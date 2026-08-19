from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

# 8 种合同类型
CONTRACT_TYPE_LITERAL = Literal[
    "劳动合同",
    "租赁合同",
    "采购合同",
    "服务合同",
    "合作协议",
    "保密协议",
    "借款合同",
    "其他",
]

CONTRACT_TYPES: list[str] = [
    "劳动合同",
    "租赁合同",
    "采购合同",
    "服务合同",
    "合作协议",
    "保密协议",
    "借款合同",
    "其他",
]


class ContractCreateRequest(BaseModel):
    """上传合同时的元数据（以 JSON 字符串形式放入 multipart 的 metadata 字段）"""

    name: str = Field(..., max_length=255, description="合同名称")
    type: CONTRACT_TYPE_LITERAL = Field(..., description="合同类型")
    counterparty: str | None = Field(None, max_length=255, description="对方名称")
    amount: Decimal | None = Field(None, max_digits=12, decimal_places=2, description="合同金额")
    signed_date: datetime | None = Field(None, description="签署日期")
    note: str | None = Field(None, max_length=1000, description="备注")


class ContractUpdateRequest(BaseModel):
    """更新合同元数据，全部字段可选"""

    name: str | None = Field(None, max_length=255)
    type: CONTRACT_TYPE_LITERAL | None = None
    counterparty: str | None = Field(None, max_length=255)
    amount: Decimal | None = Field(None, max_digits=12, decimal_places=2)
    signed_date: datetime | None = None
    note: str | None = Field(None, max_length=1000)


class ContractResponse(BaseModel):
    """合同详情响应 — amount 以字符串形式序列化，避免浮点精度丢失"""

    id: str
    user_id: str
    name: str
    type: str
    file_path: str
    parsed_text: str | None = None
    status: str
    version: int
    counterparty: str | None = None
    amount: str | None = None  # Decimal → str，保持金融数据精度
    signed_date: datetime | None = None
    note: str | None = None
    is_deleted: bool = False
    created_at: datetime
    updated_at: datetime

    @field_validator("amount", mode="before")
    @classmethod
    def coerce_amount_to_str(cls, v: object) -> str | None:
        """将 ORM 返回的 Decimal 转为字符串，避免 JSON 序列化时浮点精度丢失。"""
        if v is None:
            return None
        return str(v)

    model_config = {"from_attributes": True}


class ContractStatusResponse(BaseModel):
    """合同解析/审核状态（用于前端轮询）"""

    id: str
    status: str
    parsed_text: str | None = None
    error_message: str | None = None


class ContractListResponse(BaseModel):
    """合同列表响应"""

    items: list[ContractResponse]
    total: int


class ContractContentUpdateRequest(BaseModel):
    """更新合同原文的请求体 — content 为 TipTap 输出的 HTML 字符串"""

    content: str = Field(..., min_length=1, max_length=500000, description="合同原文（HTML 富文本）")
