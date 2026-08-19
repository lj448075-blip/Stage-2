import os
import uuid
from datetime import datetime, timezone

from fastapi import UploadFile
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppException, NotFoundException
from app.models.contract import Contract
from app.models.order import Subscription
from app.models.review import ContractVersion
from app.models.user import User
from app.schemas.contract import ContractCreateRequest, ContractUpdateRequest
from app.services.storage_service import StorageService


class ContractService:
    """合同业务逻辑：额度校验、CRUD、版本管理。"""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # 订阅与额度
    # ------------------------------------------------------------------

    async def get_subscription(self, user_id: str) -> Subscription:
        """获取用户的有效订阅（自动处理跨月额度刷新），不存在则抛出异常。"""
        sub = await self.db.scalar(
            select(Subscription).where(
                Subscription.user_id == user_id,
                Subscription.status == "active",
            )
        )
        if sub is None:
            raise AppException(
                "未找到有效订阅，请联系客服",
                status_code=402,
                error_code="NO_SUBSCRIPTION",
            )
        await self._refresh_quota_if_needed(sub)
        return sub

    async def check_and_get_quota(self, user: User) -> dict:
        """检查并返回用户剩余额度。

        管理员不受额度限制，直接返回无限额度。
        自动处理跨月重置：若 quota_refresh_at 已过期，将 monthly_used 归零
        并更新 quota_refresh_at 到下个月 1 日。

        Raises:
            AppException(status_code=403, error_code="QUOTA_EXCEEDED"): 额度已用尽

        Returns:
            {"monthly_quota": int, "monthly_used": int, "remaining": int}
        """
        if user.role == "admin":
            return {
                "monthly_quota": 999999,
                "monthly_used": 0,
                "remaining": 999999,
            }

        sub = await self.get_subscription(user.id)

        remaining = sub.monthly_quota - sub.monthly_used
        if remaining <= 0:
            raise AppException(
                f"本月审核额度已用完（已用 {sub.monthly_used} / {sub.monthly_quota} 份），"
                "请升级套餐或下月再试",
                status_code=403,
                error_code="QUOTA_EXCEEDED",
            )

        return {
            "monthly_quota": sub.monthly_quota,
            "monthly_used": sub.monthly_used,
            "remaining": remaining,
        }

    async def increment_quota_used(self, user: User) -> None:
        """审核成功后，本月已用额度 +1。管理员不消耗额度。"""
        if user.role == "admin":
            return
        sub = await self.get_subscription(user.id)
        sub.monthly_used += 1
        await self.db.flush()

    async def _refresh_quota_if_needed(self, sub: Subscription) -> None:
        """如果当前月份已超过 quota_refresh_at，重置 monthly_used。"""
        now = datetime.now(timezone.utc)
        if sub.quota_refresh_at is None or now >= sub.quota_refresh_at:
            # 下一个刷新时间为下月 1 日 00:00 UTC
            if now.month == 12:
                next_refresh = datetime(now.year + 1, 1, 1, tzinfo=timezone.utc)
            else:
                next_refresh = datetime(now.year, now.month + 1, 1, tzinfo=timezone.utc)

            sub.monthly_used = 0
            sub.quota_refresh_at = next_refresh
            await self.db.flush()

    # ------------------------------------------------------------------
    # 合同 CRUD
    # ------------------------------------------------------------------

    async def create_contract(
        self, user_id: str, file: UploadFile, metadata: ContractCreateRequest
    ) -> Contract:
        """保存上传文件并创建合同数据库记录（含初始版本）。"""
        contract_id = uuid.uuid4().hex
        version = 1

        # 保存文件到磁盘
        file_path = await StorageService.save_contract_file(
            user_id, contract_id, version, file
        )

        # 创建合同主记录
        contract = Contract(
            id=contract_id,
            user_id=user_id,
            name=metadata.name,
            type=metadata.type,
            file_path=file_path,
            status="pending_parse",
            version=version,
            counterparty=metadata.counterparty,
            amount=metadata.amount,
            signed_date=metadata.signed_date,
            note=metadata.note,
        )
        self.db.add(contract)

        # 创建初始版本记录
        contract_version = ContractVersion(
            id=uuid.uuid4().hex,
            contract_id=contract_id,
            version=version,
            file_path=file_path,
        )
        self.db.add(contract_version)

        await self.db.flush()
        return contract

    async def get_contract(self, contract_id: str, user_id: str) -> Contract:
        """获取单个合同详情（含所有权校验）。"""
        return await self._get_contract(contract_id, user_id)

    async def list_contracts(
        self, user_id: str, skip: int = 0, limit: int = 20
    ) -> tuple[list[Contract], int]:
        """列出用户未删除的合同，按创建时间倒序。"""
        # 总数
        count_q = (
            select(func.count())
            .select_from(Contract)
            .where(
                Contract.user_id == user_id,
                Contract.is_deleted == False,  # noqa: E712
            )
        )
        total = await self.db.scalar(count_q) or 0

        # 列表
        q = (
            select(Contract)
            .where(
                Contract.user_id == user_id,
                Contract.is_deleted == False,  # noqa: E712
            )
            .order_by(Contract.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.scalars(q)
        items = list(result.all())

        return items, total

    async def update_contract(
        self, contract_id: str, user_id: str, data: ContractUpdateRequest
    ) -> Contract:
        """更新合同元数据（部分更新）。"""
        contract = await self._get_contract(contract_id, user_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(contract, field, value)
        await self.db.flush()
        return contract

    async def soft_delete_contract(self, contract_id: str, user_id: str) -> None:
        """软删除合同。"""
        contract = await self._get_contract(contract_id, user_id)
        contract.is_deleted = True
        contract.deleted_at = datetime.now(timezone.utc)
        await self.db.flush()

    async def update_contract_content(
        self, contract_id: str, user_id: str, content: str
    ) -> dict:
        """保存合同原文（HTML），版本号 +1，创建 ContractVersion 历史记录。

        Returns:
            {"id": str, "version": int, "updated_at": datetime}
        """
        contract = await self._get_contract(contract_id, user_id)

        # 版本号递增
        new_version = contract.version + 1

        # 更新合同原文和版本号
        contract.parsed_text = content
        contract.version = new_version

        # 创建新版本记录（保留编辑历史）
        version_record = ContractVersion(
            id=uuid.uuid4().hex,
            contract_id=contract_id,
            version=new_version,
            file_path=contract.file_path,
            parsed_text=content,
        )
        self.db.add(version_record)

        await self.db.flush()
        await self.db.refresh(contract)

        return {
            "id": contract_id,
            "version": new_version,
            "updated_at": contract.updated_at,
        }

    async def export_contract_text(
        self, contract_id: str, user_id: str, fmt: str = "txt"
    ) -> tuple[str, str]:
        """导出合同文本，返回 (内容, 文件名)。

        Args:
            fmt: "txt" 剥离 HTML 标签返回纯文本，"html" 返回原始 HTML
        """
        contract = await self._get_contract(contract_id, user_id)
        content = contract.parsed_text or ""

        if fmt == "txt":
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(content, "html.parser")
            content = soup.get_text("\n")

        filename = f"{contract.name}.{fmt}"
        return content, filename

    async def get_contract_for_export(
        self, contract_id: str, user_id: str
    ) -> dict:
        """获取合同导出所需的数据。"""
        contract = await self._get_contract(contract_id, user_id)
        return {
            "id": contract.id,
            "name": contract.name,
            "type": contract.type,
            "parsed_text": contract.parsed_text or "",
            "counterparty": contract.counterparty,
            "amount": contract.amount,
            "signed_date": contract.signed_date,
            "version": contract.version,
        }

    # ------------------------------------------------------------------
    # 内部辅助
    # ------------------------------------------------------------------

    async def _get_contract(self, contract_id: str, user_id: str) -> Contract:
        """查询合同并校验所有权。不存在/不属于该用户 → NotFoundException。"""
        contract = await self.db.scalar(
            select(Contract).where(
                Contract.id == contract_id,
                Contract.user_id == user_id,
            )
        )
        if contract is None:
            raise NotFoundException("合同不存在")
        return contract
