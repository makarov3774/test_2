"""Reviews router stub (replaced by bookings-agent)."""

from fastapi import APIRouter, HTTPException

from ..deps import CurrentUser
from ..schemas import ReviewCreateRequest, ReviewOut

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("", response_model=ReviewOut, status_code=201)
async def create_review(payload: ReviewCreateRequest, current_user: CurrentUser) -> ReviewOut:
    raise HTTPException(status_code=501, detail="Not implemented")
