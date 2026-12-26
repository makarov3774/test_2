"""Tests for public hotels/search, meta, reviews and owner hotel/room/block APIs."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Amenity,
    Booking,
    Favorite,
    Hotel,
    HotelPhoto,
    Review,
    RoomBlock,
    RoomType,
)

TODAY = datetime.now(UTC).date()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def ensure_amenities(session: AsyncSession, codes: list[str]) -> None:
    if not codes:
        return
    result = await session.execute(select(Amenity).where(Amenity.code.in_(codes)))
    existing = {amenity.code for amenity in result.scalars().all()}
    for code in codes:
        if code not in existing:
            session.add(Amenity(code=code, name=code.title(), icon="Sparkles"))
    await session.commit()


def hotel_payload(
    *,
    name: str = "Отель",
    city: str = "Москва",
    stars: int = 4,
    description: str = "Описание",
    amenity_codes: list[str] | None = None,
    photos: list[dict] | None = None,
    country: str = "Россия",
    address: str = "ул. Тестовая, 1",
) -> dict:
    return {
        "name": name,
        "city": city,
        "country": country,
        "address": address,
        "stars": stars,
        "description": description,
        "amenity_codes": amenity_codes or [],
        "photos": photos or [],
    }


def room_payload(
    *,
    name: str = "Стандарт",
    capacity: int = 2,
    beds: str = "1 двуспальная кровать",
    size_m2: float = 20.0,
    price_per_night: float = 5000.0,
    total_units: int = 5,
    amenities: list[str] | None = None,
    description: str = "Номер",
) -> dict:
    return {
        "name": name,
        "description": description,
        "capacity": capacity,
        "beds": beds,
        "size_m2": size_m2,
        "price_per_night": price_per_night,
        "total_units": total_units,
        "amenities": amenities or [],
    }


async def create_hotel_via_api(
    client,
    headers,
    *,
    amenities: list[str] | None = None,
    **kwargs,
) -> dict:
    if amenities is not None and "amenity_codes" not in kwargs:
        kwargs["amenity_codes"] = amenities
    response = await client.post(
        "/api/v1/owner/hotels",
        headers=headers,
        json=hotel_payload(**kwargs),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_room_via_api(client, headers, hotel_id: int, **kwargs) -> dict:
    response = await client.post(
        f"/api/v1/owner/hotels/{hotel_id}/rooms",
        headers=headers,
        json=room_payload(**kwargs),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def add_booking(
    session: AsyncSession,
    *,
    user_id: int,
    hotel_id: int,
    room_type_id: int,
    check_in: date,
    check_out: date,
    rooms_count: int = 1,
    status: str = "confirmed",
    guests: int = 2,
    price_per_night: Decimal | float = Decimal("5000.00"),
) -> Booking:
    nights = (check_out - check_in).days
    price = Decimal(str(price_per_night))
    now = datetime.now(UTC)
    booking = Booking(
        code=f"SH-{uuid.uuid4().hex[:8].upper()}",
        user_id=user_id,
        hotel_id=hotel_id,
        room_type_id=room_type_id,
        check_in=check_in,
        check_out=check_out,
        nights=nights,
        guests=guests,
        rooms_count=rooms_count,
        price_per_night=price,
        total_price=price * nights * rooms_count,
        status=status,
        cancelled_at=now if status == "cancelled" else None,
    )
    session.add(booking)
    await session.commit()
    await session.refresh(booking)
    return booking


async def add_review(
    session: AsyncSession,
    *,
    booking: Booking,
    user_id: int,
    rating: int,
    created_at: datetime | None = None,
    comment: str = "Отличный отель",
) -> Review:
    review = Review(
        booking_id=booking.id,
        user_id=user_id,
        hotel_id=booking.hotel_id,
        rating=rating,
        comment=comment,
    )
    if created_at is not None:
        review.created_at = created_at
        review.updated_at = created_at
    session.add(review)
    await session.commit()
    await session.refresh(review)
    return review


# ---------------------------------------------------------------------------
# Public search and hotel card
# ---------------------------------------------------------------------------


async def test_hotels_list_empty_and_basic(
    client, db_session, make_user, auth_headers
) -> None:
    empty = await client.get("/api/v1/hotels")
    assert empty.status_code == 200
    assert empty.json() == {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 12,
        "pages": 0,
    }

    owner = await make_user(role="owner")
    await ensure_amenities(db_session, ["wifi"])
    hotel = await create_hotel_via_api(
        client,
        auth_headers(owner),
        name="Тестовый отель",
        city="Москва",
        amenities=["wifi"],
        photos=[{"url": "https://example.com/1.jpg", "alt": "Фасад"}],
    )
    response = await client.get("/api/v1/hotels")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["pages"] == 1
    item = data["items"][0]
    assert item["id"] == hotel["id"]
    assert item["name"] == "Тестовый отель"
    assert item["rating"] == 0.0
    assert item["reviews_count"] == 0
    assert item["min_price"] == 0.0
    assert item["primary_photo"] == "https://example.com/1.jpg"
    assert item["amenity_codes"] == ["wifi"]
    assert item["is_favorite"] is False
    assert item["available"] is True


async def test_search_city_case_insensitive_substring_and_strip(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    await create_hotel_via_api(client, headers, name="Москва Отель", city="Москва")
    await create_hotel_via_api(client, headers, name="Питер Отель", city="Санкт-Петербург")
    await create_hotel_via_api(client, headers, name="Казань Отель", city="Казань")

    for query in ("мос", "МОС", "  мОс  "):
        response = await client.get("/api/v1/hotels", params={"city": query})
        assert response.status_code == 200
        names = [item["name"] for item in response.json()["items"]]
        assert names == ["Москва Отель"]

    response = await client.get("/api/v1/hotels", params={"city": "петер"})
    assert [item["name"] for item in response.json()["items"]] == ["Питер Отель"]

    response = await client.get("/api/v1/hotels", params={"city": "   "})
    assert response.json()["total"] == 3


async def test_search_amenities_and_rating_and_price_filters(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    await ensure_amenities(db_session, ["wifi", "breakfast", "pool"])
    guest = await make_user(role="guest")

    h1 = await create_hotel_via_api(
        client, headers, name="H1", amenities=["wifi", "breakfast"]
    )
    h2 = await create_hotel_via_api(client, headers, name="H2", amenities=["wifi"])
    h3 = await create_hotel_via_api(
        client, headers, name="H3", amenities=["wifi", "breakfast", "pool"]
    )
    r1 = await create_room_via_api(client, headers, h1["id"], price_per_night=3000)
    r2 = await create_room_via_api(client, headers, h2["id"], price_per_night=5000)
    r3 = await create_room_via_api(client, headers, h3["id"], price_per_night=9000)

    # Add ratings via direct reviews/bookings.
    for idx, (hotel, room, rating) in enumerate(
        [(h1, r1, 9), (h2, r2, 7), (h3, r3, 9)], start=1
    ):
        check_in = TODAY - timedelta(days=20 + idx)
        check_out = check_in + timedelta(days=1)
        booking = await add_booking(
            db_session,
            user_id=guest.id,
            hotel_id=hotel["id"],
            room_type_id=room["id"],
            check_in=check_in,
            check_out=check_out,
        )
        await add_review(
            db_session,
            booking=booking,
            user_id=guest.id,
            rating=rating,
        )

    response = await client.get(
        "/api/v1/hotels",
        params=[("amenities", "wifi"), ("amenities", "breakfast")],
    )
    assert response.status_code == 200
    names = {item["name"] for item in response.json()["items"]}
    assert names == {"H1", "H3"}

    response = await client.get(
        "/api/v1/hotels", params={"amenities": "unknown_code"}
    )
    assert response.json()["total"] == 0

    response = await client.get("/api/v1/hotels", params={"min_rating": 9})
    assert {item["name"] for item in response.json()["items"]} == {"H1", "H3"}

    response = await client.get(
        "/api/v1/hotels", params={"min_price": 4000, "max_price": 9000}
    )
    assert {item["name"] for item in response.json()["items"]} == {"H2", "H3"}

    response = await client.get(
        "/api/v1/hotels", params={"min_price": 10000, "max_price": 100}
    )
    assert response.status_code == 400

    response = await client.get("/api/v1/hotels", params={"min_rating": 11})
    assert response.status_code == 422


async def test_search_sorting_and_pagination(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    guest = await make_user(role="guest")

    specs = [
        ("A", 3000, 8, 2),
        ("B", 1000, 9, 1),
        ("C", 2000, 9, 2),
        ("D", 4000, 7, 3),
    ]
    hotels = {}
    for index, (name, price, rating, review_count) in enumerate(specs):
        hotel = await create_hotel_via_api(client, headers, name=name)
        room = await create_room_via_api(
            client, headers, hotel["id"], price_per_night=price
        )
        hotels[name] = (hotel, room, rating, review_count)

    # Populate reviews: first review sets rating, additional reviews keep it.
    for name, (hotel, room, rating, review_count) in hotels.items():
        for n in range(review_count):
            check_in = TODAY - timedelta(days=100 + n * 3 + hash(name) % 5)
            check_out = check_in + timedelta(days=1)
            booking = await add_booking(
                db_session,
                user_id=guest.id,
                hotel_id=hotel["id"],
                room_type_id=room["id"],
                check_in=check_in,
                check_out=check_out,
            )
            await add_review(
                db_session,
                booking=booking,
                user_id=guest.id,
                rating=rating,
            )

    # popular: rating desc, reviews_count desc, id asc
    response = await client.get("/api/v1/hotels", params={"sort": "popular"})
    assert [i["name"] for i in response.json()["items"]] == ["C", "B", "A", "D"]

    # price_asc / price_desc by final min_price
    response = await client.get("/api/v1/hotels", params={"sort": "price_asc"})
    assert [i["name"] for i in response.json()["items"]] == ["B", "C", "A", "D"]
    response = await client.get("/api/v1/hotels", params={"sort": "price_desc"})
    assert [i["name"] for i in response.json()["items"]] == ["D", "A", "C", "B"]

    # rating_desc: rating desc, reviews_count desc, id asc
    response = await client.get("/api/v1/hotels", params={"sort": "rating_desc"})
    assert [i["name"] for i in response.json()["items"]] == ["C", "B", "A", "D"]

    # Pagination after filtering/sorting
    page1 = await client.get(
        "/api/v1/hotels", params={"sort": "price_asc", "page": 1, "page_size": 2}
    )
    body1 = page1.json()
    assert body1["total"] == 4
    assert body1["page"] == 1
    assert body1["page_size"] == 2
    assert body1["pages"] == 2
    assert [i["name"] for i in body1["items"]] == ["B", "C"]

    page2 = await client.get(
        "/api/v1/hotels", params={"sort": "price_asc", "page": 2, "page_size": 2}
    )
    assert [i["name"] for i in page2.json()["items"]] == ["A", "D"]

    page3 = await client.get(
        "/api/v1/hotels", params={"sort": "price_asc", "page": 3, "page_size": 2}
    )
    assert page3.json()["items"] == []
    assert page3.json()["total"] == 4

    assert (
        await client.get("/api/v1/hotels", params={"sort": "unknown"})
    ).status_code == 422
    assert (
        await client.get("/api/v1/hotels", params={"page_size": 51})
    ).status_code == 422
    assert (
        await client.get("/api/v1/hotels", params={"page": 0})
    ).status_code == 422


async def test_search_dates_guests_peak_occupancy_and_blocks(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    guest = await make_user(role="guest")

    h_peak = await create_hotel_via_api(client, headers, name="Peak")
    room = await create_room_via_api(
        client,
        headers,
        h_peak["id"],
        price_per_night=5000,
        capacity=2,
        total_units=2,
    )
    start = TODAY + timedelta(days=30)
    # Two non-overlapping confirmed bookings; occupancy is 1 at any night, not 2.
    await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=h_peak["id"],
        room_type_id=room["id"],
        check_in=start,
        check_out=start + timedelta(days=1),
        rooms_count=1,
    )
    await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=h_peak["id"],
        room_type_id=room["id"],
        check_in=start + timedelta(days=3),
        check_out=start + timedelta(days=4),
        rooms_count=1,
    )
    # Cancelled booking must be ignored.
    await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=h_peak["id"],
        room_type_id=room["id"],
        check_in=start + timedelta(days=1),
        check_out=start + timedelta(days=2),
        rooms_count=2,
        status="cancelled",
    )

    params = {
        "check_in": start.isoformat(),
        "check_out": (start + timedelta(days=4)).isoformat(),
        "guests": 2,
    }
    response = await client.get("/api/v1/hotels", params=params)
    item = response.json()["items"][0]
    assert item["available"] is True
    assert item["min_price"] == 5000.0

    # Guests need ceil(5 / 2) = 3 rooms, but only 2 total -> unavailable.
    response = await client.get(
        "/api/v1/hotels", params={**params, "guests": 5}
    )
    item = response.json()["items"][0]
    assert item["available"] is False
    assert item["min_price"] == 5000.0

    # Block 2 units on a middle night of the range -> peak becomes 2 -> 0 free.
    response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        json={
            "start_date": (start + timedelta(days=1)).isoformat(),
            "end_date": (start + timedelta(days=2)).isoformat(),
            "quantity": 2,
            "note": "Ремонт",
        },
    )
    assert response.status_code == 201, response.text

    response = await client.get("/api/v1/hotels", params=params)
    item = response.json()["items"][0]
    assert item["available"] is False
    assert item["min_price"] == 5000.0

    # Without dates availability is always true.
    response = await client.get("/api/v1/hotels")
    assert response.json()["items"][0]["available"] is True

    # Hotel without rooms: true without dates, false with dates, min_price 0.
    h_empty = await create_hotel_via_api(client, headers, name="Empty")
    response = await client.get("/api/v1/hotels", params={"city": "Москва"})
    by_name = {i["name"]: i for i in response.json()["items"]}
    assert by_name["Empty"]["min_price"] == 0.0
    assert by_name["Empty"]["available"] is True
    response = await client.get(
        "/api/v1/hotels", params={"city": "Москва", **params}
    )
    by_name = {i["name"]: i for i in response.json()["items"]}
    assert by_name["Empty"]["available"] is False
    assert by_name["Empty"]["min_price"] == 0.0

    # Date validation
    assert (
        await client.get(
            "/api/v1/hotels", params={"check_in": start.isoformat()}
        )
    ).status_code == 400
    assert (
        await client.get(
            "/api/v1/hotels",
            params={
                "check_in": start.isoformat(),
                "check_out": start.isoformat(),
            },
        )
    ).status_code == 400
    assert (
        await client.get("/api/v1/hotels", params={"guests": 0})
    ).status_code == 422


async def test_search_dates_min_price_uses_available_category(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    guest = await make_user(role="guest")
    hotel = await create_hotel_via_api(client, headers, name="PriceHotel")
    cheap = await create_room_via_api(
        client,
        headers,
        hotel["id"],
        name="Дешёвый",
        price_per_night=3000,
        total_units=1,
        capacity=2,
    )
    await create_room_via_api(
        client,
        headers,
        hotel["id"],
        name="Дорогой",
        price_per_night=7000,
        total_units=2,
        capacity=2,
    )
    start = TODAY + timedelta(days=40)
    end = start + timedelta(days=2)
    await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=hotel["id"],
        room_type_id=cheap["id"],
        check_in=start,
        check_out=end,
        rooms_count=1,
    )
    response = await client.get(
        "/api/v1/hotels",
        params={
            "check_in": start.isoformat(),
            "check_out": end.isoformat(),
            "guests": 2,
        },
    )
    item = response.json()["items"][0]
    assert item["available"] is True
    assert item["min_price"] == 7000.0

    # Filter by computed min_price (7000), not base price (3000).
    response = await client.get(
        "/api/v1/hotels",
        params={
            "check_in": start.isoformat(),
            "check_out": end.isoformat(),
            "guests": 2,
            "min_price": 6000,
        },
    )
    assert response.json()["total"] == 1
    response = await client.get(
        "/api/v1/hotels",
        params={
            "check_in": start.isoformat(),
            "check_out": end.isoformat(),
            "guests": 2,
            "max_price": 5000,
        },
    )
    assert response.json()["total"] == 0


async def test_is_favorite_authorized_anonymous_and_invalid_token(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    user = await make_user(role="guest")
    other = await make_user(role="guest")
    hotel = await create_hotel_via_api(client, headers, name="FavHotel")
    db_session.add(Favorite(user_id=user.id, hotel_id=hotel["id"]))
    await db_session.commit()

    response = await client.get("/api/v1/hotels", headers=auth_headers(user))
    assert response.json()["items"][0]["is_favorite"] is True
    response = await client.get("/api/v1/hotels", headers=auth_headers(other))
    assert response.json()["items"][0]["is_favorite"] is False
    response = await client.get("/api/v1/hotels")
    assert response.json()["items"][0]["is_favorite"] is False

    response = await client.get(
        f"/api/v1/hotels/{hotel['id']}", headers=auth_headers(user)
    )
    assert response.json()["is_favorite"] is True
    response = await client.get(f"/api/v1/hotels/{hotel['id']}")
    assert response.json()["is_favorite"] is False

    response = await client.get(
        "/api/v1/hotels",
        headers={"Authorization": "Bearer invalid-token"},
    )
    assert response.status_code == 401


async def test_hotel_detail_rooms_photos_amenities_and_prices(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    guest = await make_user(role="guest")
    await ensure_amenities(db_session, ["wifi", "breakfast", "pool"])
    hotel = await create_hotel_via_api(
        client,
        headers,
        name="DetailHotel",
        description="Подробное описание",
        amenities=["wifi", "breakfast"],
        photos=[
            {"url": "https://example.com/second.jpg", "alt": "2", "position": 2},
            {"url": "https://example.com/first.jpg", "alt": "1", "position": 0},
        ],
    )
    room_exp = await create_room_via_api(
        client,
        headers,
        hotel["id"],
        name="Дорогой",
        price_per_night=8000,
        capacity=2,
        total_units=3,
        amenities=["wifi"],
    )
    room_cheap = await create_room_via_api(
        client,
        headers,
        hotel["id"],
        name="Дешёвый",
        price_per_night=4000,
        capacity=2,
        total_units=4,
        amenities=["wifi", "breakfast"],
    )

    # Add one review to check rating in the card.
    start = TODAY + timedelta(days=50)
    booking = await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=hotel["id"],
        room_type_id=room_cheap["id"],
        check_in=start,
        check_out=start + timedelta(days=1),
        rooms_count=1,
    )
    await add_review(
        db_session, booking=booking, user_id=guest.id, rating=9
    )

    # Without dates
    response = await client.get(f"/api/v1/hotels/{hotel['id']}")
    assert response.status_code == 200
    data = response.json()
    assert data["description"] == "Подробное описание"
    assert [p["url"] for p in data["photos"]] == [
        "https://example.com/first.jpg",
        "https://example.com/second.jpg",
    ]
    assert [a["code"] for a in data["amenities"]] == ["breakfast", "wifi"]
    assert [r["name"] for r in data["room_types"]] == ["Дешёвый", "Дорогой"]
    assert data["rating"] == 9.0
    assert data["reviews_count"] == 1
    assert data["min_price"] == 4000.0
    assert data["available"] is True
    for room in data["room_types"]:
        assert room["total_price"] is None
        assert room["available_units"] == room["total_units"]
    assert data["room_types"][0]["amenities"] == ["breakfast", "wifi"]

    # With dates guests=3: nights=3, each room needs ceil(3/2)=2 units.
    # Cheap room has 4 units and an existing booking on night 1 -> peak 1,
    # so 3 available units >= 2. Total price = 4000*3*2=24000.
    stay_in = start
    stay_out = start + timedelta(days=3)
    response = await client.get(
        f"/api/v1/hotels/{hotel['id']}",
        params={
            "check_in": stay_in.isoformat(),
            "check_out": stay_out.isoformat(),
            "guests": 3,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["available"] is True
    assert data["min_price"] == 4000.0
    cheap_data = next(r for r in data["room_types"] if r["name"] == "Дешёвый")
    exp_data = next(r for r in data["room_types"] if r["name"] == "Дорогой")
    assert cheap_data["available_units"] == 3
    assert cheap_data["total_price"] == 24000.0
    assert exp_data["available_units"] == 3
    assert exp_data["total_price"] == 48000.0

    # guests=10 needs 5 rooms; cheap has 3 available, expensive 3 -> unavailable
    response = await client.get(
        f"/api/v1/hotels/{hotel['id']}",
        params={
            "check_in": stay_in.isoformat(),
            "check_out": stay_out.isoformat(),
            "guests": 10,
        },
    )
    data = response.json()
    assert data["available"] is False
    assert data["min_price"] == 4000.0
    assert data["room_types"][0]["total_price"] == 4000 * 3 * 5

    assert (await client.get("/api/v1/hotels/99999")).status_code == 404
    assert (
        await client.get(
            f"/api/v1/hotels/{hotel['id']}",
            params={
                "check_in": stay_out.isoformat(),
                "check_out": stay_in.isoformat(),
            },
        )
    ).status_code == 400


async def test_hotel_detail_without_rooms_with_dates(
    client, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    hotel = await create_hotel_via_api(client, auth_headers(owner), name="NoRooms")
    start = TODAY + timedelta(days=1)
    response = await client.get(
        f"/api/v1/hotels/{hotel['id']}",
        params={
            "check_in": start.isoformat(),
            "check_out": (start + timedelta(days=1)).isoformat(),
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["available"] is False
    assert data["min_price"] == 0.0
    assert data["room_types"] == []


async def test_hotel_reviews_pagination_sorting_and_404(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    guest1 = await make_user(role="guest", full_name="Анна Смирнова")
    guest2 = await make_user(role="guest", full_name="Иван Петров")
    hotel = await create_hotel_via_api(client, headers, name="ReviewHotel")
    room = await create_room_via_api(client, headers, hotel["id"])

    for n in range(7):
        check_in = TODAY - timedelta(days=30 + n)
        booking = await add_booking(
            db_session,
            user_id=(guest1 if n % 2 == 0 else guest2).id,
            hotel_id=hotel["id"],
            room_type_id=room["id"],
            check_in=check_in,
            check_out=check_in + timedelta(days=1),
        )
        created_at = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=n)
        await add_review(
            db_session,
            booking=booking,
            user_id=booking.user_id,
            rating=(n % 10) + 1,
            created_at=created_at,
            comment=f"Отзыв {n}",
        )

    response = await client.get(f"/api/v1/hotels/{hotel['id']}/reviews")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 7
    assert data["page"] == 1
    assert data["page_size"] == 5
    assert data["pages"] == 2
    assert [r["comment"] for r in data["items"]] == [
        f"Отзыв {n}" for n in [6, 5, 4, 3, 2]
    ]
    first = data["items"][0]
    assert first["user"]["id"] in {guest1.id, guest2.id}
    assert first["user"]["full_name"] in {"Анна Смирнова", "Иван Петров"}
    assert first["hotel_id"] == hotel["id"]
    assert first["created_at"].endswith("Z")

    response = await client.get(
        f"/api/v1/hotels/{hotel['id']}/reviews",
        params={"page": 2, "page_size": 5},
    )
    data = response.json()
    assert [r["comment"] for r in data["items"]] == ["Отзыв 1", "Отзыв 0"]
    assert data["pages"] == 2

    assert (
        await client.get("/api/v1/hotels/99999/reviews")
    ).status_code == 404
    assert (
        await client.get(
            f"/api/v1/hotels/{hotel['id']}/reviews",
            params={"page_size": 51},
        )
    ).status_code == 422


async def test_meta_amenities_and_cities(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    await ensure_amenities(db_session, ["wifi", "breakfast", "pool"])

    for path in ("/api/v1/amenities", "/api/v1/meta/amenities"):
        response = await client.get(path)
        assert response.status_code == 200
        data = response.json()
        assert [a["code"] for a in data] == ["wifi", "breakfast", "pool"]
        assert set(data[0]) == {"id", "code", "name", "icon"}

    await create_hotel_via_api(client, headers, name="M1", city="Москва")
    await create_hotel_via_api(client, headers, name="M2", city="Москва")
    await create_hotel_via_api(client, headers, name="SP1", city="Санкт-Петербург")
    await create_hotel_via_api(client, headers, name="K1", city="Казань")

    for path in ("/api/v1/cities", "/api/v1/meta/cities"):
        response = await client.get(path)
        assert response.status_code == 200
        data = response.json()
        assert data == [
            {"name": "Москва", "country": "Россия", "hotels_count": 2},
            {"name": "Казань", "country": "Россия", "hotels_count": 1},
            {"name": "Санкт-Петербург", "country": "Россия", "hotels_count": 1},
        ]


# ---------------------------------------------------------------------------
# Owner hotels
# ---------------------------------------------------------------------------


async def test_owner_guest_forbidden_and_unauthorized(client, make_user, auth_headers) -> None:
    guest = await make_user(role="guest")
    response = await client.get(
        "/api/v1/owner/hotels", headers=auth_headers(guest)
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "Недостаточно прав"}
    response = await client.get("/api/v1/owner/hotels")
    assert response.status_code == 401


async def test_owner_hotel_create_with_photos_and_unknown_amenity(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    await ensure_amenities(db_session, ["wifi", "breakfast"])

    response = await client.post(
        "/api/v1/owner/hotels",
        headers=headers,
        json=hotel_payload(
            name="  Новый отель  ",
            city="  Сочи  ",
            stars=5,
            description="У моря",
            amenity_codes=["wifi", "breakfast", "wifi"],
            photos=[
                {"url": "https://example.com/a.jpg", "alt": "A", "position": 1},
                {"url": "https://example.com/b.jpg", "alt": "B", "position": 0},
            ],
        ),
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["name"] == "Новый отель"
    assert data["city"] == "Сочи"
    assert data["rating"] == 0.0
    assert data["reviews_count"] == 0
    assert data["min_price"] == 0.0
    assert data["available"] is True
    assert data["is_favorite"] is False
    assert data["room_types"] == []
    assert data["amenity_codes"] == ["breakfast", "wifi"]
    assert [a["code"] for a in data["amenities"]] == ["breakfast", "wifi"]
    assert [p["url"] for p in data["photos"]] == [
        "https://example.com/b.jpg",
        "https://example.com/a.jpg",
    ]
    assert data["primary_photo"] == "https://example.com/b.jpg"

    hotel = await db_session.get(Hotel, data["id"])
    assert hotel is not None
    assert hotel.owner_id == owner.id

    response = await client.post(
        "/api/v1/owner/hotels",
        headers=headers,
        json=hotel_payload(amenity_codes=["nonexistent"]),
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Неизвестное удобство: nonexistent"


async def test_owner_hotels_list_get_patch_delete(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    await ensure_amenities(db_session, ["wifi", "breakfast", "pool"])
    guest = await make_user(role="guest")

    h1 = await create_hotel_via_api(
        client, headers, name="First", amenities=["wifi"]
    )
    r1 = await create_room_via_api(
        client, headers, h1["id"], price_per_night=4000, total_units=3
    )
    await create_hotel_via_api(client, headers, name="Second", amenities=["pool"])

    # Owner list sorted created_at DESC, id DESC
    response = await client.get("/api/v1/owner/hotels", headers=headers)
    assert response.status_code == 200
    items = response.json()
    assert [i["name"] for i in items] == ["Second", "First"]
    first_summary = items[1]
    assert first_summary["room_types_count"] == 1
    assert first_summary["total_units"] == 3
    assert first_summary["active_bookings_count"] == 0
    assert first_summary["min_price"] == 4000.0
    future = TODAY + timedelta(days=5)
    await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=h1["id"],
        room_type_id=r1["id"],
        check_in=future,
        check_out=future + timedelta(days=2),
        rooms_count=1,
    )
    response = await client.get("/api/v1/owner/hotels", headers=headers)
    assert response.json()[1]["active_bookings_count"] == 1

    # Get own hotel detail
    response = await client.get(f"/api/v1/owner/hotels/{h1['id']}", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["room_types"][0]["available_units"] == 3
    assert data["room_types"][0]["total_price"] is None

    # Patch scalars, replace photos and amenities
    response = await client.patch(
        f"/api/v1/owner/hotels/{h1['id']}",
        headers=headers,
        json={
            "name": "Renamed",
            "stars": 5,
            "amenity_codes": ["breakfast", "pool"],
            "photos": [{"url": "https://example.com/new.jpg", "alt": "New"}],
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["name"] == "Renamed"
    assert data["stars"] == 5
    assert data["amenity_codes"] == ["breakfast", "pool"]
    assert len(data["photos"]) == 1
    assert data["photos"][0]["url"] == "https://example.com/new.jpg"
    assert data["photos"][0]["position"] == 0

    # Empty patch is allowed
    response = await client.patch(
        f"/api/v1/owner/hotels/{h1['id']}", headers=headers, json={}
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"

    # Unknown amenity on patch
    response = await client.patch(
        f"/api/v1/owner/hotels/{h1['id']}",
        headers=headers,
        json={"amenity_codes": ["bad_code"]},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Неизвестное удобство: bad_code"

    # Delete is blocked by any booking (confirmed here)
    response = await client.delete(f"/api/v1/owner/hotels/{h1['id']}", headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"] == "Нельзя удалить отель, по которому есть бронирования"

    # Delete hotel without bookings cascades photos/rooms/favorites
    h2 = await create_hotel_via_api(
        client,
        headers,
        name="ToDelete",
        amenities=["wifi"],
        photos=[{"url": "https://example.com/del.jpg"}],
    )
    room2 = await create_room_via_api(client, headers, h2["id"])
    start2 = TODAY + timedelta(days=2)
    response = await client.post(
        f"/api/v1/owner/rooms/{room2['id']}/blocks",
        headers=headers,
        json={
            "start_date": start2.isoformat(),
            "end_date": (start2 + timedelta(days=1)).isoformat(),
            "quantity": 1,
        },
    )
    assert response.status_code == 201
    db_session.add(Favorite(user_id=owner.id, hotel_id=h2["id"]))
    await db_session.commit()
    response = await client.delete(f"/api/v1/owner/hotels/{h2['id']}", headers=headers)
    assert response.status_code == 204
    assert (
        await client.get(f"/api/v1/owner/hotels/{h2['id']}", headers=headers)
    ).status_code == 404
    assert (
        await db_session.execute(
            select(func.count()).select_from(HotelPhoto).where(HotelPhoto.hotel_id == h2["id"])
        )
    ).scalar_one() == 0
    assert (
        await db_session.execute(
            select(func.count()).select_from(RoomType).where(RoomType.id == room2["id"])
        )
    ).scalar_one() == 0
    assert (
        await db_session.execute(
            select(func.count()).select_from(Favorite).where(Favorite.hotel_id == h2["id"])
        )
    ).scalar_one() == 0


async def test_owner_ownership_isolation(client, db_session, make_user, auth_headers) -> None:
    owner1 = await make_user(role="owner")
    owner2 = await make_user(role="owner")
    guest = await make_user(role="guest")
    headers1 = auth_headers(owner1)
    headers2 = auth_headers(owner2)
    hotel = await create_hotel_via_api(client, headers2, name="Owner2 Hotel")
    room = await create_room_via_api(client, headers2, hotel["id"])
    start = TODAY + timedelta(days=3)
    block_response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers2,
        json={
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(days=1)).isoformat(),
            "quantity": 1,
        },
    )
    assert block_response.status_code == 201
    block = block_response.json()

    # guest role gets 403 on all owner endpoints
    for method, path, body in [
        ("get", f"/api/v1/owner/hotels/{hotel['id']}", None),
        ("patch", f"/api/v1/owner/hotels/{hotel['id']}", {"name": "X"}),
        ("delete", f"/api/v1/owner/hotels/{hotel['id']}", None),
        ("post", f"/api/v1/owner/hotels/{hotel['id']}/rooms", room_payload()),
        ("patch", f"/api/v1/owner/rooms/{room['id']}", {"name": "X"}),
        ("delete", f"/api/v1/owner/rooms/{room['id']}", None),
    ]:
        response = await client.request(
            method, path, headers=auth_headers(guest), json=body
        )
        assert response.status_code == 403, (method, path)

    # owner1 cannot access/modify/delete owner2's resources -> 404
    response = await client.get("/api/v1/owner/hotels", headers=headers1)
    assert response.json() == []

    response = await client.get(
        f"/api/v1/owner/hotels/{hotel['id']}", headers=headers1
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Отель не найден"
    assert (
        await client.patch(
            f"/api/v1/owner/hotels/{hotel['id']}",
            headers=headers1,
            json={"name": "Hacked"},
        )
    ).status_code == 404
    assert (
        await client.delete(
            f"/api/v1/owner/hotels/{hotel['id']}", headers=headers1
        )
    ).status_code == 404
    response = await client.post(
        f"/api/v1/owner/hotels/{hotel['id']}/rooms",
        headers=headers1,
        json=room_payload(),
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Отель не найден"

    response = await client.patch(
        f"/api/v1/owner/rooms/{room['id']}",
        headers=headers1,
        json={"name": "Hacked"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Категория номера не найдена"
    assert (
        await client.delete(
            f"/api/v1/owner/rooms/{room['id']}", headers=headers1
        )
    ).status_code == 404
    response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers1,
        json={
            "start_date": (start + timedelta(days=1)).isoformat(),
            "end_date": (start + timedelta(days=2)).isoformat(),
            "quantity": 1,
        },
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Категория номера не найдена"
    response = await client.get(
        f"/api/v1/owner/rooms/{room['id']}/blocks", headers=headers1
    )
    assert response.status_code == 404
    response = await client.delete(
        f"/api/v1/owner/blocks/{block['id']}", headers=headers1
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Блокировка не найдена"


# ---------------------------------------------------------------------------
# Owner rooms and blocks
# ---------------------------------------------------------------------------


async def test_owner_room_crud_and_decrease_total_units(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    guest = await make_user(role="guest")
    await ensure_amenities(db_session, ["wifi", "workspace"])
    hotel = await create_hotel_via_api(client, headers, name="RoomHotel")

    response = await client.post(
        f"/api/v1/owner/hotels/{hotel['id']}/rooms",
        headers=headers,
        json=room_payload(
            name="  Комфорт  ",
            capacity=2,
            beds="  Кровать  ",
            size_m2=25.5,
            price_per_night=6000.5,
            total_units=5,
            amenities=["wifi", "workspace", "balcony"],
        ),
    )
    assert response.status_code == 201, response.text
    room = response.json()
    assert room["name"] == "Комфорт"
    assert room["hotel_id"] == hotel["id"]
    assert room["available_units"] == 5
    assert room["total_price"] is None
    assert room["amenities"] == ["balcony", "wifi", "workspace"]
    assert room["size_m2"] == 25.5
    assert room["price_per_night"] == 6000.5

    # Partial update
    response = await client.patch(
        f"/api/v1/owner/rooms/{room['id']}",
        headers=headers,
        json={
            "name": "Обновлённый",
            "price_per_night": 7000,
            "amenities": ["wifi"],
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Обновлённый"
    assert data["price_per_night"] == 7000.0
    assert data["amenities"] == ["wifi"]
    assert data["capacity"] == 2
    assert data["available_units"] == 5

    # Empty patch
    assert (
        await client.patch(
            f"/api/v1/owner/rooms/{room['id']}", headers=headers, json={}
        )
    ).status_code == 200

    # Peak occupancy: confirmed booking 3 units on future dates
    start = TODAY + timedelta(days=10)
    await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=hotel["id"],
        room_type_id=room["id"],
        check_in=start,
        check_out=start + timedelta(days=3),
        rooms_count=3,
    )
    response = await client.patch(
        f"/api/v1/owner/rooms/{room['id']}",
        headers=headers,
        json={"total_units": 2},
    )
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Нельзя уменьшить количество номеров: "
        "есть активные бронирования или блокировки"
    )
    # Equal to peak is allowed
    response = await client.patch(
        f"/api/v1/owner/rooms/{room['id']}",
        headers=headers,
        json={"total_units": 3},
    )
    assert response.status_code == 200
    assert response.json()["total_units"] == 3
    assert response.json()["available_units"] == 3

    # Cannot delete room with active confirmed booking
    response = await client.delete(
        f"/api/v1/owner/rooms/{room['id']}", headers=headers
    )
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Нельзя удалить категорию: есть активные бронирования"
    )

    # Room with only historical confirmed booking -> soft delete
    room_hist = await create_room_via_api(client, headers, hotel["id"], name="Hist")
    past_in = TODAY - timedelta(days=10)
    await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=hotel["id"],
        room_type_id=room_hist["id"],
        check_in=past_in,
        check_out=past_in + timedelta(days=2),
        rooms_count=1,
    )
    response = await client.delete(
        f"/api/v1/owner/rooms/{room_hist['id']}", headers=headers
    )
    assert response.status_code == 204
    hist_row = (
        await db_session.execute(
            select(RoomType)
            .where(RoomType.id == room_hist["id"])
            .execution_options(populate_existing=True)
        )
    ).scalar_one()
    assert hist_row is not None
    assert hist_row.deleted_at is not None
    response = await client.get(
        f"/api/v1/hotels/{hotel['id']}"
    )
    assert room_hist["id"] not in {r["id"] for r in response.json()["room_types"]}

    # Room without bookings -> physical delete
    room_empty = await create_room_via_api(client, headers, hotel["id"], name="EmptyRoom")
    response = await client.delete(
        f"/api/v1/owner/rooms/{room_empty['id']}", headers=headers
    )
    assert response.status_code == 204
    assert await db_session.get(RoomType, room_empty["id"]) is None


async def test_owner_blocks_create_peak_list_delete_and_validation(
    client, db_session, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    guest = await make_user(role="guest")
    hotel = await create_hotel_via_api(client, headers, name="BlockHotel")
    room = await create_room_via_api(
        client, headers, hotel["id"], total_units=2, price_per_night=5000
    )
    start = TODAY + timedelta(days=20)

    # Non-overlapping booking and block should not be summed: booking Jan1-2,
    # block Jan2-4 both use 1 of 2 units -> allowed.
    await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=hotel["id"],
        room_type_id=room["id"],
        check_in=start,
        check_out=start + timedelta(days=1),
        rooms_count=1,
    )
    response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        json={
            "start_date": (start + timedelta(days=1)).isoformat(),
            "end_date": (start + timedelta(days=3)).isoformat(),
            "quantity": 1,
            "note": "  Ремонт  ",
        },
    )
    assert response.status_code == 201, response.text
    block = response.json()
    assert block["room_type_id"] == room["id"]
    assert block["quantity"] == 1
    assert block["note"] == "Ремонт"
    assert block["start_date"] == (start + timedelta(days=1)).isoformat()

    # Overlapping block: 1 existing + 1 new > 1 free on overlapping night
    response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        json={
            "start_date": (start + timedelta(days=1)).isoformat(),
            "end_date": (start + timedelta(days=2)).isoformat(),
            "quantity": 2,
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Недостаточно доступных номеров для блокировки"

    # Booking overlap at peak: add confirmed booking for 2 units on same night
    await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=hotel["id"],
        room_type_id=room["id"],
        check_in=start + timedelta(days=1),
        check_out=start + timedelta(days=2),
        rooms_count=2,
    )
    # Even quantity=1 on Jan2 night is unavailable (booking 2 + block 1 > 2)
    response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        json={
            "start_date": (start + timedelta(days=1)).isoformat(),
            "end_date": (start + timedelta(days=2)).isoformat(),
            "quantity": 1,
        },
    )
    assert response.status_code == 409

    # Validation errors
    response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        json={
            "start_date": (TODAY - timedelta(days=1)).isoformat(),
            "end_date": (TODAY + timedelta(days=1)).isoformat(),
            "quantity": 1,
        },
    )
    assert response.status_code == 400
    response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        json={
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(days=2)).isoformat(),
            "quantity": 3,
        },
    )
    assert response.status_code == 400
    response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        json={
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(days=367)).isoformat(),
            "quantity": 1,
        },
    )
    assert response.status_code == 400
    response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        json={
            "start_date": (start + timedelta(days=3)).isoformat(),
            "end_date": (start + timedelta(days=1)).isoformat(),
            "quantity": 1,
        },
    )
    assert response.status_code == 422

    # Create a second non-overlapping block for list filtering
    response = await client.post(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        json={
            "start_date": (start + timedelta(days=10)).isoformat(),
            "end_date": (start + timedelta(days=12)).isoformat(),
            "quantity": 2,
        },
    )
    assert response.status_code == 201, response.text
    later_block = response.json()

    response = await client.get(
        f"/api/v1/owner/rooms/{room['id']}/blocks", headers=headers
    )
    assert response.status_code == 200
    blocks = response.json()
    assert [b["id"] for b in blocks] == [block["id"], later_block["id"]]

    response = await client.get(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        params={
            "from_date": (start + timedelta(days=11)).isoformat(),
            "to_date": (start + timedelta(days=15)).isoformat(),
        },
    )
    assert response.status_code == 200
    assert [b["id"] for b in response.json()] == [later_block["id"]]

    # Invalid list filters
    response = await client.get(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        params={"from_date": start.isoformat()},
    )
    assert response.status_code == 422
    response = await client.get(
        f"/api/v1/owner/rooms/{room['id']}/blocks",
        headers=headers,
        params={
            "from_date": (start + timedelta(days=15)).isoformat(),
            "to_date": start.isoformat(),
        },
    )
    assert response.status_code == 400

    # Delete block and verify it disappeared
    response = await client.delete(
        f"/api/v1/owner/blocks/{block['id']}", headers=headers
    )
    assert response.status_code == 204
    response = await client.get(
        f"/api/v1/owner/rooms/{room['id']}/blocks", headers=headers
    )
    assert [b["id"] for b in response.json()] == [later_block["id"]]
    assert (
        await client.delete(
            f"/api/v1/owner/blocks/{block['id']}", headers=headers
        )
    ).status_code == 404


async def test_owner_room_not_found_and_hotel_not_found(
    client, make_user, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    response = await client.post(
        "/api/v1/owner/hotels/99999/rooms", headers=headers, json=room_payload()
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Отель не найден"
    response = await client.patch(
        "/api/v1/owner/rooms/99999", headers=headers, json={"name": "X"}
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Категория номера не найдена"
    response = await client.delete("/api/v1/owner/rooms/99999", headers=headers)
    assert response.status_code == 404
