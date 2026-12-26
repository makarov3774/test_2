"""Tests for seasonal pricing and promo codes in booking creation/cancellation."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Booking, PromoCode, SeasonalPrice


def _day(offset: int) -> date:
    return datetime.now(UTC).date() + timedelta(days=offset)


async def _add_seasonal(
    db_session: AsyncSession,
    *,
    room_type_id: int,
    start_date: date,
    end_date: date,
    price_per_night: str,
    label: str | None = None,
) -> SeasonalPrice:
    period = SeasonalPrice(
        room_type_id=room_type_id,
        start_date=start_date,
        end_date=end_date,
        price_per_night=Decimal(price_per_night),
        label=label,
    )
    db_session.add(period)
    await db_session.commit()
    await db_session.refresh(period)
    return period


async def _add_promo(
    db_session: AsyncSession,
    *,
    hotel_id: int,
    code: str = "SUMMER15",
    discount_type: str = "percent",
    discount_value: str = "15.00",
    valid_from: date | None = None,
    valid_until: date | None = None,
    max_uses: int | None = None,
    used_count: int = 0,
    is_active: bool = True,
) -> PromoCode:
    promo = PromoCode(
        hotel_id=hotel_id,
        code=code,
        discount_type=discount_type,
        discount_value=Decimal(discount_value),
        valid_from=valid_from or _day(-1),
        valid_until=valid_until or _day(30),
        max_uses=max_uses,
        used_count=used_count,
        is_active=is_active,
    )
    db_session.add(promo)
    await db_session.commit()
    await db_session.refresh(promo)
    return promo


async def _used_count(session_factory, promo_id: int) -> int:
    async with session_factory() as session:
        value = await session.scalar(
            select(PromoCode.used_count).where(PromoCode.id == promo_id)
        )
        assert value is not None
        return int(value)


async def _booking_payload(
    room_type_id: int,
    check_in: date,
    check_out: date,
    *,
    guests: int = 1,
    rooms_count: int = 1,
    promo_code: str | None = None,
) -> dict:
    payload: dict = {
        "room_type_id": room_type_id,
        "check_in": check_in.isoformat(),
        "check_out": check_out.isoformat(),
        "guests": guests,
        "rooms_count": rooms_count,
    }
    if promo_code is not None:
        payload["promo_code"] = promo_code
    return payload


async def test_booking_with_seasonal_prices_multiple_nights_and_rooms(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    room = await make_room_type(
        hotel,
        capacity=2,
        total_units=10,
        price_per_night=Decimal("5000.00"),
    )
    check_in = _day(10)
    check_out = _day(13)  # nights: day10, day11, day12
    high = await _add_seasonal(
        db_session,
        room_type_id=room.id,
        start_date=_day(10),
        end_date=_day(12),
        price_per_night="6000.00",
        label="Высокий сезон",
    )
    low = await _add_seasonal(
        db_session,
        room_type_id=room.id,
        start_date=_day(12),
        end_date=_day(14),
        price_per_night="4000.00",
        label="Низкий сезон",
    )

    response = await client.post(
        "/api/v1/bookings",
        headers=auth_headers(guest),
        json=await _booking_payload(
            room.id, check_in, check_out, guests=4, rooms_count=2
        ),
    )
    assert response.status_code == 201, response.text
    data = response.json()

    assert data["nights"] == 3
    assert data["rooms_count"] == 2
    assert data["base_subtotal"] == 30000.0
    assert data["subtotal"] == 32000.0
    assert data["discount_amount"] == 0.0
    assert data["total_price"] == 32000.0
    assert data["promo_code"] is None
    # round(32000 / (3 * 2), 2) = 5333.33
    assert data["price_per_night"] == 5333.33
    assert data["daily_prices"] == [
        {
            "date": check_in.isoformat(),
            "base_price": 5000.0,
            "price_per_night": 6000.0,
            "seasonal_price_id": high.id,
            "seasonal_label": "Высокий сезон",
        },
        {
            "date": (check_in + timedelta(days=1)).isoformat(),
            "base_price": 5000.0,
            "price_per_night": 6000.0,
            "seasonal_price_id": high.id,
            "seasonal_label": "Высокий сезон",
        },
        {
            "date": (check_in + timedelta(days=2)).isoformat(),
            "base_price": 5000.0,
            "price_per_night": 4000.0,
            "seasonal_price_id": low.id,
            "seasonal_label": "Низкий сезон",
        },
    ]

    # Stored snapshot matches response.
    booking = await db_session.scalar(select(Booking))
    assert booking is not None
    assert booking.base_subtotal == Decimal("30000.00")
    assert booking.subtotal == Decimal("32000.00")
    assert booking.discount_amount == Decimal("0.00")
    assert booking.total_price == Decimal("32000.00")
    assert booking.price_per_night == Decimal("5333.33")
    assert booking.daily_prices == data["daily_prices"]


async def test_booking_without_seasonal_prices_matches_base_tariff(
    client,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    room = await make_room_type(hotel, total_units=5, price_per_night=Decimal("5000.50"))
    check_in = _day(5)
    check_out = _day(8)

    response = await client.post(
        "/api/v1/bookings",
        headers=auth_headers(guest),
        json=await _booking_payload(room.id, check_in, check_out, rooms_count=2),
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["base_subtotal"] == 30003.0
    assert data["subtotal"] == 30003.0
    assert data["discount_amount"] == 0.0
    assert data["total_price"] == 30003.0
    assert data["price_per_night"] == 5000.5
    assert len(data["daily_prices"]) == 3
    for index, night in enumerate(data["daily_prices"]):
        assert night == {
            "date": (check_in + timedelta(days=index)).isoformat(),
            "base_price": 5000.5,
            "price_per_night": 5000.5,
            "seasonal_price_id": None,
            "seasonal_label": None,
        }


async def test_booking_with_percent_promo(
    client,
    db_session,
    session_factory,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    room = await make_room_type(hotel, total_units=5, price_per_night=Decimal("5000.00"))
    promo = await _add_promo(
        db_session,
        hotel_id=hotel.id,
        code="SUMMER15",
        discount_type="percent",
        discount_value="15.00",
    )
    promo_id = promo.id
    check_in = _day(10)
    check_out = _day(13)

    response = await client.post(
        "/api/v1/bookings",
        headers=auth_headers(guest),
        json=await _booking_payload(
            room.id, check_in, check_out, rooms_count=2, promo_code=" summer15 "
        ),
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["base_subtotal"] == 30000.0
    assert data["subtotal"] == 30000.0
    assert data["discount_amount"] == 4500.0
    assert data["total_price"] == 25500.0
    # Average nightly price before discount.
    assert data["price_per_night"] == 5000.0
    assert data["promo_code"] == "SUMMER15"
    assert len(data["daily_prices"]) == 3

    assert await _used_count(session_factory, promo_id) == 1
    booking = await db_session.scalar(select(Booking))
    assert booking is not None
    assert booking.promo_code_id == promo_id
    assert booking.promo_code == "SUMMER15"


async def test_booking_with_fixed_promo_and_fixed_capped_by_subtotal(
    client,
    db_session,
    session_factory,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    room = await make_room_type(hotel, total_units=5, price_per_night=Decimal("5000.00"))
    fixed = await _add_promo(
        db_session,
        hotel_id=hotel.id,
        code="FIX5000",
        discount_type="fixed",
        discount_value="5000.00",
    )
    huge = await _add_promo(
        db_session,
        hotel_id=hotel.id,
        code="HUGE",
        discount_type="fixed",
        discount_value="999999.00",
    )
    check_in = _day(10)
    check_out = _day(13)

    response = await client.post(
        "/api/v1/bookings",
        headers=auth_headers(guest),
        json=await _booking_payload(
            room.id, check_in, check_out, rooms_count=2, promo_code="fix5000"
        ),
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["subtotal"] == 30000.0
    assert data["discount_amount"] == 5000.0
    assert data["total_price"] == 25000.0
    assert data["promo_code"] == "FIX5000"
    assert len(data["daily_prices"]) == 3
    assert await _used_count(session_factory, fixed.id) == 1

    response = await client.post(
        "/api/v1/bookings",
        headers=auth_headers(guest),
        json=await _booking_payload(
            room.id, _day(20), _day(22), rooms_count=1, promo_code="HUGE"
        ),
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["subtotal"] == 10000.0
    assert data["discount_amount"] == 10000.0
    assert data["total_price"] == 0.0
    assert await _used_count(session_factory, huge.id) == 1


async def test_invalid_promos_do_not_create_booking_or_change_used_count(
    client,
    db_session,
    session_factory,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    other_hotel = await make_hotel(name="Другой отель")
    room = await make_room_type(hotel, total_units=5, price_per_night=Decimal("5000.00"))

    foreign = await _add_promo(
        db_session, hotel_id=other_hotel.id, code="FOREIGN", used_count=0
    )
    inactive = await _add_promo(
        db_session, hotel_id=hotel.id, code="INACTIVE", is_active=False, used_count=0
    )
    expired = await _add_promo(
        db_session,
        hotel_id=hotel.id,
        code="EXPIRED",
        valid_from=_day(-10),
        valid_until=_day(-1),
        used_count=0,
    )
    future = await _add_promo(
        db_session,
        hotel_id=hotel.id,
        code="FUTURE",
        valid_from=_day(1),
        valid_until=_day(10),
        used_count=0,
    )
    limited = await _add_promo(
        db_session,
        hotel_id=hotel.id,
        code="LIMITED",
        max_uses=1,
        used_count=1,
    )
    check_in = _day(5)
    check_out = _day(7)
    headers = auth_headers(guest)

    cases = [
        ("NOPE", 404, "Промокод не найден"),
        ("foreign", 400, "Промокод не действует для этого отеля"),
        ("INACTIVE", 400, "Промокод неактивен"),
        ("EXPIRED", 400, "Срок действия промокода истёк"),
        ("FUTURE", 400, "Промокод ещё не действует"),
        ("LIMITED", 409, "Лимит использований промокода исчерпан"),
    ]
    for code, expected_status, expected_detail in cases:
        response = await client.post(
            "/api/v1/bookings",
            headers=headers,
            json=await _booking_payload(
                room.id, check_in, check_out, promo_code=code
            ),
        )
        assert response.status_code == expected_status, (code, response.text)
        assert response.json() == {"detail": expected_detail}
        count = await db_session.scalar(select(func.count()).select_from(Booking))
        assert count == 0

    foreign_id = foreign.id
    inactive_id = inactive.id
    expired_id = expired.id
    future_id = future.id
    limited_id = limited.id
    for promo_id in (foreign_id, inactive_id, expired_id, future_id):
        assert await _used_count(session_factory, promo_id) == 0
    assert await _used_count(session_factory, limited_id) == 1

    # The failed promo attempts must not hold the room lock or block a normal booking.
    ok = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json=await _booking_payload(room.id, check_in, check_out),
    )
    assert ok.status_code == 201, ok.text


async def test_booking_snapshot_survives_seasonal_and_promo_changes(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    room = await make_room_type(hotel, total_units=5, price_per_night=Decimal("5000.00"))
    check_in = _day(10)
    check_out = _day(12)
    seasonal = await _add_seasonal(
        db_session,
        room_type_id=room.id,
        start_date=_day(10),
        end_date=_day(12),
        price_per_night="7000.00",
        label="Праздники",
    )
    promo = await _add_promo(
        db_session,
        hotel_id=hotel.id,
        code="SNAP10",
        discount_type="percent",
        discount_value="10.00",
    )

    created = await client.post(
        "/api/v1/bookings",
        headers=auth_headers(guest),
        json=await _booking_payload(room.id, check_in, check_out, promo_code="SNAP10"),
    )
    assert created.status_code == 201, created.text
    original = created.json()
    booking_id = original["id"]
    assert original["subtotal"] == 14000.0
    assert original["discount_amount"] == 1400.0
    assert original["total_price"] == 12600.0
    assert original["promo_code"] == "SNAP10"
    original_daily = original["daily_prices"]

    # Change and then delete the seasonal price; change the promo.
    seasonal.price_per_night = Decimal("9999.00")
    promo.discount_value = Decimal("50.00")
    await db_session.commit()
    await db_session.delete(seasonal)
    await db_session.commit()

    fetched = await client.get(
        f"/api/v1/bookings/{booking_id}", headers=auth_headers(guest)
    )
    assert fetched.status_code == 200
    assert fetched.json()["total_price"] == 12600.0
    assert fetched.json()["subtotal"] == 14000.0
    assert fetched.json()["discount_amount"] == 1400.0
    assert fetched.json()["daily_prices"] == original_daily

    # Delete promo: FK sets promo_code_id NULL, snapshot fields remain intact.
    await db_session.delete(promo)
    await db_session.commit()

    fetched = await client.get(
        f"/api/v1/bookings/{booking_id}", headers=auth_headers(guest)
    )
    assert fetched.status_code == 200
    data = fetched.json()
    assert data["promo_code"] == "SNAP10"
    assert data["subtotal"] == 14000.0
    assert data["discount_amount"] == 1400.0
    assert data["total_price"] == 12600.0
    assert data["daily_prices"] == original_daily

    stored = await db_session.get(Booking, booking_id)
    assert stored is not None
    assert stored.promo_code_id is None
    assert stored.promo_code == "SNAP10"

    # Cancelling after promo deletion must succeed without error.
    cancelled = await client.post(
        f"/api/v1/bookings/{booking_id}/cancel", headers=auth_headers(guest)
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["promo_code"] == "SNAP10"


async def test_cancel_decrements_promo_only_on_confirmed_transition(
    client,
    db_session,
    session_factory,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    room = await make_room_type(hotel, total_units=1, price_per_night=Decimal("5000.00"))
    promo = await _add_promo(
        db_session,
        hotel_id=hotel.id,
        code="ONCE",
        max_uses=1,
        used_count=0,
    )
    promo_id = promo.id
    check_in = _day(10)
    check_out = _day(12)
    headers = auth_headers(guest)

    created = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json=await _booking_payload(room.id, check_in, check_out, promo_code="ONCE"),
    )
    assert created.status_code == 201, created.text
    booking_id = created.json()["id"]
    assert await _used_count(session_factory, promo_id) == 1

    # Dates are occupied while confirmed.
    conflict = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json=await _booking_payload(room.id, check_in, check_out),
    )
    assert conflict.status_code == 409

    cancelled = await client.post(f"/api/v1/bookings/{booking_id}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert await _used_count(session_factory, promo_id) == 0

    # Idempotent repeated cancel does not decrement again or go below zero.
    repeated = await client.post(f"/api/v1/bookings/{booking_id}/cancel", headers=headers)
    assert repeated.status_code == 200
    assert await _used_count(session_factory, promo_id) == 0

    # Freed dates can be booked again and the promo can be reused within max_uses.
    reused = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json=await _booking_payload(room.id, check_in, check_out, promo_code="ONCE"),
    )
    assert reused.status_code == 201, reused.text
    assert await _used_count(session_factory, promo_id) == 1

    # Once exhausted, another booking is rejected with 409.
    room2 = await make_room_type(
        hotel, name="Второй", total_units=1, price_per_night=Decimal("4000.00")
    )
    exhausted = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json=await _booking_payload(room2.id, check_in, check_out, promo_code="ONCE"),
    )
    assert exhausted.status_code == 409
    assert exhausted.json() == {"detail": "Лимит использований промокода исчерпан"}

    # Cancelling a booking without a promo still works.
    no_promo = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json=await _booking_payload(room2.id, check_in, check_out),
    )
    assert no_promo.status_code == 201, no_promo.text
    no_promo_cancel = await client.post(
        f"/api/v1/bookings/{no_promo.json()['id']}/cancel", headers=headers
    )
    assert no_promo_cancel.status_code == 200
    assert await _used_count(session_factory, promo_id) == 1


async def test_legacy_booking_without_daily_prices_synthesizes_snapshot(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    room = await make_room_type(hotel, total_units=5, price_per_night=Decimal("1000.00"))
    check_in = _day(5)
    check_out = _day(8)
    price = Decimal("1000.00")
    total = Decimal("3000.00")
    booking = Booking(
        code="LEGACY01",
        user_id=guest.id,
        hotel_id=hotel.id,
        room_type_id=room.id,
        check_in=check_in,
        check_out=check_out,
        nights=3,
        guests=1,
        rooms_count=1,
        price_per_night=price,
        base_subtotal=total,
        subtotal=total,
        discount_amount=Decimal("0.00"),
        total_price=total,
        promo_code_id=None,
        promo_code=None,
        daily_prices=None,
        status="confirmed",
    )
    db_session.add(booking)
    await db_session.commit()
    await db_session.refresh(booking)

    response = await client.get(
        f"/api/v1/bookings/{booking.id}", headers=auth_headers(guest)
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["price_per_night"] == 1000.0
    assert data["total_price"] == 3000.0
    assert data["base_subtotal"] == 3000.0
    assert data["subtotal"] == 3000.0
    assert data["discount_amount"] == 0.0
    assert data["promo_code"] is None
    assert data["daily_prices"] == [
        {
            "date": (check_in + timedelta(days=index)).isoformat(),
            "base_price": 1000.0,
            "price_per_night": 1000.0,
            "seasonal_price_id": None,
            "seasonal_label": None,
        }
        for index in range(3)
    ]
