"""Tests for the owner dashboard: bookings list/cancel and statistics."""

from __future__ import annotations

import itertools
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Booking, HotelPhoto, PromoCode, Review

_code_counter = itertools.count(1)


def _next_code() -> str:
    return f"SH-TEST-{next(_code_counter):05d}"


async def _make_booking(
    db_session: AsyncSession,
    *,
    user,
    hotel,
    room_type,
    check_in: date,
    check_out: date,
    status: str = "confirmed",
    created_at: datetime | None = None,
    price_per_night: Decimal | str | float | None = None,
    total_price: Decimal | str | float | None = None,
    rooms_count: int = 1,
    guests: int = 2,
    code: str | None = None,
    base_subtotal: Decimal | str | float | None = None,
    subtotal: Decimal | str | float | None = None,
    discount_amount: Decimal | str | float | None = None,
    promo_code: str | None = None,
    promo_code_id: int | None = None,
    daily_prices: list[dict] | None = None,
) -> Booking:
    nights = (check_out - check_in).days
    if price_per_night is None:
        price_per_night = Decimal("1000.00")
    if total_price is None:
        total_price = (
            Decimal(str(price_per_night)) * Decimal(nights) * Decimal(rooms_count)
        )
    created = created_at or datetime.now(UTC)
    booking_kwargs: dict = {
        "code": code or _next_code(),
        "user_id": user.id,
        "hotel_id": hotel.id,
        "room_type_id": room_type.id,
        "check_in": check_in,
        "check_out": check_out,
        "nights": nights,
        "guests": guests,
        "rooms_count": rooms_count,
        "price_per_night": Decimal(str(price_per_night)),
        "total_price": Decimal(str(total_price)),
        "status": status,
        "created_at": created,
        "cancelled_at": created if status == "cancelled" else None,
    }
    if base_subtotal is not None:
        booking_kwargs["base_subtotal"] = Decimal(str(base_subtotal))
    if subtotal is not None:
        booking_kwargs["subtotal"] = Decimal(str(subtotal))
    if discount_amount is not None:
        booking_kwargs["discount_amount"] = Decimal(str(discount_amount))
    if promo_code is not None:
        booking_kwargs["promo_code"] = promo_code
    if promo_code_id is not None:
        booking_kwargs["promo_code_id"] = promo_code_id
    if daily_prices is not None:
        booking_kwargs["daily_prices"] = daily_prices
    booking = Booking(**booking_kwargs)
    db_session.add(booking)
    await db_session.commit()
    await db_session.refresh(booking)
    return booking


async def _make_review(
    db_session: AsyncSession,
    *,
    booking: Booking,
    user,
    hotel_id: int | None = None,
    rating: int = 10,
    comment: str = "Отличный отель",
) -> Review:
    review = Review(
        booking_id=booking.id,
        user_id=user.id,
        hotel_id=hotel_id if hotel_id is not None else booking.hotel_id,
        rating=rating,
        comment=comment,
    )
    db_session.add(review)
    await db_session.commit()
    await db_session.refresh(review)
    return review


# ---------------------------------------------------------------------------
# Auth / ownership
# ---------------------------------------------------------------------------


async def test_owner_endpoints_require_auth_and_owner_role(
    client, make_user, auth_headers
) -> None:
    guest = await make_user(role="guest")
    owner = await make_user(role="owner")

    # No token -> 401
    assert (await client.get("/api/v1/owner/bookings")).status_code == 401
    assert (await client.get("/api/v1/owner/stats")).status_code == 401
    assert (
        await client.patch("/api/v1/owner/bookings/1", json={"status": "cancelled"})
    ).status_code == 401

    # Guest -> 403
    guest_headers = auth_headers(guest)
    assert (await client.get("/api/v1/owner/bookings", headers=guest_headers)).status_code == 403
    assert (await client.get("/api/v1/owner/stats", headers=guest_headers)).status_code == 403
    response = await client.patch(
        "/api/v1/owner/bookings/1",
        json={"status": "cancelled"},
        headers=guest_headers,
    )
    assert response.status_code == 403

    # Owner -> 200
    owner_headers = auth_headers(owner)
    assert (await client.get("/api/v1/owner/bookings", headers=owner_headers)).status_code == 200
    assert (await client.get("/api/v1/owner/stats", headers=owner_headers)).status_code == 200


