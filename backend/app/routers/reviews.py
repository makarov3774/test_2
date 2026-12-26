"""Reviews API router."""

from fastapi import APIRouter

from ..deps import CurrentUser, DbSession
from ..schemas import ReviewCreateRequest, ReviewOut
from ..services import review_service

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("", response_model=ReviewOut, status_code=201)
async def create_review(
    payload: ReviewCreateRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> ReviewOut:
    return await review_service.create_review(session, current_user, payload)
