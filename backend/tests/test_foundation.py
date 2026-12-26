"""Foundation tests: app wiring, schemas/models, auth helpers, seed and migrations."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import models, schemas
from app.models import (
    Amenity,
    Booking,
    Favorite,
    Hotel,
    HotelPhoto,
    PromoCode,
    Review,
    RoomBlock,
    RoomType,
    SeasonalPrice,
    User,
)
from app.security import (
    TokenExpiredError,
    create_access_token,
    decode_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.seed import seed_data


async def test_health(client) -> None:
    response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_openapi_and_docs(client) -> None:
    docs = await client.get("/api/docs")
    assert docs.status_code == 200
    redoc = await client.get("/api/redoc")
    assert redoc.status_code == 200

    response = await client.get("/api/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    assert spec["info"]["title"] == "StayHub API"
    paths = spec["paths"]
    expected_paths = {
        "/api/health",
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/auth/me",
        "/api/v1/users/me",
        "/api/v1/amenities",
        "/api/v1/cities",
        "/api/v1/hotels",
        "/api/v1/hotels/{hotel_id}",
        "/api/v1/hotels/{hotel_id}/reviews",
        "/api/v1/hotels/{hotel_id}/favorite",
        "/api/v1/favorites",
        "/api/v1/favorites/ids",
        "/api/v1/bookings",
        "/api/v1/bookings/{booking_id}",
        "/api/v1/bookings/{booking_id}/cancel",
        "/api/v1/reviews",
        "/api/v1/owner/hotels",
        "/api/v1/owner/hotels/{hotel_id}",
        "/api/v1/owner/hotels/{hotel_id}/rooms",
        "/api/v1/owner/rooms/{room_type_id}",
        "/api/v1/owner/rooms/{room_type_id}/blocks",
        "/api/v1/owner/blocks/{block_id}",
        "/api/v1/owner/bookings",
        "/api/v1/owner/bookings/{booking_id}",
        "/api/v1/owner/stats",
    }
    assert expected_paths <= set(paths)
    assert "post" in paths["/api/v1/hotels/{hotel_id}/favorite"]
    assert "delete" in paths["/api/v1/hotels/{hotel_id}/favorite"]
    assert "get" not in paths["/api/v1/hotels/{hotel_id}/favorite"]


def test_models_and_schemas_importable() -> None:
    table_names = set(models.Base.metadata.tables)
    assert table_names == {
        "users",
        "amenities",
        "hotels",
        "hotel_photos",
        "hotel_amenities",
        "room_types",
        "room_type_amenities",
        "bookings",
        "reviews",
        "favorites",
        "room_blocks",
        "seasonal_prices",
        "promo_codes",
    }
    required_schema_names = [
        "Role",
        "BookingStatus",
        "PromoDiscountType",
        "UserOut",
        "RegisterRequest",
        "LoginRequest",
        "TokenResponse",
        "ProfileUpdateRequest",
        "AmenityOut",
        "CityOut",
        "PhotoOut",
        "RoomTypeOut",
        "RoomTypeCreateRequest",
        "RoomTypeUpdateRequest",
        "RoomBlockOut",
        "RoomBlockCreateRequest",
        "SeasonalPriceOut",
        "SeasonalPriceCreateRequest",
        "SeasonalPriceUpdateRequest",
        "PromoCodeOut",
        "PromoCodeCreateRequest",
        "PromoCodeUpdateRequest",
        "DailyPriceOut",
        "PromoApplicationOut",
        "PriceQuoteOut",
        "HotelSummary",
        "HotelDetail",
        "HotelCreateRequest",
        "HotelUpdateRequest",
        "HotelSearchResponse",
        "ReviewCreateRequest",
        "ReviewOut",
        "ReviewPage",
        "FavoriteState",
        "BookingCreateRequest",
        "BookingHotelInfo",
        "BookingRoomTypeInfo",
        "BookingOut",
        "OwnerGuestInfo",
        "OwnerBookingOut",
        "OwnerBookingPage",
        "OwnerBookingUpdateRequest",
        "OwnerHotelSummary",
        "OwnerStatsResponse",
        "RevenueByDay",
        "BookingsByStatus",
        "OccupancyByHotel",
        "TopRoom",
        "MessageOut",
    ]
    for name in required_schema_names:
        assert hasattr(schemas, name), f"Missing schema {name}"

    # Contract aliases
    assert schemas.AuthResponse is schemas.TokenResponse
    assert schemas.User is schemas.UserOut
    assert schemas.OwnerStats is schemas.OwnerStatsResponse


def test_schema_validation_and_serialization() -> None:
    request = schemas.RegisterRequest(
        email="  USER@Example.COM ",
        password="Password123!",
        full_name="  Иван  ",
        phone="",
        role="owner",
    )
    assert request.email == "user@example.com"
    assert request.full_name == "Иван"
    assert request.phone is None
    assert request.role == schemas.UserRole.owner

    with pytest.raises(Exception):
        schemas.RegisterRequest(
            email="bad-email", password="short", full_name="Name"
        )

    with pytest.raises(Exception):
        schemas.BookingCreateRequest(
            room_type_id=1,
            check_in=date(2027, 1, 10),
            check_out=date(2027, 1, 10),
            guests=1,
        )

    with pytest.raises(Exception):
        schemas.ReviewCreateRequest(booking_id=1, rating=11, comment="ok")

    with pytest.raises(Exception):
        schemas.ReviewCreateRequest(booking_id=1, rating=8, comment="   ")

    with pytest.raises(Exception):
        schemas.RoomBlockCreateRequest(
            start_date=date(2027, 1, 10),
            end_date=date(2027, 1, 5),
            quantity=1,
        )

    with pytest.raises(Exception):
        schemas.OwnerBookingUpdateRequest(status="confirmed")

    promo = schemas.PromoCodeCreateRequest(
        code="  welcome-10 ",
        discount_type=schemas.PromoDiscountType.percent,
        discount_value=10,
        valid_from=date(2026, 1, 1),
        valid_until=date(2026, 12, 31),
    )
    assert promo.code == "WELCOME-10"
    assert promo.discount_type == schemas.PromoDiscountType.percent
    assert promo.max_uses is None
    assert promo.is_active is True

    with pytest.raises(Exception, match="Код должен содержать"):
        schemas.PromoCodeCreateRequest(
            code="ab",
            discount_type="percent",
            discount_value=5,
            valid_from=date(2026, 1, 1),
            valid_until=date(2026, 12, 31),
        )
    with pytest.raises(Exception, match="Скидка в процентах"):
        schemas.PromoCodeCreateRequest(
            code="BADPERCENT",
            discount_type="percent",
            discount_value=101,
            valid_from=date(2026, 1, 1),
            valid_until=date(2026, 12, 31),
        )
    with pytest.raises(Exception, match="Дата начала действия"):
        schemas.PromoCodeCreateRequest(
            code="BADDATES",
            discount_type="fixed",
            discount_value=100,
            valid_from=date(2026, 2, 1),
            valid_until=date(2026, 1, 1),
        )

    seasonal = schemas.SeasonalPriceCreateRequest(
        start_date=date(2027, 1, 1),
        end_date=date(2027, 1, 5),
        price_per_night=9000,
        label="  Праздники  ",
    )
    assert seasonal.label == "Праздники"
    assert schemas.SeasonalPriceCreateRequest(
        start_date=date(2027, 1, 1),
        end_date=date(2027, 1, 5),
        price_per_night=0,
        label="   ",
    ).label is None
    with pytest.raises(Exception, match="Дата начала должна быть раньше"):
        schemas.SeasonalPriceCreateRequest(
            start_date=date(2027, 1, 5),
            end_date=date(2027, 1, 5),
            price_per_night=100,
        )

    booking_request = schemas.BookingCreateRequest(
        room_type_id=1,
        check_in=date(2027, 1, 1),
        check_out=date(2027, 1, 2),
        guests=1,
        promo_code="  stay10 ",
    )
    assert booking_request.promo_code == "STAY10"
    assert schemas.BookingCreateRequest(
        room_type_id=1,
        check_in=date(2027, 1, 1),
        check_out=date(2027, 1, 2),
        guests=1,
        promo_code="   ",
    ).promo_code is None

    dt = datetime(2026, 12, 26, 10, 30, 15, 123456, tzinfo=UTC)
    user_out = schemas.UserOut(
        id=1,
        email="u@example.com",
        full_name="User",
        phone=None,
        role=schemas.UserRole.guest,
        created_at=dt,
    )
    dumped = user_out.model_dump(mode="json")
    assert dumped["created_at"] == "2026-12-26T10:30:15Z"
    assert dumped["role"] == "guest"

    stats = schemas.OwnerStatsResponse(
        period_days=30,
        from_date=date(2026, 11, 27),
        to_date=date(2026, 12, 26),
        total_revenue=0.0,
        revenue_this_month=0.0,
        bookings_count=0,
        active_bookings_count=0,
        cancelled_bookings_count=0,
        occupancy_rate=0.0,
        average_rating=0.0,
        hotels_count=0,
        rooms_count=0,
        revenue_by_day=[schemas.RevenueByDay(date=date(2026, 11, 27), revenue=0.0)],
        bookings_by_status=[
            schemas.BookingsByStatus(status=schemas.BookingStatus.confirmed, count=0),
            schemas.BookingsByStatus(status=schemas.BookingStatus.cancelled, count=0),
        ],
        occupancy_by_hotel=[],
        top_rooms=[],
    )
    assert stats.model_dump(mode="json")["from_date"] == "2026-11-27"


def test_password_hashing_and_jwt() -> None:
    password = "Secret123!"
    hashed = hash_password(password)
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrong", hashed) is False
    assert verify_password(password, "not-a-hash") is False

    token = create_access_token(42, role="guest")
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "42"
    assert payload["role"] == "guest"
    assert "exp" in payload

    assert decode_access_token("not.a.token") is None
    with pytest.raises(TokenExpiredError):
        decode_token(create_access_token(42, expires_delta=timedelta(seconds=-5)))
    assert decode_access_token(create_access_token(42, expires_delta=timedelta(seconds=-5))) is None


async def test_auth_dependencies_and_endpoint_statuses(client, make_user, auth_headers) -> None:
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json() == {"detail": "Требуется авторизация"}

    response = await client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer invalid-token"}
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Недействительный токен"}

    guest = await make_user(role="guest")
    response = await client.get("/api/v1/auth/me", headers=auth_headers(guest))
    assert response.status_code == 200
    assert response.json()["role"] == "guest"

    response = await client.get("/api/v1/owner/hotels", headers=auth_headers(guest))
    assert response.status_code == 403
    assert response.json() == {"detail": "Недостаточно прав"}

    owner = await make_user(role="owner")
    response = await client.get("/api/v1/owner/hotels", headers=auth_headers(owner))
    assert response.status_code == 200
    assert response.json() == []
    response = await client.get(
        "/api/v1/owner/stats?period=15", headers=auth_headers(owner)
    )
    assert response.status_code == 422

    response = await client.get(
        "/api/v1/hotels", headers={"Authorization": "Bearer invalid-token"}
    )
    assert response.status_code == 401
    response = await client.get("/api/v1/hotels")
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0

    response = await client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


async def test_orm_basic_crud(db_session: AsyncSession, make_user) -> None:
    user = await make_user(email="crud@example.com", role="guest")
    owner = await make_user(email="owner-crud@example.com", role="owner")

    amenity = Amenity(code="wifi", name="Wi-Fi", icon="Wifi")
    db_session.add(amenity)
    await db_session.flush()

    hotel = Hotel(
        owner_id=owner.id,
        name="CRUD Отель",
        city="Москва",
        address="ул. Круд, 1",
        stars=4,
        description="Описание",
        amenities=[amenity],
    )
    db_session.add(hotel)
    await db_session.flush()

    photo = HotelPhoto(
        hotel_id=hotel.id,
        url="https://images.unsplash.com/photo-1?auto=format&fit=crop&w=1200&q=80",
        alt="Фото",
        position=0,
    )
    room = RoomType(
        hotel_id=hotel.id,
        name="Стандарт",
        description="Номер",
        capacity=2,
        beds="1 кровать",
        size_m2=Decimal("22.5"),
        price_per_night=Decimal("7500.50"),
        total_units=4,
        amenities=[amenity],
    )
    db_session.add_all([photo, room])
    await db_session.flush()

    check_in = date(2027, 1, 10)
    check_out = date(2027, 1, 12)
    booking = Booking(
        code="SH-TEST0001",
        user_id=user.id,
        hotel_id=hotel.id,
        room_type_id=room.id,
        check_in=check_in,
        check_out=check_out,
        nights=2,
        guests=2,
        rooms_count=1,
        price_per_night=Decimal("7500.50"),
        total_price=Decimal("15001.00"),
        status="confirmed",
    )
    db_session.add(booking)
    await db_session.flush()

    review = Review(
        booking_id=booking.id,
        user_id=user.id,
        hotel_id=hotel.id,
        rating=9,
        comment="Отличный отель",
    )
    favorite = Favorite(user_id=user.id, hotel_id=hotel.id)
    block = RoomBlock(
        room_type_id=room.id,
        start_date=date(2027, 1, 20),
        end_date=date(2027, 1, 22),
        quantity=1,
        note="Ремонт",
    )
    db_session.add_all([review, favorite, block])
    await db_session.commit()
    hotel_id = hotel.id
    booking_id = booking.id
    db_session.expunge_all()

    loaded = await db_session.get(Hotel, hotel_id)
    assert loaded is not None
    assert loaded.owner.email == "owner-crud@example.com"
    assert [a.code for a in loaded.amenities] == ["wifi"]
    assert len(loaded.photos) == 1
    assert len(loaded.room_types) == 1

    loaded_booking = await db_session.get(Booking, booking_id)
    assert loaded_booking is not None
    assert loaded_booking.review is not None
    assert loaded_booking.review.rating == 9
    assert loaded_booking.hotel.name == "CRUD Отель"
    assert loaded_booking.review_id == loaded_booking.review.id
    assert loaded_booking.can_review is False
    assert loaded.primary_photo == photo.url
    assert loaded.amenity_codes == ["wifi"]

    # Serialization of ORM objects through Pydantic schemas
    user_schema = schemas.UserOut.model_validate(user)
    assert user_schema.model_dump(mode="json")["role"] == "guest"
    assert user_schema.model_dump(mode="json")["created_at"].endswith("Z")
    amenity_schema = schemas.AmenityOut.model_validate(amenity)
    assert amenity_schema.code == "wifi"
    photo_schema = schemas.PhotoOut.model_validate(photo)
    assert photo_schema.position == 0
    booking_schema = schemas.BookingOut.model_validate(loaded_booking)
    booking_dumped = booking_schema.model_dump(mode="json")
    assert booking_dumped["status"] == "confirmed"
    assert booking_dumped["review_id"] == loaded_booking.review_id
    assert booking_dumped["can_review"] is False
    assert booking_dumped["hotel"]["primary_photo"] == photo.url
    owner_booking_schema = schemas.OwnerBookingOut.model_validate(loaded_booking)
    assert owner_booking_schema.guest.email == "crud@example.com"
    assert owner_booking_schema.hotel_id == hotel_id

    # Constraints enforce uniqueness
    duplicate = User(
        email="crud@example.com",
        password_hash="x",
        full_name="Dup",
        role="guest",
    )
    db_session.add(duplicate)
    with pytest.raises(Exception):
        await db_session.flush()
    await db_session.rollback()


async def test_seed_data_and_idempotency(db_session: AsyncSession) -> None:
    created = await seed_data(db_session, today=date.today())
    assert created is True
    await db_session.commit()

    async def _count(model) -> int:
        result = await db_session.execute(select(func.count()).select_from(model))
        return int(result.scalar_one())

    assert await _count(User) == 4
    assert await _count(Amenity) == 14
    assert await _count(Hotel) == 6
    assert await _count(RoomType) == 21
    assert await _count(Booking) == 28
    assert await _count(Review) == 19
    assert await _count(Favorite) == 4
    assert await _count(SeasonalPrice) == 5
    assert await _count(PromoCode) == 3

    users_result = await db_session.execute(select(User))
    users = {user.email: user for user in users_result.scalars().all()}
    assert set(users) == {
        "guest@stayhub.ru",
        "anna@stayhub.ru",
        "owner@stayhub.ru",
        "owner2@stayhub.ru",
    }
    assert verify_password("Guest123!", users["guest@stayhub.ru"].password_hash)
    assert verify_password("Owner123!", users["owner@stayhub.ru"].password_hash)
    assert users["owner@stayhub.ru"].role == "owner"
    assert users["guest@stayhub.ru"].role == "guest"

    hotels_result = await db_session.execute(select(Hotel))
    hotels = {hotel.name: hotel for hotel in hotels_result.scalars().all()}
    expected_ratings = {
        "Гранд Аврора Москва": (Decimal("9.3"), 3),
        "Сити Лофт Хотел": (Decimal("8.7"), 3),
        "Балтика Палас": (Decimal("9.0"), 4),
        "Сочи Ривьера Резорт": (Decimal("9.5"), 4),
        "Казань Кремль Отель": (Decimal("8.3"), 3),
        "Невский Буттик": (Decimal("8.0"), 2),
    }
    for name, (rating, reviews_count) in expected_ratings.items():
        assert Decimal(hotels[name].rating).quantize(Decimal("0.1")) == rating
        assert hotels[name].reviews_count == reviews_count

    assert sum(1 for h in hotels.values() if h.owner_id == users["owner@stayhub.ru"].id) == 4
    assert sum(1 for h in hotels.values() if h.owner_id == users["owner2@stayhub.ru"].id) == 2

    cities_result = await db_session.execute(
        select(Hotel.city, func.count(Hotel.id)).group_by(Hotel.city)
    )
    cities = dict(cities_result.all())
    assert cities == {
        "Москва": 2,
        "Санкт-Петербург": 2,
        "Сочи": 1,
        "Казань": 1,
    }

    bookings_result = await db_session.execute(select(Booking))
    bookings = {booking.code: booking for booking in bookings_result.scalars().all()}
    guest_id = users["guest@stayhub.ru"].id
    today = date.today()
    reviewable_codes = {
        code
        for code, booking in bookings.items()
        if booking.user_id == guest_id
        and booking.status == "confirmed"
        and booking.check_out <= today
        and booking.review is None
    }
    assert reviewable_codes == {"SH-SEED-B007", "SH-SEED-B012"}

    future_codes = {
        code
        for code, booking in bookings.items()
        if booking.user_id == guest_id
        and booking.status == "confirmed"
        and booking.check_in > today
    }
    assert {"SH-SEED-B017", "SH-SEED-B027"} <= future_codes
    assert bookings["SH-SEED-B026"].status == "cancelled"
    assert bookings["SH-SEED-B026"].cancelled_at is not None

    seasonals_result = await db_session.execute(select(SeasonalPrice))
    seasonals = {(s.room_type_id, s.start_date, s.end_date): s for s in seasonals_result.scalars().all()}
    assert len(seasonals) == 5
    assert any(s.label == "Новогодние праздники" for s in seasonals.values())
    assert any(s.label == "Высокий летний сезон" for s in seasonals.values())

    promos_result = await db_session.execute(select(PromoCode))
    promos = {promo.code: promo for promo in promos_result.scalars().all()}
    assert set(promos) == {"NEWYEAR10", "FIX1000", "SUMMER5"}
    assert promos["NEWYEAR10"].discount_type == "percent"
    assert promos["NEWYEAR10"].discount_value == Decimal("10.00")
    assert promos["NEWYEAR10"].used_count == 1
    assert promos["NEWYEAR10"].is_active is True
    assert promos["FIX1000"].discount_type == "fixed"
    assert promos["FIX1000"].used_count == 0
    assert promos["SUMMER5"].max_uses == 2
    assert promos["SUMMER5"].used_count == 0

    b028 = bookings["SH-SEED-B028"]
    assert b028.status == "confirmed"
    assert b028.check_in == date(2027, 12, 27)
    assert b028.check_out == date(2027, 12, 30)
    assert b028.price_per_night == Decimal("29000.00")
    assert b028.base_subtotal == Decimal("72000.00")
    assert b028.subtotal == Decimal("87000.00")
    assert b028.discount_amount == Decimal("8700.00")
    assert b028.total_price == Decimal("78300.00")
    assert b028.promo_code == "NEWYEAR10"
    assert b028.promo_code_id == promos["NEWYEAR10"].id
    assert b028.daily_prices is not None
    assert len(b028.daily_prices) == 3
    assert all(day["base_price"] == 24000.0 for day in b028.daily_prices)
    assert all(day["price_per_night"] == 29000.0 for day in b028.daily_prices)
    assert all(day["seasonal_label"] == "Новогодние праздники" for day in b028.daily_prices)

    b027 = bookings["SH-SEED-B027"]
    assert b027.base_subtotal == b027.subtotal == b027.total_price
    assert b027.discount_amount == Decimal("0.00")
    assert b027.promo_code is None and b027.promo_code_id is None
    assert b027.daily_prices is not None and len(b027.daily_prices) == b027.nights
    assert all(day["price_per_night"] == float(b027.price_per_night) for day in b027.daily_prices)

    # Idempotent second run: returns False and leaves data unchanged.
    second = await seed_data(db_session, today=date.today())
    assert second is False
    await db_session.commit()
    assert await _count(User) == 4
    assert await _count(Hotel) == 6
    assert await _count(Booking) == 28
    assert await _count(Review) == 19
    assert await _count(SeasonalPrice) == 5
    assert await _count(PromoCode) == 3


def test_alembic_initial_migration(tmp_path: Path) -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    db_file = tmp_path / "alembic_test.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file}"

    upgrade = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend_dir,
        env=env,
        capture_output=True,
        text=True,
    )
    assert upgrade.returncode == 0, upgrade.stdout + upgrade.stderr

    expected_tables = {
        "users",
        "amenities",
        "hotels",
        "hotel_photos",
        "hotel_amenities",
        "room_types",
        "room_type_amenities",
        "bookings",
        "reviews",
        "favorites",
        "room_blocks",
        "seasonal_prices",
        "promo_codes",
        "alembic_version",
    }
    connection = sqlite3.connect(db_file)
    try:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert expected_tables <= tables
        indexes = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='index'")
        }
        assert "ix_hotels_city_lower" in indexes
        assert "ix_bookings_room_dates_confirmed" in indexes
        assert "ix_seasonal_prices_room_dates" in indexes
        assert "ix_promo_codes_hotel_id" in indexes
        revision = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        assert revision == ("0002_seasonal_prices_promos",)
    finally:
        connection.close()

    downgrade = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "base"],
        cwd=backend_dir,
        env=env,
        capture_output=True,
        text=True,
    )
    assert downgrade.returncode == 0, downgrade.stdout + downgrade.stderr

    connection = sqlite3.connect(db_file)
    try:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert (expected_tables - {"alembic_version"}).isdisjoint(tables)
    finally:
        connection.close()
