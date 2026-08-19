import json
import logging
import secrets
import warnings

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import api_router
from app.core.config import settings
from app.core.exceptions import AppException, app_exception_handler
from app.middleware.rate_limit import _RATE_LIMITS, check_global_rate_limit, rate_limit_response, _get_client_ip
from app.services.avatar_service import get_avatar_dir

# Basic logging configuration — ensures INFO level is visible in container logs
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logging.getLogger("app.services").setLevel(logging.INFO)

# 安全校验：JWT_SECRET_KEY 不能为空（生产环境必须通过 .env 注入强随机密钥）
if not settings.JWT_SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY 未配置！请在 .env 文件中设置 JWT_SECRET_KEY（建议: python -c \"import secrets; print(secrets.token_hex(32))\"）"
    )


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    docs_url=None,
    redoc_url=None,
)

# ── 中间件注册顺序（Starlette 会后加先执行，即越晚注册越外层）──
# 目标执行顺序（内→外）：限流 → 路由处理器 → 限流 → CORS → 响应信封 → 安全头
# 这样限流返回 429 时，响应仍会经过 CORS / 响应信封 / 安全头，确保 CORS 头和安全头不丢失

# ① 全局限流 — 最先注册，最内层（接近路由处理器）
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # OPTIONS 预检请求不计入限流
    if request.method == "OPTIONS":
        return await call_next(request)
    if request.url.path.startswith("/api/"):
        path = request.url.path
        # 登录/注册/找回密码 — 独立限流规则，防止暴力破解和批量注册
        if path.rstrip("/").endswith("/auth/login"):
            max_req, window = _RATE_LIMITS["login"]
            result = await rate_limit_response(request, "login", _get_client_ip(request), max_req, window)
        elif path.rstrip("/").endswith("/auth/register"):
            max_req, window = _RATE_LIMITS["register"]
            result = await rate_limit_response(request, "register", _get_client_ip(request), max_req, window)
        elif path.rstrip("/").endswith("/auth/forgot-password"):
            max_req, window = _RATE_LIMITS["forgot_password"]
            result = await rate_limit_response(request, "forgot_password", _get_client_ip(request), max_req, window)
        # /users/me 系列使用独立的 profile 限流规则（更宽松），按 IP 计数
        elif path.rstrip("/").endswith("/users/me") or "/users/me/" in path:
            max_req, window = _RATE_LIMITS["profile"]
            result = await rate_limit_response(request, "profile", _get_client_ip(request), max_req, window)
        else:
            result = await check_global_rate_limit(request)
        if result is not None:
            return result
    return await call_next(request)

# ② CORS — 第二个注册，包裹限流层
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Retry-After", "X-RateLimit-Remaining"],
)

# ③ 响应信封 — 包裹 CORS
@app.middleware("http")
async def response_envelope(request: Request, call_next):
    response = await call_next(request)

    # Only wrap API JSON responses with content; skip 204/304/docs/static/SSE
    if (
        request.url.path.startswith("/api/")
        and 200 <= response.status_code < 300
        and response.status_code not in (204, 304)  # 204/304 不允许携带响应体
    ):
        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type and "text/event-stream" not in content_type:
            try:
                body = b""
                async for chunk in response.body_iterator:
                    body += chunk
                data = json.loads(body) if body else None
            except Exception:
                logging.getLogger("app.main").exception("响应信封包装失败，放行原始响应")
                # 如果 body 读取或 JSON 解析失败，直接返回原始响应
                return response
            new_response = JSONResponse(
                content={"code": 0, "message": "ok", "data": data},
                status_code=response.status_code,
            )
            # 保留原始响应的关键头（CORS 等由内层中间件添加）
            for key, value in response.headers.items():
                if key not in ("content-type", "content-length"):
                    new_response.headers[key] = value
            response = new_response
    return response

# ④ 安全头 — 最后注册，最外层（确保所有响应都有安全头）
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    # X-XSS-Protection 已废弃且 mode=block 在旧版 IE 下可能引入漏洞（CVE-2017-5021），CSP 已覆盖其职责
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    # HSTS 仅在 HTTPS 环境下生效（RFC 6797 §7.2），纯 HTTP 下浏览器忽略此头
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

# Exception handlers
app.add_exception_handler(AppException, app_exception_handler)


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """捕获所有未处理的异常，返回统一格式的 JSON 错误响应。"""
    logging.getLogger("app.main").exception("未处理的异常: %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"code": 500, "message": "服务器内部错误，请稍后重试", "data": None},
    )

# 安全: 合同文件必须通过 GET /contracts/{id}/file 认证端点访问
# 头像等其他公开文件通过 /uploads/avatars 静态挂载提供
_avatars_dir = get_avatar_dir()
_avatars_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads/avatars", StaticFiles(directory=str(_avatars_dir)), name="avatars")


# Routes
app.include_router(api_router)


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "version": settings.APP_VERSION}