async def test_owner_sees_only_own_bookings_and_hotels(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner1 = await make_user(role="owner")
    owner2 = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel1 = await make_hotel(owner=owner1, name="Отель 1")
    hotel2 = await make_hotel(owner=owner2, name="Отель 2")
    room1 = await make_room_type(hotel1, name="Стандарт")
    room2 = await make_room_type(hotel2, name="Стандарт")
    today = datetime.now(UTC).date()

    booking1 = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel1,
        room_type=room1,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=3),
    )
    booking2 = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel2,
        room_type=room2,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=3),
    )

    headers1 = auth_headers(owner1)
    response = await client.get("/api/v1/owner/bookings", headers=headers1)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert [item["id"] for item in data["items"]] == [booking1.id]

    headers2 = auth_headers(owner2)
    response = await client.get("/api/v1/owner/bookings", headers=headers2)
    data = response.json()
    assert data["total"] == 1
    assert [item["id"] for item in data["items"]] == [booking2.id]

    # Foreign hotel id -> 404
    response = await client.get(
        f"/api/v1/owner/bookings?hotel_id={hotel2.id}", headers=headers1
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Отель не найден"

    # Non-existent hotel id -> 404
    response = await client.get("/api/v1/owner/bookings?hotel_id=999999", headers=headers1)
    assert response.status_code == 404

    # Stats only include owner's own hotels
    response = await client.get("/api/v1/owner/stats", headers=headers1)
    assert response.status_code == 200
    stats = response.json()
    assert stats["hotels_count"] == 1
    assert len(stats["occupancy_by_hotel"]) == 1
    assert stats["occupancy_by_hotel"][0]["hotel_id"] == hotel1.id


# ---------------------------------------------------------------------------
# GET /owner/bookings
# ---------------------------------------------------------------------------


async def test_list_owner_bookings_pagination_sorting_filters_and_fields(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(
        email="guest@example.com",
        full_name="Иван Петров",
        phone="+7 900 123-45-67",
        role="guest",
    )
    hotel1 = await make_hotel(owner=owner, name="Гранд Аврора", city="Москва")
    hotel2 = await make_hotel(owner=owner, name="Сити Лофт", city="Москва")

    photo_second = HotelPhoto(
        hotel_id=hotel1.id, url="https://example.com/second.jpg", alt="second", position=1
    )
    photo_first = HotelPhoto(
        hotel_id=hotel1.id, url="https://example.com/first.jpg", alt="first", position=0
    )
    db_session.add_all([photo_second, photo_first])
    await db_session.commit()

    room1 = await make_room_type(
        hotel1, name="Делюкс", capacity=3, beds="2 кровати", total_units=4
    )
    room2 = await make_room_type(hotel2, name="Стандарт", total_units=3)

    base = datetime.now(UTC) - timedelta(hours=10)
    check_in = datetime.now(UTC).date() + timedelta(days=5)
    check_out = check_in + timedelta(days=2)

    b1 = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel1,
        room_type=room1,
        check_in=check_in,
        check_out=check_out,
        created_at=base + timedelta(minutes=0),
        total_price=10000,
    )
    b2 = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel1,
        room_type=room1,
        check_in=check_in,
        check_out=check_out,
        created_at=base + timedelta(minutes=1),
        status="cancelled",
    )
    b3 = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel1,
        room_type=room1,
        check_in=check_in,
        check_out=check_out,
        created_at=base + timedelta(minutes=2),
    )
    b4 = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel1,
        room_type=room1,
        check_in=check_in,
        check_out=check_out,
        created_at=base + timedelta(minutes=3),
    )
    b5 = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel1,
        room_type=room1,
        check_in=check_in,
        check_out=check_out,
        created_at=base + timedelta(minutes=4),
    )
    other = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel2,
        room_type=room2,
        check_in=check_in,
        check_out=check_out,
        created_at=base + timedelta(minutes=5),
    )

    headers = auth_headers(owner)

    # Sorting created_at DESC, id DESC + pagination
    response = await client.get(
        "/api/v1/owner/bookings?hotel_id={}&page=1&page_size=2".format(hotel1.id),
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert data["page"] == 1
    assert data["page_size"] == 2
    assert data["pages"] == 3
    assert [item["id"] for item in data["items"]] == [b5.id, b4.id]

    response = await client.get(
        f"/api/v1/owner/bookings?hotel_id={hotel1.id}&page=2&page_size=2",
        headers=headers,
    )
    data = response.json()
    assert [item["id"] for item in data["items"]] == [b3.id, b2.id]

    response = await client.get(
        f"/api/v1/owner/bookings?hotel_id={hotel1.id}&page=3&page_size=2",
        headers=headers,
    )
    data = response.json()
    assert [item["id"] for item in data["items"]] == [b1.id]

    # hotel2 filter shows only other booking
    response = await client.get(
        f"/api/v1/owner/bookings?hotel_id={hotel2.id}", headers=headers
    )
    data = response.json()
    assert data["total"] == 1
    assert [item["id"] for item in data["items"]] == [other.id]

    # Status filters
    response = await client.get(
        f"/api/v1/owner/bookings?hotel_id={hotel1.id}&status=cancelled", headers=headers
    )
    data = response.json()
    assert data["total"] == 1
    assert [item["id"] for item in data["items"]] == [b2.id]

    response = await client.get(
        f"/api/v1/owner/bookings?hotel_id={hotel1.id}&status=confirmed&page_size=100",
        headers=headers,
    )
    data = response.json()
    assert data["total"] == 4
    assert all(item["status"] == "confirmed" for item in data["items"])

    # Invalid status -> 422
    response = await client.get("/api/v1/owner/bookings?status=pending", headers=headers)
    assert response.status_code == 422

    # Response fields: guest + nested hotel/room_type
    item = data["items"][0]
    assert item["guest"] == {
        "id": guest.id,
        "full_name": "Иван Петров",
        "email": "guest@example.com",
        "phone": "+7 900 123-45-67",
    }
    assert item["hotel_id"] == hotel1.id
    assert item["room_type_id"] == room1.id
    assert item["hotel"] == {
        "id": hotel1.id,
        "name": "Гранд Аврора",
        "city": "Москва",
        "address": hotel1.address,
        "primary_photo": "https://example.com/first.jpg",
    }
    assert item["room_type"] == {
        "id": room1.id,
        "name": "Делюкс",
        "capacity": 3,
        "beds": "2 кровати",
    }
    assert item["nights"] == 2
    assert item["guests"] == 2
    assert item["rooms_count"] == 1
    assert item["total_price"] == 2000.0
    assert item["review_id"] is None
    assert item["can_review"] is False


async def test_list_owner_bookings_pricing_fields_and_legacy_daily_prices(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner)
    room_type = await make_room_type(hotel, price_per_night=Decimal("1000.00"))
    check_in = datetime.now(UTC).date() + timedelta(days=2)
    check_out = check_in + timedelta(days=2)
    base = datetime.now(UTC) - timedelta(hours=1)

    stored_daily_prices = [
        {
            "date": check_in.isoformat(),
            "base_price": 1000.0,
            "price_per_night": 1500.0,
            "seasonal_price_id": 7,
            "seasonal_label": "Высокий сезон",
        },
        {
            "date": (check_in + timedelta(days=1)).isoformat(),
            "base_price": 1000.0,
            "price_per_night": 1000.0,
            "seasonal_price_id": None,
            "seasonal_label": None,
        },
    ]
    seasonal_booking = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        created_at=base,
        price_per_night=1250,
        total_price=2250,
        base_subtotal=2000,
        subtotal=2500,
        discount_amount=250,
        promo_code="SUMMER10",
        daily_prices=stored_daily_prices,
    )
    legacy_booking = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        created_at=base + timedelta(minutes=1),
        price_per_night=1000,
        total_price=2000,
    )

    response = await client.get(
        f"/api/v1/owner/bookings?hotel_id={hotel.id}", headers=auth_headers(owner)
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["id"] for item in items] == [legacy_booking.id, seasonal_booking.id]

    legacy_item = items[0]
    assert legacy_item["base_subtotal"] == 0.0
    assert legacy_item["subtotal"] == 0.0
    assert legacy_item["discount_amount"] == 0.0
    assert legacy_item["promo_code"] is None
    assert legacy_item["daily_prices"] == [
        {
            "date": (check_in + timedelta(days=index)).isoformat(),
            "base_price": 1000.0,
            "price_per_night": 1000.0,
            "seasonal_price_id": None,
            "seasonal_label": None,
        }
        for index in range(2)
    ]

    seasonal_item = items[1]
    assert seasonal_item["base_subtotal"] == 2000.0
    assert seasonal_item["subtotal"] == 2500.0
    assert seasonal_item["discount_amount"] == 250.0
    assert seasonal_item["promo_code"] == "SUMMER10"
    assert seasonal_item["daily_prices"] == stored_daily_prices


