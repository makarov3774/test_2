"""Seasonal pricing and promo code engine for StayHub.

This module intentionally has no dependencies on other application services so
that booking/price-quote/owner services can all reuse it without circular
imports.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Iterable

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import PromoCode, RoomType, SeasonalPrice

_CENT = Decimal("0.01")


def _as_decimal(value: Any) -> Decimal:
    """Convert a numeric value to Decimal without binary-float artifacts."""
    if isinstance(value, Decimal):
        return value
    if value is None:
        return Decimal("0")
    if isinstance(value, bool):
        return Decimal(int(value))
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:  # pragma: no cover - defensive
        raise ValueError(f"Некорректное числовое значение: {value!r}") from exc


def money(value: Any) -> Decimal:
    """Round a monetary value to 2 decimal places using ROUND_HALF_UP."""
    return _as_decimal(value).quantize(_CENT, rounding=ROUND_HALF_UP)


def normalize_promo_code(raw: str | None) -> str | None:
    """Normalize a promo code with trim + UPPER; blank values become None."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        raw = str(raw)
    cleaned = raw.strip().upper()
    return cleaned or None


async def resolve_promo(
    session: AsyncSession,
    raw_code: str | None,
    hotel_id: int,
    *,
    for_update: bool = False,
) -> PromoCode | None:
    """Find and validate a promo code for a hotel in the documented order."""
    normalized = normalize_promo_code(raw_code)
    if normalized is None:
        return None

    stmt = select(PromoCode).where(PromoCode.code == normalized)
    is_sqlite = False
    bind = getattr(session, "bind", None)
    if bind is not None and getattr(bind, "dialect", None) is not None:
        is_sqlite = bind.dialect.name == "sqlite"
    if for_update and not is_sqlite:
        stmt = stmt.with_for_update()
    # Relationships on PromoCode/Hotel use lazy="selectin", so the identity map
    # may already hold a stale PromoCode loaded before the row lock. Force the
    # FOR UPDATE result to refresh the instance attributes.
    stmt = stmt.execution_options(populate_existing=True)

    result = await session.execute(stmt)
    promo = result.scalar_one_or_none()

    if promo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Промокод не найден",
        )
    if promo.hotel_id != hotel_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Промокод не действует для этого отеля",
        )
    if not promo.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Промокод неактивен",
        )
    today_utc = datetime.now(UTC).date()
    if today_utc < promo.valid_from:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Промокод ещё не действует",
        )
    if today_utc > promo.valid_until:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Срок действия промокода истёк",
        )
    if promo.max_uses is not None and promo.used_count >= promo.max_uses:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Лимит использований промокода исчерпан",
        )
    return promo


def seasonal_price_for_date(
    seasonal_prices: Iterable[SeasonalPrice],
    day: date,
) -> SeasonalPrice | None:
    """Return the first seasonal period covering ``day`` (start inclusive, end exclusive)."""
    for seasonal_price in seasonal_prices:
        if seasonal_price.start_date <= day < seasonal_price.end_date:
            return seasonal_price
    return None


def build_daily_prices(
    room: RoomType,
    check_in: date,
    check_out: date,
    seasonal_prices: Iterable[SeasonalPrice],
) -> list[dict[str, Any]]:
    """Build the per-night snapshot for ``[check_in, check_out)``.

    Each returned dict has ``date`` as an ISO ``YYYY-MM-DD`` string (ready for
    the JSON/JSONB booking snapshot and accepted by ``DailyPriceOut``), rounded
    ``base_price`` / ``price_per_night`` floats, and nullable
    ``seasonal_price_id`` / ``seasonal_label`` fields.
    """
    periods = list(seasonal_prices)
    base_price = money(room.price_per_night)
    daily_prices: list[dict[str, Any]] = []
    current = check_in
    while current < check_out:
        seasonal = seasonal_price_for_date(periods, current)
        if seasonal is None:
            price = base_price
            seasonal_price_id: int | None = None
            seasonal_label: str | None = None
        else:
            price = money(seasonal.price_per_night)
            seasonal_price_id = seasonal.id
            seasonal_label = seasonal.label
        daily_prices.append(
            {
                "date": current.isoformat(),
                "base_price": float(base_price),
                "price_per_night": float(price),
                "seasonal_price_id": seasonal_price_id,
                "seasonal_label": seasonal_label,
            }
        )
        current += timedelta(days=1)
    return daily_prices


def calculate_pricing(
    room: RoomType,
    check_in: date,
    check_out: date,
    rooms_count: int,
    seasonal_prices: Iterable[SeasonalPrice],
    promo: PromoCode | None,
) -> dict[str, Any]:
    """Calculate nightly, subtotal, discount and total prices for a stay."""
    rooms_count = int(rooms_count)
    base_price = money(room.price_per_night)
    daily_prices = build_daily_prices(room, check_in, check_out, seasonal_prices)
    nights = len(daily_prices)

    base_subtotal = money(base_price * nights * rooms_count)
    nightly_total = sum(
        (_as_decimal(item["price_per_night"]) for item in daily_prices),
        Decimal("0"),
    )
    subtotal = money(nightly_total * rooms_count)
    seasonal_adjustment = money(subtotal - base_subtotal)

    discount_amount = Decimal("0.00")
    promo_payload: dict[str, Any] | None = None
    if promo is not None:
        discount_type_raw = promo.discount_type
        discount_type = (
            discount_type_raw.value
            if hasattr(discount_type_raw, "value")
            else str(discount_type_raw)
        )
        discount_value = money(promo.discount_value)
        if discount_type == "percent":
            discount_amount = money(subtotal * discount_value / Decimal("100"))
        elif discount_type == "fixed":
            discount_amount = min(discount_value, subtotal)
        discount_amount = max(Decimal("0.00"), min(discount_amount, subtotal))
        discount_amount = money(discount_amount)
        promo_payload = {
            "code": promo.code,
            "discount_type": discount_type,
            "discount_value": float(discount_value),
            "discount_amount": float(discount_amount),
        }

    total_price = money(max(Decimal("0.00"), subtotal - discount_amount))
    return {
        "daily_prices": daily_prices,
        "base_price_per_night": float(base_price),
        "base_subtotal": float(base_subtotal),
        "subtotal": float(subtotal),
        "seasonal_adjustment": float(seasonal_adjustment),
        "promo": promo_payload,
        "discount_amount": float(discount_amount),
        "total_price": float(total_price),
    }


def quote_room_price(
    room: RoomType,
    check_in: date,
    check_out: date,
    rooms_count: int,
    seasonal_prices: Iterable[SeasonalPrice],
    promo: PromoCode | None,
) -> dict[str, Any]:
    """Thin wrapper around :func:`calculate_pricing` used by price quotes."""
    return calculate_pricing(
        room,
        check_in,
        check_out,
        rooms_count,
        seasonal_prices,
        promo,
    )
