"""Password hashing and JWT helpers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from jwt.exceptions import ExpiredSignatureError
from jwt.exceptions import InvalidTokenError as JWTInvalidTokenError
from pwdlib import PasswordHash

from .config import get_settings

_password_hash = PasswordHash.recommended()


class TokenDecodeError(Exception):
    """Raised when a JWT cannot be decoded/validated."""


class TokenExpiredError(TokenDecodeError):
    """Raised when a JWT signature is valid but the token has expired."""


def hash_password(password: str) -> str:
    """Hash a plaintext password with Argon2 (pwdlib)."""
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored hash."""
    try:
        return bool(_password_hash.verify(password, password_hash))
    except Exception:
        return False


def create_access_token(
    user_id: int,
    role: str | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """Create an HS256 access token with `sub=str(user_id)` and `exp`."""
    settings = get_settings()
    now = datetime.now(UTC)
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + expires_delta,
    }
    if role is not None:
        payload["role"] = role
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a token, raising TokenExpiredError/TokenDecodeError."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except ExpiredSignatureError as exc:
        raise TokenExpiredError("Срок действия токена истёк") from exc
    except JWTInvalidTokenError as exc:
        raise TokenDecodeError("Недействительный токен") from exc
    if not isinstance(payload, dict):
        raise TokenDecodeError("Недействительный токен")
    return payload


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Decode a token safely, returning None for invalid or expired tokens."""
    try:
        return decode_token(token)
    except TokenDecodeError:
        return None