# ---------------------------------------------------------------------------
# PATCH /owner/bookings/{id}
# ---------------------------------------------------------------------------


async def test_cancel_owner_booking_success_idempotent_and_availability(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner)
    room_type = await make_room_type(hotel, total_units=1)
    today = datetime.now(UTC).date()
    booking = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=3),
    )

    headers = auth_headers(owner)
    response = await client.patch(
        f"/api/v1/owner/bookings/{booking.id}",
        json={"status": "cancelled"},
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == booking.id
    assert data["status"] == "cancelled"
    assert data["cancelled_at"] is not None
    assert data["guest"]["id"] == guest.id
    first_cancelled_at = data["cancelled_at"]

    await db_session.refresh(booking)
    assert booking.status == "cancelled"
    assert booking.cancelled_at is not None

    # Idempotent repeat -> 200, same cancelled_at
    response = await client.patch(
        f"/api/v1/owner/bookings/{booking.id}",
        json={"status": "cancelled"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["cancelled_at"] == first_cancelled_at

    # Cancelled booking no longer occupies availability
    confirmed_overlapping = (
        await db_session.execute(
            select(Booking).where(
                Booking.room_type_id == room_type.id,
                Booking.status == "confirmed",
                Booking.check_in < today + timedelta(days=3),
                Booking.check_out > today + timedelta(days=1),
            )
        )
    ).scalars().all()
    assert confirmed_overlapping == []

    # Filter views reflect cancellation
    response = await client.get(
        "/api/v1/owner/bookings?status=confirmed", headers=headers
    )
    assert response.json()["total"] == 0
    response = await client.get(
        "/api/v1/owner/bookings?status=cancelled", headers=headers
    )
    assert response.json()["total"] == 1


async def test_cancel_owner_booking_decrements_promo_used_count(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner)
    room_type = await make_room_type(hotel)
    today = datetime.now(UTC).date()
    check_in = today + timedelta(days=1)
    check_out = check_in + timedelta(days=2)

    promo = PromoCode(
        hotel_id=hotel.id,
        code="OWNER10",
        discount_type="percent",
        discount_value=Decimal("10.00"),
        valid_from=today - timedelta(days=1),
        valid_until=today + timedelta(days=30),
        used_count=2,
    )
    zero_promo = PromoCode(
        hotel_id=hotel.id,
        code="OWNER0",
        discount_type="fixed",
        discount_value=Decimal("100.00"),
        valid_from=today - timedelta(days=1),
        valid_until=today + timedelta(days=30),
        used_count=0,
    )
    deleted_promo = PromoCode(
        hotel_id=hotel.id,
        code="DELETED",
        discount_type="percent",
        discount_value=Decimal("5.00"),
        valid_from=today - timedelta(days=1),
        valid_until=today + timedelta(days=30),
        used_count=1,
    )
    db_session.add_all([promo, zero_promo, deleted_promo])
    await db_session.commit()
    await db_session.refresh(promo)
    await db_session.refresh(zero_promo)
    await db_session.refresh(deleted_promo)

    booking = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        promo_code="OWNER10",
        promo_code_id=promo.id,
        base_subtotal=2000,
        subtotal=2000,
        discount_amount=200,
        total_price=1800,
    )
    zero_booking = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        promo_code="OWNER0",
        promo_code_id=zero_promo.id,
        base_subtotal=2000,
        subtotal=2000,
        discount_amount=100,
        total_price=1900,
    )
    deleted_booking = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        promo_code="DELETED",
        promo_code_id=deleted_promo.id,
        base_subtotal=2000,
        subtotal=2000,
        discount_amount=100,
        total_price=1900,
    )

    headers = auth_headers(owner)
    response = await client.patch(
        f"/api/v1/owner/bookings/{booking.id}",
        json={"status": "cancelled"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["promo_code"] == "OWNER10"
    await db_session.refresh(promo)
    assert promo.used_count == 1

    # Repeated cancel must be idempotent and must not decrement again.
    response = await client.patch(
        f"/api/v1/owner/bookings/{booking.id}",
        json={"status": "cancelled"},
        headers=headers,
    )
    assert response.status_code == 200
    await db_session.refresh(promo)
    assert promo.used_count == 1

    # used_count never drops below zero.
    response = await client.patch(
        f"/api/v1/owner/bookings/{zero_booking.id}",
        json={"status": "cancelled"},
        headers=headers,
    )
    assert response.status_code == 200
    await db_session.refresh(zero_promo)
    assert zero_promo.used_count == 0

    # Deleted promo code: FK sets promo_code_id to NULL; cancel still succeeds.
    await db_session.delete(deleted_promo)
    await db_session.commit()
    db_session.expire_all()
    await db_session.refresh(deleted_booking)
    assert deleted_booking.promo_code_id is None
    response = await client.patch(
        f"/api/v1/owner/bookings/{deleted_booking.id}",
        json={"status": "cancelled"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["promo_code"] == "DELETED"


async def test_patch_owner_booking_errors(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    other_owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner)
    other_hotel = await make_hotel(owner=other_owner)
    room_type = await make_room_type(hotel)
    other_room_type = await make_room_type(other_hotel)
    today = datetime.now(UTC).date()
    own_booking = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=2),
    )
    foreign_booking = await _make_booking(
        db_session,
        user=guest,
        hotel=other_hotel,
        room_type=other_room_type,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=2),
    )

    owner_headers = auth_headers(owner)

    # Foreign booking -> 404
    response = await client.patch(
        f"/api/v1/owner/bookings/{foreign_booking.id}",
        json={"status": "cancelled"},
        headers=owner_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Бронирование не найдено"

    # Non-existent booking -> 404
    response = await client.patch(
        "/api/v1/owner/bookings/999999",
        json={"status": "cancelled"},
        headers=owner_headers,
    )
    assert response.status_code == 404

    # Status other than cancelled -> 422
    for payload in ({"status": "confirmed"}, {"status": "pending"}, {}):
        response = await client.patch(
            f"/api/v1/owner/bookings/{own_booking.id}",
            json=payload,
            headers=owner_headers,
        )
        assert response.status_code == 422

    # Guest -> 403
    response = await client.patch(
        f"/api/v1/owner/bookings/{own_booking.id}",
        json={"status": "cancelled"},
        headers=auth_headers(guest),
    )
    assert response.status_code == 403

    # Booking still confirmed after failed attempts
    await db_session.refresh(own_booking)
    assert own_booking.status == "confirmed"


# ---------------------------------------------------------------------------
# GET /owner/stats
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("period", [30, 90, 365])
async def test_stats_period_lengths_and_dates(
    client,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
    period: int,
) -> None:
    owner = await make_user(role="owner")
    hotel = await make_hotel(owner=owner)
    await make_room_type(hotel, total_units=2)

    response = await client.get(
        f"/api/v1/owner/stats?period={period}", headers=auth_headers(owner)
    )
    assert response.status_code == 200
    data = response.json()
    today = datetime.now(UTC).date()
    from_date = today - timedelta(days=period - 1)

    assert data["period_days"] == period
    assert data["from_date"] == from_date.isoformat()
    assert data["to_date"] == today.isoformat()
    assert len(data["revenue_by_day"]) == period
    assert data["revenue_by_day"][0] == {"date": from_date.isoformat(), "revenue": 0.0}
    assert data["revenue_by_day"][-1] == {"date": today.isoformat(), "revenue": 0.0}
    dates = [date.fromisoformat(entry["date"]) for entry in data["revenue_by_day"]]
    assert dates == [from_date + timedelta(days=offset) for offset in range(period)]


async def test_stats_revenue_uses_confirmed_bookings_created_in_period(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner)
    room_type = await make_room_type(hotel, total_units=5)
    today = datetime.now(UTC).date()
    now = datetime.now(UTC)

    # Created today, confirmed, active (future stay)
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=3),
        created_at=now,
        total_price=10000,
    )
    # Created today, cancelled -> excluded from revenue
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=3),
        created_at=now,
        status="cancelled",
        total_price=50000,
    )
    # Created 10 days ago -> in 30/90/365 period
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=3),
        created_at=now - timedelta(days=10),
        total_price=20000,
    )
    # Created 40 days ago, stay already finished -> only in 90/365, not active
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today - timedelta(days=10),
        check_out=today - timedelta(days=8),
        created_at=now - timedelta(days=40),
        total_price=30000,
    )
    # Created tomorrow -> outside period
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today + timedelta(days=2),
        check_out=today + timedelta(days=5),
        created_at=now + timedelta(days=1),
        total_price=88888,
    )

    headers = auth_headers(owner)

    response = await client.get("/api/v1/owner/stats?period=30", headers=headers)
    assert response.status_code == 200
    data30 = response.json()

    assert data30["total_revenue"] == 30000.0
    assert data30["bookings_count"] == 3
    assert data30["cancelled_bookings_count"] == 1
    # Active: booking today (check_out > today), booking -10 days (check_out > today),
    # and tomorrow-created booking (check_out > today); NOT the finished stay.
    assert data30["active_bookings_count"] == 3
    assert data30["bookings_by_status"] == [
        {"status": "confirmed", "count": 2},
        {"status": "cancelled", "count": 1},
    ]

    day_map = {entry["date"]: entry["revenue"] for entry in data30["revenue_by_day"]}
    assert day_map[today.isoformat()] == 10000.0
    assert day_map[(today - timedelta(days=10)).isoformat()] == 20000.0
    assert day_map.get((today - timedelta(days=40)).isoformat(), 0.0) == 0.0
    assert sum(day_map.values()) == pytest.approx(30000.0)

    response = await client.get("/api/v1/owner/stats?period=90", headers=headers)
    data90 = response.json()
    assert data90["total_revenue"] == 60000.0
    assert data90["bookings_count"] == 4
    day_map90 = {entry["date"]: entry["revenue"] for entry in data90["revenue_by_day"]}
    assert day_map90[(today - timedelta(days=40)).isoformat()] == 30000.0


