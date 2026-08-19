import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from passlib.context import CryptContext

from app.core.config import settings

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: str | int, expires_delta: timedelta | None = None) -> str:
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    now = datetime.now(timezone.utc)
    expire = now + expires_delta
    to_encode: dict[str, Any] = {
        "sub": str(subject),
        "iat": now,
        "exp": expire,
        "type": "access",
    }
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: str | int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode: dict[str, Any] = {"sub": str(subject), "exp": expire, "type": "refresh"}
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_reset_token(subject: str | int) -> str:
    """Create a dedicated password-reset token with 24h expiry."""
    expire = datetime.now(timezone.utc) + timedelta(hours=24)
    to_encode: dict[str, Any] = {"sub": str(subject), "exp": expire, "type": "reset"}
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_pay_token(order_no: str, user_id: str) -> str:
    """Create a short-lived (30 min) token for browser-based pay page access.

    The pay HTML endpoint is loaded via browser navigation (window.open),
    which does not carry the Bearer Authorization header.  This token is
    embedded in the URL query string as an alternative auth mechanism.
    """
    expire = datetime.now(timezone.utc) + timedelta(minutes=30)
    to_encode: dict[str, Any] = {
        "sub": str(user_id),
        "order_no": order_no,
        "type": "pay",
        "exp": expire,
    }
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_pay_token(token: str) -> dict[str, Any]:
    """Validate and decode a pay_token.  Raises jwt.PyJWTError on failure."""
    payload = jwt.decode(
        token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
    )
    if payload.get("type") != "pay":
        raise jwt.InvalidTokenError("Token type is not 'pay'")
    return payload


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
