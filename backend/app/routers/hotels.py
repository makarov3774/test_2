"""Public hotels router stub (replaced by hotels-agent)."""

from datetime import date

from fastapi import APIRouter, HTTPException, Query

from ..deps import OptionalCurrentUser
from ..schemas import (
    HotelDetail,
    HotelSearchResponse,
    HotelSort,
    ReviewPage,
)

router = APIRouter(prefix="/hotels", tags=["hotels"])


@router.get("", response_model=HotelSearchResponse)
async def search_hotels(
    current_user: OptionalCurrentUser,
    city: str | None = None,
    check_in: date | None = None,
    check_out: date | None = None,
    guests: int | None = Query(default=None, ge=1),
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0, le=10),
    amenities: list[str] | None = Query(default=None),
    sort: HotelSort = HotelSort.popular,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
) -> HotelSearchResponse:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/{hotel_id}", response_model=HotelDetail)
async def get_hotel(
    hotel_id: int,
    current_user: OptionalCurrentUser,
    check_in: date | None = None,
    check_out: date | None = None,
    guests: int | None = Query(default=None, ge=1),
) -> HotelDetail:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/{hotel_id}/reviews", response_model=ReviewPage)
async def list_hotel_reviews(
    hotel_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
) -> ReviewPage:
    raise HTTPException(status_code=501, detail="Not implemented")