async def test_stats_gross_revenue_discounts_and_promo_count(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner)
    room_type = await make_room_type(hotel, total_units=5)
    today = datetime.now(UTC).date()
    now = datetime.now(UTC)
    check_in = today + timedelta(days=1)
    check_out = check_in + timedelta(days=2)

    # Confirmed in period: seasonal prices + percent promo code.
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        created_at=now,
        base_subtotal=3000,
        subtotal=4500,
        discount_amount=450,
        total_price=4050,
        promo_code="SUMMER10",
    )
    # Confirmed in period: fixed promo code.
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        created_at=now,
        base_subtotal=2000,
        subtotal=2000,
        discount_amount=500,
        total_price=1500,
        promo_code="FIX500",
    )
    # Confirmed in period: seasonal price without promo.
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        created_at=now,
        base_subtotal=1000,
        subtotal=1200,
        discount_amount=0,
        total_price=1200,
    )
    # Legacy booking with backfilled subtotal = total_price.
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        created_at=now,
        base_subtotal=1000,
        subtotal=1000,
        discount_amount=0,
        total_price=1000,
    )
    # Legacy row created without the new columns (DB defaults: subtotal 0).
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        created_at=now,
        total_price=700,
    )
    # Cancelled in period -> excluded from revenue/discount/promo stats.
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        created_at=now,
        status="cancelled",
        base_subtotal=10000,
        subtotal=10000,
        discount_amount=1000,
        total_price=9000,
        promo_code="CANCELLED",
    )
    # Confirmed outside the 30-day period -> excluded until period=90.
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=check_in,
        check_out=check_out,
        created_at=now - timedelta(days=40),
        base_subtotal=5000,
        subtotal=5500,
        discount_amount=500,
        total_price=5000,
        promo_code="OLD",
    )

    headers = auth_headers(owner)
    response = await client.get("/api/v1/owner/stats?period=30", headers=headers)
    assert response.status_code == 200
    data = response.json()

    assert data["gross_revenue"] == 8700.0
    assert data["discounts_total"] == 950.0
    assert data["bookings_with_promo_count"] == 2
    # total_price sum: 4050 + 1500 + 1200 + 1000 + 700 (cancelled/outside excluded).
    assert data["total_revenue"] == 8450.0
    day_map = {entry["date"]: entry["revenue"] for entry in data["revenue_by_day"]}
    assert day_map[today.isoformat()] == 8450.0
    assert len(data["occupancy_by_hotel"]) == 1
    hotel_stats = data["occupancy_by_hotel"][0]
    assert hotel_stats["hotel_id"] == hotel.id
    assert hotel_stats["hotel_name"] == hotel.name
    assert hotel_stats["revenue"] == 8450.0
    assert hotel_stats["bookings_count"] == 6
    assert data["top_rooms"] == [
        {
            "room_id": room_type.id,
            "room_name": room_type.name,
            "hotel_name": hotel.name,
            "bookings_count": 5,
            "revenue": 8450.0,
        }
    ]

    response = await client.get("/api/v1/owner/stats?period=90", headers=headers)
    assert response.status_code == 200
    data90 = response.json()
    assert data90["gross_revenue"] == 14200.0
    assert data90["discounts_total"] == 1450.0
    assert data90["bookings_with_promo_count"] == 3
    assert data90["total_revenue"] == 13450.0
    day_map90 = {entry["date"]: entry["revenue"] for entry in data90["revenue_by_day"]}
    assert day_map90[(today - timedelta(days=40)).isoformat()] == 5000.0
    assert data90["occupancy_by_hotel"][0]["revenue"] == 13450.0
    assert data90["top_rooms"][0]["revenue"] == 13450.0


