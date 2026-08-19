from datetime import datetime, timezone

from pydantic import BaseModel


class AnalyticsOverview(BaseModel):
    total_users: int = 0
    today_new_users: int = 0
    month_reviews: int = 0
    month_revenue: str = "0"  # Decimal → str


class UploadTrendItem(BaseModel):
    date: str
    count: int


class RiskDistribution(BaseModel):
    high: int = 0
    medium: int = 0
    low: int = 0


class RiskTypeItem(BaseModel):
    risk_type: str
    count: int


class QuotaUsage(BaseModel):
    used: int = 0
    total: int = 0
    plan_id: str = ""


class AnalyticsResponse(BaseModel):
    overview: AnalyticsOverview
    upload_trend: list[UploadTrendItem] = []
    risk_distribution: RiskDistribution
    top_risk_types: list[RiskTypeItem] = []
    quota_usage: QuotaUsage
    avg_review_duration: float = 0.0
