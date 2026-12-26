"""Bookings API router."""

from fastapi import APIRouter

from ..deps import CurrentUser, DbSession
from ..schemas import BookingCreateRequest, BookingOut, BookingStatus
from ..services import booking_service

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingOut, status_code=201)
async def create_booking(
    payload: BookingCreateRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> BookingOut:
    return await booking_service.create_booking(session, current_user, payload)


@router.get("", response_model=list[BookingOut])
async def list_bookings(
    current_user: CurrentUser,
    session: DbSession,
    status: BookingStatus | None = None,
) -> list[BookingOut]:
    return await booking_service.list_bookings(session, current_user, status)


@router.get("/{booking_id}", response_model=BookingOut)
async def get_booking(
    booking_id: int,
    current_user: CurrentUser,
    session: DbSession,
) -> BookingOut:
    return await booking_service.get_booking(session, current_user, booking_id)


@router.post("/{booking_id}/cancel", response_model=BookingOut)
async def cancel_booking(
    booking_id: int,
    current_user: CurrentUser,
    session: DbSession,
) -> BookingOut:
    return await booking_service.cancel_booking(session, current_user, booking_id)