async def test_stats_revenue_this_month(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner)
    room_type = await make_room_type(hotel, total_units=2)
    today = datetime.now(UTC).date()
    month_start = today.replace(day=1)
    prev_month_last_day = month_start - timedelta(days=1)

    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=2),
        created_at=datetime.combine(month_start, time(12, 0), tzinfo=UTC),
        total_price=12345.67,
    )
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=2),
        created_at=datetime.now(UTC),
        total_price=500,
    )
    # Previous calendar month -> excluded from revenue_this_month
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=2),
        created_at=datetime.combine(prev_month_last_day, time(12, 0), tzinfo=UTC),
        total_price=77777,
    )

    response = await client.get(
        "/api/v1/owner/stats?period=30", headers=auth_headers(owner)
    )
    assert response.status_code == 200
    data = response.json()
    assert data["revenue_this_month"] == 12845.67


async def test_stats_occupancy_rate_simple_and_cancelled_excluded(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner, name="Тестовый отель")
    room_type = await make_room_type(hotel, name="Стандарт", total_units=2)
    today = datetime.now(UTC).date()
    now = datetime.now(UTC)

    # 2 nights inside the 30-day period -> 2 / (2 * 30) * 100 = 3.333... -> 3.3
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today - timedelta(days=3),
        check_out=today - timedelta(days=1),
        created_at=now,
        total_price=10000,
    )
    # Cancelled booking must not affect occupancy, revenue, or confirmed counts
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=today - timedelta(days=1),
        check_out=today,
        created_at=now,
        status="cancelled",
        total_price=50000,
    )

    response = await client.get(
        "/api/v1/owner/stats?period=30", headers=auth_headers(owner)
    )
    assert response.status_code == 200
    data = response.json()

    assert data["occupancy_rate"] == 3.3
    assert data["total_revenue"] == 10000.0
    assert data["bookings_count"] == 2
    assert data["cancelled_bookings_count"] == 1
    assert data["bookings_by_status"] == [
        {"status": "confirmed", "count": 1},
        {"status": "cancelled", "count": 1},
    ]
    assert data["hotels_count"] == 1
    assert data["rooms_count"] == 2
    assert data["occupancy_by_hotel"] == [
        {
            "hotel_id": hotel.id,
            "hotel_name": "Тестовый отель",
            "occupancy_rate": 3.3,
            "revenue": 10000.0,
            "bookings_count": 2,
        }
    ]


