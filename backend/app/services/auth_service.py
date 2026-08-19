import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppException, NotFoundException, UnauthorizedException
from app.core.redis import get_redis_pool
from app.core.security import (
    create_access_token,
    create_refresh_token,
    create_reset_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.utils import next_month_first_day
from app.models.order import Subscription
from app.models.user import User


class AuthService:
    """Handles registration, login, token refresh, password reset, and profile management."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ─── Registration ─────────────────────────────────────────────

    async def register(
        self,
        username: str,
        password: str,
        phone: str,
        verify_code: str,
        nickname: str | None = None,
    ) -> tuple[User, str, str]:
        """Create a new user account with a free-tier subscription. Returns (user, access_token, refresh_token).
        用户名必填且唯一；手机号必填，需短信验证码校验。"""
        from app.services.sms_service import SmsService

        existing_username = await self.db.scalar(
            select(User).where(User.username == username, User.is_deleted == False)  # noqa: E712
        )
        if existing_username is not None:
            raise AppException("该用户名已被占用", status_code=409, error_code="USERNAME_EXISTS")

        # 手机号唯一 + 验证码校验
        existing_phone = await self.db.scalar(
            select(User).where(User.phone == phone, User.is_deleted == False)  # noqa: E712
        )
        if existing_phone is not None:
            raise AppException("该手机号已被注册", status_code=409, error_code="PHONE_EXISTS")
        await SmsService.verify_code(phone, verify_code)

        user = User(
            id=uuid.uuid4().hex,
            phone=phone,
            username=username,
            password_hash=hash_password(password),
            nickname=nickname or username,
        )
        self.db.add(user)

        # Create default free-tier subscription
        sub = Subscription(
            id=uuid.uuid4().hex,
            user_id=user.id,
            plan_id="free",
            status="active",
            monthly_quota=3,
            monthly_used=0,
            started_at=datetime.now(timezone.utc),
            quota_refresh_at=next_month_first_day(),
        )
        self.db.add(sub)

        await self.db.flush()
        await self.db.commit()

        access = create_access_token(user.id)
        refresh = create_refresh_token(user.id)
        return user, access, refresh

    # ─── Login ────────────────────────────────────────────────────

    async def login(self, identifier: str, password: str) -> tuple[User, str, str]:
        """Authenticate user with username OR phone number + password. Enforces lockout after 5 consecutive failures.

        Args:
            identifier: 用户名或手机号（纯数字 11 位当作手机号）。
            password: 密码明文。
        """
        if identifier.isdigit():
            user = await self.db.scalar(
                select(User).where(User.phone == identifier, User.is_deleted == False)  # noqa: E712
            )
        else:
            user = await self.db.scalar(
                select(User).where(User.username == identifier, User.is_deleted == False)  # noqa: E712
            )
        if user is None:
            # 防止用户名枚举：对不存在的用户也执行 bcrypt 验证，
            # 消除 "用户不存在" 与 "密码错误" 之间的响应时间差异
            verify_password(password, "$2b$12$LJ3m4ys3uz0Gv0gMOsYmNe2YaSxJBFhMQPMqJqONhiXU8.7KtRTFu")
            raise UnauthorizedException("用户名或密码错误")

        # Check lock
        if user.locked_until and user.locked_until > datetime.now(timezone.utc):
            remaining = int((user.locked_until - datetime.now(timezone.utc)).total_seconds() / 60)
            raise AppException(
                f"账号已被锁定，请在 {remaining} 分钟后重试",
                status_code=423,
                error_code="ACCOUNT_LOCKED",
            )

        if not verify_password(password, user.password_hash):
            user.login_attempts += 1
            if user.login_attempts >= 5:
                user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=10)
            await self.db.flush()
            await self.db.commit()
            raise UnauthorizedException("用户名或密码错误")

        # Success — reset
        user.login_attempts = 0
        user.locked_until = None
        await self.db.flush()
        await self.db.commit()

        access = create_access_token(user.id)
        refresh = create_refresh_token(user.id)
        return user, access, refresh

    async def login_by_sms(self, phone_number: str, verify_code: str) -> tuple[User, str, str]:
        """短信验证码登录。验证通过后若手机号未注册则自动注册（无密码）。"""
        from app.services.sms_service import SmsService

        await SmsService.verify_code(phone_number, verify_code)

        user = await self.db.scalar(
            select(User).where(User.phone == phone_number, User.is_deleted == False)  # noqa: E712
        )
        if user is None:
            # 自动注册 — 手机号注册的用户用户名为 p_ 前缀
            user = User(
                id=uuid.uuid4().hex,
                phone=phone_number,
                username=f"p_{uuid.uuid4().hex[:8]}",
                password_hash=hash_password(uuid.uuid4().hex),
                nickname=f"用户{phone_number[-4:]}",
            )
            self.db.add(user)
            # 同时赠送免费套餐
            sub = Subscription(
                id=uuid.uuid4().hex,
                user_id=user.id,
                plan_id="free",
                status="active",
                monthly_quota=3,
                monthly_used=0,
                started_at=datetime.now(timezone.utc),
                quota_refresh_at=next_month_first_day(),
            )
            self.db.add(sub)
            await self.db.flush()
            await self.db.commit()
        elif not user.is_active:
            raise AppException("该账号已注销", status_code=403, error_code="ACCOUNT_DEACTIVATED")

        access = create_access_token(user.id)
        refresh = create_refresh_token(user.id)
        return user, access, refresh

    # ─── Token Refresh ────────────────────────────────────────────

    async def refresh_token(self, token_str: str) -> tuple[str, str]:
        """Validate a refresh token and issue a new token pair.

        撤销旧 refresh token（添加到 Redis 黑名单，7 天后自动过期）。
        """
        try:
            payload = decode_token(token_str)
        except Exception:
            raise UnauthorizedException("无效的 Refresh Token")

        if payload.get("type") != "refresh":
            raise UnauthorizedException("无效的 Refresh Token")

        # 检查旧 token 是否已被撤销（重放攻击防护）
        token_hash = hashlib.sha256(token_str.encode()).hexdigest()[:32]
        pool = get_redis_pool()
        redis = Redis(connection_pool=pool)
        try:
            revoked = await redis.get(f"auth:revoked:{token_hash}")
            if revoked:
                raise UnauthorizedException("该 Refresh Token 已失效，请重新登录")

            user_id = payload.get("sub")
            user = await self.db.scalar(
                select(User).where(User.id == user_id, User.is_deleted == False)  # noqa: E712
            )
            if user is None or not user.is_active:
                raise UnauthorizedException("用户不存在或已禁用")

            # 撤销旧 refresh token
            await redis.setex(
                f"auth:revoked:{token_hash}",
                settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
                "1",
            )
        finally:
            await redis.aclose()

        return create_access_token(user_id), create_refresh_token(user_id)

    # ─── Password Reset ───────────────────────────────────────────

    async def reset_password_by_sms(self, phone_number: str, verify_code: str, new_password: str) -> None:
        """通过短信验证码重置密码（手机号 + 验证码 → 身份验证 → 重置密码）。"""
        from app.services.sms_service import SmsService

        await SmsService.verify_code(phone_number, verify_code)

        user = await self.db.scalar(
            select(User).where(User.phone == phone_number, User.is_deleted == False)  # noqa: E712
        )
        if user is None:
            raise NotFoundException("该手机号未注册，请先注册账号")

        if not user.is_active:
            raise AppException("该账号已注销", status_code=403, error_code="ACCOUNT_DEACTIVATED")

        user.password_hash = hash_password(new_password)
        user.login_attempts = 0
        user.locked_until = None
        await self.db.flush()

        # 撤销该用户所有已签发的 access token（密码重置后旧 token 立即失效）
        await self._revoke_access_tokens(user.id)

        await self.db.commit()

    async def reset_password(self, token_str: str, new_password: str) -> None:
        """Validate reset token and set a new password. Token is single-use.（保留兼容旧 token 方式）"""
        try:
            payload = decode_token(token_str)
        except Exception:
            raise AppException("重置链接无效或已过期", status_code=400, error_code="INVALID_RESET_TOKEN")

        if payload.get("type") != "reset":
            raise AppException("重置链接无效或已过期", status_code=400, error_code="INVALID_RESET_TOKEN")

        # 检查 token 是否已被使用（一次性保护）
        token_hash = hashlib.sha256(token_str.encode()).hexdigest()[:32]
        pool = get_redis_pool()
        redis = Redis(connection_pool=pool)
        try:
            used = await redis.get(f"auth:reset_used:{token_hash}")
            if used:
                raise AppException("重置链接已使用", status_code=400, error_code="INVALID_RESET_TOKEN")

            user_id = payload.get("sub")
            user = await self.db.scalar(
                select(User).where(User.id == user_id, User.is_deleted == False)  # noqa: E712
            )
            if user is None:
                raise NotFoundException("用户不存在")

            user.password_hash = hash_password(new_password)
            user.login_attempts = 0
            user.locked_until = None
            await self.db.flush()

            # 撤销该用户所有已签发的 access token（密码重置后旧 token 立即失效）
            await AuthService._revoke_access_tokens(user_id)

            # 标记 token 为已使用（保留 24h）
            await redis.setex(f"auth:reset_used:{token_hash}", 86400, "1")
        finally:
            await redis.aclose()

    # ─── Profile ──────────────────────────────────────────────────

    async def get_profile(self, user_id: str) -> User:
        user = await self.db.scalar(select(User).where(User.id == user_id))
        if user is None:
            raise NotFoundException("用户不存在")
        return user

    async def update_profile(self, user_id: str, nickname: str | None, bio: str | None) -> User:
        user = await self._get_user(user_id)
        if nickname is not None:
            user.nickname = nickname
        if bio is not None:
            user.bio = bio
        await self.db.flush()
        await self.db.commit()
        return user

    async def change_password(self, user_id: str, old_password: str, new_password: str) -> None:
        user = await self._get_user(user_id)
        if not verify_password(old_password, user.password_hash):
            raise AppException("原密码不正确", status_code=400, error_code="WRONG_PASSWORD")

        # PRD: new password cannot be same as last 3 passwords — simplified to current check for now
        if verify_password(new_password, user.password_hash):
            raise AppException("新密码不能与当前密码相同", status_code=400, error_code="SAME_PASSWORD")

        user.password_hash = hash_password(new_password)
        await self.db.flush()

        # 撤销该用户所有已签发的 access token（密码变更后旧 token 立即失效）
        await self._revoke_access_tokens(user_id)

        await self.db.commit()

    async def update_avatar(self, user_id: str, avatar_url: str) -> User:
        user = await self._get_user(user_id)
        user.avatar = avatar_url
        await self.db.flush()
        await self.db.commit()
        return user

    async def bind_phone(self, user_id: str, phone_number: str, verify_code: str) -> User:
        """绑定或更换手机号。需验证码校验，且手机号不可被其他用户占用。"""
        from app.services.sms_service import SmsService

        await SmsService.verify_code(phone_number, verify_code)

        existing = await self.db.scalar(
            select(User).where(
                User.phone == phone_number,
                User.is_deleted == False,  # noqa: E712
            )
        )
        if existing is not None and existing.id != user_id:
            raise AppException("该手机号已被其他账号绑定", status_code=409, error_code="PHONE_EXISTS")

        user = await self._get_user(user_id)
        user.phone = phone_number
        await self.db.flush()
        await self.db.commit()
        return user

    async def deactivate_account(self, user_id: str) -> None:
        """Set is_active=False; 7-day cooling-off before hard delete (future stage)."""
        user = await self._get_user(user_id)
        user.is_active = False
        user.deactivated_at = datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.commit()

    # ─── Helpers ──────────────────────────────────────────────────

    @staticmethod
    async def _revoke_access_tokens(user_id: str) -> None:
        """标记用户所有已签发的 access token 为无效（密码变更/重置后调用）。

        在 Redis 中记录密码变更时间戳，get_current_user 校验时，
        如果 token 的 iat 早于此时间戳，则拒绝该 token。
        """
        import time

        pool = get_redis_pool()
        redis = Redis(connection_pool=pool)
        try:
            await redis.set(
                f"auth:pwd_changed:{user_id}",
                str(int(time.time())),
                ex=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60 + 300,  # 比最长 token 多 5 分钟
            )
        finally:
            await redis.aclose()

    async def _get_user(self, user_id: str) -> User:
        user = await self.db.scalar(
            select(User).where(User.id == user_id, User.is_deleted == False)  # noqa: E712
        )
        if user is None:
            raise NotFoundException("用户不存在")
        return user
