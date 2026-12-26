"""Business logic for the owner dashboard (bookings and statistics).

Metric semantics
----------------
Statistics follow ``docs/API_CONTRACT.md`` (section 5, ``GET /owner/stats``):

* The period is the last ``period_days`` calendar days **including today (UTC)**:
  ``to_date = today``, ``from_date = today - (period_days - 1)``.
* "Created in the period" means ``bookings.created_at::date`` (UTC) falls in
  ``[from_date, to_date]``.
* ``total_revenue`` — sum of final ``total_price`` for ``confirmed`` bookings
  created in the period.
* ``gross_revenue`` — sum of ``subtotal`` (seasonal prices before promo
  discount) for ``confirmed`` bookings created in the period.
* ``discounts_total`` — sum of ``discount_amount`` for ``confirmed`` bookings
  created in the period (``0.0`` when no discounts were applied).
* ``bookings_with_promo_count`` — count of ``confirmed`` bookings created in
  the period with a non-null ``promo_code``.
* ``revenue_this_month`` — sum of final ``total_price`` for ``confirmed``
  bookings created from the 1st day of the current calendar month through
  today.
* All revenue metrics (``total_revenue``, ``gross_revenue``,
  ``revenue_this_month``, ``revenue_by_day``, ``occupancy_by_hotel.revenue``,
  ``top_rooms.revenue``) are limited to ``confirmed`` bookings; cancelled
  bookings never contribute to revenue or discount totals.
* ``bookings_count`` — all bookings (any status) created in the period;
  ``cancelled_bookings_count`` — cancelled ones among them;
  ``active_bookings_count`` — all ``confirmed`` bookings of the owner's hotels
  with ``check_out > today`` (not limited to the period).
* ``revenue_by_day`` — one entry per day of ``[from_date..to_date]``, including
  zero days; revenue is the sum of ``total_price`` for confirmed bookings whose
  ``created_at`` UTC date equals that day.
* ``occupancy_rate`` — confirmed bookings overlapping ``[from_date, to_date + 1)``:
  ``overlap_nights = max(0, min(check_out, to_date+1) - max(check_in, from_date))``,
  occupied room-nights = ``rooms_count * overlap_nights``, divided by
  ``total_units_active * period_days``, multiplied by 100, rounded to 1 decimal
  and clamped to ``0..100`` (``0.0`` when denominator is 0). Only active
  (``deleted_at IS NULL``) room categories are counted in the denominator and
  bookings of soft-deleted categories are excluded from occupancy and top rooms.
* ``occupancy_by_hotel`` — same formula per owner hotel, plus revenue (sum of
  final ``total_price`` for confirmed bookings created in the period) and
  ``bookings_count`` (all bookings created in the period), sorted by
  ``hotel_id ASC`` per contract.
* ``top_rooms`` — up to 5 active room categories grouped from confirmed bookings
  created in the period with revenue = sum of final ``total_price``, sorted by
  ``revenue DESC, bookings_count DESC, room_id ASC``.
* ``average_rating`` — average of review ratings across all owner hotels, rounded
  to 1 decimal (``0.0`` when there are no reviews; falls back to the average of
  stored hotel ratings when ratings exist without review rows).
* ``rooms_count`` — sum of ``total_units`` over active room categories of the
  owner's hotels (per ``docs/API_CONTRACT.md``).

Money values are rounded to 2 decimals and returned as floats; dates are UTC.
"""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from fastapi import status as http_status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import Booking, Hotel, PromoCode, Review, RoomType, User
from ..schemas import (
    BookingsByStatus,
    OccupancyByHotel,
    OwnerBookingOut,
    OwnerBookingPage,
    OwnerGuestInfo,
    OwnerStatsResponse,
    RevenueByDay,
    TopRoom,
)
from .booking_service import build_booking_out


def _money(value: Any) -> float:
    """Convert Decimal/float/number to a float rounded to 2 decimals."""
    if value is None:
        return 0.0
    if isinstance(value, Decimal):
        return float(round(value, 2))
    return round(float(value), 2)


