"""Owner dashboard/bookings router stub (replaced by owner-stats-agent)."""

from fastapi import APIRouter, Depends, HTTPException, Query

from ..deps import require_owner
from ..schemas import (
    BookingStatus,
    OwnerBookingOut,
    OwnerBookingPage,
    OwnerBookingUpdateRequest,
    OwnerStatsResponse,
    StatsPeriod,
)

router = APIRouter(prefix="/owner", tags=["owner"], dependencies=[Depends(require_owner)])


@router.get("/bookings", response_model=OwnerBookingPage)
async def list_owner_bookings(
    hotel_id: int | None = None,
    status: BookingStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> OwnerBookingPage:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.patch("/bookings/{booking_id}", response_model=OwnerBookingOut)
async def update_owner_booking(
    booking_id: int, payload: OwnerBookingUpdateRequest
) -> OwnerBookingOut:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/stats", response_model=OwnerStatsResponse)
async def get_owner_stats(
    period: StatsPeriod = Query(default=StatsPeriod.days_30),
) -> OwnerStatsResponse:
    raise HTTPException(status_code=501, detail="Not implemented")