async def test_stats_occupancy_boundary_overlap_only(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner)
    room_type = await make_room_type(hotel, total_units=1)
    today = datetime.now(UTC).date()
    from_date = today - timedelta(days=29)

    # Starts before period, ends 2 days into period -> only 2 nights count.
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=from_date - timedelta(days=4),
        check_out=from_date + timedelta(days=2),
        created_at=datetime.now(UTC),
        total_price=5000,
    )
    # Ends exactly at period start -> 0 overlap nights.
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=room_type,
        check_in=from_date - timedelta(days=3),
        check_out=from_date,
        created_at=datetime.now(UTC) - timedelta(days=40),
        total_price=4000,
    )

    response = await client.get(
        "/api/v1/owner/stats?period=30", headers=auth_headers(owner)
    )
    assert response.status_code == 200
    data = response.json()
    # 2 / (1 * 30) * 100 = 6.666... -> 6.7
    assert data["occupancy_rate"] == 6.7


async def test_stats_average_rating(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    other_owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel1 = await make_hotel(owner=owner, name="Отель A")
    hotel2 = await make_hotel(owner=owner, name="Отель B")
    other_hotel = await make_hotel(owner=other_owner, name="Чужой отель")
    room1 = await make_room_type(hotel1)
    room2 = await make_room_type(hotel2)
    other_room = await make_room_type(other_hotel)
    today = datetime.now(UTC).date()

    booking1 = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel1,
        room_type=room1,
        check_in=today - timedelta(days=10),
        check_out=today - timedelta(days=8),
    )
    booking2 = await _make_booking(
        db_session,
        user=guest,
        hotel=hotel2,
        room_type=room2,
        check_in=today - timedelta(days=12),
        check_out=today - timedelta(days=10),
    )
    booking3 = await _make_booking(
        db_session,
        user=guest,
        hotel=other_hotel,
        room_type=other_room,
        check_in=today - timedelta(days=12),
        check_out=today - timedelta(days=10),
    )
    await _make_review(db_session, booking=booking1, user=guest, rating=10)
    await _make_review(db_session, booking=booking2, user=guest, rating=7)
    await _make_review(db_session, booking=booking3, user=guest, rating=1)

    response = await client.get(
        "/api/v1/owner/stats", headers=auth_headers(owner)
    )
    assert response.status_code == 200
    assert response.json()["average_rating"] == 8.5


