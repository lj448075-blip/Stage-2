from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


# ── Plan ─────────────────────────────────────────────────────

class PlanFeatureResponse(BaseModel):
    """套餐功能点"""

    name: str
    included: bool = True


class PlanResponse(BaseModel):
    """套餐详情"""

    id: str
    name: str
    price: str  # Decimal 序列化为字符串
    monthly_quota: int
    features: list[str] = []


# ── Order ────────────────────────────────────────────────────

class OrderResponse(BaseModel):
    """订单详情"""

    id: str
    order_no: str
    plan_id: str
    plan_name: str
    amount: str  # Decimal → str
    status: str
    alipay_trade_no: str | None = None
    paid_at: datetime | None = None
    expire_at: datetime | None = None
    created_at: datetime

    @classmethod
    def from_orm_coerced(cls, obj) -> "OrderResponse":
        return cls(
            id=obj.id,
            order_no=obj.order_no,
            plan_id=obj.plan_id,
            plan_name=obj.plan_name,
            amount=str(obj.amount) if obj.amount is not None else "0",
            status=obj.status,
            alipay_trade_no=obj.alipay_trade_no,
            paid_at=obj.paid_at,
            expire_at=obj.expire_at,
            created_at=obj.created_at,
        )

    model_config = {"from_attributes": True, "extra": "allow"}


class OrderCreateRequest(BaseModel):
    """创建订单请求"""

    plan_id: str  # basic / pro


class BatchDeleteRequest(BaseModel):
    """批量删除订单请求"""

    order_ids: list[str]


class OrderListResponse(BaseModel):
    """订单列表"""

    items: list[OrderResponse]
    total: int


class AlipayPayResponse(BaseModel):
    """支付宝支付跳转信息"""

    order_no: str
    pay_url: str
    pay_html_url: str | None = None
    expire_at: datetime | None = None
