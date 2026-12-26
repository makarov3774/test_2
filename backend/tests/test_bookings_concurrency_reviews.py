"""Tests for bookings, availability/concurrency and reviews."""

from __future__ import annotations

import asyncio
import os
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.db import Base, get_db
from app.main import create_app
from app.models import (
    Booking,
    Hotel,
    HotelPhoto,
    PromoCode,
    Review,
    RoomBlock,
    RoomType,
    User,
)
from app.security import create_access_token, hash_password
from app.services import availability_service


def _day(offset: int) -> date:
    return date.today() + timedelta(days=offset)


async def _make_booking_row(
    db_session: AsyncSession,
    *,
    code: str,
    user: User,
    hotel: Hotel,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    status: str = "confirmed",
    guests: int = 1,
    rooms_count: int = 1,
) -> Booking:
    nights = (check_out - check_in).days
    price = Decimal(str(room_type.price_per_night)).quantize(Decimal("0.01"))
    booking = Booking(
        code=code,
        user_id=user.id,
        hotel_id=hotel.id,
        room_type_id=room_type.id,
        check_in=check_in,
        check_out=check_out,
        nights=nights,
        guests=guests,
        rooms_count=rooms_count,
        price_per_night=price,
        total_price=(price * nights * rooms_count).quantize(Decimal("0.01")),
        status=status,
        cancelled_at=datetime.now(UTC) if status == "cancelled" else None,
    )
    db_session.add(booking)
    await db_session.commit()
    await db_session.refresh(booking)
    return booking


async def test_create_booking_success(client, db_session, make_user, make_hotel, make_room_type, auth_headers) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel(name="Отель Пик")
    room = await make_room_type(
        hotel,
        name="Комфорт",
        capacity=2,
        price_per_night=Decimal("5000.50"),
        total_units=4,
    )
    db_session.add_all(
        [
            HotelPhoto(hotel_id=hotel.id, url="https://example.com/second.jpg", position=2),
            HotelPhoto(hotel_id=hotel.id, url="https://example.com/first.jpg", position=0),
        ]
    )
    await db_session.commit()

    check_in = _day(5)
    check_out = _day(8)
    response = await client.post(
        "/api/v1/bookings",
        headers=auth_headers(guest),
        json={
            "room_type_id": room.id,
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat(),
            "guests": 3,
            "rooms_count": 2,
        },
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert re.fullmatch(r"STH-[A-Z0-9]{8}", data["code"])
    assert data["status"] == "confirmed"
    assert data["hotel"] == {
        "id": hotel.id,
        "name": "Отель Пик",
        "city": hotel.city,
        "address": hotel.address,
        "primary_photo": "https://example.com/first.jpg",
    }
    assert data["room_type"] == {
        "id": room.id,
        "name": "Комфорт",
        "capacity": 2,
        "beds": room.beds,
    }
    assert data["check_in"] == check_in.isoformat()
    assert data["check_out"] == check_out.isoformat()
    assert data["nights"] == 3
    assert data["guests"] == 3
    assert data["rooms_count"] == 2
    assert data["price_per_night"] == 5000.5
    assert data["total_price"] == 30003.0
    assert data["created_at"].endswith("Z")
    assert data["cancelled_at"] is None
    assert data["review_id"] is None
    assert data["can_review"] is False

    count = await db_session.scalar(select(func.count()).select_from(Booking))
    assert count == 1


async def test_create_booking_validations(client, db_session, make_user, make_hotel, make_room_type, auth_headers) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    room = await make_room_type(hotel, capacity=2, total_units=5)
    headers = auth_headers(guest)

    past = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json={
            "room_type_id": room.id,
            "check_in": _day(-1).isoformat(),
            "check_out": _day(2).isoformat(),
            "guests": 1,
        },
    )
    assert past.status_code == 400
    assert past.json() == {"detail": "Дата заезда не может быть в прошлом"}

    equal_dates = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json={
            "room_type_id": room.id,
            "check_in": _day(3).isoformat(),
            "check_out": _day(3).isoformat(),
            "guests": 1,
        },
    )
    assert equal_dates.status_code == 422

    reversed_dates = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json={
            "room_type_id": room.id,
            "check_in": _day(4).isoformat(),
            "check_out": _day(2).isoformat(),
            "guests": 1,
        },
    )
    assert reversed_dates.status_code == 422

    too_many_guests = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json={
            "room_type_id": room.id,
            "check_in": _day(5).isoformat(),
            "check_out": _day(7).isoformat(),
            "guests": 5,
            "rooms_count": 1,
        },
    )
    assert too_many_guests.status_code == 400
    assert too_many_guests.json() == {
        "detail": "Слишком много гостей для выбранного количества номеров"
    }

    missing_room = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json={
            "room_type_id": 999999,
            "check_in": _day(5).isoformat(),
            "check_out": _day(7).isoformat(),
            "guests": 1,
        },
    )
    assert missing_room.status_code == 404
    assert missing_room.json() == {"detail": "Категория номера не найдена"}

    unauthorized = await client.post(
        "/api/v1/bookings",
        json={
            "room_type_id": room.id,
            "check_in": _day(5).isoformat(),
            "check_out": _day(7).isoformat(),
            "guests": 1,
        },
    )
    assert unauthorized.status_code == 401

    count = await db_session.scalar(select(func.count()).select_from(Booking))
    assert count == 0


