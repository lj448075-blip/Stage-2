"""支付宝沙箱支付集成服务。

支付宝沙箱文档: https://opendocs.alipay.com/open/204/105051
异步通知文档: https://opendocs.alipay.com/open/204/105301
"""

import base64
import html
import json
import logging
import time
import uuid
import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import parse_qs, quote

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppException, NotFoundException
from app.core.utils import next_month_first_day
from app.models.order import Order, Subscription

logger = logging.getLogger(__name__)

# 套餐定义
PLANS: dict[str, dict[str, Any]] = {
    "free": {
        "id": "free",
        "name": "免费版",
        "price": Decimal("0"),
        "monthly_quota": 3,
        "features": ["标准审核（5类风险）", "PDF 报告下载", "合同模板库"],
    },
    "basic": {
        "id": "basic",
        "name": "基础版",
        "price": Decimal("19"),
        "monthly_quota": 20,
        "features": ["深度审核（7类风险）", "PDF 报告下载", "合同模板库", "AI 法律咨询", "数据看板"],
    },
    "pro": {
        "id": "pro",
        "name": "专业版",
        "price": Decimal("99"),
        "monthly_quota": 100,
        "features": ["专业审核（10类风险+法条）", "PDF 报告下载", "合同模板库", "AI 法律咨询", "数据看板"],
    },
}

# 支付宝沙箱配置
ALIPAY_APP_ID = settings.ALIPAY_APP_ID
ALIPAY_GATEWAY = settings.ALIPAY_GATEWAY
ALIPAY_PRIVATE_KEY = settings.ALIPAY_PRIVATE_KEY
ORDER_TIMEOUT_MINUTES = 30

# 构造异步通知回调 URL（优先使用显式配置，其次使用 EXTERNAL_BASE_URL，最后降级 FRONTEND_URL）
def _get_notify_url() -> str:
    if settings.ALIPAY_NOTIFY_URL:
        return settings.ALIPAY_NOTIFY_URL
    base = settings.EXTERNAL_BASE_URL or settings.FRONTEND_URL
    notify_url = f"{base}/api/v1/orders/alipay/notify"
    # 生产环境不应使用 localhost 作为 notify_url
    if "localhost" in notify_url or "127.0.0.1" in notify_url:
        logger.warning(
            "notify_url=%s 是本地地址，支付宝沙箱将无法回调！"
            "请配置 EXTERNAL_BASE_URL 为公网可达地址（natapp/ngrok/frp）。",
            notify_url,
        )
    return notify_url


def _get_return_url(order_no: str) -> str:
    """构造支付成功后的同步跳转地址（用户浏览器从支付宝返回的页面）。

    注意：return_url 由用户浏览器发起跳转，必须使用前端地址 (FRONTEND_URL)，
    而非公网穿透地址 (EXTERNAL_BASE_URL)。后者仅用于服务器端回调 (notify_url)。
    """
    return f"{settings.FRONTEND_URL}/payment/result?order_no={order_no}"


