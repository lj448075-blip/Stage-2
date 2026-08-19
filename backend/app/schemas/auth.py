import re
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


# ─── Auth ──────────────────────────────────────────────────────────

_PASSWORD_PATTERN = re.compile(r"^(?=.*[A-Za-z])(?=.*\d)")
_USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_]{3,20}$")


class RegisterRequest(BaseModel):
    """注册请求：用户名 + 手机号 + 验证码必填，密码用于后续密码登录。"""
    username: str = Field(..., min_length=3, max_length=20)
    phone: str = Field(..., min_length=11, max_length=20)
    verify_code: str = Field(..., max_length=6)
    password: str = Field(min_length=8, max_length=20)
    nickname: str | None = Field(default=None, min_length=2, max_length=20)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not _PASSWORD_PATTERN.match(v):
            raise ValueError("密码需包含字母和数字")
        return v

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        v = v.strip()
        if not _USERNAME_PATTERN.match(v):
            raise ValueError("用户名只能包含字母、数字、下划线，长度3-20位")
        return v

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit() or len(v) < 11:
            raise ValueError("手机号格式不正确")
        return v


class LoginRequest(BaseModel):
    """支持使用用户名或手机号登录。"""
    identifier: str = Field(..., min_length=3, max_length=255, description="用户名或手机号")
    password: str

    @field_validator("identifier")
    @classmethod
    def validate_identifier(cls, v: str) -> str:
        v = v.strip()
        # 11 位纯数字 → 手机号
        if v.isdigit():
            if len(v) < 11:
                raise ValueError("手机号格式不正确")
            return v
        # 否则走用户名校验
        if not _USERNAME_PATTERN.match(v):
            raise ValueError("用户名只能包含字母、数字、下划线，长度3-20位")
        return v


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class SendSmsCodeRequest(BaseModel):
    """发送短信验证码的请求体。"""
    phone_number: str = Field(..., min_length=11, max_length=20)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit() or len(v) < 11:
            raise ValueError("手机号格式不正确")
        return v


class SmsLoginRequest(BaseModel):
    """短信验证码登录请求体。"""
    phone_number: str = Field(..., min_length=11, max_length=20)
    verify_code: str = Field(..., max_length=6)


class BindPhoneRequest(BaseModel):
    """绑定 / 修改手机号请求体。"""
    phone_number: str = Field(..., min_length=11, max_length=20)
    verify_code: str = Field(..., max_length=6)


class ForgotPasswordRequest(BaseModel):
    """忘记密码 — 通过手机号 + 验证码验证身份后设置新密码。"""
    phone_number: str = Field(..., min_length=11, max_length=20)
    verify_code: str = Field(..., max_length=6)
    new_password: str = Field(min_length=8, max_length=20)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit() or len(v) < 11:
            raise ValueError("手机号格式不正确")
        return v

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not _PASSWORD_PATTERN.match(v):
            raise ValueError("密码需包含字母和数字")
        return v


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=20)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not _PASSWORD_PATTERN.match(v):
            raise ValueError("密码需包含字母和数字")
        return v


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=20)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not _PASSWORD_PATTERN.match(v):
            raise ValueError("密码需包含字母和数字")
        return v


# ─── User / Profile ────────────────────────────────────────────────

class UserResponse(BaseModel):
    id: str
    phone: str | None
    username: str | None
    nickname: str | None
    avatar: str | None
    bio: str | None
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserSubscriptionInfo(BaseModel):
    """用户订阅简要信息"""
    plan_id: str
    plan_name: str | None = None
    status: str
    monthly_quota: int
    monthly_used: int
    expires_at: datetime | None = None


class AdminUserResponse(BaseModel):
    """管理员后台用户列表响应，包含订阅信息"""
    id: str
    phone: str | None
    username: str | None
    nickname: str | None
    role: str
    is_active: bool
    created_at: datetime
    subscription: UserSubscriptionInfo | None = None

    model_config = {"from_attributes": True}


class ProfileUpdateRequest(BaseModel):
    nickname: str | None = Field(default=None, min_length=2, max_length=20)
    bio: str | None = Field(default=None, max_length=200)


class AvatarResponse(BaseModel):
    avatar_url: str
