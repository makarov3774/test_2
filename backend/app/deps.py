"""FastAPI dependencies for DB sessions, authentication and role guards."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .models import User
from .security import TokenDecodeError, TokenExpiredError, decode_token

DbSession = Annotated[AsyncSession, Depends(get_db)]


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _extract_bearer_token(request: Request) -> str | None:
    header = request.headers.get("Authorization")
    if not header:
        return None
    parts = header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise _unauthorized("Требуется авторизация")
    return parts[1]


async def _resolve_user_from_token(token: str, session: AsyncSession) -> User:
    try:
        payload = decode_token(token)
    except TokenExpiredError as exc:
        raise _unauthorized("Срок действия токена истёк") from exc
    except TokenDecodeError as exc:
        raise _unauthorized("Недействительный токен") from exc

    raw_sub = payload.get("sub")
    try:
        user_id = int(raw_sub)
    except (TypeError, ValueError) as exc:
        raise _unauthorized("Недействительный токен") from exc
    if user_id <= 0:
        raise _unauthorized("Недействительный токен")

    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise _unauthorized("Недействительный токен")
    return user


async def get_current_user(request: Request, session: DbSession) -> User:
    """Require a valid Bearer token and return the current User."""
    token = _extract_bearer_token(request)
    if token is None:
        raise _unauthorized("Требуется авторизация")
    return await _resolve_user_from_token(token, session)


async def get_current_user_optional(request: Request, session: DbSession) -> User | None:
    """Return User if a valid Bearer token is sent; None when header is absent.

    A present but malformed/expired/invalid Authorization header results in 401.
    """
    token = _extract_bearer_token(request)
    if token is None:
        return None
    return await _resolve_user_from_token(token, session)


async def require_owner(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Require an authenticated owner; guest gets 403."""
    if current_user.role != "owner":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Недостаточно прав")
    return current_user


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalCurrentUser = Annotated[User | None, Depends(get_current_user_optional)]
OwnerUser = Annotated[User, Depends(require_owner)]

__all__ = [
    "CurrentUser",
    "DbSession",
    "OptionalCurrentUser",
    "OwnerUser",
    "get_current_user",
    "get_current_user_optional",
    "get_db",
    "require_owner",
]
