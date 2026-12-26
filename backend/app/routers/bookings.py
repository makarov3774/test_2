"""Bookings router stub (replaced by bookings-agent)."""

from fastapi import APIRouter, HTTPException

from ..deps import CurrentUser
from ..schemas import BookingCreateRequest, BookingOut, BookingStatus

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingOut, status_code=201)
async def create_booking(payload: BookingCreateRequest, current_user: CurrentUser) -> BookingOut:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("", response_model=list[BookingOut])
async def list_bookings(
    current_user: CurrentUser,
    status: BookingStatus | None = None,
) -> list[BookingOut]:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/{booking_id}", response_model=BookingOut)
async def get_booking(booking_id: int, current_user: CurrentUser) -> BookingOut:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.post("/{booking_id}/cancel", response_model=BookingOut)
async def cancel_booking(booking_id: int, current_user: CurrentUser) -> BookingOut:
    raise HTTPException(status_code=501, detail="Not implemented")
