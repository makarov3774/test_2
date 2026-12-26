"""Unit tests for ``app.services.pricing_service``.

Covers promo code normalization and resolution (including error precedence and
inclusive UTC date boundaries), seasonal price lookup, daily price breakdown,
ROUND_HALF_UP rounding and percent/fixed discounts.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PromoCode, RoomType, SeasonalPrice
from app.services.pricing_service import (
    build_daily_prices,
    calculate_pricing,
    normalize_promo_code,
    resolve_promo,
    seasonal_price_for_date,
)

PRICING_KEYS = {
    "daily_prices",
    "base_price_per_night",
    "base_subtotal",
    "subtotal",
    "seasonal_adjustment",
    "promo",
    "discount_amount",
    "total_price",
}

DAILY_PRICE_KEYS = {
    "date",
    "base_price",
    "price_per_night",
    "seasonal_price_id",
    "seasonal_label",
}


def utc_today() -> date:
    return datetime.now(UTC).date()


def make_room(
    price_per_night: Decimal | str | float = Decimal("5000.00"),
    *,
    room_id: int = 1,
) -> RoomType:
    """Build an in-memory RoomType without touching the database."""
    return RoomType(
        id=room_id,
        hotel_id=1,
        name="Стандарт",
        description="",
        capacity=2,
        beds="1 двуспальная кровать",
        size_m2=Decimal("20.0"),
        price_per_night=Decimal(str(price_per_night)),
        total_units=5,
    )


def make_seasonal(
    *,
    start_date: date,
    end_date: date,
    price_per_night: Decimal | str | float,
    label: str | None = "Сезон",
    seasonal_id: int = 1,
) -> SimpleNamespace:
    """Lightweight seasonal period object for pure pricing tests."""
    return SimpleNamespace(
        id=seasonal_id,
        room_type_id=1,
        start_date=start_date,
        end_date=end_date,
        price_per_night=Decimal(str(price_per_night)),
        label=label,
    )


def make_promo_obj(
    *,
    code: str = "SAVE10",
    discount_type: str = "percent",
    discount_value: Decimal | str | float = Decimal("10.00"),
    promo_id: int = 1,
    hotel_id: int = 1,
) -> PromoCode:
    """Build an in-memory PromoCode without touching the database."""
    today = utc_today()
    return PromoCode(
        id=promo_id,
        hotel_id=hotel_id,
        code=code,
        discount_type=discount_type,
        discount_value=Decimal(str(discount_value)),
        valid_from=today - timedelta(days=1),
        valid_until=today + timedelta(days=1),
        max_uses=None,
        used_count=0,
        is_active=True,
    )


async def add_promo(
    session: AsyncSession,
    *,
    hotel_id: int,
    code: str = "PROMO10",
    discount_type: str = "percent",
    discount_value: Decimal = Decimal("10.00"),
    valid_from: date | None = None,
    valid_until: date | None = None,
    max_uses: int | None = None,
    used_count: int = 0,
    is_active: bool = True,
) -> PromoCode:
    today = utc_today()
    promo = PromoCode(
        hotel_id=hotel_id,
        code=code,
        discount_type=discount_type,
        discount_value=discount_value,
        valid_from=valid_from if valid_from is not None else today - timedelta(days=1),
        valid_until=valid_until if valid_until is not None else today + timedelta(days=1),
        max_uses=max_uses,
        used_count=used_count,
        is_active=is_active,
    )
    session.add(promo)
    await session.commit()
    await session.refresh(promo)
    return promo


async def assert_promo_http_error(
    session: AsyncSession,
    raw_code: str | None,
    hotel_id: int,
    *,
    status_code: int,
    detail: str,
) -> None:
    with pytest.raises(HTTPException) as exc_info:
        await resolve_promo(session, raw_code, hotel_id)
    assert exc_info.value.status_code == status_code
    assert exc_info.value.detail == detail


def money(value: Any) -> float:
    return float(value)


def assert_daily_price_shape(day: dict[str, Any]) -> None:
    assert set(day.keys()) == DAILY_PRICE_KEYS
    assert isinstance(day["base_price"], float)
    assert isinstance(day["price_per_night"], float)


def assert_pricing_shape(result: dict[str, Any]) -> None:
    assert set(result.keys()) == PRICING_KEYS


# ---------------------------------------------------------------------------
# normalize_promo_code
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, None),
        ("", None),
        ("   ", None),
        ("\t\n", None),
        ("summer10", "SUMMER10"),
        ("  Summer-10  ", "SUMMER-10"),
        ("NEW_YEAR_2027", "NEW_YEAR_2027"),
        ("  mixed Case  ", "MIXED CASE"),
    ],
)
def test_normalize_promo_code(raw: str | None, expected: str | None) -> None:
    assert normalize_promo_code(raw) == expected


# ---------------------------------------------------------------------------
# seasonal_price_for_date
# ---------------------------------------------------------------------------


def test_seasonal_price_for_date_start_inclusive_end_exclusive() -> None:
    period = make_seasonal(
        start_date=date(2026, 6, 1),
        end_date=date(2026, 6, 5),
        price_per_night="9000.00",
        label="Лето",
        seasonal_id=7,
    )
    periods = [period]

    assert seasonal_price_for_date(periods, date(2026, 5, 31)) is None
    assert seasonal_price_for_date(periods, date(2026, 6, 1)) is period
    assert seasonal_price_for_date(periods, date(2026, 6, 4)) is period
    assert seasonal_price_for_date(periods, date(2026, 6, 5)) is None
    assert seasonal_price_for_date(periods, date(2026, 6, 6)) is None
    assert seasonal_price_for_date([], date(2026, 6, 1)) is None


def test_seasonal_price_for_date_returns_first_matching_period() -> None:
    first = make_seasonal(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 5),
        price_per_night="100.00",
        seasonal_id=1,
    )
    second = make_seasonal(
        start_date=date(2026, 1, 3),
        end_date=date(2026, 1, 10),
        price_per_night="200.00",
        seasonal_id=2,
    )

    assert seasonal_price_for_date([first, second], date(2026, 1, 3)) is first
    assert seasonal_price_for_date([first, second], date(2026, 1, 5)) is second
    # "Первый период" means first in iteration order.
    assert seasonal_price_for_date([second, first], date(2026, 1, 3)) is second


# ---------------------------------------------------------------------------
# build_daily_prices
# ---------------------------------------------------------------------------


def test_build_daily_prices_all_base_nights() -> None:
    room = make_room("5000.00")

    prices = build_daily_prices(
        room,
        date(2026, 1, 10),
        date(2026, 1, 13),
        [],
    )

    assert prices == [
        {
            "date": "2026-01-10",
            "base_price": 5000.0,
            "price_per_night": 5000.0,
            "seasonal_price_id": None,
            "seasonal_label": None,
        },
        {
            "date": "2026-01-11",
            "base_price": 5000.0,
            "price_per_night": 5000.0,
            "seasonal_price_id": None,
            "seasonal_label": None,
        },
        {
            "date": "2026-01-12",
            "base_price": 5000.0,
            "price_per_night": 5000.0,
            "seasonal_price_id": None,
            "seasonal_label": None,
        },
    ]
    for day in prices:
        assert_daily_price_shape(day)


def test_build_daily_prices_seasonal_boundaries() -> None:
    room = make_room("5000.00")
    period = make_seasonal(
        start_date=date(2026, 3, 1),
        end_date=date(2026, 3, 2),
        price_per_night="7500.55",
        label="Пик",
        seasonal_id=11,
    )

    prices = build_daily_prices(
        room,
        date(2026, 2, 28),
        date(2026, 3, 4),
        [period],
    )

    assert [day["date"] for day in prices] == [
        "2026-02-28",
        "2026-03-01",
        "2026-03-02",
        "2026-03-03",
    ]

    # Before the period (base).
    assert prices[0]["base_price"] == 5000.0
    assert prices[0]["price_per_night"] == 5000.0
    assert prices[0]["seasonal_price_id"] is None
    assert prices[0]["seasonal_label"] is None

    # start_date is inclusive.
    assert prices[1]["base_price"] == 5000.0
    assert prices[1]["price_per_night"] == 7500.55
    assert prices[1]["seasonal_price_id"] == 11
    assert prices[1]["seasonal_label"] == "Пик"

    # end_date is exclusive (the night of March 2 is base again).
    assert prices[2]["base_price"] == 5000.0
    assert prices[2]["price_per_night"] == 5000.0
    assert prices[2]["seasonal_price_id"] is None
    assert prices[2]["seasonal_label"] is None

    # After the period.
    assert prices[3]["base_price"] == 5000.0
    assert prices[3]["price_per_night"] == 5000.0
    assert prices[3]["seasonal_price_id"] is None
    assert prices[3]["seasonal_label"] is None

    for day in prices:
        assert_daily_price_shape(day)


def test_build_daily_prices_seasonal_covers_whole_stay() -> None:
    room = make_room("5000.00")
    period = make_seasonal(
        start_date=date(2026, 3, 1),
        end_date=date(2026, 3, 3),
        price_per_night="8100.00",
        label=None,
        seasonal_id=12,
    )

    prices = build_daily_prices(
        room,
        date(2026, 3, 1),
        date(2026, 3, 3),
        [period],
    )

    assert [day["date"] for day in prices] == ["2026-03-01", "2026-03-02"]
    for day in prices:
        assert_daily_price_shape(day)
        assert day["base_price"] == 5000.0
        assert day["price_per_night"] == 8100.0
        assert day["seasonal_price_id"] == 12
        assert day["seasonal_label"] is None


def test_build_daily_prices_multiple_periods_with_gap_crossing_year() -> None:
    room = make_room("5000.00")
    new_year = make_seasonal(
        start_date=date(2026, 12, 31),
        end_date=date(2027, 1, 2),
        price_per_night="8000.00",
        label="Новый год",
        seasonal_id=21,
    )
    winter = make_seasonal(
        start_date=date(2027, 1, 3),
        end_date=date(2027, 1, 5),
        price_per_night="9000.00",
        label="Зимний сезон",
        seasonal_id=22,
    )

    prices = build_daily_prices(
        room,
        date(2026, 12, 30),
        date(2027, 1, 5),
        [new_year, winter],
    )

    by_date = {day["date"]: day for day in prices}
    assert list(by_date.keys()) == [
        "2026-12-30",
        "2026-12-31",
        "2027-01-01",
        "2027-01-02",
        "2027-01-03",
        "2027-01-04",
    ]

    assert by_date["2026-12-30"]["price_per_night"] == 5000.0
    assert by_date["2026-12-30"]["seasonal_price_id"] is None

    assert by_date["2026-12-31"]["price_per_night"] == 8000.0
    assert by_date["2026-12-31"]["seasonal_price_id"] == 21
    assert by_date["2026-12-31"]["seasonal_label"] == "Новый год"

    assert by_date["2027-01-01"]["price_per_night"] == 8000.0
    assert by_date["2027-01-01"]["seasonal_price_id"] == 21

    # Gap between the two periods.
    assert by_date["2027-01-02"]["price_per_night"] == 5000.0
    assert by_date["2027-01-02"]["seasonal_price_id"] is None
    assert by_date["2027-01-02"]["seasonal_label"] is None

    for day_str in ("2027-01-03", "2027-01-04"):
        day = by_date[day_str]
        assert day["price_per_night"] == 9000.0
        assert day["seasonal_price_id"] == 22
        assert day["seasonal_label"] == "Зимний сезон"

    for day in prices:
        assert_daily_price_shape(day)


def test_build_daily_prices_rounds_half_up_to_two_decimals() -> None:
    room = make_room("100.005")
    period = make_seasonal(
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 2),
        price_per_night="150.555",
        label="Сезон",
        seasonal_id=31,
    )

    prices = build_daily_prices(
        room,
        date(2026, 1, 1),
        date(2026, 1, 3),
        [period],
    )

    assert len(prices) == 2
    for day in prices:
        assert_daily_price_shape(day)
        # 100.005 -> 100.01 (ROUND_HALF_UP, not banker's rounding).
        assert day["base_price"] == 100.01

    # 150.555 -> 150.56 (ROUND_HALF_UP).
    assert prices[0]["price_per_night"] == 150.56
    assert prices[0]["seasonal_price_id"] == 31

    assert prices[1]["price_per_night"] == 100.01
    assert prices[1]["seasonal_price_id"] is None


# ---------------------------------------------------------------------------
# calculate_pricing
# ---------------------------------------------------------------------------


def test_calculate_pricing_all_base_nights_without_promo() -> None:
    room = make_room("5000.00")

    result = calculate_pricing(
        room,
        date(2026, 1, 10),
        date(2026, 1, 13),
        1,
        [],
        None,
    )

    assert_pricing_shape(result)
    assert [day["date"] for day in result["daily_prices"]] == [
        "2026-01-10",
        "2026-01-11",
        "2026-01-12",
    ]
    assert all(day["price_per_night"] == 5000.0 for day in result["daily_prices"])
    assert money(result["base_price_per_night"]) == pytest.approx(5000.0)
    assert money(result["base_subtotal"]) == pytest.approx(15000.0)
    assert money(result["subtotal"]) == pytest.approx(15000.0)
    assert money(result["seasonal_adjustment"]) == pytest.approx(0.0)
    assert result["promo"] is None
    assert money(result["discount_amount"]) == pytest.approx(0.0)
    assert money(result["total_price"]) == pytest.approx(15000.0)


def test_calculate_pricing_rooms_count_and_seasonal_adjustment() -> None:
    room = make_room("5000.00")
    period = make_seasonal(
        start_date=date(2026, 3, 2),
        end_date=date(2026, 3, 3),
        price_per_night="7000.00",
        label="Высокий сезон",
        seasonal_id=5,
    )

    result = calculate_pricing(
        room,
        date(2026, 3, 1),
        date(2026, 3, 4),
        2,
        [period],
        None,
    )

    assert_pricing_shape(result)
    daily = result["daily_prices"]
    assert [day["date"] for day in daily] == ["2026-03-01", "2026-03-02", "2026-03-03"]
    # daily_prices are per room/night and do not depend on rooms_count.
    assert [day["price_per_night"] for day in daily] == [5000.0, 7000.0, 5000.0]
    assert [day["seasonal_price_id"] for day in daily] == [None, 5, None]

    # (5000 + 7000 + 5000) * 2 rooms = 34000.
    assert money(result["subtotal"]) == pytest.approx(34000.0)
    assert money(result["base_subtotal"]) == pytest.approx(30000.0)
    assert money(result["seasonal_adjustment"]) == pytest.approx(4000.0)
    assert money(result["discount_amount"]) == pytest.approx(0.0)
    assert money(result["total_price"]) == pytest.approx(34000.0)


def test_calculate_pricing_rounds_each_night_before_summing() -> None:
    room = make_room("100.00")
    period = make_seasonal(
        start_date=date(2026, 1, 2),
        end_date=date(2026, 1, 3),
        price_per_night="150.555",
        label="Сезон",
        seasonal_id=3,
    )

    result = calculate_pricing(
        room,
        date(2026, 1, 1),
        date(2026, 1, 3),
        2,
        [period],
        None,
    )

    assert_pricing_shape(result)
    daily = result["daily_prices"]
    assert daily[0]["price_per_night"] == 100.0
    # Night price is rounded to 150.56 before summing.
    assert daily[1]["price_per_night"] == 150.56

    # (100.00 + 150.56) * 2 = 501.12 (raw sum would give 501.11).
    assert money(result["subtotal"]) == pytest.approx(501.12)
    assert money(result["base_subtotal"]) == pytest.approx(400.0)
    assert money(result["seasonal_adjustment"]) == pytest.approx(101.12)
    assert money(result["total_price"]) == pytest.approx(501.12)


def test_calculate_pricing_negative_seasonal_adjustment() -> None:
    room = make_room("6000.00")
    period = make_seasonal(
        start_date=date(2026, 4, 2),
        end_date=date(2026, 4, 3),
        price_per_night="4500.50",
        label="Низкий сезон",
        seasonal_id=6,
    )

    result = calculate_pricing(
        room,
        date(2026, 4, 1),
        date(2026, 4, 3),
        1,
        [period],
        None,
    )

    assert_pricing_shape(result)
    assert money(result["subtotal"]) == pytest.approx(10500.50)
    assert money(result["base_subtotal"]) == pytest.approx(12000.0)
    assert money(result["seasonal_adjustment"]) == pytest.approx(-1499.50)
    assert money(result["total_price"]) == pytest.approx(10500.50)


def test_calculate_pricing_percent_promo() -> None:
    room = make_room("5000.00")
    period = make_seasonal(
        start_date=date(2026, 1, 2),
        end_date=date(2026, 1, 3),
        price_per_night="6000.00",
        seasonal_id=9,
    )
    promo = make_promo_obj(
        code="SUMMER15",
        discount_type="percent",
        discount_value=Decimal("15.00"),
        promo_id=41,
    )

    result = calculate_pricing(
        room,
        date(2026, 1, 1),
        date(2026, 1, 3),
        1,
        [period],
        promo,
    )

    assert_pricing_shape(result)
    # (5000 + 6000) = 11000; 15% = 1650.
    assert money(result["subtotal"]) == pytest.approx(11000.0)
    assert money(result["discount_amount"]) == pytest.approx(1650.0)
    assert money(result["total_price"]) == pytest.approx(9350.0)

    promo_summary = result["promo"]
    assert promo_summary is not None
    assert set(promo_summary.keys()) == {
        "code",
        "discount_type",
        "discount_value",
        "discount_amount",
    }
    assert promo_summary["code"] == "SUMMER15"
    assert promo_summary["discount_type"] == "percent"
    assert money(promo_summary["discount_value"]) == pytest.approx(15.0)
    assert money(promo_summary["discount_amount"]) == pytest.approx(1650.0)


def test_calculate_pricing_percent_promo_rounds_half_up() -> None:
    room = make_room("100.05")
    promo = make_promo_obj(
        code="TEN",
        discount_type="percent",
        discount_value=Decimal("10.00"),
    )

    result = calculate_pricing(
        room,
        date(2026, 1, 1),
        date(2026, 1, 2),
        1,
        [],
        promo,
    )

    assert_pricing_shape(result)
    assert money(result["subtotal"]) == pytest.approx(100.05)
    # 100.05 * 10 / 100 = 10.005 -> 10.01 (ROUND_HALF_UP).
    assert money(result["discount_amount"]) == pytest.approx(10.01)
    assert money(result["total_price"]) == pytest.approx(90.04)
    assert money(result["promo"]["discount_amount"]) == pytest.approx(10.01)


def test_calculate_pricing_percent_promo_100_percent_yields_zero_total() -> None:
    room = make_room("2500.00")
    promo = make_promo_obj(
        code="FREE100",
        discount_type="percent",
        discount_value=Decimal("100.00"),
    )

    result = calculate_pricing(
        room,
        date(2026, 1, 1),
        date(2026, 1, 3),
        1,
        [],
        promo,
    )

    assert_pricing_shape(result)
    assert money(result["subtotal"]) == pytest.approx(5000.0)
    assert money(result["discount_amount"]) == pytest.approx(5000.0)
    assert money(result["total_price"]) == pytest.approx(0.0)


def test_calculate_pricing_fixed_promo() -> None:
    room = make_room("5000.00")
    promo = make_promo_obj(
        code="FIX1500",
        discount_type="fixed",
        discount_value=Decimal("1500.50"),
        promo_id=42,
    )

    result = calculate_pricing(
        room,
        date(2026, 1, 1),
        date(2026, 1, 3),
        1,
        [],
        promo,
    )

    assert_pricing_shape(result)
    assert money(result["subtotal"]) == pytest.approx(10000.0)
    assert money(result["discount_amount"]) == pytest.approx(1500.50)
    assert money(result["total_price"]) == pytest.approx(8499.50)

    promo_summary = result["promo"]
    assert promo_summary is not None
    assert promo_summary["code"] == "FIX1500"
    assert promo_summary["discount_type"] == "fixed"
    assert money(promo_summary["discount_value"]) == pytest.approx(1500.50)
    assert money(promo_summary["discount_amount"]) == pytest.approx(1500.50)


def test_calculate_pricing_fixed_promo_rounds_value_half_up() -> None:
    room = make_room("100.00")
    promo = make_promo_obj(
        code="FIXSMALL",
        discount_type="fixed",
        discount_value=Decimal("15.555"),
    )

    result = calculate_pricing(
        room,
        date(2026, 1, 1),
        date(2026, 1, 2),
        1,
        [],
        promo,
    )

    assert_pricing_shape(result)
    # 15.555 -> 15.56 (ROUND_HALF_UP).
    assert money(result["discount_amount"]) == pytest.approx(15.56)
    assert money(result["total_price"]) == pytest.approx(84.44)


def test_calculate_pricing_fixed_promo_is_capped_by_subtotal() -> None:
    room = make_room("5000.00")
    promo = make_promo_obj(
        code="BIGFIX",
        discount_type="fixed",
        discount_value=Decimal("25000.00"),
        promo_id=43,
    )

    result = calculate_pricing(
        room,
        date(2026, 1, 1),
        date(2026, 1, 3),
        1,
        [],
        promo,
    )

    assert_pricing_shape(result)
    assert money(result["subtotal"]) == pytest.approx(10000.0)
    # Discount is capped at subtotal and the total never goes negative.
    assert money(result["discount_amount"]) == pytest.approx(10000.0)
    assert money(result["discount_amount"]) <= money(result["subtotal"])
    assert money(result["total_price"]) == pytest.approx(0.0)
    assert result["promo"] is not None
    assert money(result["promo"]["discount_amount"]) == pytest.approx(10000.0)


# ---------------------------------------------------------------------------
# ORM integration for SeasonalPrice
# ---------------------------------------------------------------------------


async def test_seasonal_price_orm_round_trip_and_usage_in_pricing(
    db_session: AsyncSession,
    make_hotel,
    make_room_type,
) -> None:
    hotel = await make_hotel(name="Отель с сезоном")
    room = await make_room_type(hotel, price_per_night=Decimal("5000.00"))

    period = SeasonalPrice(
        room_type_id=room.id,
        start_date=date(2026, 7, 1),
        end_date=date(2026, 7, 3),
        price_per_night=Decimal("7800.50"),
        label="Июль",
    )
    db_session.add(period)
    await db_session.commit()
    await db_session.refresh(period)

    assert period.id is not None

    seasonal_prices = [period]
    assert seasonal_price_for_date(seasonal_prices, date(2026, 7, 1)) is period
    assert seasonal_price_for_date(seasonal_prices, date(2026, 7, 3)) is None

    daily = build_daily_prices(
        room,
        date(2026, 6, 30),
        date(2026, 7, 4),
        seasonal_prices,
    )

    assert [day["date"] for day in daily] == [
        "2026-06-30",
        "2026-07-01",
        "2026-07-02",
        "2026-07-03",
    ]
    for day in daily:
        assert_daily_price_shape(day)

    assert daily[0]["base_price"] == 5000.0
    assert daily[0]["price_per_night"] == 5000.0
    assert daily[0]["seasonal_price_id"] is None

    for day in (daily[1], daily[2]):
        assert day["base_price"] == 5000.0
        assert day["price_per_night"] == 7800.5
        assert day["seasonal_price_id"] == period.id
        assert day["seasonal_label"] == "Июль"

    assert daily[3]["price_per_night"] == 5000.0
    assert daily[3]["seasonal_price_id"] is None
    assert daily[3]["seasonal_label"] is None


# ---------------------------------------------------------------------------
# resolve_promo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("raw_code", [None, "", "   ", "\t\n"])
async def test_resolve_promo_blank_returns_none(
    db_session: AsyncSession,
    raw_code: str | None,
) -> None:
    assert await resolve_promo(db_session, raw_code, hotel_id=1) is None
    assert await resolve_promo(db_session, raw_code, hotel_id=1, for_update=True) is None


async def test_resolve_promo_unknown_code_404(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()

    await assert_promo_http_error(
        db_session,
        "UNKNOWN",
        hotel.id,
        status_code=404,
        detail="Промокод не найден",
    )


async def test_resolve_promo_valid_and_normalizes_input(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()
    promo = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="SUMMER10",
        discount_type="percent",
        discount_value=Decimal("10.00"),
    )

    resolved = await resolve_promo(db_session, "  summer10  ", hotel.id)
    assert isinstance(resolved, PromoCode)
    assert resolved.id == promo.id
    assert resolved.code == "SUMMER10"
    assert resolved.used_count == 0

    # for_update=True must work too (on SQLite it is a no-op lock).
    resolved_locked = await resolve_promo(db_session, "SUMMER10", hotel.id, for_update=True)
    assert resolved_locked is not None
    assert resolved_locked.id == promo.id


async def test_resolve_promo_valid_from_today_is_inclusive(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()
    today = utc_today()
    promo = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="STARTTODAY",
        valid_from=today,
        valid_until=today + timedelta(days=5),
    )

    resolved = await resolve_promo(db_session, "starttoday", hotel.id)
    assert resolved is not None
    assert resolved.id == promo.id


async def test_resolve_promo_valid_until_today_is_inclusive(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()
    today = utc_today()
    promo = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="ENDTODAY",
        valid_from=today - timedelta(days=5),
        valid_until=today,
    )

    resolved = await resolve_promo(db_session, "endtoday", hotel.id)
    assert resolved is not None
    assert resolved.id == promo.id


async def test_resolve_promo_single_day_window_today_is_inclusive(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()
    today = utc_today()
    promo = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="ONEDAY",
        valid_from=today,
        valid_until=today,
    )

    resolved = await resolve_promo(db_session, "ONEDAY", hotel.id)
    assert resolved is not None
    assert resolved.id == promo.id


async def test_resolve_promo_foreign_hotel_400(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel_a = await make_hotel(name="Отель A")
    hotel_b = await make_hotel(name="Отель B")
    await add_promo(db_session, hotel_id=hotel_a.id, code="HOTELA10")

    await assert_promo_http_error(
        db_session,
        "HOTELA10",
        hotel_b.id,
        status_code=400,
        detail="Промокод не действует для этого отеля",
    )


async def test_resolve_promo_inactive_400(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()
    today = utc_today()
    await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="INACTIVE",
        valid_from=today - timedelta(days=1),
        valid_until=today + timedelta(days=1),
        is_active=False,
    )

    await assert_promo_http_error(
        db_session,
        "INACTIVE",
        hotel.id,
        status_code=400,
        detail="Промокод неактивен",
    )


async def test_resolve_promo_before_valid_from_400(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()
    today = utc_today()
    await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="FUTURE",
        valid_from=today + timedelta(days=1),
        valid_until=today + timedelta(days=10),
    )

    await assert_promo_http_error(
        db_session,
        "FUTURE",
        hotel.id,
        status_code=400,
        detail="Промокод ещё не действует",
    )


async def test_resolve_promo_after_valid_until_400(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()
    today = utc_today()
    await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="EXPIRED",
        valid_from=today - timedelta(days=10),
        valid_until=today - timedelta(days=1),
    )

    await assert_promo_http_error(
        db_session,
        "EXPIRED",
        hotel.id,
        status_code=400,
        detail="Срок действия промокода истёк",
    )


async def test_resolve_promo_limit_reached_409(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()
    today = utc_today()
    await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="USEDUP",
        valid_from=today - timedelta(days=1),
        valid_until=today + timedelta(days=1),
        max_uses=2,
        used_count=2,
    )

    await assert_promo_http_error(
        db_session,
        "USEDUP",
        hotel.id,
        status_code=409,
        detail="Лимит использований промокода исчерпан",
    )


async def test_resolve_promo_limit_not_reached_returns_promo(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()
    today = utc_today()
    promo = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="USEDONCE",
        valid_from=today - timedelta(days=1),
        valid_until=today + timedelta(days=1),
        max_uses=2,
        used_count=1,
    )

    resolved = await resolve_promo(db_session, "USEDONCE", hotel.id)
    assert resolved is not None
    assert resolved.id == promo.id


async def test_resolve_promo_without_max_uses_ignores_used_count(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel = await make_hotel()
    today = utc_today()
    promo = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="UNLIMITED",
        valid_from=today - timedelta(days=1),
        valid_until=today + timedelta(days=1),
        max_uses=None,
        used_count=100,
    )

    resolved = await resolve_promo(db_session, "UNLIMITED", hotel.id)
    assert resolved is not None
    assert resolved.id == promo.id


async def test_resolve_promo_error_precedence(
    db_session: AsyncSession,
    make_hotel,
) -> None:
    hotel_a = await make_hotel(name="Отель A")
    hotel_b = await make_hotel(name="Отель B")
    today = utc_today()

    # 404 has the highest priority even for a foreign hotel.
    await assert_promo_http_error(
        db_session,
        "MISSING",
        hotel_b.id,
        status_code=404,
        detail="Промокод не найден",
    )

    # Belongs to hotel A, inactive, future and exhausted at the same time.
    await add_promo(
        db_session,
        hotel_id=hotel_a.id,
        code="ALLBAD",
        valid_from=today + timedelta(days=1),
        valid_until=today + timedelta(days=5),
        max_uses=1,
        used_count=1,
        is_active=False,
    )

    # Foreign hotel check comes before is_active and all other checks.
    await assert_promo_http_error(
        db_session,
        "ALLBAD",
        hotel_b.id,
        status_code=400,
        detail="Промокод не действует для этого отеля",
    )

    # For the owning hotel, is_active comes before date and limit checks.
    await assert_promo_http_error(
        db_session,
        "ALLBAD",
        hotel_a.id,
        status_code=400,
        detail="Промокод неактивен",
    )

    # Active but future and exhausted -> date check comes before max_uses.
    await add_promo(
        db_session,
        hotel_id=hotel_a.id,
        code="FUTUREUSED",
        valid_from=today + timedelta(days=1),
        valid_until=today + timedelta(days=5),
        max_uses=1,
        used_count=1,
    )
    await assert_promo_http_error(
        db_session,
        "FUTUREUSED",
        hotel_a.id,
        status_code=400,
        detail="Промокод ещё не действует",
    )

    # Active, expired and exhausted -> expiry check comes before max_uses.
    await add_promo(
        db_session,
        hotel_id=hotel_a.id,
        code="EXPIREDUSED",
        valid_from=today - timedelta(days=5),
        valid_until=today - timedelta(days=1),
        max_uses=1,
        used_count=1,
    )
    await assert_promo_http_error(
        db_session,
        "EXPIREDUSED",
        hotel_a.id,
        status_code=400,
        detail="Срок действия промокода истёк",
    )

    # All validity checks pass, only the usage limit is exceeded -> 409.
    await add_promo(
        db_session,
        hotel_id=hotel_a.id,
        code="EXHAUSTED",
        valid_from=today - timedelta(days=1),
        valid_until=today + timedelta(days=1),
        max_uses=1,
        used_count=1,
    )
    await assert_promo_http_error(
        db_session,
        "EXHAUSTED",
        hotel_a.id,
        status_code=409,
        detail="Лимит использований промокода исчерпан",
    )
