from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.middleware.rate_limit import rate_limit_response, _RATE_LIMITS, _get_client_ip
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SendSmsCodeRequest,
    SmsLoginRequest,
    TokenResponse,
)
from app.services.auth_service import AuthService
from app.services.sms_service import SmsService

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(
    body: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    # 端点级限流: 每 IP 5次/小时
    max_req, window = _RATE_LIMITS["register"]
    result = await rate_limit_response(request, "register", _get_client_ip(request), max_req, window)
    if result is not None:
        return result

    svc = AuthService(db)
    _, access, refresh = await svc.register(
        username=body.username,
        password=body.password,
        phone=body.phone,
        verify_code=body.verify_code,
        nickname=body.nickname,
    )
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    # 端点级限流: 每 IP 10次/分钟
    max_req, window = _RATE_LIMITS["login"]
    result = await rate_limit_response(request, "login", _get_client_ip(request), max_req, window)
    if result is not None:
        return result

    svc = AuthService(db)
    _, access, refresh = await svc.login(identifier=body.identifier, password=body.password)
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/send-sms-code", status_code=204)
async def send_sms_code(
    body: SendSmsCodeRequest,
    request: Request,
):
    # 端点级限流: 每 IP 3次/分钟
    max_req, window = _RATE_LIMITS["send_sms"]
    result = await rate_limit_response(request, "send_sms", _get_client_ip(request), max_req, window)
    if result is not None:
        return result

    await SmsService.send_verification_code(body.phone_number)
    return None


@router.post("/login/sms", response_model=TokenResponse)
async def login_by_sms(
    body: SmsLoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    # 端点级限流: 每 IP 5次/分钟，防止短信验证码暴力破解
    max_req, window = _RATE_LIMITS["sms_login"]
    result = await rate_limit_response(request, "sms_login", _get_client_ip(request), max_req, window)
    if result is not None:
        return result
    svc = AuthService(db)
    _, access, refresh = await svc.login_by_sms(body.phone_number, body.verify_code)
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    access, refresh = await svc.refresh_token(body.refresh_token)
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/forgot-password", status_code=204)
async def forgot_password(
    body: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """通过短信验证码重置密码：验证手机号 → 验证验证码 → 设置新密码。"""
    # 端点级限流: 每 IP 5次/小时
    max_req, window = _RATE_LIMITS["forgot_password"]
    result = await rate_limit_response(request, "forgot_password", _get_client_ip(request), max_req, window)
    if result is not None:
        return result

    svc = AuthService(db)
    await svc.reset_password_by_sms(body.phone_number, body.verify_code, body.new_password)
    return None


@router.post("/reset-password", status_code=204)
async def reset_password(body: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    await svc.reset_password(body.token, body.new_password)
    return None