async def test_stats_occupancy_by_hotel_and_top_rooms(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel_a = await make_hotel(owner=owner, name="Отель A")
    hotel_b = await make_hotel(owner=owner, name="Отель B")
    room_a1 = await make_room_type(hotel_a, name="Стандарт A", total_units=2)
    room_a2 = await make_room_type(hotel_a, name="Люкс A", total_units=1)
    room_b1 = await make_room_type(hotel_b, name="Стандарт B", total_units=3)
    today = datetime.now(UTC).date()
    now = datetime.now(UTC)

    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel_a,
        room_type=room_a1,
        check_in=today - timedelta(days=2),
        check_out=today,
        created_at=now,
        total_price=5000,
    )
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel_a,
        room_type=room_a1,
        check_in=today - timedelta(days=2),
        check_out=today,
        created_at=now,
        total_price=3000,
    )
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel_a,
        room_type=room_a2,
        check_in=today - timedelta(days=1),
        check_out=today,
        created_at=now,
        total_price=4000,
    )
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel_b,
        room_type=room_b1,
        check_in=today - timedelta(days=1),
        check_out=today,
        created_at=now,
        total_price=6000,
    )

    response = await client.get(
        "/api/v1/owner/stats?period=30", headers=auth_headers(owner)
    )
    assert response.status_code == 200
    data = response.json()

    # Overall: occupied = 2 + 2 + 1 + 1 = 6; units = 6; 6 / (6*30) * 100 = 3.33 -> 3.3
    assert data["occupancy_rate"] == 3.3
    # Hotel A: occupied = 5; units = 3; 5 / 90 * 100 = 5.55 -> 5.6
    # Hotel B: occupied = 1; units = 3; 1 / 90 * 100 = 1.11 -> 1.1
    assert data["occupancy_by_hotel"] == [
        {
            "hotel_id": hotel_a.id,
            "hotel_name": "Отель A",
            "occupancy_rate": 5.6,
            "revenue": 12000.0,
            "bookings_count": 3,
        },
        {
            "hotel_id": hotel_b.id,
            "hotel_name": "Отель B",
            "occupancy_rate": 1.1,
            "revenue": 6000.0,
            "bookings_count": 1,
        },
    ]

    assert data["top_rooms"] == [
        {
            "room_id": room_a1.id,
            "room_name": "Стандарт A",
            "hotel_name": "Отель A",
            "bookings_count": 2,
            "revenue": 8000.0,
        },
        {
            "room_id": room_b1.id,
            "room_name": "Стандарт B",
            "hotel_name": "Отель B",
            "bookings_count": 1,
            "revenue": 6000.0,
        },
        {
            "room_id": room_a2.id,
            "room_name": "Люкс A",
            "hotel_name": "Отель A",
            "bookings_count": 1,
            "revenue": 4000.0,
        },
    ]


