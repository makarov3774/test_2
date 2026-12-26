"""Booking business logic: creation, listing, retrieval and cancellation."""

from __future__ import annotations

import secrets
import string
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import Booking, Hotel, PromoCode, SeasonalPrice, User
from ..schemas import (
    BookingCreateRequest,
    BookingHotelInfo,
    BookingOut,
    BookingRoomTypeInfo,
    BookingStatus,
)
from .availability_service import lock_room_type, peak_occupied
from .pricing_service import calculate_pricing, resolve_promo

_CODE_ALPHABET = string.ascii_uppercase + string.digits
_CODE_LENGTH = 8
_CODE_PREFIX = "STH-"
_MAX_CODE_ATTEMPTS = 10
_MAX_CREATE_ATTEMPTS = 5


def _booking_options():
    return (
        selectinload(Booking.hotel).selectinload(Hotel.photos),
        selectinload(Booking.room_type),
        selectinload(Booking.review),
    )


async def _load_booking(session: AsyncSession, booking_id: int) -> Booking | None:
    result = await session.execute(
        select(Booking).where(Booking.id == booking_id).options(*_booking_options())
    )
    return result.scalar_one_or_none()


def _generate_code() -> str:
    suffix = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(_CODE_LENGTH))
    return f"{_CODE_PREFIX}{suffix}"


async def _generate_unique_code(session: AsyncSession) -> str:
    for _ in range(_MAX_CODE_ATTEMPTS):
        code = _generate_code()
        exists = await session.scalar(select(Booking.id).where(Booking.code == code))
        if exists is None:
            return code
    await session.rollback()
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Не удалось сгенерировать уникальный код бронирования",
    )


def _serialize_daily_prices(booking: Booking) -> list[dict]:
    """Return the stored nightly price snapshot or synthesize it for legacy rows."""
    if booking.daily_prices:
        return list(booking.daily_prices)
    base_price = float(booking.price_per_night)
    result: list[dict] = []
    current = booking.check_in
    while current < booking.check_out:
        result.append(
            {
                "date": current.isoformat(),
                "base_price": base_price,
                "price_per_night": base_price,
                "seasonal_price_id": None,
                "seasonal_label": None,
            }
        )
        current += timedelta(days=1)
    return result


def build_booking_out(booking: Booking) -> BookingOut:
    """Serialize an eagerly loaded Booking into BookingOut."""
    hotel = booking.hotel
    photos = list(hotel.photos or [])
    primary_photo = (
        min(photos, key=lambda photo: (photo.position, photo.id)).url if photos else None
    )

    room_type = booking.room_type
    review_id = booking.review.id if booking.review is not None else None
    can_review = (
        booking.status == "confirmed"
        and booking.check_out <= datetime.now(UTC).date()
        and review_id is None
    )

    return BookingOut(
        id=booking.id,
        code=booking.code,
        status=BookingStatus(booking.status),
        hotel=BookingHotelInfo(
            id=hotel.id,
            name=hotel.name,
            city=hotel.city,
            address=hotel.address,
            primary_photo=primary_photo,
        ),
        room_type=BookingRoomTypeInfo(
            id=room_type.id,
            name=room_type.name,
            capacity=room_type.capacity,
            beds=room_type.beds,
        ),
        check_in=booking.check_in,
        check_out=booking.check_out,
        nights=booking.nights,
        guests=booking.guests,
        rooms_count=booking.rooms_count,
        price_per_night=float(booking.price_per_night),
        total_price=float(booking.total_price),
        base_subtotal=float(booking.base_subtotal),
        subtotal=float(booking.subtotal),
        discount_amount=float(booking.discount_amount),
        promo_code=booking.promo_code,
        daily_prices=_serialize_daily_prices(booking),
        created_at=booking.created_at,
        cancelled_at=booking.cancelled_at,
        review_id=review_id,
        can_review=can_review,
    )


