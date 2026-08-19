"""Dify Chat API 集成 — AI 法律咨询对话服务。

Dify Chat API: POST /v1/chat-messages (SSE streaming)
参考: https://docs.dify.ai/api-reference/chat/chat-messages

模拟模式: DIFY_API_KEY 未配置时返回预设回复。
"""

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppException, NotFoundException
from app.models.chat import ChatSession, ChatMessage

logger = logging.getLogger(__name__)

_MOCK_REPLIES = [
    "根据《中华人民共和国民法典》相关规定，合同双方应当遵循公平原则确定各方的权利和义务。如果您遇到的具体问题涉及合同条款的理解，建议您提供更多上下文，我可以帮您分析相关法律风险。",
    "您提到的这个问题涉及合同法的基本原则。从法律角度看，合同条款是否公平合理需要结合具体交易背景来判断。如果某一条款明显加重一方责任、减轻另一方责任，可能构成格式条款无效的情形。",
    "关于违约责任的问题，根据《民法典》第577条，当事人一方不履行合同义务或者履行合同义务不符合约定的，应当承担继续履行、采取补救措施或者赔偿损失等违约责任。违约金的约定应合理，过高的违约金可能被法院调整。",
    "在签署合同前，请重点关注以下几个方面：1）合同主体是否适格；2）主要权利义务是否对等；3）违约责任条款是否公平；4）争议解决方式是否合理；5）是否有不合理的免责条款。需要我帮您详细分析其中某个方面吗？",
    "感谢您的提问。需要提醒您，我提供的分析仅供参考，不构成正式法律意见。如涉及重大利益或复杂法律问题，建议咨询具有执业资格的律师。",
]