class PaymentService:
    """支付宝沙箱支付服务。

    使用场景：
    1. 创建订单 → 返回支付宝支付链接（QR 码或跳转 URL）
    2. 支付宝异步回调 → 验签 → 更新订单状态 → 激活套餐
    3. 查询订单（本地 + 支付宝查询）
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── 套餐查询 ────────────────────────────────────────────────

    @staticmethod
    def get_plans() -> list[dict[str, Any]]:
        """获取所有套餐列表。"""
        return [PLANS[p] for p in ("free", "basic", "pro")]

    @staticmethod
    def get_plan(plan_id: str) -> dict[str, Any]:
        """获取单个套餐详情。"""
        if plan_id not in PLANS:
            raise NotFoundException("套餐不存在")
        return PLANS[plan_id]

    # ── 订单创建 ────────────────────────────────────────────────

    async def create_order(self, user_id: str, plan_id: str) -> Order:
        """创建支付订单。

        Returns:
            新建的 Order 记录（status=pending）
        """
        plan = PLANS.get(plan_id)
        if plan is None:
            raise NotFoundException("套餐不存在")
        if plan_id == "free":
            raise AppException("免费版无需购买", status_code=400, error_code="FREE_PLAN_NO_PURCHASE")

        order = Order(
            id=uuid.uuid4().hex,
            user_id=user_id,
            order_no=_generate_order_no(),
            plan_id=plan_id,
            plan_name=plan["name"],
            amount=plan["price"],
            status="pending",
            expire_at=datetime.now(timezone.utc) + timedelta(minutes=ORDER_TIMEOUT_MINUTES),
        )
        self.db.add(order)
        await self.db.flush()
        return order

    @staticmethod
    def _build_alipay_params(order: Order) -> dict[str, str]:
        """构建支付宝请求的公共参数（不含 sign）。"""
        # 金额格式化为两位小数（支付宝规范：单位为元，精确到分）
        amount_str = f"{order.amount:.2f}"
        # 支付宝要求 timestamp 使用北京时间（东八区）
        beijing_tz = timezone(timedelta(hours=8))

        # 构建业务参数
        biz_content: dict[str, str] = {
            "out_trade_no": order.order_no,
            "product_code": "FAST_INSTANT_TRADE_PAY",
            "total_amount": amount_str,
            "subject": f"文契风控 - {order.plan_name}",
            "body": f"文契风控{order.plan_name}订阅，包含{PLANS[order.plan_id]['monthly_quota']}份审核额度",
            "timeout_express": f"{ORDER_TIMEOUT_MINUTES}m",
        }

        # 扫码支付模式配置
        if settings.ALIPAY_QR_PAY_MODE > 0:
            biz_content["qr_pay_mode"] = str(settings.ALIPAY_QR_PAY_MODE)

        # 卖家信息（如配置）
        if settings.ALIPAY_SELLER_ID:
            biz_content["seller_id"] = settings.ALIPAY_SELLER_ID

        params: dict[str, str] = {
            "app_id": ALIPAY_APP_ID,
            "method": "alipay.trade.page.pay",
            "format": "JSON",
            "charset": "utf-8",
            "sign_type": "RSA2",
            "timestamp": datetime.now(beijing_tz).strftime("%Y-%m-%d %H:%M:%S"),
            "version": "1.0",
            "notify_url": _get_notify_url(),
            "return_url": _get_return_url(order.order_no),
            "biz_content": json.dumps(
                biz_content,
                ensure_ascii=False,
                separators=(",", ":"),
            ),
        }
        return params

    async def get_alipay_pay_url(self, order: Order) -> str:
        """生成支付宝沙箱支付 URL（RSA2 签名后拼接 query string）。"""
        if not ALIPAY_APP_ID or not ALIPAY_PRIVATE_KEY:
            raise AppException(
                "支付服务未配置（缺少支付宝密钥），请联系管理员",
                status_code=503,
                error_code="PAYMENT_NOT_CONFIGURED",
            )

        params = self._build_alipay_params(order)

        sign = _sign_alipay_params(params)
        if not sign:
            logger.error("支付宝签名失败: order_no=%s", order.order_no)
            raise AppException(
                "支付服务暂时不可用，请稍后重试",
                status_code=503,
                error_code="PAYMENT_SIGN_FAILED",
            )

        params["sign"] = sign
        query_string = "&".join(
            f"{quote(k, safe='')}={quote(v, safe='')}"
            for k, v in sorted(params.items())
        )
        return f"{ALIPAY_GATEWAY}?{query_string}"

    async def get_alipay_pay_html(self, order: Order) -> str:
        """生成支付宝沙箱支付 HTML 页面（POST 表单自动提交）。"""
        if not ALIPAY_APP_ID or not ALIPAY_PRIVATE_KEY:
            raise AppException(
                "支付服务未配置（缺少支付宝密钥），请联系管理员",
                status_code=503,
                error_code="PAYMENT_NOT_CONFIGURED",
            )

        params = self._build_alipay_params(order)
        sign = _sign_alipay_params(params)
        if not sign:
            logger.error("支付宝签名失败: order_no=%s", order.order_no)
            raise AppException(
                "支付服务暂时不可用，请稍后重试",
                status_code=503,
                error_code="PAYMENT_SIGN_FAILED",
            )

        params["sign"] = sign
        fields = "\n".join(
            f'    <input type="hidden" name="{html.escape(k, quote=True)}" value="{html.escape(v, quote=True)}">'
            for k, v in params.items()
        )
        # 注意：POST 表单提交时，charset 参数必须同时出现在 URL 查询字符串中
        # （支付宝网关要求 charset 在 URL 里，否则会报 invalid-signature）
        form_action = f"{ALIPAY_GATEWAY}?charset=utf-8"
        return (
            "<!DOCTYPE html>\n"
            '<html lang="zh-CN">\n'
            "<head>\n"
            '<meta charset="utf-8">\n'
            "<title>正在跳转到支付宝</title>\n"
            "</head>\n"
            "<body>\n"
            '<p style="text-align:center;margin-top:100px;font-size:18px;">正在跳转到支付宝，请稍候...</p>\n'
            f'<form id="alipay_form" method="post" action="{html.escape(form_action, quote=True)}">\n'
            f"{fields}\n"
            "</form>\n"
            '<script type="text/javascript">\n'
            "document.getElementById('alipay_form').submit();\n"
            "</script>\n"
            "</body>\n"
            "</html>\n"
        )

    # ── 支付回调 ────────────────────────────────────────────────

    async def handle_alipay_notify(self, params: dict[str, str]) -> str:
        """处理支付宝异步通知（严格遵循支付宝官方验签规范）。

        支付宝官方验签步骤（RSA2）:
        1. 收到 application/x-www-form-urlencoded 格式的 POST 数据
        2. 解析后得到所有 key=value 对（值已由 Web 框架自动 URL 解码）
        3. 取出 sign 字段值作为待验证签名
        4. 除 sign 和 sign_type 外，所有非空值参数按 key 字典序排序
        5. 用 "key=value" 格式（值不取 URL 编码，因为已解码）用 "&" 拼接成待签名字符串
        6. 用支付宝公钥执行 RSA2(SHA256withRSA) 签名验证
        7. 验签通过才信任该回调并执行业务逻辑

        此外还增加以下业务一致性校验：
        - app_id 必须与本应用一致
        - total_amount 必须与订单金额一致
        - seller_id（可选）需与配置一致（如配置）

        如果当前未配置支付宝公钥，为了避免任何人可以伪造回调，
        该方法将拒绝所有回调。
        """
        signature = params.get("sign", "")
        sign_type = params.get("sign_type", "RSA2")
        out_trade_no = params.get("out_trade_no", "")

        # ── 配置校验 ────────────────────────────────────────────
        if not ALIPAY_APP_ID:
            logger.warning("支付宝回调拒绝[out_trade_no=%s]: ALIPAY_APP_ID 未配置",
                           out_trade_no)
            return "failure"

        if not signature:
            logger.warning("支付宝回调拒绝[out_trade_no=%s]: 缺少 sign 字段",
                           out_trade_no)
            return "failure"

        # ── 构造待验签字符串 ────────────────────────────────────
        # 按支付宝规范：剔除 sign，按 key 排序，跳过空值
        # 注意：sign_type 也需要参与验签（与请求签名保持一致）
        verify_items: list[tuple[str, str]] = []
        for k in sorted(params.keys()):
            if k == "sign":
                continue
            v = params[k]
            if v is None or v == "":
                continue
            verify_items.append((k, v))
        message = "&".join(f"{k}={v}" for k, v in verify_items)

        # ── RSA2 验签 ───────────────────────────────────────────
        verified = False
        if sign_type.upper() == "RSA2":
            verified = _verify_alipay_sign(message, signature)

        if not verified:
            logger.warning(
                "支付宝回调拒绝: 签名验证失败 out_trade_no=%s sign_type=%s",
                out_trade_no, sign_type,
            )
            return "failure"

        # ── 业务一致性校验 ──────────────────────────────────────
        # 校验 app_id：防止其他应用的回调被误处理
        notify_app_id = params.get("app_id", "")
        if notify_app_id and notify_app_id != ALIPAY_APP_ID:
            logger.warning(
                "支付宝回调拒绝: app_id 不匹配 local=%s notify=%s out_trade_no=%s",
                ALIPAY_APP_ID, notify_app_id, out_trade_no,
            )
            return "failure"

        # 校验 seller_id（部分沙箱返回 seller_email，选其一）
        notify_seller = params.get("seller_id") or params.get("seller_email") or ""
        if settings.ALIPAY_SELLER_ID and notify_seller and notify_seller != settings.ALIPAY_SELLER_ID:
            logger.warning(
                "支付宝回调拒绝: seller_id 不匹配 local=%s notify=%s out_trade_no=%s",
                settings.ALIPAY_SELLER_ID, notify_seller, out_trade_no,
            )
            return "failure"

        # ── 业务处理 ────────────────────────────────────────────
        trade_status = params.get("trade_status", "")
        trade_no = params.get("trade_no", "")
        total_amount = params.get("total_amount", "")

        if not out_trade_no:
            logger.warning("支付宝回调缺少 out_trade_no")
            return "failure"

        if trade_status not in ("TRADE_SUCCESS", "TRADE_FINISHED"):
            logger.info("支付宝回调: out_trade_no=%s 状态=%s（非终态不处理）",
                        out_trade_no, trade_status)
            return "success"

        # 校验订单存在且金额一致
        order = await self.db.scalar(
            select(Order).where(Order.order_no == out_trade_no)
        )
        if order is None:
            logger.warning("支付宝回调: 订单 %s 不存在", out_trade_no)
            return "failure"

        if total_amount:
            try:
                notify_amount = Decimal(total_amount)
                if abs(notify_amount - Decimal(order.amount)) > Decimal("0.01"):
                    logger.warning(
                        "支付宝回调拒绝: 金额不匹配 order_amount=%s notify_amount=%s out_trade_no=%s",
                        order.amount, total_amount, out_trade_no,
                    )
                    return "failure"
            except Exception:
                logger.warning(
                    "支付宝回调拒绝: total_amount 解析失败 value=%s out_trade_no=%s",
                    total_amount, out_trade_no,
                )
                return "failure"

        # 幂等控制：已支付的订单直接返回 success
        if order.alipay_trade_no and order.status == "paid":
            logger.info("支付宝回调: 订单 %s 已处理（幂等）", out_trade_no)
            return "success"

        # 更新订单状态
        order.status = "paid"
        order.alipay_trade_no = trade_no
        order.paid_at = datetime.now(timezone.utc)

        # 激活/升级套餐
        await self._activate_subscription(order.user_id, order.plan_id)

        await self.db.flush()
        logger.info("支付宝支付成功: 订单 %s, 金额 %s", out_trade_no, order.amount)
        return "success"

    # ── 订单查询 ────────────────────────────────────────────────

    async def get_order(self, order_id: str, user_id: str | None = None) -> Order:
        """获取订单详情（可选所有权校验）。"""
        predicates = [Order.id == order_id]
        if user_id:
            predicates.append(Order.user_id == user_id)
        order = await self.db.scalar(select(Order).where(*predicates))
        if order is None:
            raise NotFoundException("订单不存在")
        return order

    async def get_order_by_no(self, order_no: str) -> Order | None:
        """按订单号查找。"""
        return await self.db.scalar(select(Order).where(Order.order_no == order_no))

    async def list_orders(
        self, user_id: str, skip: int = 0, limit: int = 20
    ) -> tuple[list[Order], int]:
        """获取用户订单列表。"""
        count = await self.db.scalar(
            select(func.count()).select_from(Order).where(Order.user_id == user_id)
        ) or 0
        result = await self.db.scalars(
            select(Order)
            .where(Order.user_id == user_id)
            .order_by(Order.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.all()), count

    async def delete_order(self, order_id: str, user_id: str) -> None:
        """删除订单 — 仅允许删除非 paid 状态且属于当前用户的订单。"""
        order = await self.db.scalar(
            select(Order).where(Order.id == order_id, Order.user_id == user_id)
        )
        if order is None:
            raise NotFoundException("订单不存在")
        if order.status == "paid":
            raise AppException(
                "已支付的订单不可删除",
                status_code=400,
                error_code="ORDER_DELETE_FORBIDDEN",
            )
        await self.db.delete(order)
        await self.db.flush()

    async def batch_delete_orders(self, order_ids: list[str], user_id: str) -> int:
        """批量删除订单 — 仅删除非 paid 状态且属于当前用户的订单，返回成功删除的数量。"""
        if not order_ids:
            return 0
        result = await self.db.scalars(
            select(Order).where(
                Order.id.in_(order_ids),
                Order.user_id == user_id,
                Order.status != "paid",
            )
        )
        orders = list(result.all())
        for order in orders:
            await self.db.delete(order)
        await self.db.flush()
        return len(orders)

    # ── 支付宝主动查单 ──────────────────────────────────────────

    async def query_alipay_order(self, out_trade_no: str) -> dict[str, Any] | None:
        """调用支付宝 alipay.trade.query 接口查询订单状态。

        Returns:
            成功时返回支付宝订单信息字典；失败或未找到返回 None
        """
        if not ALIPAY_APP_ID or not ALIPAY_PRIVATE_KEY:
            logger.warning("支付宝查单: 配置不完整")
            return None

        max_retries = 2
        last_error = None

        for attempt in range(max_retries + 1):
            try:
                biz_content = json.dumps({
                    "out_trade_no": out_trade_no,
                }, ensure_ascii=False, separators=(",", ":"))

                beijing_tz = timezone(timedelta(hours=8))
                params = {
                    "app_id": ALIPAY_APP_ID,
                    "method": "alipay.trade.query",
                    "format": "JSON",
                    "charset": "utf-8",
                    "sign_type": "RSA2",
                    "timestamp": datetime.now(beijing_tz).strftime("%Y-%m-%d %H:%M:%S"),
                    "version": "1.0",
                    "biz_content": biz_content,
                }

                sign = _sign_alipay_params(params)
                if not sign:
                    return None
                params["sign"] = sign

                # 使用 GET 方式（POST 方式在沙箱环境可能有编码问题）
                query_string = "&".join(
                    f"{quote(k, safe='')}={quote(v, safe='')}"
                    for k, v in sorted(params.items())
                )
                url = f"{ALIPAY_GATEWAY}?{query_string}"

                async with httpx.AsyncClient(timeout=30.0) as client:
                    resp = await client.get(url)
                    resp.raise_for_status()
                    data = resp.json()

                resp_key = "alipay_trade_query_response"
                if resp_key not in data:
                    logger.warning("支付宝查单响应格式异常: out_trade_no=%s keys=%s",
                                   out_trade_no, list(data.keys()))
                    return None

                result = data[resp_key]
                code = str(result.get("code", ""))
                if code != "10000":
                    sub_code = result.get("sub_code", "")
                    # 订单不存在是正常情况（刚创建可能还没同步），不打 warning
                    if sub_code == "ACQ.TRADE_NOT_EXIST":
                        logger.info(
                            "支付宝查单: 订单不存在 out_trade_no=%s (可能尚未同步)",
                            out_trade_no,
                        )
                    else:
                        logger.warning(
                            "支付宝查单失败: out_trade_no=%s code=%s msg=%s sub_code=%s sub_msg=%s",
                            out_trade_no, code, result.get("msg", ""),
                            sub_code, result.get("sub_msg", ""),
                        )
                    return None

                return result

            except Exception as e:
                last_error = e
                if attempt < max_retries:
                    logger.info("支付宝查单第 %d 次失败，重试中: out_trade_no=%s error=%s",
                                attempt + 1, out_trade_no, str(e)[:100])
                    await asyncio.sleep(1)
                else:
                    logger.exception("支付宝查单异常（已重试%d次）: out_trade_no=%s",
                                     max_retries, out_trade_no)

        return None

    async def sync_order_status_from_alipay(self, order_no: str) -> bool:
        """主动从支付宝查询订单状态，如果已支付则更新本地订单状态。

        Returns:
            True 表示订单已支付（或已支付已更新），False 表示未支付或查询失败
        """
        order = await self.get_order_by_no(order_no)
        if order is None:
            return False

        if order.status == "paid":
            return True

        alipay_result = await self.query_alipay_order(order_no)
        if not alipay_result:
            return False

        trade_status = alipay_result.get("trade_status", "")
        if trade_status not in ("TRADE_SUCCESS", "TRADE_FINISHED"):
            logger.info(
                "支付宝查单: 订单 %s 状态 %s（未支付）",
                order_no, trade_status,
            )
            return False

        trade_no = alipay_result.get("trade_no", "")
        total_amount = alipay_result.get("total_amount", "")

        if total_amount:
            try:
                notify_amount = Decimal(total_amount)
                if abs(notify_amount - Decimal(order.amount)) > Decimal("0.01"):
                    logger.warning(
                        "支付宝查单: 金额不匹配 order_amount=%s alipay_amount=%s out_trade_no=%s",
                        order.amount, total_amount, order_no,
                    )
                    return False
            except Exception:
                logger.warning("支付宝查单: 金额解析失败 value=%s", total_amount)
                return False

        order.status = "paid"
        order.alipay_trade_no = trade_no
        order.paid_at = datetime.now(timezone.utc)

        await self._activate_subscription(order.user_id, order.plan_id)
        await self.db.flush()

        logger.info(
            "支付宝主动查单更新成功: 订单 %s, 金额 %s",
            order_no, order.amount,
        )
        return True

    # ── 套餐激活 ────────────────────────────────────────────────

    async def _activate_subscription(self, user_id: str, plan_id: str) -> Subscription:
        """激活或升级用户的订阅套餐。"""
        plan = PLANS[plan_id]

        # 查找当前有效订阅
        sub = await self.db.scalar(
            select(Subscription).where(
                Subscription.user_id == user_id,
                Subscription.status == "active",
            )
        )

        now = datetime.now(timezone.utc)

        if sub is None:
            # 新用户或无有效订阅 → 创建
            sub = Subscription(
                id=uuid.uuid4().hex,
                user_id=user_id,
                plan_id=plan_id,
                status="active",
                monthly_quota=plan["monthly_quota"],
                monthly_used=0,
                started_at=now,
                expires_at=now + timedelta(days=30),
                quota_refresh_at=next_month_first_day(),
            )
            self.db.add(sub)
        else:
            # 升级套餐：新额度立即生效 = 新套餐月额度 - 本月已用额度
            remaining_new = max(0, plan["monthly_quota"] - sub.monthly_used)
            sub.plan_id = plan_id
            sub.monthly_quota = plan["monthly_quota"]
            sub.monthly_used = sub.monthly_used  # 保留已用额度
            sub.expires_at = now + timedelta(days=30)

        await self.db.flush()
        return sub


def _generate_order_no() -> str:
    """生成 32 位唯一订单号。"""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"WQ{ts}{uuid.uuid4().hex[:16].upper()}"




# ── 支付宝签名 / 验签（RSA2） ────────────────────────────────

_ALIPAY_PUBLIC_KEY = settings.ALIPAY_PUBLIC_KEY
_ALIPAY_PRIVATE_KEY = settings.ALIPAY_PRIVATE_KEY


def _prepare_private_pem(raw_key: str) -> str:
    """将原始的应用私钥字符串包装为 PEM 格式。

    支付宝开放平台的密钥工具可能生成 PKCS#1 或 PKCS#8 两种格式：
    - PKCS#8: 以 "MIIEvQI..." 开头, 需要 -----BEGIN PRIVATE KEY-----
    - PKCS#1: 以 "MIIEpAI..." 开头, 需要 -----BEGIN RSA PRIVATE KEY-----

    此函数尝试两种格式，返回能被 cryptography 库正确加载的版本。
    """
    raw_key = raw_key.strip()
    if "-----BEGIN" in raw_key:
        return raw_key

    from cryptography.hazmat.primitives import serialization

    # 先尝试 PKCS#8 (通用私钥格式)
    pem_pkcs8 = (
        "-----BEGIN PRIVATE KEY-----\n"
        + "\n".join(raw_key[i:i + 64] for i in range(0, len(raw_key), 64))
        + "\n-----END PRIVATE KEY-----"
    )
    try:
        serialization.load_pem_private_key(pem_pkcs8.encode("utf-8"), password=None)
        return pem_pkcs8
    except Exception:
        pass

    # PKCS#8 失败, 尝试 PKCS#1 (RSA 私钥格式)
    pem_pkcs1 = (
        "-----BEGIN RSA PRIVATE KEY-----\n"
        + "\n".join(raw_key[i:i + 64] for i in range(0, len(raw_key), 64))
        + "\n-----END RSA PRIVATE KEY-----"
    )
    try:
        serialization.load_pem_private_key(pem_pkcs1.encode("utf-8"), password=None)
        return pem_pkcs1
    except Exception:
        pass

    # 两种都失败, 返回 PKCS#8 作为默认 (让调用方拿到明确错误)
    return pem_pkcs8


def _prepare_public_pem(raw_key: str) -> str:
    """将原始的支付宝公钥字符串包装为 PEM 格式。"""
    raw_key = raw_key.strip()
    if "-----BEGIN" in raw_key:
        return raw_key
    return (
        "-----BEGIN PUBLIC KEY-----\n"
        + "\n".join(raw_key[i:i + 64] for i in range(0, len(raw_key), 64))
        + "\n-----END PUBLIC KEY-----"
    )


def _sign_alipay_params(params: dict[str, str]) -> str | None:
    """对支付宝请求参数进行 RSA2 签名（SHA256withRSA + PKCS1v15）。

    按支付宝官方签名流程：
    1. 按 key 字典序排序（跳过 sign/sign_type，跳过空值）
    2. 用 "key=value" 格式 "&" 拼接为待签名字符串（值不做 URL 编码）
    3. 用应用私钥对该字符串做 SHA256withRSA 签名
    4. 将签名结果做 base64 编码后返回

    Returns:
        成功时返回 base64 字符串；未配置私钥或签名失败时返回 None
    """
    if not _ALIPAY_PRIVATE_KEY:
        logger.warning("支付宝签名: ALIPAY_PRIVATE_KEY 未配置")
        return None

    try:
        # 构造待签名字符串
        # 注意：sign_type 也需要参与签名（支付宝沙箱网关会用包含 sign_type 的字符串验签）
        sign_items: list[tuple[str, str]] = []
        for k in sorted(params.keys()):
            if k == "sign":
                continue
            v = params[k]
            if v is None or v == "":
                continue
            sign_items.append((k, v))
        message = "&".join(f"{k}={v}" for k, v in sign_items)

        pem_key = _prepare_private_pem(_ALIPAY_PRIVATE_KEY)
        private_key = serialization.load_pem_private_key(
            pem_key.encode("utf-8"),
            password=None,
        )
        sig_bytes = private_key.sign(
            message.encode("utf-8"),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
        return base64.b64encode(sig_bytes).decode("ascii")
    except Exception:
        logger.exception("支付宝签名: 异常")
        return None


def _verify_alipay_sign(message: str, signature: str) -> bool:
    """使用支付宝公钥进行 RSA2 (SHA256withRSA) 签名验证。

    如果未配置支付宝公钥，则返回 False，以防止伪造回调被信任。

    Args:
        message: 已按 key 排序并以 "key=value" 拼接的待签名字符串
            （不含 sign 和 sign_type 字段）。
        signature: 支付宝回调中 sign 字段的值（base64 字符串）。

    Returns:
        True 表示验签通过，False 表示验签失败或缺少必要配置。
    """
    if not _ALIPAY_PUBLIC_KEY:
        logger.warning("支付宝签名验证: ALIPAY_PUBLIC_KEY 未配置，拒绝")
        return False

    try:
        pem_key = _prepare_public_pem(_ALIPAY_PUBLIC_KEY)
        public_key = serialization.load_pem_public_key(pem_key.encode("utf-8"))
        sig_bytes = base64.b64decode(signature)

        public_key.verify(
            sig_bytes,
            message.encode("utf-8"),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
        return True
    except InvalidSignature:
        logger.warning("支付宝签名验证: 签名不匹配")
        return False
    except Exception:
        logger.exception("支付宝签名验证: 异常")
        return False
