"""Users router stub (replaced by auth-agent)."""

from fastapi import APIRouter, HTTPException

from ..deps import CurrentUser
from ..schemas import ProfileUpdateRequest, UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.patch("/me", response_model=UserOut)
async def update_me(payload: ProfileUpdateRequest, current_user: CurrentUser) -> UserOut:
    raise HTTPException(status_code=501, detail="Not implemented")
