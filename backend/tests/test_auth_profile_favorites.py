"""Tests for auth, user profile and favorites endpoints."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Booking,
    Favorite,
    HotelPhoto,
    Review,
    User,
)
from app.security import create_access_token, verify_password

REGISTERED_EMAIL_ERROR = "Пользователь с таким email уже зарегистрирован"
INVALID_CREDENTIALS_ERROR = "Неверный email или пароль"
HOTEL_NOT_FOUND_ERROR = "Отель не найден"


async def test_register_guest_normalizes_email_and_returns_working_token(
    client, db_session: AsyncSession
) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "  New.Guest@Example.COM ",
            "password": "Password123!",
            "full_name": "  Иван Петров  ",
            "phone": "+7 900 123-45-67",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    user = body["user"]
    assert user["email"] == "new.guest@example.com"
    assert user["full_name"] == "Иван Петров"
    assert user["phone"] == "+7 900 123-45-67"
    assert user["role"] == "guest"
    assert "password_hash" not in user

    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["id"] == user["id"]
    assert me.json()["email"] == "new.guest@example.com"

    stored = await db_session.scalar(
        select(User).where(User.email == "new.guest@example.com")
    )
    assert stored is not None
    assert stored.password_hash != "Password123!"
    assert verify_password("Password123!", stored.password_hash)
    assert stored.role == "guest"


async def test_register_owner_and_login(client, db_session: AsyncSession) -> None:
    register = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "Owner.User@Example.com",
            "password": "OwnerPass123!",
            "full_name": "Сергей Волков",
            "phone": "",
            "role": "owner",
        },
    )
    assert register.status_code == 201
    body = register.json()
    assert body["user"]["role"] == "owner"
    assert body["user"]["email"] == "owner.user@example.com"
    assert body["user"]["phone"] is None

    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["role"] == "owner"

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "  OWNER.USER@EXAMPLE.COM ", "password": "OwnerPass123!"},
    )
    assert login.status_code == 200
    login_body = login.json()
    assert login_body["token_type"] == "bearer"
    assert login_body["user"]["id"] == body["user"]["id"]
    assert login_body["user"]["role"] == "owner"

    me_login = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login_body['access_token']}"},
    )
    assert me_login.status_code == 200
    assert me_login.json()["email"] == "owner.user@example.com"


async def test_register_duplicate_email_case_insensitive(client) -> None:
    payload = {
        "email": "duplicate@example.com",
        "password": "Password123!",
        "full_name": "Первый",
    }
    first = await client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = await client.post(
        "/api/v1/auth/register",
        json={**payload, "email": " DUPLICATE@EXAMPLE.COM ", "full_name": "Второй"},
    )
    assert second.status_code == 409
    assert second.json() == {"detail": REGISTERED_EMAIL_ERROR}


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "bad-email", "password": "Password123!", "full_name": "Имя"},
        {"email": "valid@example.com", "password": "short", "full_name": "Имя"},
        {"email": "valid@example.com", "password": "Password123!", "full_name": "   "},
        {"email": "valid@example.com", "password": "Password123!", "full_name": ""},
        {
            "email": "valid@example.com",
            "password": "Password123!",
            "full_name": "Имя",
            "phone": "not-a-phone",
        },
        {
            "email": "valid@example.com",
            "password": "Password123!",
            "full_name": "Имя",
            "role": "admin",
        },
    ],
)
async def test_register_validation_errors(client, payload: dict) -> None:
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 422


async def test_login_failures_do_not_reveal_user_existence(client, make_user) -> None:
    await make_user(email="known@example.com", password="Password123!")

    wrong_password = await client.post(
        "/api/v1/auth/login",
        json={"email": "known@example.com", "password": "WrongPass123!"},
    )
    unknown_email = await client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@example.com", "password": "Password123!"},
    )

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json() == {"detail": INVALID_CREDENTIALS_ERROR}
    assert unknown_email.json() == {"detail": INVALID_CREDENTIALS_ERROR}


async def test_auth_me_requires_valid_bearer(client, make_user, auth_headers) -> None:
    user = await make_user(email="me@example.com")

    missing = await client.get("/api/v1/auth/me")
    assert missing.status_code == 401
    assert missing.json() == {"detail": "Требуется авторизация"}

    malformed = await client.get(
        "/api/v1/auth/me", headers={"Authorization": "Basic something"}
    )
    assert malformed.status_code == 401

    invalid = await client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"}
    )
    assert invalid.status_code == 401
    assert invalid.json() == {"detail": "Недействительный токен"}

    expired_token = create_access_token(user.id, expires_delta=timedelta(seconds=-5))
    expired = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired.status_code == 401
    assert expired.json() == {"detail": "Срок действия токена истёк"}

    ok = await client.get("/api/v1/auth/me", headers=auth_headers(user))
    assert ok.status_code == 200
    assert ok.json()["email"] == "me@example.com"


async def test_patch_profile_updates_only_allowed_fields(
    client, make_user, auth_headers, db_session: AsyncSession
) -> None:
    user = await make_user(
        email="profile@example.com",
        full_name="Старое Имя",
        phone="+7 900 000-00-00",
        role="guest",
    )
    headers = auth_headers(user)

    update_name = await client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={
            "email": "hacker@example.com",
            "role": "owner",
            "full_name": "  Новое Имя  ",
        },
    )
    assert update_name.status_code == 200
    body = update_name.json()
    assert body["full_name"] == "Новое Имя"
    assert body["email"] == "profile@example.com"
    assert body["role"] == "guest"
    assert body["phone"] == "+7 900 000-00-00"

    clear_phone = await client.patch(
        "/api/v1/users/me", headers=headers, json={"phone": None}
    )
    assert clear_phone.status_code == 200
    assert clear_phone.json()["phone"] is None
    assert clear_phone.json()["full_name"] == "Новое Имя"

    set_phone = await client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"phone": "  +7 901 111-22-33  "},
    )
    assert set_phone.status_code == 200
    assert set_phone.json()["phone"] == "+7 901 111-22-33"

    clear_phone_blank = await client.patch(
        "/api/v1/users/me", headers=headers, json={"phone": "   "}
    )
    assert clear_phone_blank.status_code == 200
    assert clear_phone_blank.json()["phone"] is None

    empty = await client.patch("/api/v1/users/me", headers=headers, json={})
    assert empty.status_code == 200
    assert empty.json()["email"] == "profile@example.com"
    assert empty.json()["full_name"] == "Новое Имя"
    assert empty.json()["phone"] is None

    user_id = user.id
    db_session.expire_all()
    stored = await db_session.get(User, user_id)
    assert stored is not None
    assert stored.full_name == "Новое Имя"
    assert stored.phone is None
    assert stored.email == "profile@example.com"
    assert stored.role == "guest"


async def test_patch_profile_validation_and_auth(client, make_user, auth_headers) -> None:
    user = await make_user(email="patch-errors@example.com")
    headers = auth_headers(user)

    unauthorized = await client.patch("/api/v1/users/me", json={"full_name": "Имя"})
    assert unauthorized.status_code == 401

    whitespace_name = await client.patch(
        "/api/v1/users/me", headers=headers, json={"full_name": "   "}
    )
    assert whitespace_name.status_code in (400, 422)

    null_name = await client.patch(
        "/api/v1/users/me", headers=headers, json={"full_name": None}
    )
    assert null_name.status_code in (400, 422)


async def test_add_favorite_is_idempotent_and_validates_hotel(
    client, make_user, make_hotel, auth_headers, db_session: AsyncSession
) -> None:
    guest = await make_user(email="fav-add@example.com")
    hotel = await make_hotel(name="Отель для избранного")
    headers = auth_headers(guest)

    unauthorized = await client.post(f"/api/v1/hotels/{hotel.id}/favorite")
    assert unauthorized.status_code == 401

    first = await client.post(
        f"/api/v1/hotels/{hotel.id}/favorite", headers=headers
    )
    assert first.status_code == 201
    assert first.json() == {"hotel_id": hotel.id, "is_favorite": True}

    second = await client.post(
        f"/api/v1/hotels/{hotel.id}/favorite", headers=headers
    )
    assert second.status_code == 200
    assert second.json() == {"hotel_id": hotel.id, "is_favorite": True}

    favorites = (
        await db_session.execute(
            select(Favorite).where(
                Favorite.user_id == guest.id, Favorite.hotel_id == hotel.id
            )
        )
    ).scalars().all()
    assert len(favorites) == 1

    missing = await client.post("/api/v1/hotels/999999/favorite", headers=headers)
    assert missing.status_code == 404
    assert missing.json() == {"detail": HOTEL_NOT_FOUND_ERROR}


async def test_remove_favorite_is_idempotent_and_validates_hotel(
    client, make_user, make_hotel, auth_headers, db_session: AsyncSession
) -> None:
    guest = await make_user(email="fav-remove@example.com")
    other = await make_user(email="fav-remove-other@example.com")
    hotel = await make_hotel(name="Отель для удаления из избранного")
    headers = auth_headers(guest)

    unauthorized = await client.delete(f"/api/v1/hotels/{hotel.id}/favorite")
    assert unauthorized.status_code == 401

    added = await client.post(
        f"/api/v1/hotels/{hotel.id}/favorite", headers=headers
    )
    assert added.status_code == 201
    other_added = await client.post(
        f"/api/v1/hotels/{hotel.id}/favorite", headers=auth_headers(other)
    )
    assert other_added.status_code == 201

    removed = await client.delete(
        f"/api/v1/hotels/{hotel.id}/favorite", headers=headers
    )
    assert removed.status_code == 204
    assert removed.content == b""

    removed_again = await client.delete(
        f"/api/v1/hotels/{hotel.id}/favorite", headers=headers
    )
    assert removed_again.status_code == 204
    assert removed_again.content == b""

    guest_favorites = (
        await db_session.execute(
            select(Favorite).where(
                Favorite.user_id == guest.id, Favorite.hotel_id == hotel.id
            )
        )
    ).scalars().all()
    assert guest_favorites == []

    other_favorite = await db_session.scalar(
        select(Favorite).where(
            Favorite.user_id == other.id, Favorite.hotel_id == hotel.id
        )
    )
    assert other_favorite is not None

    missing = await client.delete(
        "/api/v1/hotels/999999/favorite", headers=headers
    )
    assert missing.status_code == 404
    assert missing.json() == {"detail": HOTEL_NOT_FOUND_ERROR}


async def test_favorites_list_ids_sorting_and_summary_fields(
    client,
    db_session: AsyncSession,
    make_user,
    auth_headers,
    make_amenity,
    make_hotel,
    make_room_type,
) -> None:
    guest = await make_user(email="favorites-list@example.com")
    other = await make_user(email="favorites-list-other@example.com")
    owner = await make_user(email="favorites-owner@example.com", role="owner")

    wifi = await make_amenity(code="wifi", name="Wi-Fi", icon="Wifi")
    pool = await make_amenity(code="pool", name="Бассейн", icon="Waves")
    breakfast = await make_amenity(code="breakfast", name="Завтрак", icon="Coffee")

    hotel_rich = await make_hotel(
        owner=owner,
        name="Богатый отель",
        city="Москва",
        stars=5,
        amenities=[wifi, pool, breakfast],
    )
    hotel_plain = await make_hotel(
        owner=owner,
        name="Простой отель",
        city="Казань",
        stars=3,
        amenities=[],
    )
    hotel_photo = await make_hotel(
        owner=owner,
        name="Отель с фото",
        city="Сочи",
        stars=4,
        amenities=[wifi],
    )

    # Photos are intentionally inserted out of position order.
    db_session.add_all(
        [
            HotelPhoto(
                hotel_id=hotel_rich.id,
                url="https://example.com/second.jpg",
                alt="Второе",
                position=2,
            ),
            HotelPhoto(
                hotel_id=hotel_rich.id,
                url="https://example.com/first.jpg",
                alt="Первое",
                position=0,
            ),
            HotelPhoto(
                hotel_id=hotel_rich.id,
                url="https://example.com/middle.jpg",
                alt="Среднее",
                position=1,
            ),
            HotelPhoto(
                hotel_id=hotel_photo.id,
                url="https://example.com/photo-hotel.jpg",
                alt="Фасад",
                position=0,
            ),
        ]
    )
    await db_session.flush()

    room_rich = await make_room_type(
        hotel_rich,
        name="Стандарт",
        price_per_night=Decimal("5000.00"),
        capacity=2,
        total_units=4,
    )
    room_deleted = await make_room_type(
        hotel_rich,
        name="Устаревший",
        price_per_night=Decimal("1000.00"),
        capacity=2,
        total_units=2,
    )
    await make_room_type(
        hotel_rich,
        name="Люкс",
        price_per_night=Decimal("7500.00"),
        capacity=3,
        total_units=2,
    )
    await make_room_type(
        hotel_photo,
        name="Стандарт",
        price_per_night=Decimal("3200.00"),
        capacity=2,
        total_units=3,
    )
    room_deleted.deleted_at = datetime.now(UTC)
    await db_session.commit()

    # hotel_rich: reviews 10, 9, 9 -> average 9.333... -> 9.3
    bookings = [
        Booking(
            code=f"SH-FAV{i:04d}",
            user_id=guest.id,
            hotel_id=hotel_rich.id,
            room_type_id=room_rich.id,
            check_in=date(2026, 1, 10 + i),
            check_out=date(2026, 1, 11 + i),
            nights=1,
            guests=2,
            rooms_count=1,
            price_per_night=Decimal("5000.00"),
            total_price=Decimal("5000.00"),
            status="confirmed",
        )
        for i in range(1, 4)
    ]
    db_session.add_all(bookings)
    await db_session.flush()
    reviews = [
        Review(
            booking_id=booking.id,
            user_id=guest.id,
            hotel_id=hotel_rich.id,
            rating=rating,
            comment=f"Отзыв {index}",
        )
        for index, (booking, rating) in enumerate(zip(bookings, [10, 9, 9], strict=True), 1)
    ]
    db_session.add_all(reviews)
    await db_session.commit()

    guest_headers = auth_headers(guest)
    other_headers = auth_headers(other)

    # Another user's favorite should not leak into guest's list.
    other_add = await client.post(
        f"/api/v1/hotels/{hotel_plain.id}/favorite", headers=other_headers
    )
    assert other_add.status_code == 201

    for hotel in (hotel_plain, hotel_rich, hotel_photo):
        added = await client.post(
            f"/api/v1/hotels/{hotel.id}/favorite", headers=guest_headers
        )
        assert added.status_code == 201

    # Fix created_at values to make the expected order deterministic.
    now = datetime(2026, 12, 26, 12, 0, 0, tzinfo=UTC)
    timestamps = {
        hotel_plain.id: now - timedelta(hours=2),
        hotel_rich.id: now - timedelta(hours=1),
        hotel_photo.id: now,
    }
    guest_favorites = (
        await db_session.execute(select(Favorite).where(Favorite.user_id == guest.id))
    ).scalars().all()
    for favorite in guest_favorites:
        favorite.created_at = timestamps[favorite.hotel_id]
    await db_session.commit()

    unauthorized_list = await client.get("/api/v1/favorites")
    assert unauthorized_list.status_code == 401
    unauthorized_ids = await client.get("/api/v1/favorites/ids")
    assert unauthorized_ids.status_code == 401

    response = await client.get("/api/v1/favorites", headers=guest_headers)
    assert response.status_code == 200
    items = response.json()
    assert [item["id"] for item in items] == [
        hotel_photo.id,
        hotel_rich.id,
        hotel_plain.id,
    ]

    by_id = {item["id"]: item for item in items}
    rich = by_id[hotel_rich.id]
    assert rich["name"] == "Богатый отель"
    assert rich["city"] == "Москва"
    assert rich["country"] == "Россия"
    assert rich["address"] == "ул. Тестовая, 1"
    assert rich["stars"] == 5
    assert rich["rating"] == 9.3
    assert rich["reviews_count"] == 3
    assert rich["min_price"] == 5000.0
    assert rich["primary_photo"] == "https://example.com/first.jpg"
    assert rich["amenity_codes"] == ["breakfast", "pool", "wifi"]
    assert rich["is_favorite"] is True
    assert rich["available"] is True

    plain = by_id[hotel_plain.id]
    assert plain["rating"] == 0.0
    assert plain["reviews_count"] == 0
    assert plain["min_price"] == 0.0
    assert plain["primary_photo"] is None
    assert plain["amenity_codes"] == []
    assert plain["is_favorite"] is True
    assert plain["available"] is True

    with_photo = by_id[hotel_photo.id]
    assert with_photo["min_price"] == 3200.0
    assert with_photo["primary_photo"] == "https://example.com/photo-hotel.jpg"
    assert with_photo["amenity_codes"] == ["wifi"]
    assert with_photo["rating"] == 0.0
    assert with_photo["reviews_count"] == 0

    ids_response = await client.get("/api/v1/favorites/ids", headers=guest_headers)
    assert ids_response.status_code == 200
    assert ids_response.json() == sorted(
        [hotel_rich.id, hotel_plain.id, hotel_photo.id]
    )

    other_response = await client.get("/api/v1/favorites", headers=other_headers)
    assert other_response.status_code == 200
    assert [item["id"] for item in other_response.json()] == [hotel_plain.id]
