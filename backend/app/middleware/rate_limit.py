"""Redis-based rate limiting middleware for FastAPI.

Uses a sliding window counter stored in Redis.
"""

import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.core.redis import get_redis_pool

# 限流规则: key_pattern → (max_requests, window_seconds)
_RATE_LIMITS: dict[str, tuple[int, int]] = {
    "login": (10, 60),           # 登录: 10次/分钟/每IP
    "register": (5, 3600),       # 注册: 5次/小时/每IP
    "forgot_password": (5, 3600),  # 找回密码: 5次/小时/每IP
    "send_sms": (3, 60),         # 发送验证码: 3次/分钟/每IP
    "sms_login": (5, 60),        # 短信登录: 5次/分钟/每IP
    "upload": (20, 3600),        # 上传: 20次/小时/每用户
    "ai_chat": (30, 60),         # AI对话: 30次/分钟/每用户
    "profile": (60, 60),         # 个人信息: 60次/分钟/每IP
    "polling": (120, 60),        # 轮询: 120次/分钟/每用户
    "global": (200, 60),         # 全局: 200次/分钟/每IP
}


def _get_client_ip(request: Request) -> str:
    """获取客户端真实 IP（支持反向代理）。"""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def check_rate_limit(
    key: str,
    identifier: str,
    max_requests: int,
    window_seconds: int,
) -> tuple[bool, int, int]:
    """检查是否超出限流（滑动窗口计数器）。

    Returns:
        (allowed, remaining, retry_after_seconds)
    """
    pool = get_redis_pool()
    redis = Redis(connection_pool=pool)

    now = int(time.time() * 1000)  # 毫秒精度，避免同一秒内多个请求共享同一 score
    window_start = now - (window_seconds * 1000)
    redis_key = f"ratelimit:{key}:{identifier}"

    try:
        pipe = redis.pipeline()
        pipe.zremrangebyscore(redis_key, 0, window_start)  # 清理过期记录
        pipe.zadd(redis_key, {uuid.uuid4().hex: now})       # 每个请求唯一 member
        pipe.zcard(redis_key)                                # 统计窗口内请求数
        pipe.expire(redis_key, window_seconds)               # 设置过期时间
        results = await pipe.execute()

        request_count = results[2]
        remaining = max(0, max_requests - request_count)
        allowed = request_count <= max_requests

        retry_after = 0
        if not allowed:
            oldest = await redis.zrange(redis_key, 0, 0, withscores=True)
            retry_after = window_seconds
            if oldest:
                retry_after = max(1, int(window_seconds - (now - oldest[0][1]) / 1000))

        return allowed, remaining, retry_after
    finally:
        await redis.aclose()


async def rate_limit_response(
    request: Request,
    key: str,
    identifier: str,
    max_requests: int,
    window_seconds: int,
) -> JSONResponse | None:
    """检查限流，超出时返回 429 响应，未超出返回 None。"""
    allowed, remaining, retry_after = await check_rate_limit(
        key, identifier, max_requests, window_seconds
    )
    if not allowed:
        return JSONResponse(
            status_code=429,
            content={
                "code": 429,
                "message": f"请求过于频繁，请 {retry_after} 秒后重试",
                "data": None,
            },
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Remaining": "0",
            },
        )
    return None


async def check_global_rate_limit(request: Request) -> JSONResponse | None:
    """全局 IP 级限流。"""
    max_req, window = _RATE_LIMITS["global"]
    ip = _get_client_ip(request)
    return await rate_limit_response(request, "global", ip, max_req, window)
