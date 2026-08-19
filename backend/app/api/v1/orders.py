from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.exceptions import AppException, ForbiddenException, NotFoundException, UnauthorizedException
from app.core.security import create_pay_token, decode_pay_token
from app.models.user import User
from app.schemas.order import (
    AlipayPayResponse,
    BatchDeleteRequest,
    OrderCreateRequest,
    OrderListResponse,
    OrderResponse,
    PlanResponse,
)
from app.services.payment_service import PLANS, PaymentService

router = APIRouter()


# ── 套餐 ──────────────────────────────────────────────────────────


@router.get("/plans", response_model=list[PlanResponse])
async def list_plans():
    """获取所有套餐列表。"""
    plans = PaymentService.get_plans()
    return [
        PlanResponse(
            id=p["id"],
            name=p["name"],
            price=str(p["price"]),
            monthly_quota=p["monthly_quota"],
            features=p["features"],
        )
        for p in plans
    ]


@router.get("/plans/{plan_id}", response_model=PlanResponse)
async def get_plan(plan_id: str):
    """获取单个套餐详情。"""
    p = PaymentService.get_plan(plan_id)
    return PlanResponse(
        id=p["id"],
        name=p["name"],
        price=str(p["price"]),
        monthly_quota=p["monthly_quota"],
        features=p["features"],
    )


# ── 订单 ──────────────────────────────────────────────────────────


@router.post("/orders", response_model=AlipayPayResponse, status_code=201)
async def create_order(
    body: OrderCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """创建订单，返回支付宝支付链接。"""
    svc = PaymentService(db)
    order = await svc.create_order(current_user.id, body.plan_id)
    pay_url = await svc.get_alipay_pay_url(order)
    # 生成一次性的 pay_token，嵌入 HTML 支付页 URL，解决浏览器导航无 Bearer token 的问题
    pay_token = create_pay_token(order.order_no, current_user.id)
    return AlipayPayResponse(
        order_no=order.order_no,
        pay_url=pay_url,
        pay_html_url=f"/api/v1/orders/orders/by-no/{order.order_no}/pay?token={pay_token}",
        expire_at=order.expire_at,
    )


@router.get("/orders", response_model=OrderListResponse)
async def list_orders(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取当前用户的订单列表。"""
    svc = PaymentService(db)
    items, total = await svc.list_orders(current_user.id, skip, limit)
    return OrderListResponse(
        items=[OrderResponse.from_orm_coerced(o) for o in items],
        total=total,
    )


@router.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取订单详情。"""
    svc = PaymentService(db)
    order = await svc.get_order(order_id, current_user.id)
    return OrderResponse.from_orm_coerced(order)


@router.delete("/orders/{order_id}", status_code=204)
async def delete_order(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """删除订单（仅允许删除非 paid 状态的订单）。"""
    svc = PaymentService(db)
    await svc.delete_order(order_id, current_user.id)
    return None


@router.post("/orders/batch-delete", status_code=200)
async def batch_delete_orders(
    body: BatchDeleteRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """批量删除订单（仅删除非 paid 状态的订单）。"""
    svc = PaymentService(db)
    count = await svc.batch_delete_orders(body.order_ids, current_user.id)
    await db.commit()
    return {"deleted": count}


@router.get("/orders/by-no/{order_no}", response_model=OrderResponse)
async def get_order_by_no(
    order_no: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """按订单号查询订单（支付结果页使用）。

    如果订单状态为 pending，会主动向支付宝查询订单状态，
    确保支付结果能及时同步（即使异步回调延迟或丢失）。
    """
    svc = PaymentService(db)
    order = await svc.get_order_by_no(order_no)
    if order is None or order.user_id != current_user.id:
        raise NotFoundException("订单不存在")

    if order.status == "pending":
        await svc.sync_order_status_from_alipay(order_no)
        await db.commit()
        order = await svc.get_order_by_no(order_no)

    return OrderResponse.from_orm_coerced(order)


@router.get("/orders/by-no/{order_no}/pay", response_class=HTMLResponse)
async def get_order_pay_html(
    order_no: str,
    token: str = Query(..., description="支付令牌（由创建订单接口返回）"),
    db: AsyncSession = Depends(get_db),
):
    """按订单号返回支付宝支付 HTML 表单（POST 自动提交）。

    认证方式：通过 URL query 参数 ?token=... 传递一次性支付令牌，
    而非 Authorization header —— 因为本端点由浏览器 window.open 导航调用，
    无法附加 Bearer token。
    """
    # 验证 pay_token
    try:
        payload = decode_pay_token(token)
    except Exception:
        raise UnauthorizedException("支付令牌无效或已过期")

    if payload.get("order_no") != order_no:
        raise UnauthorizedException("支付令牌与订单不匹配")

    user_id = payload.get("sub")

    svc = PaymentService(db)
    order = await svc.get_order_by_no(order_no)
    if order is None or order.user_id != user_id:
        raise NotFoundException("订单不存在")
    if order.status != "pending":
        raise AppException(
            "订单状态不允许支付",
            status_code=400,
            error_code="ORDER_NOT_PAYABLE",
        )
    pay_html = await svc.get_alipay_pay_html(order)
    return HTMLResponse(content=pay_html)


# ── 支付回调 ──────────────────────────────────────────────────────


@router.post("/orders/alipay/notify")
async def alipay_notify(request: Request, db: AsyncSession = Depends(get_db)):
    """支付宝异步通知回调。

    支付宝服务器会以 application/x-www-form-urlencoded 形式 POST 回调数据。
    此端点：
    1. 解析所有表单字段
    2. 转交给 PaymentService 进行验签 + 业务一致性校验
    3. 验签通过后更新订单状态并激活订阅
    4. 返回 "success" 告知支付宝不再重试（失败时返回 "failure"）
    """
    import logging
    logger = logging.getLogger(__name__)

    form = await request.form()
    params: dict[str, str] = {k: str(v) for k, v in form.items()}

    out_trade_no = params.get("out_trade_no", "")
    trade_status = params.get("trade_status", "")
    logger.info(
        "收到支付宝回调: out_trade_no=%s trade_status=%s params=%s",
        out_trade_no, trade_status, list(params.keys()),
    )

    svc = PaymentService(db)
    result = await svc.handle_alipay_notify(params)

    logger.info(
        "支付宝回调处理结果: out_trade_no=%s result=%s",
        out_trade_no, result,
    )

    if result == "success":
        await db.commit()
    else:
        await db.rollback()

    return PlainTextResponse(content=result)
