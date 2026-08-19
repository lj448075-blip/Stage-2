from datetime import datetime

from pydantic import BaseModel, Field


class ChatSessionResponse(BaseModel):
    id: str
    user_id: str
    contract_id: str | None = None
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ChatMessageResponse(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    rating: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatSessionCreateRequest(BaseModel):
    contract_id: str | None = None
    title: str = "新对话"


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000, description="消息内容，最多 4000 字符")


class RateMessageRequest(BaseModel):
    rating: str  # useful / useless
