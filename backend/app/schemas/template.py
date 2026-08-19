import json

from pydantic import BaseModel, Field


class TemplateResponse(BaseModel):
    """模板详情响应"""

    id: str
    name: str
    category: str
    description: str | None = None
    content: str | None = None  # 合同正文范文
    tips: list[str] | None = None  # JSON 字符串 → Python list
    usage_count: int = 0
    is_active: bool = True
    file_path: str = ""

    @classmethod
    def from_orm_with_tips(cls, obj) -> "TemplateResponse":
        tips_raw = getattr(obj, "tips", None)
        tips_list: list[str] | None = None
        if tips_raw:
            try:
                tips_list = json.loads(tips_raw)
            except (json.JSONDecodeError, TypeError):
                tips_list = None
        return cls(
            id=obj.id,
            name=obj.name,
            category=obj.category,
            description=obj.description,
            content=getattr(obj, "content", None),
            tips=tips_list,
            usage_count=obj.usage_count or 0,
            is_active=obj.is_active if hasattr(obj, "is_active") else True,
            file_path=getattr(obj, "file_path", ""),
        )

    model_config = {"from_attributes": True}


class TemplateListResponse(BaseModel):
    """模板列表响应"""

    items: list[TemplateResponse]
    total: int


class TemplateUpdateRequest(BaseModel):
    """管理员更新模板 — 全部字段可选"""

    name: str | None = Field(None, max_length=255)
    category: str | None = Field(None, max_length=50)
    description: str | None = None
    content: str | None = None
    tips: str | None = Field(None, description="JSON string of tips list")
    is_active: bool | None = None


class TemplateHotResponse(BaseModel):
    """热门模板摘要"""

    id: str
    name: str
    category: str
    description: str | None = None
    usage_count: int = 0