async def test_peak_availability_blocks_and_no_overbooking(
    client, db_session, make_user, make_hotel, make_room_type, auth_headers
) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    room = await make_room_type(hotel, capacity=4, total_units=2, price_per_night=100)
    headers = auth_headers(guest)

    async def book(room_type_id: int, ci: date, co: date, rooms_count: int = 1):
        return await client.post(
            "/api/v1/bookings",
            headers=headers,
            json={
                "room_type_id": room_type_id,
                "check_in": ci.isoformat(),
                "check_out": co.isoformat(),
                "guests": 1,
                "rooms_count": rooms_count,
            },
        )

    # Bookings on disjoint nights must not be summed by peak occupancy.
    a = await book(room.id, _day(10), _day(12))
    b = await book(room.id, _day(13), _day(15))
    assert a.status_code == 201, a.text
    assert b.status_code == 201, b.text

    assert await availability_service.peak_occupied(db_session, room.id, _day(10), _day(15)) == 1
    assert await availability_service.available_units(db_session, room.id, _day(10), _day(15)) == 1

    # rooms_count=2 cannot fit alongside the existing 1 unit on overlapping nights.
    conflict = await book(room.id, _day(10), _day(15), rooms_count=2)
    assert conflict.status_code == 409
    assert conflict.json() == {
        "detail": "На выбранные даты нет свободных номеров этой категории"
    }

    # rooms_count=1 fits: peak is 1, not 2, so 1 + 1 <= total_units (2).
    spanning = await book(room.id, _day(10), _day(15), rooms_count=1)
    assert spanning.status_code == 201, spanning.text
    assert await availability_service.peak_occupied(db_session, room.id, _day(10), _day(15)) == 2
    assert await availability_service.available_units(db_session, room.id, _day(10), _day(15)) == 0

    # Failed attempt leaves no junk behind.
    confirmed_count = await db_session.scalar(
        select(func.count())
        .select_from(Booking)
        .where(Booking.room_type_id == room.id, Booking.status == "confirmed")
    )
    assert confirmed_count == 3

    # Room blocks also consume capacity and are included in the sweep line.
    blocked_room = await make_room_type(
        hotel, name="С блокировкой", capacity=4, total_units=3, price_per_night=200
    )
    db_session.add(
        RoomBlock(
            room_type_id=blocked_room.id,
            start_date=_day(20),
            end_date=_day(22),
            quantity=2,
            note="Ремонт",
        )
    )
    await db_session.commit()

    too_big = await book(blocked_room.id, _day(20), _day(22), rooms_count=2)
    assert too_big.status_code == 409
    fits = await book(blocked_room.id, _day(20), _day(22), rooms_count=1)
    assert fits.status_code == 201, fits.text


