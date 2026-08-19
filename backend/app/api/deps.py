from typing import AsyncGenerator

from fastapi import Depends, Header
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_factory
from app.core.exceptions import UnauthorizedException
from app.core.redis import get_redis_pool
from app.core.security import decode_token
from app.models.user import User

# 向后兼容别名：后台任务和其他模块仍然可以从 deps 导入这些基础设施对象
# （推荐新代码直接从 app.core.database / app.core.redis 导入）
_get_redis_pool = get_redis_pool


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_redis() -> AsyncGenerator[Redis, None]:
    client = Redis(connection_pool=_get_redis_pool())
    try:
        yield client
    finally:
        await client.aclose()  # returns connection to pool, doesn't close socket


async def _check_token_not_revoked(user_id: str, token_iat: float | None) -> None:
    """检查 access token 是否在密码变更后签发。如果 token 的 iat 早于密码变更时间戳，则拒绝。"""
    pool = get_redis_pool()
    redis = Redis(connection_pool=pool)
    try:
        changed_at = await redis.get(f"auth:pwd_changed:{user_id}")
        if changed_at and token_iat is not None:
            if float(token_iat) < float(changed_at):
                raise UnauthorizedException("密码已变更，请重新登录")
    finally:
        await redis.aclose()


async def get_current_user(
    authorization: str | None = Header(default=None, description="Bearer <access_token>"),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Extract and validate the Access Token from the Authorization header, return the current user."""
    if not authorization:
        raise UnauthorizedException("缺少认证信息，请先登录")
    if not authorization.startswith("Bearer "):
        raise UnauthorizedException("认证格式错误，需为 Bearer <token>")

    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = decode_token(token)
    except Exception:
        raise UnauthorizedException("Token 无效或已过期")

    if payload.get("type") != "access":
        raise UnauthorizedException("请使用 Access Token")

    user_id = payload.get("sub")
    user = await db.scalar(
        select(User).where(User.id == user_id, User.is_deleted == False)  # noqa: E712
    )
    if user is None or not user.is_active:
        raise UnauthorizedException("用户不存在或已禁用")

    # 检查 token 是否在密码变更前签发（密码变更后旧 token 自动失效）
    token_iat = payload.get("iat")
    await _check_token_not_revoked(user_id, token_iat)

    return user