async def create_booking(
    session: AsyncSession,
    current_user: User,
    payload: BookingCreateRequest,
) -> BookingOut:
    """Create a confirmed booking under a row lock on the room category."""
    if payload.check_in >= payload.check_out:
        raise HTTPException(
            status_code=422,
            detail="Дата заезда должна быть раньше даты выезда",
        )
    if payload.check_in < datetime.now(UTC).date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Дата заезда не может быть в прошлом",
        )

    for _ in range(_MAX_CREATE_ATTEMPTS):
        room_type = await lock_room_type(session, payload.room_type_id)
        if room_type is None:
            await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Категория номера не найдена",
            )

        peak = await peak_occupied(
            session, room_type.id, payload.check_in, payload.check_out
        )
        if peak + payload.rooms_count > room_type.total_units:
            await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="На выбранные даты нет свободных номеров этой категории",
            )

        if payload.guests > room_type.capacity * payload.rooms_count:
            await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Слишком много гостей для выбранного количества номеров",
            )

        nights = (payload.check_out - payload.check_in).days
        seasonal_prices = list(
            (
                await session.execute(
                    select(SeasonalPrice)
                    .where(
                        SeasonalPrice.room_type_id == room_type.id,
                        SeasonalPrice.start_date < payload.check_out,
                        SeasonalPrice.end_date > payload.check_in,
                    )
                    .order_by(SeasonalPrice.start_date, SeasonalPrice.id)
                )
            )
            .scalars()
            .all()
        )
        try:
            promo = await resolve_promo(
                session,
                payload.promo_code,
                room_type.hotel_id,
                for_update=True,
            )
        except HTTPException:
            await session.rollback()
            raise

        pricing = calculate_pricing(
            room_type,
            payload.check_in,
            payload.check_out,
            payload.rooms_count,
            seasonal_prices,
            promo,
        )
        price_per_night = (
            Decimal(str(pricing["subtotal"])) / Decimal(nights * payload.rooms_count)
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        base_subtotal = Decimal(str(pricing["base_subtotal"]))
        subtotal = Decimal(str(pricing["subtotal"]))
        discount_amount = Decimal(str(pricing["discount_amount"]))
        total_price = Decimal(str(pricing["total_price"]))
        daily_prices = pricing["daily_prices"]
        promo_code_id = promo.id if promo is not None else None
        promo_code = promo.code if promo is not None else None

        code = await _generate_unique_code(session)
        booking = Booking(
            code=code,
            user_id=current_user.id,
            hotel_id=room_type.hotel_id,
            room_type_id=room_type.id,
            check_in=payload.check_in,
            check_out=payload.check_out,
            nights=nights,
            guests=payload.guests,
            rooms_count=payload.rooms_count,
            price_per_night=price_per_night,
            base_subtotal=base_subtotal,
            subtotal=subtotal,
            discount_amount=discount_amount,
            total_price=total_price,
            promo_code_id=promo_code_id,
            promo_code=promo_code,
            daily_prices=daily_prices,
            status="confirmed",
        )
        if promo is not None:
            promo.used_count = (promo.used_count or 0) + 1
        session.add(booking)
        try:
            await session.commit()
        except IntegrityError:
            # Extremely unlikely code collision (or a concurrent constraint
            # violation): release the row lock and retry under a fresh one.
            await session.rollback()
            continue

        booking_id = booking.id
        loaded = await _load_booking(session, booking_id)
        if loaded is None:  # pragma: no cover - defensive
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Бронирование не найдено",
            )
        return build_booking_out(loaded)

    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Не удалось создать бронирование, попробуйте ещё раз",
    )


async def list_bookings(
    session: AsyncSession,
    current_user: User,
    booking_status: BookingStatus | str | None = None,
) -> list[BookingOut]:
    """List only the current user's bookings with optional status filter."""
    stmt = (
        select(Booking)
        .where(Booking.user_id == current_user.id)
        .options(*_booking_options())
        .order_by(Booking.created_at.desc(), Booking.id.desc())
    )
    if booking_status is not None:
        status_value = (
            booking_status.value
            if isinstance(booking_status, BookingStatus)
            else str(booking_status)
        )
        stmt = stmt.where(Booking.status == status_value)

    result = await session.execute(stmt)
    return [build_booking_out(booking) for booking in result.scalars().all()]


async def get_booking(
    session: AsyncSession,
    current_user: User,
    booking_id: int,
) -> BookingOut:
    """Return one of the current user's bookings or 404."""
    result = await session.execute(
        select(Booking)
        .where(Booking.id == booking_id, Booking.user_id == current_user.id)
        .options(*_booking_options())
    )
    booking = result.scalar_one_or_none()
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Бронирование не найдено",
        )
    return build_booking_out(booking)


async def cancel_booking(
    session: AsyncSession,
    current_user: User,
    booking_id: int,
) -> BookingOut:
    """Cancel a booking (idempotently) as its guest or the hotel owner."""
    result = await session.execute(
        select(Booking)
        .where(Booking.id == booking_id)
        .options(*_booking_options())
        .with_for_update()
    )
    booking = result.scalar_one_or_none()
    if booking is None:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Бронирование не найдено",
        )

    is_booking_owner = booking.user_id == current_user.id
    is_hotel_owner = (
        current_user.role == "owner" and booking.hotel.owner_id == current_user.id
    )
    if not (is_booking_owner or is_hotel_owner):
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Бронирование не найдено",
        )

    if booking.status == "cancelled":
        await session.commit()
        loaded = await _load_booking(session, booking_id)
        return build_booking_out(loaded or booking)

    if booking.promo_code_id is not None:
        promo_result = await session.execute(
            select(PromoCode)
            .where(PromoCode.id == booking.promo_code_id)
            .with_for_update()
        )
        promo = promo_result.scalar_one_or_none()
        if promo is not None:
            promo.used_count = max(0, (promo.used_count or 0) - 1)

    booking.status = "cancelled"
    booking.cancelled_at = datetime.now(UTC)
    await session.commit()

    loaded = await _load_booking(session, booking_id)
    return build_booking_out(loaded or booking)