async def test_cancel_permissions_idempotency_and_listing(
    client, make_user, make_hotel, make_room_type, auth_headers
) -> None:
    guest = await make_user(role="guest")
    other_guest = await make_user(role="guest")
    owner = await make_user(role="owner")
    other_owner = await make_user(role="owner")
    hotel = await make_hotel(owner=owner)
    room = await make_room_type(hotel, capacity=2, total_units=1, price_per_night=1000)
    guest_headers = auth_headers(guest)

    async def create(ci: date, co: date):
        return await client.post(
            "/api/v1/bookings",
            headers=guest_headers,
            json={
                "room_type_id": room.id,
                "check_in": ci.isoformat(),
                "check_out": co.isoformat(),
                "guests": 1,
                "rooms_count": 1,
            },
        )

    first = await create(_day(10), _day(12))
    assert first.status_code == 201
    first_id = first.json()["id"]

    # Dates are occupied before cancellation.
    occupied = await create(_day(10), _day(12))
    assert occupied.status_code == 409

    # Cancelling releases dates; repeated cancellation is idempotent.
    cancelled = await client.post(
        f"/api/v1/bookings/{first_id}/cancel", headers=guest_headers
    )
    assert cancelled.status_code == 200
    cancelled_data = cancelled.json()
    assert cancelled_data["status"] == "cancelled"
    assert cancelled_data["cancelled_at"] is not None
    assert cancelled_data["can_review"] is False

    repeated = await client.post(
        f"/api/v1/bookings/{first_id}/cancel", headers=guest_headers
    )
    assert repeated.status_code == 200
    assert repeated.json()["cancelled_at"] == cancelled_data["cancelled_at"]

    # Foreign guest and foreign owner cannot cancel or read the booking.
    assert (
        await client.post(
            f"/api/v1/bookings/{first_id}/cancel", headers=auth_headers(other_guest)
        )
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/bookings/{first_id}/cancel", headers=auth_headers(other_owner)
        )
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/bookings/{first_id}", headers=auth_headers(other_guest))
    ).status_code == 404
    assert (
        await client.get("/api/v1/bookings/999999", headers=guest_headers)
    ).status_code == 404

    # Freed dates can be booked again.
    rebooked = await create(_day(10), _day(12))
    assert rebooked.status_code == 201
    rebooked_id = rebooked.json()["id"]

    # The hotel owner may cancel a guest's booking.
    owner_cancelled = await client.post(
        f"/api/v1/bookings/{rebooked_id}/cancel", headers=auth_headers(owner)
    )
    assert owner_cancelled.status_code == 200
    assert owner_cancelled.json()["status"] == "cancelled"

    second = await create(_day(20), _day(22))
    assert second.status_code == 201
    second_id = second.json()["id"]

    listing = await client.get("/api/v1/bookings", headers=guest_headers)
    assert listing.status_code == 200
    items = listing.json()
    assert [item["id"] for item in items] == [second_id, rebooked_id, first_id]

    cancelled_only = await client.get(
        "/api/v1/bookings", params={"status": "cancelled"}, headers=guest_headers
    )
    assert cancelled_only.status_code == 200
    assert {item["id"] for item in cancelled_only.json()} == {first_id, rebooked_id}
    assert all(item["status"] == "cancelled" for item in cancelled_only.json())

    confirmed_only = await client.get(
        "/api/v1/bookings", params={"status": "confirmed"}, headers=guest_headers
    )
    assert confirmed_only.status_code == 200
    assert [item["id"] for item in confirmed_only.json()] == [second_id]

    bad_status = await client.get(
        "/api/v1/bookings", params={"status": "unknown"}, headers=guest_headers
    )
    assert bad_status.status_code == 422

    other_listing = await client.get(
        "/api/v1/bookings", headers=auth_headers(other_guest)
    )
    assert other_listing.status_code == 200
    assert other_listing.json() == []


