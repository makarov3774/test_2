"""Public hotels router: search, hotel card and reviews."""

from datetime import date

from fastapi import APIRouter, Query

from ..deps import DbSession, OptionalCurrentUser
from ..schemas import (
    HotelDetail,
    HotelSearchResponse,
    HotelSort,
    ReviewPage,
)
from ..services import hotel_service

router = APIRouter(prefix="/hotels", tags=["hotels"])


@router.get("", response_model=HotelSearchResponse)
async def search_hotels(
    current_user: OptionalCurrentUser,
    session: DbSession,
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
    page_size: int = Query(default=12, ge=1, le=50),
) -> HotelSearchResponse:
    return await hotel_service.search_hotels(
        session,
        user_id=current_user.id if current_user is not None else None,
        city=city,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        amenities=amenities,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/{hotel_id}", response_model=HotelDetail)
async def get_hotel(
    hotel_id: int,
    current_user: OptionalCurrentUser,
    session: DbSession,
    check_in: date | None = None,
    check_out: date | None = None,
    guests: int | None = Query(default=None, ge=1),
) -> HotelDetail:
    return await hotel_service.get_hotel_detail(
        session,
        hotel_id,
        user_id=current_user.id if current_user is not None else None,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
    )


@router.get("/{hotel_id}/reviews", response_model=ReviewPage)
async def list_hotel_reviews(
    hotel_id: int,
    session: DbSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=5, ge=1, le=50),
) -> ReviewPage:
    return await hotel_service.list_hotel_reviews(
        session,
        hotel_id,
        page=page,
        page_size=page_size,
    )
