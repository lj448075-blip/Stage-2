from datetime import datetime

from pydantic import BaseModel


class SubscriptionResponse(BaseModel):
    """当前用户订阅及额度信息"""

    plan_id: str
    status: str
    monthly_quota: int
    monthly_used: int
    quota_refresh_at: datetime | None = None
    started_at: datetime | None = None
    expires_at: datetime | None = None

    model_config = {"from_attributes": True}
