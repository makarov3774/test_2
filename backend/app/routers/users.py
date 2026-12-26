"""Users router: current user profile updates."""

from __future__ import annotations

from fastapi import APIRouter

from ..deps import CurrentUser, DbSession
from ..schemas import ProfileUpdateRequest, UserOut
from ..services import auth_service

router = APIRouter(prefix="/users", tags=["users"])


@router.patch("/me", response_model=UserOut)
async def update_me(
    payload: ProfileUpdateRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> UserOut:
    user = await auth_service.update_profile(session, current_user, payload)
    return UserOut.model_validate(user)