def _as_decimal(value: Any) -> Decimal:
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _utc_date(value: datetime) -> date:
    """Return the UTC calendar date of a datetime (naive values treated as UTC)."""
    if value.tzinfo is None:
        return value.date()
    return value.astimezone(UTC).date()


def _booking_options():
    """Eager-load everything needed to serialize an OwnerBookingOut."""
    return (
        selectinload(Booking.hotel).selectinload(Hotel.photos),
        selectinload(Booking.user),
        selectinload(Booking.room_type),
        selectinload(Booking.review),
    )


def _serialize_owner_booking(booking: Booking) -> OwnerBookingOut:
    base = build_booking_out(booking)
    guest: User = booking.user
    return OwnerBookingOut(
        **base.model_dump(),
        hotel_id=booking.hotel_id,
        room_type_id=booking.room_type_id,
        guest=OwnerGuestInfo(
            id=guest.id,
            full_name=guest.full_name,
            email=guest.email,
            phone=guest.phone,
        ),
    )


async def list_owner_bookings(
    session: AsyncSession,
    *,
    owner_id: int,
    hotel_id: int | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> OwnerBookingPage:
    """Return paginated bookings of the owner's hotels.

    Sorted by ``created_at DESC, id DESC``. When ``hotel_id`` is provided the
    hotel must exist and belong to the current owner, otherwise 404.
    """
    if hotel_id is not None:
        result = await session.execute(
            select(Hotel.id).where(Hotel.id == hotel_id, Hotel.owner_id == owner_id)
        )
        if result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND, detail="Отель не найден"
            )

    filters = [Hotel.owner_id == owner_id]
    if hotel_id is not None:
        filters.append(Booking.hotel_id == hotel_id)
    if status is not None:
        filters.append(Booking.status == status)

    count_stmt = (
        select(func.count(Booking.id))
        .select_from(Booking)
        .join(Hotel, Booking.hotel_id == Hotel.id)
        .where(*filters)
    )
    total = int((await session.execute(count_stmt)).scalar_one())

    stmt = (
        select(Booking)
        .join(Hotel, Booking.hotel_id == Hotel.id)
        .where(*filters)
        .options(*_booking_options())
        .order_by(Booking.created_at.desc(), Booking.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    bookings = list((await session.execute(stmt)).scalars().unique().all())
    pages = math.ceil(total / page_size) if total > 0 else 0

    return OwnerBookingPage(
        items=[_serialize_owner_booking(booking) for booking in bookings],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


async def cancel_owner_booking(
    session: AsyncSession,
    *,
    owner_id: int,
    booking_id: int,
) -> OwnerBookingOut:
    """Cancel a booking of the owner's hotel (idempotent on already cancelled)."""
    stmt = (
        select(Booking)
        .where(Booking.id == booking_id)
        .options(*_booking_options())
        .with_for_update()
    )
    booking = (await session.execute(stmt)).scalars().unique().one_or_none()
    if booking is None or booking.hotel is None or booking.hotel.owner_id != owner_id:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND, detail="Бронирование не найдено"
        )

    if booking.status != "cancelled":
        if booking.promo_code_id is not None:
            promo_result = await session.execute(
                select(PromoCode)
                .where(PromoCode.id == booking.promo_code_id)
                .with_for_update()
            )
            promo = promo_result.scalar_one_or_none()
            if promo is not None:
                promo.used_count = max(0, (promo.used_count or 0) - 1)
        now = datetime.now(UTC)
        booking.status = "cancelled"
        booking.cancelled_at = now
        booking.updated_at = now
        await session.flush()
        result = _serialize_owner_booking(booking)
        await session.commit()
        return result

    return _serialize_owner_booking(booking)


def _overlap_nights(
    check_in: date,
    check_out: date,
    from_date: date,
    to_date_exclusive: date,
) -> int:
    start = max(check_in, from_date)
    end = min(check_out, to_date_exclusive)
    if end <= start:
        return 0
    return (end - start).days


async def get_owner_stats(
    session: AsyncSession,
    *,
    owner_id: int,
    period_days: int = 30,
) -> OwnerStatsResponse:
    """Compute owner dashboard statistics for the last ``period_days`` days.

    See the module docstring for exact metric semantics.
    """
    today = datetime.now(UTC).date()
    from_date = today - timedelta(days=period_days - 1)
    to_date = today
    to_date_exclusive = to_date + timedelta(days=1)
    month_start = today.replace(day=1)

    hotels_stmt = (
        select(Hotel)
        .where(Hotel.owner_id == owner_id)
        .options(selectinload(Hotel.room_types))
        .order_by(Hotel.id.asc())
    )
    hotels = list((await session.execute(hotels_stmt)).scalars().unique().all())
    hotel_ids = [hotel.id for hotel in hotels]

    rooms_by_id: dict[int, RoomType] = {}
    units_by_hotel: dict[int, int] = {hotel.id: 0 for hotel in hotels}
    hotel_name_by_id: dict[int, str] = {hotel.id: hotel.name for hotel in hotels}
    total_units_active = 0

    for hotel in hotels:
        for room_type in hotel.room_types:
            rooms_by_id[room_type.id] = room_type
            if room_type.deleted_at is None:
                units_by_hotel[hotel.id] += room_type.total_units
                total_units_active += room_type.total_units

    rooms_count = total_units_active

    bookings: list[Booking] = []
    reviews: list[Review] = []
    if hotel_ids:
        bookings_stmt = (
            select(Booking)
            .where(Booking.hotel_id.in_(hotel_ids))
            .options(selectinload(Booking.room_type))
        )
        bookings = list((await session.execute(bookings_stmt)).scalars().unique().all())

        reviews_stmt = select(Review.rating).where(Review.hotel_id.in_(hotel_ids))
        reviews = list((await session.execute(reviews_stmt)).scalars().all())

    # Per-day revenue skeleton (all days present, ascending)
    day_list = [from_date + timedelta(days=offset) for offset in range(period_days)]
    revenue_by_day_map: dict[date, Decimal] = {day: Decimal("0") for day in day_list}

    total_revenue = Decimal("0")
    gross_revenue = Decimal("0")
    discounts_total = Decimal("0")
    bookings_with_promo_count = 0
    revenue_this_month = Decimal("0")
    bookings_count = 0
    confirmed_in_period = 0
    cancelled_in_period = 0
    active_bookings_count = 0

    # Occupancy accumulators
    total_occupied_nights = 0
    hotel_occupied_nights: dict[int, int] = {hotel_id: 0 for hotel_id in hotel_ids}

    # Per-hotel revenue/bookings aggregates
    hotel_revenue: dict[int, Decimal] = {hotel_id: Decimal("0") for hotel_id in hotel_ids}
    hotel_bookings_count: dict[int, int] = {hotel_id: 0 for hotel_id in hotel_ids}

    # Top rooms aggregates: room_id -> [bookings_count, revenue]
    room_aggregates: dict[int, list[Any]] = {}

    for booking in bookings:
        price = _as_decimal(booking.total_price)
        is_confirmed = booking.status == "confirmed"
        is_cancelled = booking.status == "cancelled"
        created_date = _utc_date(booking.created_at)
        in_period = from_date <= created_date <= to_date

        if is_confirmed and booking.check_out > today:
            active_bookings_count += 1

        if in_period:
            bookings_count += 1
            if booking.hotel_id in hotel_bookings_count:
                hotel_bookings_count[booking.hotel_id] += 1
            if is_confirmed:
                confirmed_in_period += 1
                total_revenue += price
                gross_revenue += _as_decimal(booking.subtotal)
                discounts_total += _as_decimal(booking.discount_amount)
                if booking.promo_code is not None:
                    bookings_with_promo_count += 1
                if booking.hotel_id in hotel_revenue:
                    hotel_revenue[booking.hotel_id] += price
                if created_date in revenue_by_day_map:
                    revenue_by_day_map[created_date] += price
                room_type = rooms_by_id.get(booking.room_type_id) or booking.room_type
                if room_type is not None and room_type.deleted_at is None:
                    agg = room_aggregates.get(room_type.id)
                    if agg is None:
                        room_aggregates[room_type.id] = [1, price]
                    else:
                        agg[0] += 1
                        agg[1] += price
            elif is_cancelled:
                cancelled_in_period += 1

        # Revenue this month: confirmed bookings created in the calendar month
        if is_confirmed and month_start <= created_date <= today:
            revenue_this_month += price

        # Occupancy: all confirmed bookings overlapping the period, active rooms only
        if is_confirmed:
            room_type = rooms_by_id.get(booking.room_type_id) or booking.room_type
            if room_type is not None and room_type.deleted_at is None:
                nights = _overlap_nights(
                    booking.check_in, booking.check_out, from_date, to_date_exclusive
                )
                if nights > 0:
                    occupied = nights * booking.rooms_count
                    total_occupied_nights += occupied
                    if booking.hotel_id in hotel_occupied_nights:
                        hotel_occupied_nights[booking.hotel_id] += occupied

    # Occupancy rates
    if total_units_active > 0 and period_days > 0:
        occupancy_rate = round(
            total_occupied_nights / (total_units_active * period_days) * 100, 1
        )
        occupancy_rate = max(0.0, min(100.0, occupancy_rate))
    else:
        occupancy_rate = 0.0

    # Average rating
    if reviews:
        average_rating = round(sum(int(rating) for rating in reviews) / len(reviews), 1)
    else:
        hotel_ratings = [float(hotel.rating) for hotel in hotels if hotel.rating is not None]
        positive_ratings = [value for value in hotel_ratings if value > 0]
        average_rating = (
            round(sum(positive_ratings) / len(positive_ratings), 1)
            if positive_ratings
            else 0.0
        )

    revenue_by_day = [
        RevenueByDay(date=day, revenue=_money(revenue_by_day_map[day])) for day in day_list
    ]

    bookings_by_status = [
        BookingsByStatus(status="confirmed", count=confirmed_in_period),
        BookingsByStatus(status="cancelled", count=cancelled_in_period),
    ]

    occupancy_by_hotel: list[OccupancyByHotel] = []
    for hotel in hotels:
        units = units_by_hotel.get(hotel.id, 0)
        if units > 0 and period_days > 0:
            hotel_rate = round(
                hotel_occupied_nights.get(hotel.id, 0) / (units * period_days) * 100, 1
            )
            hotel_rate = max(0.0, min(100.0, hotel_rate))
        else:
            hotel_rate = 0.0
        occupancy_by_hotel.append(
            OccupancyByHotel(
                hotel_id=hotel.id,
                hotel_name=hotel.name,
                occupancy_rate=hotel_rate,
                revenue=_money(hotel_revenue.get(hotel.id, Decimal("0"))),
                bookings_count=hotel_bookings_count.get(hotel.id, 0),
            )
        )

    top_rooms_raw = []
    for room_id, (count, revenue) in room_aggregates.items():
        room_type = rooms_by_id.get(room_id)
        if room_type is None:
            continue
        hotel_name = hotel_name_by_id.get(room_type.hotel_id, "")
        top_rooms_raw.append((room_id, count, revenue, room_type.name, hotel_name))
    top_rooms_raw.sort(key=lambda item: (-item[2], -item[1], item[0]))
    top_rooms = [
        TopRoom(
            room_id=room_id,
            room_name=room_name,
            hotel_name=hotel_name,
            bookings_count=count,
            revenue=_money(revenue),
        )
        for room_id, count, revenue, room_name, hotel_name in top_rooms_raw[:5]
    ]

    return OwnerStatsResponse(
        period_days=period_days,
        from_date=from_date,
        to_date=to_date,
        total_revenue=_money(total_revenue),
        gross_revenue=_money(gross_revenue),
        discounts_total=_money(discounts_total),
        bookings_with_promo_count=bookings_with_promo_count,
        revenue_this_month=_money(revenue_this_month),
        bookings_count=bookings_count,
        active_bookings_count=active_bookings_count,
        cancelled_bookings_count=cancelled_in_period,
        occupancy_rate=occupancy_rate,
        average_rating=average_rating,
        hotels_count=len(hotels),
        rooms_count=rooms_count,
        revenue_by_day=revenue_by_day,
        bookings_by_status=bookings_by_status,
        occupancy_by_hotel=occupancy_by_hotel,
        top_rooms=top_rooms,
    )


__all__ = [
    "cancel_owner_booking",
    "get_owner_stats",
    "list_owner_bookings",
]
