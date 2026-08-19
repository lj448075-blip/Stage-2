from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Contract(Base, TimestampMixin):
    __tablename__ = "contracts"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    # 劳动合同/租赁合同/采购合同/服务合同/合作协议/保密协议/借款合同/其他
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    parsed_text: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="pending_parse")
    # pending_parse / parsing / pending_review / reviewing / review_done / review_failed
    version: Mapped[int] = mapped_column(Integer, default=1)
    counterparty: Mapped[str | None] = mapped_column(String(255))  # 对方名称
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))  # 合同金额
    signed_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(String(1000))  # 备注
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)  # 软删除
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    user = relationship("User", back_populates="contracts")
    review_results = relationship("ReviewResult", back_populates="contract")
    versions = relationship("ContractVersion", back_populates="contract")
    chat_sessions = relationship("ChatSession", back_populates="contract")
