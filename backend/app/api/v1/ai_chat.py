from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.exceptions import NotFoundException
from app.models.user import User
from app.schemas.chat import (
    ChatMessageResponse,
    ChatSessionCreateRequest,
    ChatSessionResponse,
    RateMessageRequest,
    SendMessageRequest,
)
from app.services.chat_service import ChatService

router = APIRouter()


# ── Sessions ───────────────────────────────────────────────────────


@router.post("/sessions", response_model=ChatSessionResponse, status_code=201)
async def create_session(
    body: ChatSessionCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = ChatService(db)
    session = await svc.create_session(
        current_user.id,
        contract_id=body.contract_id,
        title=body.title,
    )
    return session


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def list_sessions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = ChatService(db)
    sessions = await svc.list_sessions(current_user.id)
    return sessions


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = ChatService(db)
    session = await svc.get_session(session_id)
    if session.user_id != current_user.id:
        raise NotFoundException("对话不存在")
    await svc.delete_session(session_id)
    return None


# ── Messages ───────────────────────────────────────────────────────


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageResponse])
async def get_messages(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = ChatService(db)
    session = await svc.get_session(session_id)
    if session.user_id != current_user.id:
        raise NotFoundException("对话不存在")
    messages = await svc.get_messages(session_id)
    return messages


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: str,
    body: SendMessageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """发送消息并获取 AI 流式回复 (SSE)。

    返回 Server-Sent Events 流。
    """
    svc = ChatService(db)
    session = await svc.get_session(session_id)
    if session.user_id != current_user.id:
        raise NotFoundException("对话不存在")

    # 验证订阅状态有效即可（所有订阅级别均可使用AI法律咨询）
    from app.services.contract_service import ContractService

    c_svc = ContractService(db)
    await c_svc.get_subscription(current_user.id)  # 确保用户有有效订阅

    async def event_generator():
        async for chunk in svc.send_message(session_id, current_user.id, body.content):
            yield f"data: {chunk}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/messages/{message_id}/rate", response_model=ChatMessageResponse)
async def rate_message(
    message_id: str,
    body: RateMessageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = ChatService(db)
    msg = await svc.get_message(message_id)
    session = await svc.get_session(msg.session_id)
    if session.user_id != current_user.id:
        raise NotFoundException("消息不存在")
    return await svc.rate_message(message_id, body.rating)
