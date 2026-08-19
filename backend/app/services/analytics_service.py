"""数据看板服务 — 聚合统计查询。"""

from datetime import datetime, timezone, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.contract import Contract
from app.models.review import ReviewResult, RiskItem
from app.models.order import Order, Subscription
from app.schemas.analytics import (
    AnalyticsOverview,
    AnalyticsResponse,
    QuotaUsage,
    RiskDistribution,
    RiskTypeItem,
    UploadTrendItem,
)


class AnalyticsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_analytics(self, user_id: str, role: str = "user") -> AnalyticsResponse:
        """获取个人用户的看板数据。"""
        now = datetime.now(timezone.utc)
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        # 上传趋势（近30天）
        upload_trend = await self._upload_trend(user_id, now - timedelta(days=30), now)

        # 风险分布（近30天）
        risk_dist = await self._risk_distribution(user_id, month_start)

        # 高频风险类型
        top_risk_types = await self._top_risk_types(user_id, 5)

        # 额度使用（管理员不受限制）
        quota = await self._quota_usage(user_id, role)

        # 平均审核耗时
        avg_duration = await self._avg_review_duration(user_id, month_start)

        # 概览（个人：审核数量 + 合同数量）
        total_contracts = await self.db.scalar(
            select(func.count())
            .select_from(Contract)
            .where(
                Contract.user_id == user_id,
                Contract.is_deleted == False,  # noqa: E712
            )
        ) or 0

        month_reviews = await self.db.scalar(
            select(func.count())
            .select_from(ReviewResult)
            .join(Contract, ReviewResult.contract_id == Contract.id)
            .where(
                Contract.user_id == user_id,
                ReviewResult.created_at >= month_start,
            )
        ) or 0

        return AnalyticsResponse(
            overview=AnalyticsOverview(
                total_users=1,  # 个人看板不显示总用户
                today_new_users=0,
                month_reviews=month_reviews,
                month_revenue="0",
            ),
            upload_trend=upload_trend,
            risk_distribution=risk_dist,
            top_risk_types=top_risk_types,
            quota_usage=quota,
            avg_review_duration=avg_duration,
        )

    async def get_admin_analytics(self) -> AnalyticsResponse:
        """获取管理员全局看板。"""
        now = datetime.now(timezone.utc)
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        thirty_days_ago = now - timedelta(days=30)

        total_users = await self.db.scalar(
            select(func.count()).select_from(User).where(User.is_deleted == False)  # noqa: E712
        ) or 0

        today_new = await self.db.scalar(
            select(func.count()).select_from(User).where(
                User.created_at >= day_start,
                User.is_deleted == False,  # noqa: E712
            )
        ) or 0

        month_reviews = await self.db.scalar(
            select(func.count()).select_from(ReviewResult).where(
                ReviewResult.created_at >= month_start
            )
        ) or 0

        month_orders = await self.db.scalar(
            select(func.sum(Order.amount)).select_from(Order).where(
                Order.status == "paid",
                Order.paid_at >= month_start,
            )
        )

        upload_trend = await self._admin_upload_trend(thirty_days_ago, now)

        risk_dist = await self._admin_risk_distribution(month_start)

        top_risk_types = await self._admin_top_risk_types(5)

        avg_duration = await self._admin_avg_review_duration(month_start)

        return AnalyticsResponse(
            overview=AnalyticsOverview(
                total_users=total_users,
                today_new_users=today_new,
                month_reviews=month_reviews,
                month_revenue=str(month_orders or 0),
            ),
            upload_trend=upload_trend,
            risk_distribution=risk_dist,
            top_risk_types=top_risk_types,
            quota_usage=QuotaUsage(),
            avg_review_duration=avg_duration,
        )

    async def _admin_upload_trend(self, since: datetime, until: datetime) -> list[UploadTrendItem]:
        rows = await self.db.execute(
            select(
                func.date(Contract.created_at).label("date"),
                func.count().label("cnt"),
            )
            .where(
                Contract.created_at >= since,
                Contract.is_deleted == False,  # noqa: E712
            )
            .group_by(func.date(Contract.created_at))
            .order_by(func.date(Contract.created_at).asc())
        )
        return [UploadTrendItem(date=str(r.date), count=r.cnt) for r in rows.all()]

    async def _admin_risk_distribution(self, since: datetime) -> RiskDistribution:
        rows = await self.db.execute(
            select(RiskItem.risk_level, func.count().label("cnt"))
            .join(ReviewResult, RiskItem.review_result_id == ReviewResult.id)
            .where(RiskItem.created_at >= since)
            .group_by(RiskItem.risk_level)
        )
        dist = RiskDistribution()
        for r in rows.all():
            if r.risk_level == "high":
                dist.high = r.cnt
            elif r.risk_level == "medium":
                dist.medium = r.cnt
            elif r.risk_level == "low":
                dist.low = r.cnt
        return dist

    async def _admin_top_risk_types(self, limit: int) -> list[RiskTypeItem]:
        rows = await self.db.execute(
            select(RiskItem.risk_type, func.count().label("cnt"))
            .join(ReviewResult, RiskItem.review_result_id == ReviewResult.id)
            .group_by(RiskItem.risk_type)
            .order_by(func.count().desc())
            .limit(limit)
        )
        return [RiskTypeItem(risk_type=r.risk_type, count=r.cnt) for r in rows.all()]

    async def _admin_avg_review_duration(self, since: datetime) -> float:
        avg = await self.db.scalar(
            select(func.avg(ReviewResult.duration_seconds))
            .where(
                ReviewResult.status == "done",
                ReviewResult.created_at >= since,
            )
        )
        return round(float(avg or 0), 1)

    # ── helpers ───────────────────────────────────────────────

    async def _upload_trend(self, user_id: str, since: datetime, until: datetime) -> list[UploadTrendItem]:
        rows = await self.db.execute(
            select(
                func.date(Contract.created_at).label("date"),
                func.count().label("cnt"),
            )
            .where(
                Contract.user_id == user_id,
                Contract.created_at >= since,
                Contract.is_deleted == False,  # noqa: E712
            )
            .group_by(func.date(Contract.created_at))
            .order_by(func.date(Contract.created_at).asc())
        )
        return [UploadTrendItem(date=str(r.date), count=r.cnt) for r in rows.all()]

    async def _risk_distribution(self, user_id: str, since: datetime) -> RiskDistribution:
        rows = await self.db.execute(
            select(RiskItem.risk_level, func.count().label("cnt"))
            .join(ReviewResult, RiskItem.review_result_id == ReviewResult.id)
            .join(Contract, ReviewResult.contract_id == Contract.id)
            .where(Contract.user_id == user_id, RiskItem.created_at >= since)
            .group_by(RiskItem.risk_level)
        )
        dist = RiskDistribution()
        for r in rows.all():
            if r.risk_level == "high":
                dist.high = r.cnt
            elif r.risk_level == "medium":
                dist.medium = r.cnt
            elif r.risk_level == "low":
                dist.low = r.cnt
        return dist

    async def _top_risk_types(self, user_id: str, limit: int) -> list[RiskTypeItem]:
        rows = await self.db.execute(
            select(RiskItem.risk_type, func.count().label("cnt"))
            .join(ReviewResult, RiskItem.review_result_id == ReviewResult.id)
            .join(Contract, ReviewResult.contract_id == Contract.id)
            .where(Contract.user_id == user_id)
            .group_by(RiskItem.risk_type)
            .order_by(func.count().desc())
            .limit(limit)
        )
        return [RiskTypeItem(risk_type=r.risk_type, count=r.cnt) for r in rows.all()]

    async def _quota_usage(self, user_id: str, role: str = "user") -> QuotaUsage:
        if role == "admin":
            return QuotaUsage(used=0, total=999999, plan_id="admin")
        sub = await self.db.scalar(
            select(Subscription).where(
                Subscription.user_id == user_id,
                Subscription.status == "active",
            )
        )
        if sub is None:
            return QuotaUsage()
        return QuotaUsage(used=sub.monthly_used, total=sub.monthly_quota, plan_id=sub.plan_id)

    async def _avg_review_duration(self, user_id: str, since: datetime) -> float:
        avg = await self.db.scalar(
            select(func.avg(ReviewResult.duration_seconds))
            .join(Contract, ReviewResult.contract_id == Contract.id)
            .where(
                Contract.user_id == user_id,
                ReviewResult.status == "done",
                ReviewResult.created_at >= since,
            )
        )
        return round(float(avg or 0), 1)