async def test_reviews_and_can_review_flag(
    client, db_session, make_user, make_hotel, make_room_type, auth_headers
) -> None:
    guest = await make_user(role="guest", full_name="Иван Иванов")
    other_guest = await make_user(role="guest")
    hotel = await make_hotel(name="Отель Отзывов")
    room = await make_room_type(hotel, capacity=2, total_units=5, price_per_night=1000)
    guest_headers = auth_headers(guest)

    completed = await _make_booking_row(
        db_session,
        code="SH-OLD00001",
        user=guest,
        hotel=hotel,
        room_type=room,
        check_in=_day(-5),
        check_out=_day(-2),
    )
    future = await _make_booking_row(
        db_session,
        code="SH-FUT00002",
        user=guest,
        hotel=hotel,
        room_type=room,
        check_in=_day(2),
        check_out=_day(4),
    )
    cancelled_booking = await _make_booking_row(
        db_session,
        code="SH-CAN00003",
        user=guest,
        hotel=hotel,
        room_type=room,
        check_in=_day(-5),
        check_out=_day(-2),
        status="cancelled",
    )

    completed_view = await client.get(
        f"/api/v1/bookings/{completed.id}", headers=guest_headers
    )
    assert completed_view.status_code == 200
    assert completed_view.json()["can_review"] is True
    assert completed_view.json()["review_id"] is None

    future_view = await client.get(
        f"/api/v1/bookings/{future.id}", headers=guest_headers
    )
    assert future_view.json()["can_review"] is False

    created = await client.post(
        "/api/v1/reviews",
        headers=guest_headers,
        json={
            "booking_id": completed.id,
            "rating": 9,
            "comment": "  Отличный отель  ",
        },
    )
    assert created.status_code == 201, created.text
    review = created.json()
    assert review["hotel_id"] == hotel.id
    assert review["user"] == {"id": guest.id, "full_name": "Иван Иванов"}
    assert review["rating"] == 9
    assert review["comment"] == "Отличный отель"
    assert review["created_at"].endswith("Z")

    after_review = await client.get(
        f"/api/v1/bookings/{completed.id}", headers=guest_headers
    )
    assert after_review.json()["review_id"] == review["id"]
    assert after_review.json()["can_review"] is False

    duplicate = await client.post(
        "/api/v1/reviews",
        headers=guest_headers,
        json={"booking_id": completed.id, "rating": 8, "comment": "Ещё один отзыв"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "Вы уже оставили отзыв"}

    future_review = await client.post(
        "/api/v1/reviews",
        headers=guest_headers,
        json={"booking_id": future.id, "rating": 8, "comment": "Рано отзываться"},
    )
    assert future_review.status_code == 400
    assert future_review.json() == {
        "detail": "Отзыв можно оставить после окончания проживания"
    }

    cancelled_review = await client.post(
        "/api/v1/reviews",
        headers=guest_headers,
        json={"booking_id": cancelled_booking.id, "rating": 8, "comment": "Отменённая бронь"},
    )
    assert cancelled_review.status_code == 400
    assert cancelled_review.json() == {
        "detail": "Отзыв можно оставить только после подтверждённого проживания"
    }

    foreign_review = await client.post(
        "/api/v1/reviews",
        headers=auth_headers(other_guest),
        json={"booking_id": completed.id, "rating": 8, "comment": "Чужой отзыв"},
    )
    assert foreign_review.status_code == 404
    assert foreign_review.json() == {"detail": "Бронирование не найдено"}

    missing_booking = await client.post(
        "/api/v1/reviews",
        headers=guest_headers,
        json={"booking_id": 999999, "rating": 8, "comment": "Нет брони"},
    )
    assert missing_booking.status_code == 404

    for bad_rating in (0, 11):
        bad = await client.post(
            "/api/v1/reviews",
            headers=guest_headers,
            json={
                "booking_id": future.id,
                "rating": bad_rating,
                "comment": "Оценка вне диапазона",
            },
        )
        assert bad.status_code == 422

    for bad_comment in ("   ", "ok"):
        bad = await client.post(
            "/api/v1/reviews",
            headers=guest_headers,
            json={"booking_id": future.id, "rating": 8, "comment": bad_comment},
        )
        assert bad.status_code in (400, 422)

    too_long = await client.post(
        "/api/v1/reviews",
        headers=guest_headers,
        json={"booking_id": future.id, "rating": 8, "comment": "x" * 2001},
    )
    assert too_long.status_code == 422

    unauthorized = await client.post(
        "/api/v1/reviews",
        json={"booking_id": completed.id, "rating": 8, "comment": "Без токена"},
    )
    assert unauthorized.status_code == 401

    # Recalculate hotel aggregate on a second review.
    second_completed = await _make_booking_row(
        db_session,
        code="SH-OLD00004",
        user=guest,
        hotel=hotel,
        room_type=room,
        check_in=_day(-4),
        check_out=_day(-1),
    )
    second_review = await client.post(
        "/api/v1/reviews",
        headers=guest_headers,
        json={"booking_id": second_completed.id, "rating": 8, "comment": "Хорошо"},
    )
    assert second_review.status_code == 201

    hotel_id = hotel.id
    db_session.expire_all()
    refreshed_hotel = await db_session.get(Hotel, hotel_id)
    assert refreshed_hotel is not None
    assert refreshed_hotel.reviews_count == 2
    assert refreshed_hotel.rating == Decimal("8.5")

    total_reviews = await db_session.scalar(select(func.count()).select_from(Review))
    assert total_reviews == 2


async def test_promo_max_uses_one_sequential_rejects_second_booking(
    client,
    db_session,
    make_user,
    make_hotel,
    make_room_type,
    auth_headers,
) -> None:
    guest = await make_user(role="guest")
    hotel = await make_hotel()
    room_a = await make_room_type(hotel, name="A", total_units=2, price_per_night=1000)
    room_b = await make_room_type(hotel, name="B", total_units=2, price_per_night=2000)
    today = datetime.now(UTC).date()
    promo = PromoCode(
        hotel_id=hotel.id,
        code="ONCEONLY",
        discount_type="percent",
        discount_value=Decimal("10.00"),
        valid_from=today - timedelta(days=1),
        valid_until=today + timedelta(days=30),
        max_uses=1,
        used_count=0,
        is_active=True,
    )
    db_session.add(promo)
    await db_session.commit()
    await db_session.refresh(promo)
    promo_id = promo.id
    headers = auth_headers(guest)
    check_in = _day(10)
    check_out = _day(12)

    first = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json={
            "room_type_id": room_a.id,
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat(),
            "guests": 1,
            "rooms_count": 1,
            "promo_code": "ONCEONLY",
        },
    )
    assert first.status_code == 201, first.text
    assert first.json()["promo_code"] == "ONCEONLY"
    assert first.json()["discount_amount"] == 200.0
    assert first.json()["total_price"] == 1800.0

    second = await client.post(
        "/api/v1/bookings",
        headers=headers,
        json={
            "room_type_id": room_b.id,
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat(),
            "guests": 1,
            "rooms_count": 1,
            "promo_code": "ONCEONLY",
        },
    )
    assert second.status_code == 409, second.text
    assert second.json() == {"detail": "Лимит использований промокода исчерпан"}

    db_session.expire_all()
    refreshed = await db_session.get(PromoCode, promo_id)
    assert refreshed is not None
    assert refreshed.used_count == 1
    confirmed_count = await db_session.scalar(
        select(func.count()).select_from(Booking).where(Booking.status == "confirmed")
    )
    total_count = await db_session.scalar(select(func.count()).select_from(Booking))
    assert confirmed_count == 1
    assert total_count == 1