async def test_stats_top_rooms_limit_and_sorting(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner, name="Отель")
    today = datetime.now(UTC).date()
    now = datetime.now(UTC)

    rooms = []
    for index in range(7):
        room = await make_room_type(hotel, name=f"Категория {index}", total_units=1)
        rooms.append(room)
        await _make_booking(
            db_session,
            user=guest,
            hotel=hotel,
            room_type=room,
            check_in=today - timedelta(days=1),
            check_out=today,
            created_at=now,
            total_price=1000 * (index + 1),
        )

    # Cancelled booking with high price must not appear in top_rooms
    await _make_booking(
        db_session,
        user=guest,
        hotel=hotel,
        room_type=rooms[0],
        check_in=today - timedelta(days=1),
        check_out=today,
        created_at=now,
        status="cancelled",
        total_price=99999,
    )

    response = await client.get(
        "/api/v1/owner/stats?period=30", headers=auth_headers(owner)
    )
    assert response.status_code == 200
    data = response.json()
    top_rooms = data["top_rooms"]
    assert len(top_rooms) == 5
    assert [room["revenue"] for room in top_rooms] == [
        7000.0,
        6000.0,
        5000.0,
        4000.0,
        3000.0,
    ]
    assert [room["room_name"] for room in top_rooms] == [
        "Категория 6",
        "Категория 5",
        "Категория 4",
        "Категория 3",
        "Категория 2",
    ]
    assert all(room["bookings_count"] == 1 for room in top_rooms)
    assert all(room["hotel_name"] == "Отель" for room in top_rooms)


async def test_stats_empty_owner(client, make_user, auth_headers) -> None:
    owner = await make_user(role="owner")
    response = await client.get(
        "/api/v1/owner/stats", headers=auth_headers(owner)
    )
    assert response.status_code == 200
    data = response.json()
    today = datetime.now(UTC).date()
    from_date = today - timedelta(days=29)

    assert data["period_days"] == 30
    assert data["from_date"] == from_date.isoformat()
    assert data["to_date"] == today.isoformat()
    assert data["total_revenue"] == 0.0
    assert data["gross_revenue"] == 0.0
    assert data["discounts_total"] == 0.0
    assert data["bookings_with_promo_count"] == 0
    assert data["revenue_this_month"] == 0.0
    assert data["bookings_count"] == 0
    assert data["active_bookings_count"] == 0
    assert data["cancelled_bookings_count"] == 0
    assert data["occupancy_rate"] == 0.0
    assert data["average_rating"] == 0.0
    assert data["hotels_count"] == 0
    assert data["rooms_count"] == 0
    assert len(data["revenue_by_day"]) == 30
    assert all(entry["revenue"] == 0.0 for entry in data["revenue_by_day"])
    assert data["bookings_by_status"] == [
        {"status": "confirmed", "count": 0},
        {"status": "cancelled", "count": 0},
    ]
    assert data["occupancy_by_hotel"] == []
    assert data["top_rooms"] == []


async def test_stats_invalid_period(client, make_user, auth_headers) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    response = await client.get("/api/v1/owner/stats?period=15", headers=headers)
    assert response.status_code == 422
    response = await client.get("/api/v1/owner/stats?period=0", headers=headers)
    assert response.status_code == 422
