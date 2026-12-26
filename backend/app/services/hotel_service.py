"""Public hotel search, hotel detail, reviews and meta business logic."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import (
    Amenity,
    Hotel,
    HotelPhoto,
    Review,
    RoomType,
    SeasonalPrice,
)
from ..schemas import (
    AmenityOut,
    CityOut,
    HotelDetail,
    HotelSearchResponse,
    HotelSort,
    HotelSummary,
    PhotoOut,
    ReviewOut,
    ReviewPage,
    RoomTypeOut,
)
from .pricing_service import calculate_pricing


# ---------------------------------------------------------------------------
# Numeric helpers
# ---------------------------------------------------------------------------


def _as_decimal(value: Decimal | float | int | str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def money(value: Decimal | float | int | str) -> float:
    """Round a monetary amount to 2 decimal places (ROUND_HALF_UP)."""
    return float(_as_decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def rating_value(value: Decimal | float | int | str) -> float:
    """Round a rating to 1 decimal place (ROUND_HALF_UP)."""
    return float(_as_decimal(value).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def today_utc() -> date:
    return datetime.now(UTC).date()


# ---------------------------------------------------------------------------
# Availability (peak occupancy / sweep-line)
# ---------------------------------------------------------------------------


def rooms_needed(room_type: RoomType, guests: int | None) -> int:
    """How many units of this category are needed for the given guest count."""
    if guests is None:
        return 1
    capacity = max(int(room_type.capacity), 1)
    return max(1, math.ceil(guests / capacity))


def _peak_from_intervals(intervals: Iterable[tuple[date, date, int]]) -> int:
    """Peak simultaneous quantity across half-open date intervals [start, end)."""
    events: dict[date, int] = {}
    for start, end, quantity in intervals:
        if quantity <= 0 or start >= end:
            continue
        events[start] = events.get(start, 0) + quantity
        events[end] = events.get(end, 0) - quantity
    current = 0
    peak = 0
    for day in sorted(events):
        current += events[day]
        if current > peak:
            peak = current
    return peak


def peak_occupancy(
    room_type: RoomType,
    check_in: date | None,
    check_out: date | None,
) -> int:
    """Peak occupancy of a category on [check_in, check_out).

    Counts confirmed bookings and room blocks clipped to the requested range.
    Uses a sweep-line over events so non-overlapping bookings are not summed.
    """
    if check_in is None or check_out is None or check_out <= check_in:
        return 0

    intervals: list[tuple[date, date, int]] = []
    for booking in room_type.bookings:
        if booking.status != "confirmed":
            continue
        start = max(booking.check_in, check_in)
        end = min(booking.check_out, check_out)
        if start < end:
            intervals.append((start, end, int(booking.rooms_count)))
    for block in room_type.blocks:
        start = max(block.start_date, check_in)
        end = min(block.end_date, check_out)
        if start < end:
            intervals.append((start, end, int(block.quantity)))
    return _peak_from_intervals(intervals)


def peak_occupancy_all(room_type: RoomType) -> int:
    """Peak occupancy across all dates of confirmed bookings and blocks."""
    intervals: list[tuple[date, date, int]] = []
    for booking in room_type.bookings:
        if booking.status == "confirmed":
            intervals.append((booking.check_in, booking.check_out, int(booking.rooms_count)))
    for block in room_type.blocks:
        intervals.append((block.start_date, block.end_date, int(block.quantity)))
    return _peak_from_intervals(intervals)


def available_units_for_room(
    room_type: RoomType,
    check_in: date | None,
    check_out: date | None,
) -> int:
    """Available units of a category on a range (or total_units without dates)."""
    if check_in is None or check_out is None:
        return int(room_type.total_units)
    return max(0, int(room_type.total_units) - peak_occupancy(room_type, check_in, check_out))


# ---------------------------------------------------------------------------
# Summaries / detail builders
# ---------------------------------------------------------------------------


def active_room_types(hotel: Hotel) -> list[RoomType]:
    rooms = [room for room in hotel.room_types if room.deleted_at is None]
    return sorted(rooms, key=lambda room: (room.price_per_night, room.id))


def base_min_price(hotel: Hotel) -> float:
    rooms = active_room_types(hotel)
    if not rooms:
        return 0.0
    return money(min(room.price_per_night for room in rooms))


def has_seasonal_overlap(
    seasonal_prices: Iterable[SeasonalPrice],
    check_in: date,
    check_out: date,
) -> bool:
    """True when any seasonal period intersects the half-open stay range."""
    return any(
        period.start_date < check_out and period.end_date > check_in
        for period in seasonal_prices
    )


def average_price_per_night_for_room(
    room_type: RoomType,
    check_in: date,
    check_out: date,
    guests: int | None,
) -> float:
    """Seasonal average price per night for required rooms (rounded to 2dp)."""
    nights = (check_out - check_in).days
    required_rooms = rooms_needed(room_type, guests)
    pricing = calculate_pricing(
        room_type,
        check_in,
        check_out,
        required_rooms,
        room_type.seasonal_prices,
        None,
    )
    return money(pricing["subtotal"] / (nights * required_rooms))


def hotel_rating_reviews(hotel: Hotel) -> tuple[float, int]:
    reviews = list(hotel.reviews)
    if not reviews:
        return 0.0, 0
    average = sum(int(review.rating) for review in reviews) / len(reviews)
    return rating_value(average), len(reviews)


def _is_favorite(hotel: Hotel, user_id: int | None) -> bool:
    if user_id is None:
        return False
    return any(favorite.user_id == user_id for favorite in hotel.favorites)


def _sorted_photos(hotel: Hotel) -> list[HotelPhoto]:
    return sorted(hotel.photos, key=lambda photo: (photo.position, photo.id))


def _sorted_amenities(hotel: Hotel) -> list[Amenity]:
    return sorted(hotel.amenities, key=lambda amenity: (amenity.code, amenity.id))


def room_type_out(
    room_type: RoomType,
    *,
    available_units: int,
    total_price: float | None,
    check_in: date | None = None,
    check_out: date | None = None,
    guests: int | None = None,
    seasonal_prices: Iterable[SeasonalPrice] | None = None,
) -> RoomTypeOut:
    periods = list(
        seasonal_prices if seasonal_prices is not None else room_type.seasonal_prices
    )
    total_price_value = total_price
    base_total_price: float | None = None
    average_price_per_night: float | None = None
    has_seasonal_prices = bool(periods)

    if check_in is not None and check_out is not None:
        nights = (check_out - check_in).days
        required_rooms = rooms_needed(room_type, guests)
        pricing = calculate_pricing(
            room_type,
            check_in,
            check_out,
            required_rooms,
            periods,
            None,
        )
        total_price_value = pricing["subtotal"]
        base_total_price = pricing["base_subtotal"]
        average_price_per_night = money(
            pricing["subtotal"] / (nights * required_rooms)
        )
        has_seasonal_prices = has_seasonal_overlap(periods, check_in, check_out)

    return RoomTypeOut(
        id=room_type.id,
        hotel_id=room_type.hotel_id,
        name=room_type.name,
        description=room_type.description,
        capacity=room_type.capacity,
        beds=room_type.beds,
        size_m2=float(room_type.size_m2),
        price_per_night=money(room_type.price_per_night),
        total_units=room_type.total_units,
        amenities=sorted(amenity.code for amenity in room_type.amenities),
        available_units=available_units,
        total_price=total_price_value,
        base_total_price=base_total_price,
        average_price_per_night=average_price_per_night,
        has_seasonal_prices=has_seasonal_prices,
    )


def build_hotel_summary(
    hotel: Hotel,
    *,
    user_id: int | None = None,
    check_in: date | None = None,
    check_out: date | None = None,
    guests: int | None = None,
) -> HotelSummary:
    rating, reviews_count = hotel_rating_reviews(hotel)
    rooms = active_room_types(hotel)
    base_price = base_min_price(hotel)

    if check_in is None or check_out is None:
        available = True
        min_price = base_price
    else:
        qualifying_prices: list[float] = []
        for room in rooms:
            required_rooms = rooms_needed(room, guests)
            units = available_units_for_room(room, check_in, check_out)
            if units >= required_rooms:
                qualifying_prices.append(
                    average_price_per_night_for_room(
                        room, check_in, check_out, guests
                    )
                )
        available = bool(qualifying_prices)
        min_price = (
            money(min(qualifying_prices)) if qualifying_prices else base_price
        )

    return HotelSummary(
        id=hotel.id,
        name=hotel.name,
        city=hotel.city,
        country=hotel.country,
        address=hotel.address,
        stars=hotel.stars,
        rating=rating,
        reviews_count=reviews_count,
        min_price=min_price,
        primary_photo=hotel.primary_photo,
        amenity_codes=hotel.amenity_codes,
        is_favorite=_is_favorite(hotel, user_id),
        available=available,
    )


def build_hotel_detail(
    hotel: Hotel,
    *,
    user_id: int | None = None,
    check_in: date | None = None,
    check_out: date | None = None,
    guests: int | None = None,
) -> HotelDetail:
    summary = build_hotel_summary(
        hotel,
        user_id=user_id,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
    )

    has_dates = check_in is not None and check_out is not None

    room_outputs: list[RoomTypeOut] = []
    for room in active_room_types(hotel):
        units = available_units_for_room(room, check_in, check_out)
        room_outputs.append(
            room_type_out(
                room,
                available_units=units,
                total_price=None,
                check_in=check_in if has_dates else None,
                check_out=check_out if has_dates else None,
                guests=guests if has_dates else None,
                seasonal_prices=room.seasonal_prices,
            )
        )

    return HotelDetail(
        **summary.model_dump(),
        description=hotel.description,
        photos=[PhotoOut.model_validate(photo) for photo in _sorted_photos(hotel)],
        amenities=[
            AmenityOut.model_validate(amenity) for amenity in _sorted_amenities(hotel)
        ],
        room_types=room_outputs,
    )


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def hotel_load_options() -> tuple:
    return (
        selectinload(Hotel.owner),
        selectinload(Hotel.photos),
        selectinload(Hotel.amenities),
        selectinload(Hotel.room_types).selectinload(RoomType.amenities),
        selectinload(Hotel.room_types).selectinload(RoomType.seasonal_prices),
        selectinload(Hotel.room_types).selectinload(RoomType.bookings),
        selectinload(Hotel.room_types).selectinload(RoomType.blocks),
        selectinload(Hotel.bookings),
        selectinload(Hotel.reviews),
        selectinload(Hotel.favorites),
    )


async def fetch_hotel(
    session: AsyncSession,
    hotel_id: int,
    *,
    owner_id: int | None = None,
) -> Hotel | None:
    stmt = (
        select(Hotel)
        .options(*hotel_load_options())
        .where(Hotel.id == hotel_id)
        .execution_options(populate_existing=True)
    )
    if owner_id is not None:
        stmt = stmt.where(Hotel.owner_id == owner_id)
    result = await session.execute(stmt)
    return result.scalars().unique().one_or_none()


# ---------------------------------------------------------------------------
# Public search / detail / reviews
# ---------------------------------------------------------------------------


def validate_stay_range(check_in: date | None, check_out: date | None) -> None:
    if (check_in is None) != (check_out is None):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Параметры check_in и check_out должны передаваться вместе",
        )
    if check_in is not None and check_out is not None and check_out <= check_in:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Дата заезда должна быть раньше даты выезда",
        )


async def search_hotels(
    session: AsyncSession,
    *,
    user_id: int | None,
    city: str | None,
    check_in: date | None,
    check_out: date | None,
    guests: int | None,
    min_price: float | None,
    max_price: float | None,
    min_rating: float | None,
    amenities: list[str] | None,
    sort: HotelSort,
    page: int,
    page_size: int,
) -> HotelSearchResponse:
    validate_stay_range(check_in, check_out)
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Минимальная цена не может быть больше максимальной",
        )

    result = await session.execute(
        select(Hotel).options(*hotel_load_options()).order_by(Hotel.id)
    )
    hotels = list(result.scalars().unique().all())

    city_query = city.strip().casefold() if city else ""
    required_amenities = {
        code.strip() for code in (amenities or []) if code and code.strip()
    }
    has_dates = check_in is not None and check_out is not None

    entries: list[tuple[Hotel, HotelSummary]] = []
    for hotel in hotels:
        if city_query and city_query not in hotel.city.casefold():
            continue
        if required_amenities and not required_amenities.issubset(
            set(hotel.amenity_codes)
        ):
            continue
        summary = build_hotel_summary(
            hotel,
            user_id=user_id,
            check_in=check_in,
            check_out=check_out,
            guests=guests if has_dates else None,
        )
        if min_rating is not None and summary.rating < min_rating:
            continue
        if min_price is not None and summary.min_price < min_price:
            continue
        if max_price is not None and summary.min_price > max_price:
            continue
        entries.append((hotel, summary))

    if sort == HotelSort.price_asc:
        entries.sort(key=lambda item: (item[1].min_price, -item[1].rating, item[0].id))
    elif sort == HotelSort.price_desc:
        entries.sort(key=lambda item: (-item[1].min_price, -item[1].rating, item[0].id))
    elif sort == HotelSort.rating_desc:
        entries.sort(
            key=lambda item: (
                -item[1].rating,
                -item[1].reviews_count,
                item[0].id,
            )
        )
    else:  # popular
        entries.sort(
            key=lambda item: (
                -item[1].rating,
                -item[1].reviews_count,
                item[0].id,
            )
        )

    total = len(entries)
    pages = math.ceil(total / page_size) if total else 0
    start = (page - 1) * page_size
    page_items = [summary for _, summary in entries[start : start + page_size]]

    return HotelSearchResponse(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


async def get_hotel_detail(
    session: AsyncSession,
    hotel_id: int,
    *,
    user_id: int | None,
    check_in: date | None = None,
    check_out: date | None = None,
    guests: int | None = None,
) -> HotelDetail:
    validate_stay_range(check_in, check_out)
    hotel = await fetch_hotel(session, hotel_id)
    if hotel is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Отель не найден",
        )
    return build_hotel_detail(
        hotel,
        user_id=user_id,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
    )


async def list_hotel_reviews(
    session: AsyncSession,
    hotel_id: int,
    *,
    page: int,
    page_size: int,
) -> ReviewPage:
    exists = await session.execute(select(Hotel.id).where(Hotel.id == hotel_id))
    if exists.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Отель не найден",
        )

    total_result = await session.execute(
        select(Review.id).where(Review.hotel_id == hotel_id)
    )
    total = len(total_result.scalars().all())
    pages = math.ceil(total / page_size) if total else 0

    result = await session.execute(
        select(Review)
        .options(selectinload(Review.user))
        .where(Review.hotel_id == hotel_id)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    reviews = result.scalars().unique().all()
    items = [ReviewOut.model_validate(review) for review in reviews]
    return ReviewPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


# ---------------------------------------------------------------------------
# Meta
# ---------------------------------------------------------------------------


async def list_amenities(session: AsyncSession) -> list[AmenityOut]:
    result = await session.execute(select(Amenity).order_by(Amenity.id))
    return [AmenityOut.model_validate(amenity) for amenity in result.scalars().all()]


async def list_cities(session: AsyncSession) -> list[CityOut]:
    result = await session.execute(select(Hotel.city, Hotel.country))
    counts: dict[tuple[str, str], int] = {}
    for city, country in result.all():
        key = (city, country)
        counts[key] = counts.get(key, 0) + 1
    entries = [
        CityOut(name=name, country=country, hotels_count=count)
        for (name, country), count in counts.items()
    ]
    entries.sort(key=lambda city: (-city.hotels_count, city.name, city.country))
    return entries


__all__ = [
    "active_room_types",
    "average_price_per_night_for_room",
    "available_units_for_room",
    "base_min_price",
    "build_hotel_detail",
    "build_hotel_summary",
    "fetch_hotel",
    "get_hotel_detail",
    "has_seasonal_overlap",
    "hotel_load_options",
    "hotel_rating_reviews",
    "list_amenities",
    "list_cities",
    "list_hotel_reviews",
    "money",
    "peak_occupancy",
    "peak_occupancy_all",
    "rating_value",
    "room_type_out",
    "rooms_needed",
    "search_hotels",
    "today_utc",
    "validate_stay_range",
]
