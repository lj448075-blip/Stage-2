"""Redis 连接池 — 基础设施层，供 api / tasks / services 各层共享。"""

from redis.asyncio import ConnectionPool

from app.core.config import settings

_redis_pool: ConnectionPool | None = None


def get_redis_pool() -> ConnectionPool:
    """返回全局唯一的 Redis 连接池（懒初始化）。"""
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = ConnectionPool(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            decode_responses=True,
        )
    return _redis_pool