POSTGRES_URL = os.getenv("TEST_DATABASE_URL")


@pytest.mark.postgres
@pytest.mark.skipif(
    not POSTGRES_URL,
    reason="TEST_DATABASE_URL не задан; конкурентный тест требует PostgreSQL",
)
async def test_concurrent_booking_on_postgres() -> None:
    """Two simultaneous requests for the last unit: exactly one 201, one 409."""
    assert POSTGRES_URL is not None
    pg_engine = create_async_engine(POSTGRES_URL, future=True)
    session_factory = async_sessionmaker(
        bind=pg_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    try:
        async with pg_engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
            await connection.run_sync(Base.metadata.create_all)

        async with session_factory() as setup:
            guest = User(
                email="race@example.com",
                password_hash=hash_password("Password123!"),
                full_name="Гость Гонки",
                role="guest",
            )
            owner = User(
                email="race-owner@example.com",
                password_hash=hash_password("Password123!"),
                full_name="Владелец Гонки",
                role="owner",
            )
            setup.add_all([guest, owner])
            await setup.flush()

            hotel = Hotel(
                owner_id=owner.id,
                name="Отель Гонки",
                city="Москва",
                address="ул. Конкурентная, 1",
                stars=4,
            )
            setup.add(hotel)
            await setup.flush()

            room_type = RoomType(
                hotel_id=hotel.id,
                name="Последний номер",
                capacity=2,
                beds="1 двуспальная кровать",
                size_m2=Decimal("20.0"),
                price_per_night=Decimal("5000.00"),
                total_units=1,
            )
            setup.add(room_type)
            await setup.commit()
            guest_id = guest.id
            room_type_id = room_type.id

        application = create_app()

        async def _override_get_db():
            async with session_factory() as session:
                try:
                    yield session
                except Exception:
                    await session.rollback()
                    raise

        application.dependency_overrides[get_db] = _override_get_db
        headers = {"Authorization": f"Bearer {create_access_token(guest_id, role='guest')}"}
        check_in = _day(30)
        check_out = _day(32)
        payload = {
            "room_type_id": room_type_id,
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat(),
            "guests": 2,
            "rooms_count": 1,
        }

        barrier = asyncio.Barrier(2)

        async def attempt() -> tuple[int, dict]:
            transport = ASGITransport(app=application)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                await barrier.wait()
                response = await client.post(
                    "/api/v1/bookings", headers=headers, json=payload
                )
                return response.status_code, response.json()

        (status_one, body_one), (status_two, body_two) = await asyncio.gather(
            attempt(), attempt()
        )
        statuses = sorted([status_one, status_two])
        assert statuses == [201, 409], (status_one, body_one, status_two, body_two)

        for code, body in ((status_one, body_one), (status_two, body_two)):
            if code == 409:
                assert body == {
                    "detail": "На выбранные даты нет свободных номеров этой категории"
                }
            else:
                assert re.fullmatch(r"STH-[A-Z0-9]{8}", body["code"])
                assert body["status"] == "confirmed"

        async with session_factory() as check_session:
            confirmed_count = await check_session.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.status == "confirmed")
            )
            total_count = await check_session.scalar(
                select(func.count()).select_from(Booking)
            )
            assert confirmed_count == 1
            assert total_count == 1
    finally:
        async with pg_engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await pg_engine.dispose()


