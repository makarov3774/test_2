"""Owner dashboard router: bookings management and statistics."""

from __future__ import annotations

from fastapi import APIRouter, Query

from ..deps import DbSession, OwnerUser
from ..schemas import (
    BookingStatus,
    OwnerBookingOut,
    OwnerBookingPage,
    OwnerBookingUpdateRequest,
    OwnerStatsResponse,
    StatsPeriod,
)
from ..services import stats_service

router = APIRouter(prefix="/owner", tags=["owner"])


@router.get("/bookings", response_model=OwnerBookingPage)
async def list_owner_bookings(
    current_user: OwnerUser,
    session: DbSession,
    hotel_id: int | None = None,
    status: BookingStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> OwnerBookingPage:
    return await stats_service.list_owner_bookings(
        session,
        owner_id=current_user.id,
        hotel_id=hotel_id,
        status=status.value if status is not None else None,
        page=page,
        page_size=page_size,
    )


@router.patch("/bookings/{booking_id}", response_model=OwnerBookingOut)
async def update_owner_booking(
    booking_id: int,
    payload: OwnerBookingUpdateRequest,
    current_user: OwnerUser,
    session: DbSession,
) -> OwnerBookingOut:
    return await stats_service.cancel_owner_booking(
        session,
        owner_id=current_user.id,
        booking_id=booking_id,
    )


@router.get("/stats", response_model=OwnerStatsResponse)
async def get_owner_stats(
    current_user: OwnerUser,
    session: DbSession,
    period: StatsPeriod = Query(default=StatsPeriod.days_30),
) -> OwnerStatsResponse:
    return await stats_service.get_owner_stats(
        session,
        owner_id=current_user.id,
        period_days=int(period),
    )
