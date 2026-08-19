from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# 风险等级
RiskLevel = Literal["high", "medium", "low"]

# 风险类型
RiskType = Literal[
    "违约金风险",
    "权责划分风险",
    "期限风险",
    "合规缺失风险",
    "终止条件风险",
    "数据安全风险",
    "争议解决风险",
]

# 用户标记状态
UserStatus = Literal["unmarked", "need_modify", "negotiated", "accepted", "ignored"]


# ── Item ──────────────────────────────────────────────────────────

class RiskItemResponse(BaseModel):
    """单条风险条目的完整展示"""

    id: str
    review_result_id: str
    risk_level: str
    risk_type: str
    description: str
    original_text: str
    position_start: int | None = None
    position_end: int | None = None
    legal_basis: str | None = None
    suggestion: str | None = None
    suggested_clause: str | None = None
    user_status: str = "unmarked"
    user_note: str | None = None

    model_config = {"from_attributes": True}


class RiskItemStatusUpdate(BaseModel):
    """用户更新风险条目的状态和备注"""

    user_status: UserStatus | None = None
    user_note: str | None = Field(default=None, max_length=500)


# ── Result ────────────────────────────────────────────────────────

class ReviewResponse(BaseModel):
    """一次审核的完整结果"""

    id: str
    contract_id: str
    status: str
    duration_seconds: int | None = None
    overall_assessment: str | None = None
    risk_items: list[RiskItemResponse] = []
    created_at: datetime

    model_config = {"from_attributes": True}


class ReviewSummaryResponse(BaseModel):
    """审核结果摘要（不含风险详情）"""

    id: str
    contract_id: str
    status: str
    duration_seconds: int | None = None
    overall_assessment: str | None = None
    risk_count_high: int = 0
    risk_count_medium: int = 0
    risk_count_low: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class ReviewStatusResponse(BaseModel):
    """审核进度状态（用于前端轮询）"""

    contract_id: str
    review_id: str | None = None  # 审核完成前为 None
    status: str  # pending / segmenting / identifying / matching_law / generating / done / failed
    stage: str | None = None  # 当前阶段中文描述
    error_message: str | None = None
