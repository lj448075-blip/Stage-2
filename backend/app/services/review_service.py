"""审核业务逻辑：审核记录 CRUD、风险条目管理。"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.models.contract import Contract
from app.models.review import ReviewResult, RiskItem
from app.schemas.review import RiskItemStatusUpdate


class ReviewService:
    """审核记录与风险条目管理。"""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── 审核记录 ─────────────────────────────────────────────────

    async def create_review(self, contract_id: str) -> ReviewResult:
        """为合同创建一条待处理的审核记录。"""
        review = ReviewResult(
            id=uuid.uuid4().hex,
            contract_id=contract_id,
            status="pending",
        )
        self.db.add(review)
        await self.db.flush()
        return review

    async def get_review(self, review_id: str) -> ReviewResult:
        """获取单条审核记录（含风险条目）。"""
        review = await self.db.scalar(
            select(ReviewResult).where(ReviewResult.id == review_id)
        )
        if review is None:
            raise NotFoundException("审核记录不存在")
        return review

    async def get_latest_review(self, contract_id: str) -> ReviewResult | None:
        """获取合同最近一次审核记录。"""
        return await self.db.scalar(
            select(ReviewResult)
            .where(ReviewResult.contract_id == contract_id)
            .order_by(ReviewResult.created_at.desc())
        )

    async def get_reviews_for_contract(self, contract_id: str) -> list[ReviewResult]:
        """获取合同的所有历史审核记录（按时间倒序）。"""
        result = await self.db.scalars(
            select(ReviewResult)
            .where(ReviewResult.contract_id == contract_id)
            .order_by(ReviewResult.created_at.desc())
        )
        return list(result.all())

    async def update_review_status(
        self, review_id: str, status: str
    ) -> ReviewResult:
        """更新审核记录状态。"""
        review = await self.get_review(review_id)
        review.status = status
        await self.db.flush()
        return review

    async def complete_review(
        self,
        review_id: str,
        overall_assessment: str,
        risk_items: list[dict],
        duration_seconds: int,
    ) -> ReviewResult:
        """审核完成：写入总体评价 + 风险条目。

        逐条 flush 而非批量：SQLAlchemy 2.0 insertmanyvalues 与 asyncpg UUID
        sentinel 存在类型不匹配问题（发送 str hex，RETURNING 返回 str hex，
        但内部的 sentinel key 比较使用了不同的表示），逐条插入可避免此 Bug。
        参见: https://github.com/sqlalchemy/sqlalchemy/issues/9607
        """
        review = await self.get_review(review_id)
        review.status = "done"
        review.overall_assessment = overall_assessment
        review.duration_seconds = duration_seconds

        for item in risk_items:
            risk = RiskItem(
                id=uuid.uuid4().hex,
                review_result_id=review_id,
                risk_level=item.get("risk_level", "low"),
                risk_type=item.get("risk_type", ""),
                description=item.get("description", ""),
                original_text=item.get("original_text", ""),
                position_start=item.get("position_start"),
                position_end=item.get("position_end"),
                legal_basis=item.get("legal_basis"),
                suggestion=item.get("suggestion"),
                suggested_clause=item.get("suggested_clause"),
            )
            self.db.add(risk)
            await self.db.flush()  # 逐条 flush 避免 insertmanyvalues sentinel 问题

        return review

    async def fail_review(self, review_id: str, error_message: str) -> ReviewResult:
        """审核失败：记录失败状态和总体评价。"""
        review = await self.get_review(review_id)
        review.status = "failed"
        review.overall_assessment = error_message  # 复用字段存储错误信息
        await self.db.flush()
        return review

    # ── 风险条目 ─────────────────────────────────────────────────

    async def update_risk_item_status(
        self, risk_item_id: str, data: RiskItemStatusUpdate
    ) -> RiskItem:
        """更新用户对某条风险的状态和备注。"""
        risk = await self.db.scalar(
            select(RiskItem).where(RiskItem.id == risk_item_id)
        )
        if risk is None:
            raise NotFoundException("风险条目不存在")

        if data.user_status is not None:
            risk.user_status = data.user_status
        if data.user_note is not None:
            risk.user_note = data.user_note

        await self.db.flush()
        return risk

    async def get_risk_items(self, review_id: str) -> list[RiskItem]:
        """获取某次审核的所有风险条目。"""
        result = await self.db.scalars(
            select(RiskItem)
            .where(RiskItem.review_result_id == review_id)
            .order_by(
                # 高风险在前（desc 使 TRUE 排在 FALSE 前面）
                (RiskItem.risk_level == "high").desc(),
                (RiskItem.risk_level == "medium").desc(),
                (RiskItem.risk_level == "low").desc(),
            )
        )
        return list(result.all())

    # ── 风险统计 ─────────────────────────────────────────────────

    @staticmethod
    def count_by_level(
        risk_items: list[RiskItem],
    ) -> dict[str, int]:
        """统计各等级风险数量。"""
        counts: dict[str, int] = {"high": 0, "medium": 0, "low": 0}
        for item in risk_items:
            level = item.risk_level
            if level in counts:
                counts[level] += 1
        return counts