class ChatService:
    """AI 法律咨询对话服务。

    支持两种模式：
    1. Dify Chat API（配置了 DIFY_API_KEY 时）
    2. 模拟模式（开发环境，未配置 API KEY）
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Session CRUD ──────────────────────────────────────────

    async def create_session(
        self, user_id: str, contract_id: str | None = None, title: str = "新对话"
    ) -> ChatSession:
        session = ChatSession(
            id=uuid.uuid4().hex,
            user_id=user_id,
            contract_id=contract_id,
            title=title,
        )
        self.db.add(session)
        await self.db.flush()
        return session

    async def get_session(self, session_id: str) -> ChatSession:
        session = await self.db.scalar(
            select(ChatSession).where(ChatSession.id == session_id)
        )
        if session is None:
            raise NotFoundException("对话不存在")
        return session

    async def list_sessions(self, user_id: str) -> list[ChatSession]:
        result = await self.db.scalars(
            select(ChatSession)
            .where(ChatSession.user_id == user_id)
            .order_by(ChatSession.updated_at.desc())
        )
        return list(result.all())

    async def delete_session(self, session_id: str) -> None:
        session = await self.get_session(session_id)
        # 显式删除相关消息，确保级联删除可靠
        await self.db.execute(
            select(ChatMessage).where(ChatMessage.session_id == session_id)
        )
        await self.db.execute(
            ChatMessage.__table__.delete().where(ChatMessage.session_id == session_id)
        )
        await self.db.delete(session)
        await self.db.flush()

    async def update_title(self, session_id: str, title: str) -> ChatSession:
        session = await self.get_session(session_id)
        session.title = title
        await self.db.flush()
        return session

    # ── Messages ──────────────────────────────────────────────

    async def get_messages(
        self, session_id: str, limit: int = 40
    ) -> list[ChatMessage]:
        result = await self.db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.asc())
            .limit(limit)
        )
        return list(result.all())

    async def get_message(self, message_id: str) -> ChatMessage:
        """获取单条消息。"""
        msg = await self.db.scalar(
            select(ChatMessage).where(ChatMessage.id == message_id)
        )
        if msg is None:
            raise NotFoundException("消息不存在")
        return msg

    async def rate_message(self, message_id: str, rating: str) -> ChatMessage:
        msg = await self.db.scalar(
            select(ChatMessage).where(ChatMessage.id == message_id)
        )
        if msg is None:
            raise NotFoundException("消息不存在")
        msg.rating = rating
        await self.db.flush()
        return msg

    # ── Chat / SSE streaming ──────────────────────────────────

    async def send_message(
        self, session_id: str, user_id: str, content: str
    ) -> AsyncGenerator[str, None]:
        """发送消息并流式返回 AI 回复。

        写入 user 消息 → 调用 Dify Chat API (SSE) → 流式 yield 给前端 → 写入 assistant 消息。
        """
        # 1. 保存用户消息
        user_msg = ChatMessage(
            id=uuid.uuid4().hex,
            session_id=session_id,
            role="user",
            content=content,
        )
        self.db.add(user_msg)
        await self.db.flush()

        # 2. 获取历史上下文
        recent = await self.get_messages(session_id, 40)
        conversation = [{"role": m.role, "content": m.content} for m in recent]

        # 3. 自动更新标题（首条消息）
        session = await self.get_session(session_id)
        if session.title == "新对话":
            session.title = content[:30] + ("..." if len(content) > 30 else "")
            await self.db.flush()

        # 4. 流式调用 Dify
        full_reply = ""
        async for chunk in self._stream_chat(session_id, conversation, user_id):
            full_reply += chunk
            yield chunk

        # 5. 保存 AI 回复
        ai_msg = ChatMessage(
            id=uuid.uuid4().hex,
            session_id=session_id,
            role="assistant",
            content=full_reply,
        )
        self.db.add(ai_msg)
        await self.db.flush()

    async def _stream_chat(
        self,
        session_id: str,
        conversation: list[dict[str, str]],
        user_id: str,
    ) -> AsyncGenerator[str, None]:
        """调用 AI 对话 API（Dify SSE 或 OpenAI 兼容 SSE）或降级为模拟模式。"""
        if not settings.DIFY_API_KEY:
            # 模拟模式
            import asyncio
            import random

            reply = random.choice(_MOCK_REPLIES)
            # 模拟逐字输出
            for i in range(0, len(reply), 5):
                chunk = reply[i : i + 5]
                yield chunk
                await asyncio.sleep(0.05)
            return

        api_mode = settings.DIFY_API_MODE.lower()

        if api_mode == "openai":
            # OpenAI 兼容模式（小米 Mimo、DeepSeek、OpenAI 等）
            url = f"{settings.DIFY_API_BASE_URL}/chat/completions"
            headers = {
                "Authorization": f"Bearer {settings.DIFY_API_KEY}",
                "Content-Type": "application/json",
            }
            messages = [
                {"role": "system", "content": "你是一个专业的法律顾问，擅长分析合同条款、解答法律问题。请基于中国法律（《民法典》《民事诉讼法》等）提供专业、实用的法律建议。回答应简洁明了，引用法律条文时注明出处。"}
            ] + conversation[-10:]  # 限制上下文避免 token 超限
            payload = {
                "model": settings.DIFY_MODEL,
                "messages": messages,
                "stream": True,
                "temperature": 0.7,
                "max_tokens": 2000,
            }
            has_output = False
            try:
                async with httpx.AsyncClient(timeout=120) as client:
                    async with client.stream("POST", url, headers=headers, json=payload) as resp:
                        resp.raise_for_status()
                        async for line in resp.aiter_lines():
                            if line.startswith("data: "):
                                data_str = line.removeprefix("data: ").strip()
                                if data_str == "[DONE]":
                                    break
                                if data_str:
                                    try:
                                        data = json.loads(data_str)
                                        delta = data.get("choices", [{}])[0].get("delta", {})
                                        chunk_text = delta.get("content", "") or delta.get("reasoning_content", "")
                                        if chunk_text:
                                            yield chunk_text
                                            has_output = True
                                    except json.JSONDecodeError:
                                        continue
            except Exception:
                logger.exception("OpenAI 对话 API 调用失败")
                if not has_output:
                    yield "\n\n[AI 服务暂时不可用，请稍后重试]"
            return

        # 默认 Dify Chat API
        url = f"{settings.DIFY_API_BASE_URL}/chat-messages"
        headers = {
            "Authorization": f"Bearer {settings.DIFY_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "inputs": {},
            "query": conversation[-1]["content"] if conversation else "",
            "response_mode": "streaming",
            "conversation_id": session_id,
            "user": user_id,
        }

        has_output = False
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                async with client.stream("POST", url, headers=headers, json=payload) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line.removeprefix("data: ").strip()
                            if data_str:
                                try:
                                    data = json.loads(data_str)
                                    event = data.get("event", "")
                                    if event == "message":
                                        chunk_text = data.get("answer", "")
                                        if chunk_text:
                                            yield chunk_text
                                            has_output = True
                                    elif event == "error":
                                        logger.error("Dify Chat 错误: %s", data)
                                except json.JSONDecodeError:
                                    continue
        except Exception:
            logger.exception("Dify Chat API 调用失败")
            if not has_output:
                yield "\n\n[AI 服务暂时不可用，请稍后重试]"
