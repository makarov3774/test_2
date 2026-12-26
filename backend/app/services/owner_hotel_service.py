"""Owner-side hotel, room type and room block business logic."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import Amenity, Booking, Hotel, HotelPhoto, RoomBlock, RoomType
from ..schemas import (
    HotelCreateRequest,
    HotelDetail,
    HotelUpdateRequest,
    OwnerHotelSummary,
    RoomBlockCreateRequest,
    RoomBlockOut,
    RoomTypeCreateRequest,
    RoomTypeOut,
    RoomTypeUpdateRequest,
)
from .hotel_service import (
    active_room_types,
    available_units_for_room,
    base_min_price,
    build_hotel_detail,
    fetch_hotel,
    hotel_rating_reviews,
    peak_occupancy_all,
    room_type_out,
    today_utc,
)

HOTEL_NOT_FOUND = "Отель не найден"
ROOM_NOT_FOUND = "Категория номера не найдена"
BLOCK_NOT_FOUND = "Блокировка не найдена"


def _as_decimal(value: Decimal | float | int | str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _dialect_name(session: AsyncSession) -> str:
    try:
        bind = session.get_bind()
    except Exception:  # pragma: no cover - defensive
        return ""
    dialect = getattr(bind, "dialect", None)
    return getattr(dialect, "name", "")


def _maybe_for_update(session: AsyncSession, stmt: Any, *, of: Any | None = None) -> Any:
    """Apply FOR UPDATE on PostgreSQL; SQLite ignores/does not support it."""
    if _dialect_name(session) == "sqlite":
        return stmt
    if of is not None:
        return stmt.with_for_update(of=of)
    return stmt.with_for_update()


async def _resolve_hotel_amenities(
    session: AsyncSession, codes: list[str]
) -> list[Amenity]:
    if not codes:
        return []
    result = await session.execute(select(Amenity).where(Amenity.code.in_(codes)))
    by_code = {amenity.code: amenity for amenity in result.scalars().all()}
    resolved: list[Amenity] = []
    for code in codes:
        amenity = by_code.get(code)
        if amenity is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Неизвестное удобство: {code}",
            )
        resolved.append(amenity)
    return resolved


async def _resolve_room_amenities(
    session: AsyncSession, codes: list[str]
) -> list[Amenity]:
    """Resolve room amenity codes; missing codes are stored in the directory.

    Room amenities are exposed as a plain list of strings, so arbitrary codes
    are accepted and persisted as amenity rows to satisfy the M2M schema.
    """
    if not codes:
        return []
    result = await session.execute(select(Amenity).where(Amenity.code.in_(codes)))
    by_code = {amenity.code: amenity for amenity in result.scalars().all()}
    resolved: list[Amenity] = []
    for code in codes:
        amenity = by_code.get(code)
        if amenity is None:
            amenity = Amenity(code=code, name=code, icon="Sparkles")
            session.add(amenity)
            await session.flush()
            by_code[code] = amenity
        resolved.append(amenity)
    return resolved


async def _fetch_owned_hotel(
    session: AsyncSession, owner_id: int, hotel_id: int
) -> Hotel:
    hotel = await fetch_hotel(session, hotel_id, owner_id=owner_id)
    if hotel is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=HOTEL_NOT_FOUND,
        )
    return hotel


async def _fetch_owned_room(
    session: AsyncSession,
    owner_id: int,
    room_type_id: int,
    *,
    for_update: bool = False,
) -> RoomType:
    stmt = (
        select(RoomType)
        .join(Hotel, RoomType.hotel_id == Hotel.id)
        .where(
            RoomType.id == room_type_id,
            Hotel.owner_id == owner_id,
            RoomType.deleted_at.is_(None),
        )
        .options(
            selectinload(RoomType.amenities),
            selectinload(RoomType.seasonal_prices),
            selectinload(RoomType.bookings),
            selectinload(RoomType.blocks),
            selectinload(RoomType.hotel),
        )
    )
    if for_update:
        stmt = _maybe_for_update(session, stmt, of=RoomType)
    result = await session.execute(stmt)
    room = result.scalars().unique().one_or_none()
    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ROOM_NOT_FOUND,
        )
    return room


async def list_owner_hotels(
    session: AsyncSession, owner_id: int
) -> list[OwnerHotelSummary]:
    result = await session.execute(
        select(Hotel)
        .options(
            selectinload(Hotel.photos),
            selectinload(Hotel.amenities),
            selectinload(Hotel.room_types),
            selectinload(Hotel.bookings),
            selectinload(Hotel.reviews),
        )
        .where(Hotel.owner_id == owner_id)
        .order_by(Hotel.created_at.desc(), Hotel.id.desc())
    )
    hotels = result.scalars().unique().all()
    today = today_utc()
    summaries: list[OwnerHotelSummary] = []
    for hotel in hotels:
        rooms = active_room_types(hotel)
        rating, reviews_count = hotel_rating_reviews(hotel)
        active_bookings = sum(
            1
            for booking in hotel.bookings
            if booking.status == "confirmed" and booking.check_out > today
        )
        summaries.append(
            OwnerHotelSummary(
                id=hotel.id,
                name=hotel.name,
                city=hotel.city,
                country=hotel.country,
                address=hotel.address,
                stars=hotel.stars,
                rating=rating,
                reviews_count=reviews_count,
                min_price=base_min_price(hotel),
                primary_photo=hotel.primary_photo,
                room_types_count=len(rooms),
                total_units=sum(room.total_units for room in rooms),
                active_bookings_count=active_bookings,
                created_at=hotel.created_at,
            )
        )
    return summaries


async def create_owner_hotel(
    session: AsyncSession,
    owner_id: int,
    payload: HotelCreateRequest,
) -> HotelDetail:
    amenities = await _resolve_hotel_amenities(session, payload.amenity_codes)
    hotel = Hotel(
        owner_id=owner_id,
        name=payload.name,
        city=payload.city,
        country=payload.country,
        address=payload.address,
        stars=payload.stars,
        description=payload.description,
        rating=Decimal("0.0"),
        reviews_count=0,
        amenities=amenities,
    )
    session.add(hotel)
    await session.flush()

    photos: list[HotelPhoto] = []
    for index, photo in enumerate(payload.photos):
        photos.append(
            HotelPhoto(
                hotel_id=hotel.id,
                url=photo.url,
                alt=photo.alt,
                position=photo.position if photo.position is not None else index,
            )
        )
    session.add_all(photos)

    try:
        await session.commit()
    except IntegrityError as exc:  # pragma: no cover - defensive
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Не удалось сохранить отель",
        ) from exc

    hotel = await _fetch_owned_hotel(session, owner_id, hotel.id)
    return build_hotel_detail(hotel, user_id=owner_id)


async def get_owner_hotel(
    session: AsyncSession, owner_id: int, hotel_id: int
) -> HotelDetail:
    hotel = await _fetch_owned_hotel(session, owner_id, hotel_id)
    return build_hotel_detail(hotel, user_id=owner_id)


async def update_owner_hotel(
    session: AsyncSession,
    owner_id: int,
    hotel_id: int,
    payload: HotelUpdateRequest,
) -> HotelDetail:
    hotel = await _fetch_owned_hotel(session, owner_id, hotel_id)
    fields_set = payload.model_fields_set

    for field in ("name", "city", "country", "address", "stars", "description"):
        if field in fields_set:
            value = getattr(payload, field)
            if value is not None:
                setattr(hotel, field, value)

    if "amenity_codes" in fields_set and payload.amenity_codes is not None:
        hotel.amenities = await _resolve_hotel_amenities(
            session, payload.amenity_codes
        )

    if "photos" in fields_set and payload.photos is not None:
        new_photos: list[HotelPhoto] = []
        for index, photo in enumerate(payload.photos):
            new_photos.append(
                HotelPhoto(
                    url=photo.url,
                    alt=photo.alt,
                    position=photo.position if photo.position is not None else index,
                )
            )
        hotel.photos = new_photos

    try:
        await session.commit()
    except IntegrityError as exc:  # pragma: no cover - defensive
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Не удалось обновить отель",
        ) from exc

    hotel = await _fetch_owned_hotel(session, owner_id, hotel_id)
    return build_hotel_detail(hotel, user_id=owner_id)


async def delete_owner_hotel(
    session: AsyncSession, owner_id: int, hotel_id: int
) -> None:
    hotel = await _fetch_owned_hotel(session, owner_id, hotel_id)

    # Serialize deletion against booking creation by locking all room type rows.
    lock_stmt = (
        select(RoomType.id)
        .where(RoomType.hotel_id == hotel.id)
        .order_by(RoomType.id)
    )
    lock_stmt = _maybe_for_update(session, lock_stmt)
    await session.execute(lock_stmt)

    bookings_result = await session.execute(
        select(Booking.id).where(Booking.hotel_id == hotel.id).limit(1)
    )
    if bookings_result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нельзя удалить отель, по которому есть бронирования",
        )

    try:
        await session.delete(hotel)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нельзя удалить отель, по которому есть бронирования",
        ) from exc


async def create_room_type(
    session: AsyncSession,
    owner_id: int,
    hotel_id: int,
    payload: RoomTypeCreateRequest,
) -> RoomTypeOut:
    hotel = await _fetch_owned_hotel(session, owner_id, hotel_id)
    amenities = await _resolve_room_amenities(session, payload.amenities)
    room = RoomType(
        hotel_id=hotel.id,
        name=payload.name,
        description=payload.description,
        capacity=payload.capacity,
        beds=payload.beds,
        size_m2=_as_decimal(payload.size_m2),
        price_per_night=_as_decimal(payload.price_per_night),
        total_units=payload.total_units,
        amenities=amenities,
    )
    session.add(room)
    try:
        await session.commit()
    except IntegrityError as exc:  # pragma: no cover - defensive
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Не удалось создать категорию номера",
        ) from exc
    await session.refresh(room)
    return room_type_out(
        room,
        available_units=room.total_units,
        total_price=None,
        seasonal_prices=[],
    )


async def update_room_type(
    session: AsyncSession,
    owner_id: int,
    room_type_id: int,
    payload: RoomTypeUpdateRequest,
) -> RoomTypeOut:
    room = await _fetch_owned_room(
        session, owner_id, room_type_id, for_update=True
    )
    fields_set = payload.model_fields_set

    if "name" in fields_set and payload.name is not None:
        room.name = payload.name
    if "description" in fields_set and payload.description is not None:
        room.description = payload.description
    if "capacity" in fields_set and payload.capacity is not None:
        room.capacity = payload.capacity
    if "beds" in fields_set and payload.beds is not None:
        room.beds = payload.beds
    if "size_m2" in fields_set and payload.size_m2 is not None:
        room.size_m2 = _as_decimal(payload.size_m2)
    if "price_per_night" in fields_set and payload.price_per_night is not None:
        room.price_per_night = _as_decimal(payload.price_per_night)
    if "total_units" in fields_set and payload.total_units is not None:
        new_total = payload.total_units
        if new_total < room.total_units:
            peak = peak_occupancy_all(room)
            if new_total < peak:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "Нельзя уменьшить количество номеров: "
                        "есть активные бронирования или блокировки"
                    ),
                )
        room.total_units = new_total
    if "amenities" in fields_set and payload.amenities is not None:
        room.amenities = await _resolve_room_amenities(session, payload.amenities)

    try:
        await session.commit()
    except IntegrityError as exc:  # pragma: no cover - defensive
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Не удалось обновить категорию номера",
        ) from exc
    return room_type_out(
        room,
        available_units=room.total_units,
        total_price=None,
        seasonal_prices=room.seasonal_prices,
    )


async def delete_room_type(
    session: AsyncSession, owner_id: int, room_type_id: int
) -> None:
    room = await _fetch_owned_room(
        session, owner_id, room_type_id, for_update=True
    )
    today = today_utc()
    has_active = any(
        booking.status == "confirmed" and booking.check_out > today
        for booking in room.bookings
    )
    if has_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нельзя удалить категорию: есть активные бронирования",
        )

    try:
        if room.bookings:
            now = datetime.now(UTC)
            room.deleted_at = now
            room.updated_at = now
        else:
            await session.delete(room)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нельзя удалить категорию номера с бронированиями",
        ) from exc


async def create_room_block(
    session: AsyncSession,
    owner_id: int,
    room_type_id: int,
    payload: RoomBlockCreateRequest,
) -> RoomBlockOut:
    room = await _fetch_owned_room(
        session, owner_id, room_type_id, for_update=True
    )
    today = today_utc()
    if payload.start_date < today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Дата начала блокировки не может быть в прошлом",
        )
    if (payload.end_date - payload.start_date).days > 366:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Длительность блокировки не может превышать 366 дней",
        )
    if payload.quantity > room.total_units:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Количество блокируемых номеров превышает общее "
                "количество номеров категории"
            ),
        )

    available = available_units_for_room(room, payload.start_date, payload.end_date)
    if available < payload.quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Недостаточно доступных номеров для блокировки",
        )

    block = RoomBlock(
        room_type_id=room.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        quantity=payload.quantity,
        note=payload.note,
    )
    session.add(block)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Недостаточно доступных номеров для блокировки",
        ) from exc
    await session.refresh(block)
    return RoomBlockOut.model_validate(block)


async def list_room_blocks(
    session: AsyncSession,
    owner_id: int,
    room_type_id: int,
    *,
    from_date: date | None,
    to_date: date | None,
) -> list[RoomBlockOut]:
    if (from_date is None) != (to_date is None):
        raise HTTPException(
            status_code=422,
            detail="Параметры from_date и to_date должны передаваться вместе",
        )
    if from_date is not None and to_date is not None and from_date >= to_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Дата начала должна быть раньше даты окончания",
        )

    ownership = await session.execute(
        select(RoomType.id)
        .join(Hotel, RoomType.hotel_id == Hotel.id)
        .where(
            RoomType.id == room_type_id,
            Hotel.owner_id == owner_id,
            RoomType.deleted_at.is_(None),
        )
    )
    if ownership.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ROOM_NOT_FOUND,
        )

    stmt = select(RoomBlock).where(RoomBlock.room_type_id == room_type_id)
    if from_date is not None and to_date is not None:
        stmt = stmt.where(
            RoomBlock.start_date < to_date,
            RoomBlock.end_date > from_date,
        )
    stmt = stmt.order_by(RoomBlock.start_date.asc(), RoomBlock.id.asc())
    result = await session.execute(stmt)
    return [RoomBlockOut.model_validate(block) for block in result.scalars().all()]


async def delete_room_block(
    session: AsyncSession, owner_id: int, block_id: int
) -> None:
    result = await session.execute(
        select(RoomBlock)
        .join(RoomType, RoomBlock.room_type_id == RoomType.id)
        .join(Hotel, RoomType.hotel_id == Hotel.id)
        .where(RoomBlock.id == block_id, Hotel.owner_id == owner_id)
    )
    block = result.scalars().unique().one_or_none()
    if block is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=BLOCK_NOT_FOUND,
        )
    try:
        await session.delete(block)
        await session.commit()
    except IntegrityError as exc:  # pragma: no cover - defensive
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Не удалось удалить блокировку",
        ) from exc


__all__ = [
    "create_owner_hotel",
    "create_room_block",
    "create_room_type",
    "delete_owner_hotel",
    "delete_room_block",
    "delete_room_type",
    "get_owner_hotel",
    "list_owner_hotels",
    "list_room_blocks",
    "update_owner_hotel",
    "update_room_type",
]
