"""管理员后台业务逻辑 — 概览 + 用户/合同/模板/订单的 CRUD 管理。"""

from datetime import datetime, timezone

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.exceptions import AppException, NotFoundException
from app.models.user import User
from app.models.contract import Contract
from app.models.template import Template
from app.models.order import Order, Subscription
from app.schemas.contract import ContractUpdateRequest
from app.schemas.template import TemplateUpdateRequest
from app.services.analytics_service import AnalyticsService

# 批量操作最大数量
MAX_BATCH_SIZE = 100


class AdminService:
    """管理员后台服务层 — 所有管理操作集中于此。"""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @staticmethod
    def _check_not_self(operator_id: str, target_id: str, action: str) -> None:
        """防止管理员误操作自己的账号。"""
        if operator_id == target_id:
            raise AppException(
                f"不能{action}自己的账号",
                status_code=400,
                error_code="CANNOT_TARGET_SELF",
            )

    async def get_overview(self) -> dict:
        svc = AnalyticsService(self.db)
        return await svc.get_admin_analytics()

    # ── 用户管理 ─────────────────────────────────────────────────

    async def list_users(
        self, search: str | None = None, skip: int = 0, limit: int = 20,
    ) -> tuple[list[User], int]:
        predicates = [User.is_deleted == False, User.role != "admin"]  # noqa: E712
        if search:
            predicates.append(
                or_(
                    User.username.ilike(f"%{search}%"),
                    User.phone.ilike(f"%{search}%"),
                    User.nickname.ilike(f"%{search}%"),
                )
            )
        total = await self.db.scalar(
            select(func.count()).select_from(User).where(*predicates)
        ) or 0
        result = await self.db.scalars(
            select(User)
            .options(joinedload(User.subscriptions))
            .where(*predicates)
            .order_by(User.created_at.desc())
            .offset(skip).limit(limit)
        )
        return list(result.unique().all()), total

    async def toggle_user_active(self, user_id: str, operator_id: str) -> dict:
        self._check_not_self(operator_id, user_id, "禁用/启用自己的")
        user = await self._get_user(user_id)
        user.is_active = not user.is_active
        await self.db.flush()
        return {"id": user.id, "is_active": user.is_active}

    async def delete_user(self, user_id: str, operator_id: str) -> None:
        """硬删除用户（彻底删除）。"""
        self._check_not_self(operator_id, user_id, "删除")
        user = await self._get_user(user_id)
        await self.db.delete(user)
        await self.db.flush()

    async def batch_delete_users(self, user_ids: list[str], operator_id: str) -> int:
        """批量硬删除用户，返回删除数量。禁止删除操作者自己。"""
        if len(user_ids) > MAX_BATCH_SIZE:
            raise AppException(
                f"单次批量操作最多 {MAX_BATCH_SIZE} 条",
                status_code=400,
                error_code="BATCH_TOO_LARGE",
            )
        # 从列表中排除操作者自己
        filtered = [uid for uid in user_ids if uid != operator_id]
        if not filtered:
            raise AppException("没有可删除的用户", status_code=400, error_code="NOTHING_TO_DELETE")
        result = await self.db.execute(
            delete(User).where(User.id.in_(filtered), User.is_deleted == False)  # noqa: E712
        )
        await self.db.flush()
        return result.rowcount or 0

    async def _get_user(self, user_id: str) -> User:
        user = await self.db.scalar(
            select(User)
            .options(joinedload(User.subscriptions))
            .where(User.id == user_id, User.is_deleted == False)  # noqa: E712
        )
        if user is None:
            raise NotFoundException("用户不存在")
        return user

    # ── 合同管理 ─────────────────────────────────────────────────

    async def list_contracts(
        self, search: str | None = None, skip: int = 0, limit: int = 20,
    ) -> tuple[list[Contract], int]:
        predicates = []
        if search:
            predicates.append(Contract.name.ilike(f"%{search}%"))
        total = await self.db.scalar(
            select(func.count()).select_from(Contract).where(*predicates)
        ) or 0
        result = await self.db.scalars(
            select(Contract).where(*predicates)
            .order_by(Contract.created_at.desc())
            .offset(skip).limit(limit)
        )
        return list(result.all()), total

    async def update_contract(
        self, contract_id: str, data: ContractUpdateRequest,
    ) -> Contract:
        contract = await self._get_contract(contract_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(contract, field, value)
        await self.db.flush()
        return contract

    async def delete_contract(self, contract_id: str) -> None:
        """硬删除合同（彻底删除）。"""
        contract = await self._get_contract(contract_id)
        await self.db.delete(contract)
        await self.db.flush()

    async def batch_delete_contracts(self, contract_ids: list[str]) -> int:
        """批量硬删除合同，返回删除数量。"""
        if len(contract_ids) > MAX_BATCH_SIZE:
            raise AppException(
                f"单次批量操作最多 {MAX_BATCH_SIZE} 条",
                status_code=400,
                error_code="BATCH_TOO_LARGE",
            )
        result = await self.db.execute(
            delete(Contract).where(Contract.id.in_(contract_ids))
        )
        await self.db.flush()
        return result.rowcount or 0

    async def _get_contract(self, contract_id: str) -> Contract:
        contract = await self.db.scalar(
            select(Contract).where(Contract.id == contract_id)
        )
        if contract is None:
            raise NotFoundException("合同不存在")
        return contract

    # ── 模板管理 ─────────────────────────────────────────────────

    async def list_templates(self) -> list[Template]:
        result = await self.db.scalars(
            select(Template)
            .where(Template.is_deleted == False)  # noqa: E712
            .order_by(Template.usage_count.desc())
        )
        return list(result.all())

    async def toggle_template_active(self, template_id: str) -> dict:
        tpl = await self._get_template(template_id)
        tpl.is_active = not tpl.is_active
        await self.db.flush()
        return {"id": tpl.id, "is_active": tpl.is_active}

    async def update_template(
        self, template_id: str, data: TemplateUpdateRequest,
    ) -> Template:
        tpl = await self._get_template(template_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(tpl, field, value)
        await self.db.flush()
        return tpl

    async def delete_template(self, template_id: str) -> None:
        """硬删除模板（彻底删除）。"""
        tpl = await self._get_template(template_id)
        await self.db.delete(tpl)
        await self.db.flush()

    async def batch_delete_templates(self, template_ids: list[str]) -> int:
        """批量硬删除模板，返回删除数量。"""
        if len(template_ids) > MAX_BATCH_SIZE:
            raise AppException(
                f"单次批量操作最多 {MAX_BATCH_SIZE} 条",
                status_code=400,
                error_code="BATCH_TOO_LARGE",
            )
        result = await self.db.execute(
            delete(Template).where(
                Template.id.in_(template_ids),
                Template.is_deleted == False,  # noqa: E712
            )
        )
        await self.db.flush()
        return result.rowcount or 0

    async def _get_template(self, template_id: str) -> Template:
        tpl = await self.db.scalar(
            select(Template).where(
                Template.id == template_id,
                Template.is_deleted == False,  # noqa: E712
            )
        )
        if tpl is None:
            raise NotFoundException("模板不存在")
        return tpl

    # ── 订单管理 ─────────────────────────────────────────────────

    async def list_orders(
        self, skip: int = 0, limit: int = 20,
    ) -> tuple[list[Order], int]:
        total = await self.db.scalar(
            select(func.count()).select_from(Order)
        ) or 0
        result = await self.db.scalars(
            select(Order).order_by(Order.created_at.desc())
            .offset(skip).limit(limit)
        )
        return list(result.all()), total

    async def delete_order(self, order_id: str) -> None:
        """硬删除订单（彻底删除）。"""
        order = await self.db.scalar(
            select(Order).where(Order.id == order_id)
        )
        if order is None:
            raise NotFoundException("订单不存在")
        await self.db.delete(order)
        await self.db.flush()

    async def batch_delete_orders(self, order_ids: list[str]) -> int:
        """批量硬删除订单，返回删除数量。"""
        if len(order_ids) > MAX_BATCH_SIZE:
            raise AppException(
                f"单次批量操作最多 {MAX_BATCH_SIZE} 条",
                status_code=400,
                error_code="BATCH_TOO_LARGE",
            )
        result = await self.db.execute(
            delete(Order).where(Order.id.in_(order_ids))
        )
        await self.db.flush()
        return result.rowcount or 0
