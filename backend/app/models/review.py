from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class ReviewResult(Base, TimestampMixin):
    __tablename__ = "review_results"

    contract_id: Mapped[str] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(30), default="pending")
    # pending / segmenting / identifying / matching_law / generating / done / failed
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    overall_assessment: Mapped[str | None] = mapped_column(Text)  # 总体评价

    # Relationships
    contract = relationship("Contract", back_populates="review_results")
    risk_items = relationship("RiskItem", back_populates="review_result")


class RiskItem(Base, TimestampMixin):
    __tablename__ = "risk_items"

    review_result_id: Mapped[str] = mapped_column(
        ForeignKey("review_results.id", ondelete="CASCADE"), nullable=False, index=True
    )
    risk_level: Mapped[str] = mapped_column(String(10), nullable=False)  # high / medium / low
    risk_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # 违约金风险/权责划分风险/期限风险/合规缺失风险/终止条件风险/数据安全风险/争议解决风险
    description: Mapped[str] = mapped_column(Text, nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)  # 风险条款原文
    position_start: Mapped[int | None] = mapped_column(Integer)  # 原文起始位置
    position_end: Mapped[int | None] = mapped_column(Integer)  # 原文结束位置
    legal_basis: Mapped[str | None] = mapped_column(Text)  # 法律依据+法条引用
    suggestion: Mapped[str | None] = mapped_column(Text)  # 修改建议
    suggested_clause: Mapped[str | None] = mapped_column(Text)  # 修改后条款示例
    user_status: Mapped[str] = mapped_column(String(20), default="unmarked")
    # unmarked / need_modify / negotiated / accepted / ignored
    user_note: Mapped[str | None] = mapped_column(String(500))  # 用户备注

    # Relationships
    review_result = relationship("ReviewResult", back_populates="risk_items")


class ContractVersion(Base, TimestampMixin):
    __tablename__ = "contract_versions"

    contract_id: Mapped[str] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    parsed_text: Mapped[str | None] = mapped_column(Text)

    # Relationships
    contract = relationship("Contract", back_populates="versions")
