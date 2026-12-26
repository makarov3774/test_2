"""Owner-side seasonal price and promo code CRUD plus public price quotes."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import Hotel, PromoCode, RoomType, SeasonalPrice
from ..schemas import (
    FIXED_DISCOUNT_ERROR,
    PERCENT_DISCOUNT_ERROR,
    PROMO_CODE_ERROR,
    PriceQuoteOut,
    PromoCodeCreateRequest,
    PromoCodeOut,
    PromoCodeUpdateRequest,
    SeasonalPriceCreateRequest,
    SeasonalPriceOut,
    SeasonalPriceUpdateRequest,
)
from .pricing_service import calculate_pricing, normalize_promo_code, resolve_promo

ROOM_NOT_FOUND = "Категория номера не найдена"
HOTEL_NOT_FOUND = "Отель не найден"
SEASONAL_NOT_FOUND = "Сезонная цена не найдена"
PROMO_NOT_FOUND = "Промокод не найден"
SEASONAL_OVERLAP = "Период сезонной цены пересекается с существующим"
SEASONAL_START_PAST = "Дата начала не может быть в прошлом"
SEASONAL_DATES_ORDER = "Дата начала должна быть раньше даты окончания"
PROMO_DUPLICATE = "Промокод с таким кодом уже существует"
PROMO_MAX_USES_TOO_LOW = (
    "Лимит использований не может быть меньше уже использованного количества"
)
PROMO_DATES_ORDER = "Дата начала действия не может быть позже даты окончания"
QUOTE_DATES_ORDER = "Дата заезда должна быть раньше даты выезда"
QUOTE_START_PAST = "Дата заезда не может быть в прошлом"


def today_utc() -> date:
    """Current UTC date used for past-date and promo validity checks."""
    return datetime.now(UTC).date()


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


def _as_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _enum_value(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _normalize_label(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return str(value)


async def _get_owned_room(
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
        .options(selectinload(RoomType.seasonal_prices))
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


def _seasonal_price_out(price: SeasonalPrice) -> SeasonalPriceOut:
    return SeasonalPriceOut.model_validate(price)


def _promo_code_out(promo: PromoCode) -> PromoCodeOut:
    return PromoCodeOut.model_validate(promo)


async def list_seasonal_prices(
    session: AsyncSession,
    owner_id: int,
    room_type_id: int,
) -> list[SeasonalPriceOut]:
    await _get_owned_room(session, owner_id, room_type_id)
    result = await session.execute(
        select(SeasonalPrice)
        .where(SeasonalPrice.room_type_id == room_type_id)
        .order_by(SeasonalPrice.start_date.asc(), SeasonalPrice.id.asc())
    )
    return [_seasonal_price_out(price) for price in result.scalars().all()]


async def create_seasonal_price(
    session: AsyncSession,
    owner_id: int,
    room_type_id: int,
    payload: SeasonalPriceCreateRequest,
) -> SeasonalPriceOut:
    room = await _get_owned_room(session, owner_id, room_type_id, for_update=True)
    if payload.start_date < today_utc():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=SEASONAL_START_PAST,
        )
    if payload.start_date >= payload.end_date:
        raise HTTPException(
            status_code=422,
            detail=SEASONAL_DATES_ORDER,
        )

    overlap = await session.execute(
        select(SeasonalPrice.id)
        .where(
            SeasonalPrice.room_type_id == room.id,
            SeasonalPrice.start_date < payload.end_date,
            SeasonalPrice.end_date > payload.start_date,
        )
        .limit(1)
    )
    if overlap.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=SEASONAL_OVERLAP,
        )

    seasonal = SeasonalPrice(
        room_type_id=room.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        price_per_night=_as_decimal(payload.price_per_night),
        label=_normalize_label(payload.label),
    )
    session.add(seasonal)
    await session.commit()
    await session.refresh(seasonal)
    return _seasonal_price_out(seasonal)


async def update_seasonal_price(
    session: AsyncSession,
    owner_id: int,
    seasonal_price_id: int,
    payload: SeasonalPriceUpdateRequest,
) -> SeasonalPriceOut:
    result = await session.execute(
        select(SeasonalPrice)
        .join(RoomType, SeasonalPrice.room_type_id == RoomType.id)
        .join(Hotel, RoomType.hotel_id == Hotel.id)
        .where(
            SeasonalPrice.id == seasonal_price_id,
            Hotel.owner_id == owner_id,
            RoomType.deleted_at.is_(None),
        )
    )
    seasonal = result.scalars().unique().one_or_none()
    if seasonal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=SEASONAL_NOT_FOUND,
        )

    # Lock the owning category row before mutating its seasonal periods.
    await _get_owned_room(session, owner_id, seasonal.room_type_id, for_update=True)
    await session.refresh(seasonal)

    fields_set = payload.model_fields_set
    start_date = seasonal.start_date
    end_date = seasonal.end_date
    price_per_night = seasonal.price_per_night
    label = seasonal.label

    start_changed = False
    if "start_date" in fields_set and payload.start_date is not None:
        start_changed = payload.start_date != seasonal.start_date
        start_date = payload.start_date
    if "end_date" in fields_set and payload.end_date is not None:
        end_date = payload.end_date
    if "price_per_night" in fields_set and payload.price_per_night is not None:
        price_per_night = _as_decimal(payload.price_per_night)
    if "label" in fields_set:
        label = _normalize_label(payload.label)

    if start_date >= end_date:
        raise HTTPException(
            status_code=422,
            detail=SEASONAL_DATES_ORDER,
        )
    if start_changed and start_date < today_utc():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=SEASONAL_START_PAST,
        )

    overlap = await session.execute(
        select(SeasonalPrice.id)
        .where(
            SeasonalPrice.room_type_id == seasonal.room_type_id,
            SeasonalPrice.id != seasonal.id,
            SeasonalPrice.start_date < end_date,
            SeasonalPrice.end_date > start_date,
        )
        .limit(1)
    )
    if overlap.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=SEASONAL_OVERLAP,
        )

    seasonal.start_date = start_date
    seasonal.end_date = end_date
    seasonal.price_per_night = price_per_night
    seasonal.label = label
    seasonal.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(seasonal)
    return _seasonal_price_out(seasonal)


async def delete_seasonal_price(
    session: AsyncSession,
    owner_id: int,
    seasonal_price_id: int,
) -> None:
    result = await session.execute(
        select(SeasonalPrice)
        .join(RoomType, SeasonalPrice.room_type_id == RoomType.id)
        .join(Hotel, RoomType.hotel_id == Hotel.id)
        .where(
            SeasonalPrice.id == seasonal_price_id,
            Hotel.owner_id == owner_id,
            RoomType.deleted_at.is_(None),
        )
    )
    seasonal = result.scalars().unique().one_or_none()
    if seasonal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=SEASONAL_NOT_FOUND,
        )
    await _get_owned_room(session, owner_id, seasonal.room_type_id, for_update=True)
    await session.delete(seasonal)
    await session.commit()


async def _get_owned_hotel(
    session: AsyncSession,
    owner_id: int,
    hotel_id: int,
) -> Hotel:
    result = await session.execute(
        select(Hotel).where(Hotel.id == hotel_id, Hotel.owner_id == owner_id)
    )
    hotel = result.scalars().unique().one_or_none()
    if hotel is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=HOTEL_NOT_FOUND,
        )
    return hotel


async def list_promos(
    session: AsyncSession,
    owner_id: int,
    hotel_id: int,
) -> list[PromoCodeOut]:
    hotel = await _get_owned_hotel(session, owner_id, hotel_id)
    result = await session.execute(
        select(PromoCode)
        .where(PromoCode.hotel_id == hotel.id)
        .order_by(PromoCode.created_at.desc(), PromoCode.id.desc())
    )
    return [_promo_code_out(promo) for promo in result.scalars().all()]


def _validate_promo_fields(
    discount_type: str,
    discount_value: Decimal,
    valid_from: date,
    valid_until: date,
) -> None:
    if discount_type == "percent":
        if discount_value <= 0 or discount_value > Decimal("100"):
            raise HTTPException(
                status_code=422,
                detail=PERCENT_DISCOUNT_ERROR,
            )
    elif discount_type == "fixed":
        if discount_value <= 0 or discount_value > Decimal("1000000"):
            raise HTTPException(
                status_code=422,
                detail=FIXED_DISCOUNT_ERROR,
            )
    if valid_from > valid_until:
        raise HTTPException(
            status_code=422,
            detail=PROMO_DATES_ORDER,
        )


async def _ensure_promo_code_unique(
    session: AsyncSession,
    code: str,
    *,
    exclude_id: int | None = None,
) -> None:
    stmt = select(PromoCode.id).where(PromoCode.code == code)
    if exclude_id is not None:
        stmt = stmt.where(PromoCode.id != exclude_id)
    result = await session.execute(stmt.limit(1))
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=PROMO_DUPLICATE,
        )


async def create_promo(
    session: AsyncSession,
    owner_id: int,
    hotel_id: int,
    payload: PromoCodeCreateRequest,
) -> PromoCodeOut:
    hotel = await _get_owned_hotel(session, owner_id, hotel_id)

    code = normalize_promo_code(payload.code)
    if code is None:
        raise HTTPException(
            status_code=422,
            detail=PROMO_CODE_ERROR,
        )
    discount_type = _enum_value(payload.discount_type)
    discount_value = _as_decimal(payload.discount_value)
    _validate_promo_fields(
        discount_type, discount_value, payload.valid_from, payload.valid_until
    )
    await _ensure_promo_code_unique(session, code)

    promo = PromoCode(
        hotel_id=hotel.id,
        code=code,
        discount_type=discount_type,
        discount_value=discount_value,
        valid_from=payload.valid_from,
        valid_until=payload.valid_until,
        max_uses=payload.max_uses,
        used_count=0,
        is_active=payload.is_active,
    )
    session.add(promo)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=PROMO_DUPLICATE,
        ) from exc
    await session.refresh(promo)
    return _promo_code_out(promo)


async def update_promo(
    session: AsyncSession,
    owner_id: int,
    promo_id: int,
    payload: PromoCodeUpdateRequest,
) -> PromoCodeOut:
    result = await session.execute(
        select(PromoCode)
        .join(Hotel, PromoCode.hotel_id == Hotel.id)
        .where(PromoCode.id == promo_id, Hotel.owner_id == owner_id)
    )
    promo = result.scalars().unique().one_or_none()
    if promo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=PROMO_NOT_FOUND,
        )

    fields_set = payload.model_fields_set
    code = promo.code
    discount_type = _enum_value(promo.discount_type)
    discount_value = _as_decimal(promo.discount_value)
    valid_from = promo.valid_from
    valid_until = promo.valid_until
    max_uses = promo.max_uses
    is_active = promo.is_active

    if "code" in fields_set and payload.code is not None:
        normalized = normalize_promo_code(payload.code)
        if normalized is not None:
            code = normalized
    if "discount_type" in fields_set and payload.discount_type is not None:
        discount_type = _enum_value(payload.discount_type)
    if "discount_value" in fields_set and payload.discount_value is not None:
        discount_value = _as_decimal(payload.discount_value)
    if "valid_from" in fields_set and payload.valid_from is not None:
        valid_from = payload.valid_from
    if "valid_until" in fields_set and payload.valid_until is not None:
        valid_until = payload.valid_until
    if "max_uses" in fields_set:
        max_uses = payload.max_uses
    if "is_active" in fields_set and payload.is_active is not None:
        is_active = payload.is_active

    _validate_promo_fields(discount_type, discount_value, valid_from, valid_until)
    if max_uses is not None and max_uses < promo.used_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=PROMO_MAX_USES_TOO_LOW,
        )
    await _ensure_promo_code_unique(session, code, exclude_id=promo.id)

    promo.code = code
    promo.discount_type = discount_type
    promo.discount_value = discount_value
    promo.valid_from = valid_from
    promo.valid_until = valid_until
    promo.max_uses = max_uses
    promo.is_active = is_active
    promo.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(promo)
    return _promo_code_out(promo)


async def delete_promo(
    session: AsyncSession,
    owner_id: int,
    promo_id: int,
) -> None:
    result = await session.execute(
        select(PromoCode)
        .join(Hotel, PromoCode.hotel_id == Hotel.id)
        .where(PromoCode.id == promo_id, Hotel.owner_id == owner_id)
    )
    promo = result.scalars().unique().one_or_none()
    if promo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=PROMO_NOT_FOUND,
        )
    try:
        await session.delete(promo)
        await session.commit()
    except IntegrityError as exc:  # pragma: no cover - defensive
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Не удалось удалить промокод",
        ) from exc


async def get_price_quote(
    session: AsyncSession,
    room_type_id: int,
    check_in: date,
    check_out: date,
    rooms_count: int = 1,
    promo_code: str | None = None,
) -> PriceQuoteOut:
    result = await session.execute(
        select(RoomType)
        .options(selectinload(RoomType.seasonal_prices))
        .where(RoomType.id == room_type_id, RoomType.deleted_at.is_(None))
    )
    room = result.scalars().unique().one_or_none()
    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ROOM_NOT_FOUND,
        )
    if check_in >= check_out:
        raise HTTPException(
            status_code=422,
            detail=QUOTE_DATES_ORDER,
        )
    if check_in < today_utc():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=QUOTE_START_PAST,
        )

    promo = await resolve_promo(session, promo_code, room.hotel_id, for_update=False)
    pricing = calculate_pricing(
        room,
        check_in,
        check_out,
        rooms_count,
        room.seasonal_prices,
        promo,
    )
    nights = (check_out - check_in).days
    return PriceQuoteOut(
        room_type_id=room.id,
        check_in=check_in,
        check_out=check_out,
        nights=nights,
        rooms_count=rooms_count,
        base_price_per_night=float(pricing["base_price_per_night"]),
        daily_prices=pricing["daily_prices"],
        base_subtotal=pricing["base_subtotal"],
        subtotal=pricing["subtotal"],
        seasonal_adjustment=pricing["seasonal_adjustment"],
        promo=pricing["promo"],
        discount_amount=pricing["discount_amount"],
        total_price=pricing["total_price"],
    )


__all__ = [
    "create_promo",
    "create_seasonal_price",
    "delete_promo",
    "delete_seasonal_price",
    "get_price_quote",
    "list_promos",
    "list_seasonal_prices",
    "today_utc",
    "update_promo",
    "update_seasonal_price",
]
