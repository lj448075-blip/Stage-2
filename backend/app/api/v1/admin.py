"""管理员后台 API 路由 — 仅 admin 角色可访问。

所有业务逻辑委托给 AdminService，路由层仅负责权限校验和响应序列化。
"""

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.exceptions import AppException, ForbiddenException
from app.models.user import User
from app.schemas.auth import AdminUserResponse, UserSubscriptionInfo
from app.schemas.contract import ContractResponse, ContractUpdateRequest
from app.schemas.order import OrderResponse
from app.schemas.template import TemplateResponse, TemplateUpdateRequest
from app.services.admin_service import AdminService
from app.services.payment_service import PLANS

router = APIRouter()


# ── 权限依赖 ───────────────────────────────────────────────────────

async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise ForbiddenException("仅管理员可访问")
    return current_user


def _build_admin_user_response(user: User) -> AdminUserResponse:
    """将 User 模型转换为 AdminUserResponse，附带订阅信息。"""
    subscription = None
    if user.subscriptions:
        sub = user.subscriptions[0]
        plan = PLANS.get(sub.plan_id, {})
        subscription = UserSubscriptionInfo(
            plan_id=sub.plan_id,
            plan_name=plan.get("name", sub.plan_id),
            status=sub.status,
            monthly_quota=sub.monthly_quota,
            monthly_used=sub.monthly_used,
            expires_at=sub.expires_at,
        )
    return AdminUserResponse(
        id=user.id,
        phone=user.phone,
        username=user.username,
        nickname=user.nickname,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        subscription=subscription,
    )


# ── 概览 ───────────────────────────────────────────────────────────

@router.get("/overview")
async def admin_overview(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return await AdminService(db).get_overview()


# ── 用户管理 ───────────────────────────────────────────────────────

@router.get("/users")
async def admin_list_users(
    search: str | None = Query(None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    users, total = await AdminService(db).list_users(search, skip, limit)
    return {
        "items": [_build_admin_user_response(u) for u in users],
        "total": total,
    }


@router.patch("/users/{user_id}/toggle-active")
async def admin_toggle_user_active(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return await AdminService(db).toggle_user_active(user_id, current_admin.id)


@router.delete("/users/{user_id}", status_code=204)
async def admin_delete_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    await AdminService(db).delete_user(user_id, current_admin.id)
    return None


@router.post("/users/batch-delete", status_code=200)
async def admin_batch_delete_users(
    body: dict = Body(...),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    user_ids = body.get("user_ids", [])
    if not user_ids or not isinstance(user_ids, list):
        raise AppException("user_ids 不能为空")
    count = await AdminService(db).batch_delete_users(user_ids, current_admin.id)
    return {"deleted_count": count}


# ── 合同管理 ───────────────────────────────────────────────────────

@router.get("/contracts")
async def admin_list_contracts(
    search: str | None = Query(None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    contracts, total = await AdminService(db).list_contracts(search, skip, limit)
    return {"items": [ContractResponse.model_validate(c) for c in contracts], "total": total}


@router.patch("/contracts/{contract_id}", response_model=ContractResponse)
async def admin_update_contract(
    contract_id: str,
    body: ContractUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return await AdminService(db).update_contract(contract_id, body)


@router.delete("/contracts/{contract_id}", status_code=204)
async def admin_delete_contract(
    contract_id: str,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    await AdminService(db).delete_contract(contract_id)
    return None


@router.post("/contracts/batch-delete", status_code=200)
async def admin_batch_delete_contracts(
    body: dict = Body(...),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    ids = body.get("contract_ids", [])
    if not ids or not isinstance(ids, list):
        raise AppException("contract_ids 不能为空")
    count = await AdminService(db).batch_delete_contracts(ids)
    return {"deleted_count": count}


# ── 模板管理 ───────────────────────────────────────────────────────

@router.get("/templates")
async def admin_list_templates(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    templates = await AdminService(db).list_templates()
    return [TemplateResponse.from_orm_with_tips(t) for t in templates]


@router.patch("/templates/{template_id}/toggle-active")
async def admin_toggle_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return await AdminService(db).toggle_template_active(template_id)


@router.patch("/templates/{template_id}", response_model=TemplateResponse)
async def admin_update_template(
    template_id: str,
    body: TemplateUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    tpl = await AdminService(db).update_template(template_id, body)
    return TemplateResponse.from_orm_with_tips(tpl)


@router.delete("/templates/{template_id}", status_code=204)
async def admin_delete_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    await AdminService(db).delete_template(template_id)
    return None


@router.post("/templates/batch-delete", status_code=200)
async def admin_batch_delete_templates(
    body: dict = Body(...),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    ids = body.get("template_ids", [])
    if not ids or not isinstance(ids, list):
        raise AppException("template_ids 不能为空")
    count = await AdminService(db).batch_delete_templates(ids)
    return {"deleted_count": count}


# ── 订单管理 ───────────────────────────────────────────────────────

@router.get("/orders")
async def admin_list_orders(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    orders, total = await AdminService(db).list_orders(skip, limit)
    return {"items": [OrderResponse.from_orm_coerced(o) for o in orders], "total": total}


@router.delete("/orders/{order_id}", status_code=204)
async def admin_delete_order(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    await AdminService(db).delete_order(order_id)
    return None


@router.post("/orders/batch-delete", status_code=200)
async def admin_batch_delete_orders(
    body: dict = Body(...),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    ids = body.get("order_ids", [])
    if not ids or not isinstance(ids, list):
        raise AppException("order_ids 不能为空")
    count = await AdminService(db).batch_delete_orders(ids)
    return {"deleted_count": count}