@pytest.mark.postgres
@pytest.mark.skipif(
    not POSTGRES_URL,
    reason="TEST_DATABASE_URL не задан; конкурентный тест требует PostgreSQL",
)
async def test_concurrent_promo_max_uses_one_on_postgres() -> None:
    """Two parallel bookings on different categories race for one promo use."""
    assert POSTGRES_URL is not None
    pg_engine = create_async_engine(POSTGRES_URL, future=True)
    session_factory = async_sessionmaker(
        bind=pg_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    try:
        async with pg_engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
            await connection.run_sync(Base.metadata.create_all)

        async with session_factory() as setup:
            guest = User(
                email="promo-race@example.com",
                password_hash=hash_password("Password123!"),
                full_name="Гость Промо Гонки",
                role="guest",
            )
            owner = User(
                email="promo-race-owner@example.com",
                password_hash=hash_password("Password123!"),
                full_name="Владелец Промо Гонки",
                role="owner",
            )
            setup.add_all([guest, owner])
            await setup.flush()

            hotel = Hotel(
                owner_id=owner.id,
                name="Отель Промо Гонки",
                city="Москва",
                address="ул. Промо, 1",
                stars=4,
            )
            setup.add(hotel)
            await setup.flush()

            room_a = RoomType(
                hotel_id=hotel.id,
                name="Категория A",
                capacity=2,
                beds="1 двуспальная кровать",
                size_m2=Decimal("20.0"),
                price_per_night=Decimal("5000.00"),
                total_units=5,
            )
            room_b = RoomType(
                hotel_id=hotel.id,
                name="Категория B",
                capacity=2,
                beds="1 двуспальная кровать",
                size_m2=Decimal("20.0"),
                price_per_night=Decimal("7000.00"),
                total_units=5,
            )
            setup.add_all([room_a, room_b])
            await setup.flush()

            today = datetime.now(UTC).date()
            promo = PromoCode(
                hotel_id=hotel.id,
                code="PGONCE",
                discount_type="percent",
                discount_value=Decimal("10.00"),
                valid_from=today - timedelta(days=1),
                valid_until=today + timedelta(days=30),
                max_uses=1,
                used_count=0,
                is_active=True,
            )
            setup.add(promo)
            await setup.commit()
            guest_id = guest.id
            room_a_id = room_a.id
            room_b_id = room_b.id
            promo_id = promo.id

        application = create_app()

        async def _override_get_db():
            async with session_factory() as session:
                try:
                    yield session
                except Exception:
                    await session.rollback()
                    raise

        application.dependency_overrides[get_db] = _override_get_db
        headers = {"Authorization": f"Bearer {create_access_token(guest_id, role='guest')}"}
        check_in = _day(30)
        check_out = _day(32)
        payloads = [
            {
                "room_type_id": room_a_id,
                "check_in": check_in.isoformat(),
                "check_out": check_out.isoformat(),
                "guests": 2,
                "rooms_count": 1,
                "promo_code": "PGONCE",
            },
            {
                "room_type_id": room_b_id,
                "check_in": check_in.isoformat(),
                "check_out": check_out.isoformat(),
                "guests": 2,
                "rooms_count": 1,
                "promo_code": "PGONCE",
            },
        ]

        barrier = asyncio.Barrier(2)

        async def attempt(payload: dict) -> tuple[int, dict]:
            transport = ASGITransport(app=application)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                await barrier.wait()
                response = await client.post(
                    "/api/v1/bookings", headers=headers, json=payload
                )
                return response.status_code, response.json()

        results = await asyncio.gather(*(attempt(payload) for payload in payloads))
        statuses = sorted(code for code, _ in results)
        assert statuses == [201, 409], results

        for code, body in results:
            if code == 409:
                assert body == {"detail": "Лимит использований промокода исчерпан"}
            else:
                assert body["status"] == "confirmed"
                assert body["promo_code"] == "PGONCE"
                assert body["discount_amount"] > 0

        async with session_factory() as check_session:
            confirmed_count = await check_session.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.status == "confirmed")
            )
            total_count = await check_session.scalar(
                select(func.count()).select_from(Booking)
            )
            promo = await check_session.get(PromoCode, promo_id)
            assert promo is not None
            assert promo.used_count == 1
            assert confirmed_count == 1
            assert total_count == 1
    finally:
        async with pg_engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await pg_engine.dispose()
