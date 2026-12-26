"""Tests for owner seasonal prices/promo codes, public price quote and seasonal pricing in hotels.

Covers task #17:
- owner CRUD for seasonal prices and promo codes with validation/ownership;
- public ``GET /api/v1/rooms/{room_type_id}/price-quote``;
- seasonal-aware pricing in ``GET /api/v1/hotels`` and ``GET /api/v1/hotels/{id}``.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Booking, PromoCode, SeasonalPrice

TODAY = datetime.now(UTC).date()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def seasonal_body(
    start: date,
    end: date,
    *,
    price: float = 6000.0,
    label: str | None = None,
) -> dict:
    return {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "price_per_night": price,
        "label": label,
    }


def promo_body(
    code: str,
    *,
    discount_type: str = "percent",
    discount_value: float = 10.0,
    valid_from: date | None = None,
    valid_until: date | None = None,
    **extra,
) -> dict:
    payload = {
        "code": code,
        "discount_type": discount_type,
        "discount_value": discount_value,
        "valid_from": (valid_from or TODAY).isoformat(),
        "valid_until": (valid_until or TODAY + timedelta(days=30)).isoformat(),
    }
    payload.update(extra)
    return payload


def assert_error(response, status_code: int, detail: str) -> None:
    assert response.status_code == status_code, response.text
    assert response.json() == {"detail": detail}


def assert_validation_message(response, message: str) -> None:
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    if isinstance(detail, str):
        assert detail == message
    else:
        assert any(message in item.get("msg", "") for item in detail), detail


async def add_seasonal(
    session: AsyncSession,
    room_type_id: int,
    *,
    start_date: date,
    end_date: date,
    price_per_night: Decimal | float = Decimal("6000.00"),
    label: str | None = "Сезон",
) -> SeasonalPrice:
    seasonal = SeasonalPrice(
        room_type_id=room_type_id,
        start_date=start_date,
        end_date=end_date,
        price_per_night=Decimal(str(price_per_night)),
        label=label,
    )
    session.add(seasonal)
    await session.commit()
    await session.refresh(seasonal)
    return seasonal


async def add_promo(
    session: AsyncSession,
    *,
    hotel_id: int,
    code: str = "SAVE10",
    discount_type: str = "percent",
    discount_value: Decimal | float = Decimal("10.00"),
    valid_from: date | None = None,
    valid_until: date | None = None,
    max_uses: int | None = None,
    used_count: int = 0,
    is_active: bool = True,
    created_at: datetime | None = None,
) -> PromoCode:
    promo = PromoCode(
        hotel_id=hotel_id,
        code=code,
        discount_type=discount_type,
        discount_value=Decimal(str(discount_value)),
        valid_from=valid_from or TODAY - timedelta(days=1),
        valid_until=valid_until or TODAY + timedelta(days=10),
        max_uses=max_uses,
        used_count=used_count,
        is_active=is_active,
    )
    if created_at is not None:
        promo.created_at = created_at
        promo.updated_at = created_at
    session.add(promo)
    await session.commit()
    await session.refresh(promo)
    return promo


async def add_booking(
    session: AsyncSession,
    *,
    user_id: int,
    hotel_id: int,
    room_type_id: int,
    check_in: date,
    check_out: date,
    rooms_count: int = 1,
    guests: int = 2,
    price_per_night: Decimal | float = Decimal("5000.00"),
    base_subtotal: Decimal | float | None = None,
    subtotal: Decimal | float | None = None,
    discount_amount: Decimal | float = Decimal("0.00"),
    total_price: Decimal | float | None = None,
    promo_code_id: int | None = None,
    promo_code: str | None = None,
    daily_prices: list[dict] | None = None,
    status: str = "confirmed",
) -> Booking:
    nights = (check_out - check_in).days
    price = Decimal(str(price_per_night))
    base = price * nights * rooms_count
    base_sub = Decimal(str(base_subtotal)) if base_subtotal is not None else base
    calc_subtotal = Decimal(str(subtotal)) if subtotal is not None else base
    discount = Decimal(str(discount_amount))
    total = (
        Decimal(str(total_price))
        if total_price is not None
        else calc_subtotal - discount
    )
    now = datetime.now(UTC)
    booking = Booking(
        code=f"STH-{uuid.uuid4().hex[:8].upper()}",
        user_id=user_id,
        hotel_id=hotel_id,
        room_type_id=room_type_id,
        check_in=check_in,
        check_out=check_out,
        nights=nights,
        guests=guests,
        rooms_count=rooms_count,
        price_per_night=price,
        base_subtotal=base_sub,
        subtotal=calc_subtotal,
        discount_amount=discount,
        total_price=total,
        promo_code_id=promo_code_id,
        promo_code=promo_code,
        daily_prices=daily_prices,
        status=status,
        cancelled_at=now if status == "cancelled" else None,
    )
    session.add(booking)
    await session.commit()
    await session.refresh(booking)
    return booking


async def post_seasonal(client, headers, room_id: int, start: date, end: date, **kwargs):
    response = await client.post(
        f"/api/v1/owner/rooms/{room_id}/seasonal-prices",
        headers=headers,
        json=seasonal_body(start, end, **kwargs),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_promo(client, headers, hotel_id: int, code: str, **kwargs):
    response = await client.post(
        f"/api/v1/owner/hotels/{hotel_id}/promos",
        headers=headers,
        json=promo_body(code, **kwargs),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def setup_seasonal_hotel(make_hotel, make_room_type, db_session, owner):
    """Hotel with five categories, one of which has a seasonal period."""
    stay_start = TODAY + timedelta(days=30)
    hotel = await make_hotel(owner=owner, name="Сезонный отель")
    # Deliberately created out of price order; D and B2 share the same base price.
    lux = await make_room_type(
        hotel, name="Люкс", price_per_night=9000, capacity=2, total_units=5
    )
    family = await make_room_type(
        hotel, name="Семейный", price_per_night=4800, capacity=2, total_units=5
    )
    comfort_plus = await make_room_type(
        hotel, name="Комфорт Плюс", price_per_night=4800, capacity=2, total_units=5
    )
    comfort = await make_room_type(
        hotel, name="Комфорт", price_per_night=4600, capacity=2, total_units=2
    )
    standard = await make_room_type(
        hotel, name="Стандарт", price_per_night=4000, capacity=2, total_units=5
    )
    seasonal = await add_seasonal(
        db_session,
        standard.id,
        start_date=stay_start,
        end_date=stay_start + timedelta(days=2),
        price_per_night=6000,
        label="Высокий сезон",
    )
    return {
        "hotel": hotel,
        "lux": lux,
        "family": family,
        "comfort_plus": comfort_plus,
        "comfort": comfort,
        "standard": standard,
        "seasonal": seasonal,
        "stay_start": stay_start,
    }


# ---------------------------------------------------------------------------
# Authorization on owner endpoints
# ---------------------------------------------------------------------------


async def test_owner_seasonal_and_promo_endpoints_guest_forbidden_and_unauthorized(
    client, db_session, make_user, make_hotel, make_room_type, auth_headers
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    hotel = await make_hotel(owner=owner, name="AuthHotel")
    room = await make_room_type(hotel)
    start = TODAY + timedelta(days=10)
    seasonal = await add_seasonal(
        db_session,
        room.id,
        start_date=start,
        end_date=start + timedelta(days=2),
    )
    promo = await add_promo(db_session, hotel_id=hotel.id, code="AUTH10")

    cases = [
        ("get", f"/api/v1/owner/rooms/{room.id}/seasonal-prices", None),
        (
            "post",
            f"/api/v1/owner/rooms/{room.id}/seasonal-prices",
            seasonal_body(start, start + timedelta(days=2), price=7000),
        ),
        (
            "patch",
            f"/api/v1/owner/seasonal-prices/{seasonal.id}",
            {"price_per_night": 7100},
        ),
        ("delete", f"/api/v1/owner/seasonal-prices/{seasonal.id}", None),
        ("get", f"/api/v1/owner/hotels/{hotel.id}/promos", None),
        ("post", f"/api/v1/owner/hotels/{hotel.id}/promos", promo_body("NEWPROMO")),
        ("patch", f"/api/v1/owner/promos/{promo.id}", {"discount_value": 12}),
        ("delete", f"/api/v1/owner/promos/{promo.id}", None),
    ]

    for method, path, body in cases:
        response = await client.request(
            method, path, headers=auth_headers(guest), json=body
        )
        assert response.status_code == 403, (method, path, response.text)
        assert response.json() == {"detail": "Недостаточно прав"}, (method, path)

        response = await client.request(method, path, json=body)
        assert response.status_code == 401, (method, path, response.text)


# ---------------------------------------------------------------------------
# Owner seasonal prices
# ---------------------------------------------------------------------------


async def test_owner_seasonal_prices_create_list_label_and_delete(
    client, make_user, make_hotel, make_room_type, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner, name="SeasonalHotel")
    room = await make_room_type(hotel)
    base = TODAY + timedelta(days=10)

    # Created in non-chronological order; the earliest period starts today.
    later = await post_seasonal(
        client, headers, room.id, base + timedelta(days=5), base + timedelta(days=8),
        price=7000, label="  Поздний сезон  ",
    )
    assert later["price_per_night"] == 7000.0
    assert later["label"] == "Поздний сезон"
    assert later["start_date"] == (base + timedelta(days=5)).isoformat()
    assert later["end_date"] == (base + timedelta(days=8)).isoformat()
    assert later["room_type_id"] == room.id
    assert later["created_at"].endswith("Z")
    assert later["updated_at"].endswith("Z")

    middle = await post_seasonal(
        client, headers, room.id, base + timedelta(days=2), base + timedelta(days=4),
        price=6500.5, label="   ",
    )
    assert middle["label"] is None

    today_period = await post_seasonal(
        client, headers, room.id, TODAY, TODAY + timedelta(days=1), price=5500
    )
    assert today_period["label"] is None
    assert today_period["start_date"] == TODAY.isoformat()

    response = await client.get(
        f"/api/v1/owner/rooms/{room.id}/seasonal-prices", headers=headers
    )
    assert response.status_code == 200
    items = response.json()
    assert [item["id"] for item in items] == [
        today_period["id"],
        middle["id"],
        later["id"],
    ]
    assert [item["start_date"] for item in items] == [
        TODAY.isoformat(),
        (base + timedelta(days=2)).isoformat(),
        (base + timedelta(days=5)).isoformat(),
    ]

    response = await client.delete(
        f"/api/v1/owner/seasonal-prices/{middle['id']}", headers=headers
    )
    assert response.status_code == 204
    assert response.content == b""

    response = await client.get(
        f"/api/v1/owner/rooms/{room.id}/seasonal-prices", headers=headers
    )
    assert [item["id"] for item in response.json()] == [
        today_period["id"],
        later["id"],
    ]

    assert_error(
        await client.delete(
            f"/api/v1/owner/seasonal-prices/{middle['id']}", headers=headers
        ),
        404,
        "Сезонная цена не найдена",
    )


async def test_owner_seasonal_prices_create_validation(
    client, make_user, make_hotel, make_room_type, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    room = await make_room_type(hotel)
    start = TODAY + timedelta(days=10)
    path = f"/api/v1/owner/rooms/{room.id}/seasonal-prices"

    response = await client.post(
        path,
        headers=headers,
        json=seasonal_body(TODAY - timedelta(days=1), TODAY + timedelta(days=1)),
    )
    assert_error(response, 400, "Дата начала не может быть в прошлом")

    response = await client.post(
        path,
        headers=headers,
        json=seasonal_body(start, start),
    )
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert_validation_message(response, "Дата начала должна быть раньше даты окончания")

    response = await client.post(
        path,
        headers=headers,
        json=seasonal_body(start + timedelta(days=2), start + timedelta(days=1)),
    )
    assert_validation_message(response, "Дата начала должна быть раньше даты окончания")

    for price in (-1, 1_000_001):
        response = await client.post(
            path,
            headers=headers,
            json=seasonal_body(start, start + timedelta(days=1), price=price),
        )
        assert response.status_code == 422

    response = await client.post(
        path,
        headers=headers,
        json=seasonal_body(
            start, start + timedelta(days=1), label="x" * 121
        ),
    )
    assert response.status_code == 422

    # Zero price is allowed by the contract.
    response = await client.post(
        path,
        headers=headers,
        json=seasonal_body(start, start + timedelta(days=1), price=0),
    )
    assert response.status_code == 201, response.text
    assert response.json()["price_per_night"] == 0.0


async def test_owner_seasonal_prices_overlap_and_touching_boundaries(
    client, make_user, make_hotel, make_room_type, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    room = await make_room_type(hotel)
    start = TODAY + timedelta(days=10)
    path = f"/api/v1/owner/rooms/{room.id}/seasonal-prices"

    middle = await post_seasonal(
        client, headers, room.id, start, start + timedelta(days=3), price=6000
    )
    # Touching on both sides is allowed: [start-2, start) and [start+3, start+5).
    before = await post_seasonal(
        client, headers, room.id, start - timedelta(days=2), start, price=5800
    )
    after = await post_seasonal(
        client, headers, room.id,
        start + timedelta(days=3), start + timedelta(days=5), price=6200,
    )

    overlap_cases = [
        (start + timedelta(days=1), start + timedelta(days=2)),  # inside
        (start + timedelta(days=2), start + timedelta(days=4)),  # right edge
        (start - timedelta(days=3), start - timedelta(days=1)),  # left edge
        (start - timedelta(days=5), start + timedelta(days=10)),  # spans all
    ]
    for new_start, new_end in overlap_cases:
        response = await client.post(
            path,
            headers=headers,
            json=seasonal_body(new_start, new_end, price=6100),
        )
        assert_error(
            response, 409, "Период сезонной цены пересекается с существующим"
        )

    response = await client.get(path, headers=headers)
    assert [item["id"] for item in response.json()] == [
        before["id"],
        middle["id"],
        after["id"],
    ]


async def test_owner_seasonal_prices_patch_partial_and_label_clearing(
    client, make_user, make_hotel, make_room_type, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    room = await make_room_type(hotel)
    start = TODAY + timedelta(days=10)
    created = await post_seasonal(
        client, headers, room.id, start, start + timedelta(days=3),
        price=6000, label=" Сезон ",
    )
    path = f"/api/v1/owner/seasonal-prices/{created['id']}"

    response = await client.patch(path, headers=headers, json={})
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert response.json()["price_per_night"] == 6000.0
    assert response.json()["label"] == "Сезон"

    response = await client.patch(
        path, headers=headers, json={"price_per_night": 6800.5}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["price_per_night"] == 6800.5
    assert data["start_date"] == start.isoformat()
    assert data["end_date"] == (start + timedelta(days=3)).isoformat()
    assert data["label"] == "Сезон"

    response = await client.patch(
        path, headers=headers, json={"label": "  Обновлено  "}
    )
    assert response.status_code == 200
    assert response.json()["label"] == "Обновлено"
    assert response.json()["price_per_night"] == 6800.5

    response = await client.patch(path, headers=headers, json={"label": ""})
    assert response.status_code == 200
    assert response.json()["label"] is None
    assert response.json()["price_per_night"] == 6800.5

    response = await client.patch(path, headers=headers, json={"label": "Снова"})
    assert response.status_code == 200
    assert response.json()["label"] == "Снова"
    response = await client.patch(path, headers=headers, json={"label": None})
    assert response.status_code == 200
    assert response.json()["label"] is None

    response = await client.patch(
        path,
        headers=headers,
        json={"end_date": (start + timedelta(days=5)).isoformat()},
    )
    assert response.status_code == 200
    assert response.json()["end_date"] == (start + timedelta(days=5)).isoformat()
    assert response.json()["start_date"] == start.isoformat()

    response = await client.patch(
        path,
        headers=headers,
        json={"start_date": (start + timedelta(days=1)).isoformat()},
    )
    assert response.status_code == 200
    assert response.json()["start_date"] == (start + timedelta(days=1)).isoformat()
    assert response.json()["end_date"] == (start + timedelta(days=5)).isoformat()


async def test_owner_seasonal_prices_patch_validation_conflicts_and_past(
    client, db_session, make_user, make_hotel, make_room_type, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    room = await make_room_type(hotel)
    start = TODAY + timedelta(days=10)
    first = await post_seasonal(
        client, headers, room.id, start, start + timedelta(days=3), price=6000
    )
    second = await post_seasonal(
        client, headers, room.id,
        start + timedelta(days=5), start + timedelta(days=8), price=6200,
    )
    first_path = f"/api/v1/owner/seasonal-prices/{first['id']}"
    second_path = f"/api/v1/owner/seasonal-prices/{second['id']}"

    # Extending first into second's period overlaps.
    response = await client.patch(
        first_path,
        headers=headers,
        json={"end_date": (start + timedelta(days=6)).isoformat()},
    )
    assert_error(
        response, 409, "Период сезонной цены пересекается с существующим"
    )

    # Moving second's start into first's period overlaps.
    response = await client.patch(
        second_path,
        headers=headers,
        json={"start_date": (start + timedelta(days=2)).isoformat()},
    )
    assert_error(
        response, 409, "Период сезонной цены пересекается с существующим"
    )

    # Same range for the record itself is not an overlap.
    response = await client.patch(
        second_path,
        headers=headers,
        json={
            "start_date": (start + timedelta(days=5)).isoformat(),
            "end_date": (start + timedelta(days=8)).isoformat(),
        },
    )
    assert response.status_code == 200, response.text

    # Runtime validation of the resulting range.
    for end in (start, start - timedelta(days=1)):
        response = await client.patch(
            first_path,
            headers=headers,
            json={"end_date": end.isoformat()},
        )
        assert_error(response, 422, "Дата начала должна быть раньше даты окончания")

    # Changed start_date in the past is rejected.
    response = await client.patch(
        first_path,
        headers=headers,
        json={"start_date": (TODAY - timedelta(days=1)).isoformat()},
    )
    assert_error(response, 400, "Дата начала не может быть в прошлом")

    # Existing historical record may be updated as long as start_date is unchanged.
    past_record = await add_seasonal(
        db_session,
        room.id,
        start_date=TODAY - timedelta(days=10),
        end_date=TODAY - timedelta(days=5),
        price_per_night=4500,
        label="Прошлый сезон",
    )
    past_path = f"/api/v1/owner/seasonal-prices/{past_record.id}"

    response = await client.patch(
        past_path, headers=headers, json={"price_per_night": 4700}
    )
    assert response.status_code == 200, response.text
    assert response.json()["price_per_night"] == 4700.0
    assert response.json()["start_date"] == (TODAY - timedelta(days=10)).isoformat()

    response = await client.patch(
        past_path,
        headers=headers,
        json={"start_date": (TODAY - timedelta(days=10)).isoformat()},
    )
    assert response.status_code == 200, response.text

    response = await client.patch(
        past_path,
        headers=headers,
        json={"start_date": (TODAY - timedelta(days=9)).isoformat()},
    )
    assert_error(response, 400, "Дата начала не может быть в прошлом")


async def test_owner_seasonal_prices_ownership_and_deleted_category(
    client, db_session, make_user, make_hotel, make_room_type, auth_headers
) -> None:
    owner1 = await make_user(role="owner")
    owner2 = await make_user(role="owner")
    headers1 = auth_headers(owner1)
    hotel2 = await make_hotel(owner=owner2, name="OtherHotel")
    room2 = await make_room_type(hotel2)
    start = TODAY + timedelta(days=10)
    seasonal2 = await add_seasonal(
        db_session, room2.id, start_date=start, end_date=start + timedelta(days=2)
    )

    assert_error(
        await client.get(
            f"/api/v1/owner/rooms/{room2.id}/seasonal-prices", headers=headers1
        ),
        404,
        "Категория номера не найдена",
    )
    assert_error(
        await client.post(
            f"/api/v1/owner/rooms/{room2.id}/seasonal-prices",
            headers=headers1,
            json=seasonal_body(start, start + timedelta(days=2)),
        ),
        404,
        "Категория номера не найдена",
    )
    assert_error(
        await client.patch(
            f"/api/v1/owner/seasonal-prices/{seasonal2.id}",
            headers=headers1,
            json={"price_per_night": 7000},
        ),
        404,
        "Сезонная цена не найдена",
    )
    assert_error(
        await client.delete(
            f"/api/v1/owner/seasonal-prices/{seasonal2.id}", headers=headers1
        ),
        404,
        "Сезонная цена не найдена",
    )

    assert_error(
        await client.get(
            "/api/v1/owner/rooms/99999/seasonal-prices", headers=headers1
        ),
        404,
        "Категория номера не найдена",
    )
    assert_error(
        await client.patch(
            "/api/v1/owner/seasonal-prices/99999",
            headers=headers1,
            json={},
        ),
        404,
        "Сезонная цена не найдена",
    )
    assert_error(
        await client.delete("/api/v1/owner/seasonal-prices/99999", headers=headers1),
        404,
        "Сезонная цена не найдена",
    )

    # Soft-deleted category hides its seasonal prices from all owner operations.
    hotel1 = await make_hotel(owner=owner1)
    deleted_room = await make_room_type(hotel1)
    deleted_seasonal = await add_seasonal(
        db_session,
        deleted_room.id,
        start_date=start,
        end_date=start + timedelta(days=2),
    )
    deleted_room.deleted_at = datetime.now(UTC)
    db_session.add(deleted_room)
    await db_session.commit()

    assert_error(
        await client.get(
            f"/api/v1/owner/rooms/{deleted_room.id}/seasonal-prices",
            headers=headers1,
        ),
        404,
        "Категория номера не найдена",
    )
    assert_error(
        await client.post(
            f"/api/v1/owner/rooms/{deleted_room.id}/seasonal-prices",
            headers=headers1,
            json=seasonal_body(start, start + timedelta(days=2)),
        ),
        404,
        "Категория номера не найдена",
    )
    assert_error(
        await client.patch(
            f"/api/v1/owner/seasonal-prices/{deleted_seasonal.id}",
            headers=headers1,
            json={"price_per_night": 7000},
        ),
        404,
        "Сезонная цена не найдена",
    )
    assert_error(
        await client.delete(
            f"/api/v1/owner/seasonal-prices/{deleted_seasonal.id}",
            headers=headers1,
        ),
        404,
        "Сезонная цена не найдена",
    )


async def test_owner_seasonal_price_delete_preserves_booking_snapshot(
    client, db_session, session_factory, make_user, make_hotel, make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    room = await make_room_type(hotel)
    start = TODAY + timedelta(days=10)
    seasonal = await post_seasonal(
        client, headers, room.id, start, start + timedelta(days=2),
        price=6500, label="Сезон",
    )
    daily_prices = [
        {
            "date": start.isoformat(),
            "base_price": 5000.0,
            "price_per_night": 6500.0,
            "seasonal_price_id": seasonal["id"],
            "seasonal_label": "Сезон",
        },
        {
            "date": (start + timedelta(days=1)).isoformat(),
            "base_price": 5000.0,
            "price_per_night": 6500.0,
            "seasonal_price_id": seasonal["id"],
            "seasonal_label": "Сезон",
        },
    ]
    booking = await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=hotel.id,
        room_type_id=room.id,
        check_in=start,
        check_out=start + timedelta(days=2),
        subtotal=13000,
        base_subtotal=10000,
        total_price=13000,
        daily_prices=daily_prices,
    )

    response = await client.delete(
        f"/api/v1/owner/seasonal-prices/{seasonal['id']}", headers=headers
    )
    assert response.status_code == 204

    async with session_factory() as session:
        row = await session.get(Booking, booking.id)
        assert row is not None
        assert row.total_price == Decimal("13000.00")
        assert row.subtotal == Decimal("13000.00")
        assert row.daily_prices == daily_prices


# ---------------------------------------------------------------------------
# Owner promo codes
# ---------------------------------------------------------------------------


async def test_owner_promos_list_sorting_and_includes_inactive(
    client, db_session, make_user, make_hotel, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    t1 = datetime(2026, 1, 1, tzinfo=UTC)
    t2 = t1 + timedelta(hours=1)
    first = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="OLD111",
        valid_from=TODAY - timedelta(days=30),
        valid_until=TODAY - timedelta(days=1),
        created_at=t1,
    )
    second = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="INACT222",
        is_active=False,
        created_at=t2,
    )
    third = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="LATEST3",
        created_at=t2,
    )

    response = await client.get(
        f"/api/v1/owner/hotels/{hotel.id}/promos", headers=headers
    )
    assert response.status_code == 200
    items = response.json()
    # created_at DESC, id DESC (second and third share created_at).
    assert [item["id"] for item in items] == [third.id, second.id, first.id]
    assert [item["code"] for item in items] == ["LATEST3", "INACT222", "OLD111"]
    assert items[1]["is_active"] is False
    assert items[2]["valid_until"] == (TODAY - timedelta(days=1)).isoformat()


async def test_owner_promo_create_normalization_defaults_and_fixed(
    client, make_user, make_hotel, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    path = f"/api/v1/owner/hotels/{hotel.id}/promos"

    response = await client.post(
        path,
        headers=headers,
        json=promo_body(
            "  summer10  ",
            discount_type="percent",
            discount_value=15,
            valid_from=TODAY,
            valid_until=TODAY + timedelta(days=30),
            max_uses=100,
        ),
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["hotel_id"] == hotel.id
    assert data["code"] == "SUMMER10"
    assert data["discount_type"] == "percent"
    assert data["discount_value"] == 15.0
    assert data["valid_from"] == TODAY.isoformat()
    assert data["valid_until"] == (TODAY + timedelta(days=30)).isoformat()
    assert data["max_uses"] == 100
    assert data["used_count"] == 0
    assert data["is_active"] is True
    assert data["created_at"].endswith("Z")
    assert data["updated_at"].endswith("Z")

    # max_uses defaults to null; valid_from == valid_until is allowed.
    response = await client.post(
        path,
        headers=headers,
        json=promo_body(
            "fixed500",
            discount_type="fixed",
            discount_value=500.5,
            valid_from=TODAY,
            valid_until=TODAY,
        ),
    )
    assert response.status_code == 201, response.text
    fixed = response.json()
    assert fixed["code"] == "FIXED500"
    assert fixed["discount_type"] == "fixed"
    assert fixed["discount_value"] == 500.5
    assert fixed["max_uses"] is None
    assert fixed["used_count"] == 0
    assert fixed["is_active"] is True

    # Percent boundary 100 and explicit is_active=false.
    response = await client.post(
        path,
        headers=headers,
        json=promo_body(
            "max100", discount_type="percent", discount_value=100, is_active=False
        ),
    )
    assert response.status_code == 201, response.text
    assert response.json()["code"] == "MAX100"
    assert response.json()["discount_value"] == 100.0
    assert response.json()["is_active"] is False


async def test_owner_promo_create_invalid_code(
    client, make_user, make_hotel, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    path = f"/api/v1/owner/hotels/{hotel.id}/promos"
    message = "Код должен содержать 3–32 символа"

    for code in ["ab", "A" * 33, "AB CD", "ПРОМО10", "bad!"]:
        response = await client.post(
            path, headers=headers, json=promo_body(code)
        )
        assert_validation_message(response, message)


async def test_owner_promo_create_discount_and_date_validation(
    client, make_user, make_hotel, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    path = f"/api/v1/owner/hotels/{hotel.id}/promos"
    percent_message = "Скидка в процентах должна быть больше 0 и не превышать 100"
    fixed_message = (
        "Фиксированная скидка должна быть больше 0 и не превышать 1 000 000"
    )
    date_message = "Дата начала действия не может быть позже даты окончания"

    for value in (0, -10, 100.01):
        response = await client.post(
            path,
            headers=headers,
            json=promo_body(
                "BADPCT", discount_type="percent", discount_value=value
            ),
        )
        assert_validation_message(response, percent_message)

    for value in (0, -5, 1_000_000.01):
        response = await client.post(
            path,
            headers=headers,
            json=promo_body(
                "BADFIX", discount_type="fixed", discount_value=value
            ),
        )
        assert_validation_message(response, fixed_message)

    response = await client.post(
        path,
        headers=headers,
        json=promo_body(
            "BADDATES",
            valid_from=TODAY + timedelta(days=10),
            valid_until=TODAY + timedelta(days=5),
        ),
    )
    assert_validation_message(response, date_message)

    response = await client.post(
        path, headers=headers, json=promo_body("BADUSES", max_uses=0)
    )
    assert response.status_code == 422


async def test_owner_promo_create_global_duplicate_check(
    client, make_user, make_hotel, auth_headers
) -> None:
    owner1 = await make_user(role="owner")
    owner2 = await make_user(role="owner")
    hotel1 = await make_hotel(owner=owner1, name="H1")
    hotel2 = await make_hotel(owner=owner2, name="H2")
    created = await create_promo(client, auth_headers(owner1), hotel1.id, " dup10 ")
    assert created["code"] == "DUP10"

    response = await client.post(
        f"/api/v1/owner/hotels/{hotel1.id}/promos",
        headers=auth_headers(owner1),
        json=promo_body("  DUP10 "),
    )
    assert_error(response, 409, "Промокод с таким кодом уже существует")

    response = await client.post(
        f"/api/v1/owner/hotels/{hotel2.id}/promos",
        headers=auth_headers(owner2),
        json=promo_body("Dup10"),
    )
    assert_error(response, 409, "Промокод с таким кодом уже существует")


async def test_owner_promo_patch_partial_and_empty(
    client, make_user, make_hotel, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    created = await create_promo(
        client,
        headers,
        hotel.id,
        "patchme",
        discount_value=10,
        valid_from=TODAY,
        valid_until=TODAY + timedelta(days=30),
        max_uses=5,
    )
    path = f"/api/v1/owner/promos/{created['id']}"

    response = await client.patch(path, headers=headers, json={})
    assert response.status_code == 200
    assert response.json()["code"] == "PATCHME"
    assert response.json()["discount_value"] == 10.0

    response = await client.patch(
        path,
        headers=headers,
        json={
            "code": "  new_code ",
            "discount_value": 15.5,
            "max_uses": 10,
            "valid_until": (TODAY + timedelta(days=20)).isoformat(),
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == created["id"]
    assert data["code"] == "NEW_CODE"
    assert data["discount_type"] == "percent"
    assert data["discount_value"] == 15.5
    assert data["max_uses"] == 10
    assert data["valid_from"] == TODAY.isoformat()
    assert data["valid_until"] == (TODAY + timedelta(days=20)).isoformat()
    assert data["used_count"] == 0
    assert data["is_active"] is True

    # Changing only the type is validated against the merged value.
    response = await client.patch(
        path, headers=headers, json={"discount_type": "fixed"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["discount_type"] == "fixed"
    assert response.json()["discount_value"] == 15.5


async def test_owner_promo_patch_max_uses_and_used_count(
    client, db_session, make_user, make_hotel, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    promo = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="LIMITED",
        used_count=3,
        max_uses=5,
    )
    path = f"/api/v1/owner/promos/{promo.id}"

    response = await client.patch(path, headers=headers, json={"max_uses": 2})
    assert_error(
        response,
        409,
        "Лимит использований не может быть меньше уже использованного количества",
    )

    response = await client.patch(path, headers=headers, json={"max_uses": 3})
    assert response.status_code == 200, response.text
    assert response.json()["max_uses"] == 3
    assert response.json()["used_count"] == 3

    response = await client.patch(path, headers=headers, json={"max_uses": None})
    assert response.status_code == 200, response.text
    assert response.json()["max_uses"] is None
    assert response.json()["used_count"] == 3

    # used_count is not editable even if passed in the payload.
    response = await client.patch(
        path, headers=headers, json={"max_uses": 4, "used_count": 99}
    )
    assert response.status_code == 200, response.text
    assert response.json()["max_uses"] == 4
    assert response.json()["used_count"] == 3


async def test_owner_promo_patch_validation_after_merge(
    client, db_session, make_user, make_hotel, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    percent_promo = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="PCT10",
        discount_type="percent",
        discount_value=10,
        valid_from=TODAY,
        valid_until=TODAY + timedelta(days=10),
    )
    fixed_promo = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="FIX500K",
        discount_type="fixed",
        discount_value=500000,
        valid_from=TODAY,
        valid_until=TODAY + timedelta(days=10),
    )
    percent_path = f"/api/v1/owner/promos/{percent_promo.id}"
    fixed_path = f"/api/v1/owner/promos/{fixed_promo.id}"
    percent_message = "Скидка в процентах должна быть больше 0 и не превышать 100"
    date_message = "Дата начала действия не может быть позже даты окончания"

    response = await client.patch(
        percent_path, headers=headers, json={"discount_value": 150}
    )
    assert_error(response, 422, percent_message)

    response = await client.patch(
        fixed_path, headers=headers, json={"discount_type": "percent"}
    )
    assert_error(response, 422, percent_message)

    response = await client.patch(
        percent_path,
        headers=headers,
        json={"valid_from": (TODAY + timedelta(days=20)).isoformat()},
    )
    assert_error(response, 422, date_message)

    response = await client.patch(
        percent_path,
        headers=headers,
        json={"valid_until": (TODAY - timedelta(days=1)).isoformat()},
    )
    assert_error(response, 422, date_message)

    response = await client.patch(
        percent_path, headers=headers, json={"discount_value": 0}
    )
    assert response.status_code == 422

    # Failed patches did not modify the stored promo.
    response = await client.patch(percent_path, headers=headers, json={})
    assert response.status_code == 200
    assert response.json()["discount_value"] == 10.0
    assert response.json()["valid_from"] == TODAY.isoformat()
    assert response.json()["valid_until"] == (TODAY + timedelta(days=10)).isoformat()


async def test_owner_promo_patch_duplicate_code(
    client, db_session, make_user, make_hotel, auth_headers
) -> None:
    owner = await make_user(role="owner")
    headers = auth_headers(owner)
    hotel1 = await make_hotel(owner=owner, name="H1")
    hotel2 = await make_hotel(owner=owner, name="H2")
    first = await add_promo(db_session, hotel_id=hotel1.id, code="CODE111")
    second = await add_promo(db_session, hotel_id=hotel2.id, code="CODE222")
    second_path = f"/api/v1/owner/promos/{second.id}"

    response = await client.patch(
        second_path, headers=headers, json={"code": "  code111 "}
    )
    assert_error(response, 409, "Промокод с таким кодом уже существует")

    # Re-sending own code in another case is allowed.
    response = await client.patch(
        second_path, headers=headers, json={"code": "code222"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["code"] == "CODE222"
    assert response.json()["id"] == second.id
    assert first.id != second.id


async def test_owner_promos_ownership_isolation(
    client, db_session, make_user, make_hotel, auth_headers
) -> None:
    owner1 = await make_user(role="owner")
    owner2 = await make_user(role="owner")
    headers1 = auth_headers(owner1)
    hotel2 = await make_hotel(owner=owner2, name="OtherHotel")
    promo2 = await add_promo(db_session, hotel_id=hotel2.id, code="OTHER10")

    assert_error(
        await client.get(
            f"/api/v1/owner/hotels/{hotel2.id}/promos", headers=headers1
        ),
        404,
        "Отель не найден",
    )
    assert_error(
        await client.post(
            f"/api/v1/owner/hotels/{hotel2.id}/promos",
            headers=headers1,
            json=promo_body("NEWCODE"),
        ),
        404,
        "Отель не найден",
    )
    assert_error(
        await client.patch(
            f"/api/v1/owner/promos/{promo2.id}",
            headers=headers1,
            json={"discount_value": 12},
        ),
        404,
        "Промокод не найден",
    )
    assert_error(
        await client.delete(
            f"/api/v1/owner/promos/{promo2.id}", headers=headers1
        ),
        404,
        "Промокод не найден",
    )

    assert_error(
        await client.get("/api/v1/owner/hotels/99999/promos", headers=headers1),
        404,
        "Отель не найден",
    )
    assert_error(
        await client.patch(
            "/api/v1/owner/promos/99999", headers=headers1, json={}
        ),
        404,
        "Промокод не найден",
    )
    assert_error(
        await client.delete("/api/v1/owner/promos/99999", headers=headers1),
        404,
        "Промокод не найден",
    )


async def test_owner_promo_delete_sets_booking_promo_id_null_and_keeps_snapshot(
    client, db_session, session_factory, make_user, make_hotel, make_room_type,
    auth_headers,
) -> None:
    owner = await make_user(role="owner")
    guest = await make_user(role="guest")
    headers = auth_headers(owner)
    hotel = await make_hotel(owner=owner)
    room = await make_room_type(hotel)
    promo = await create_promo(
        client, headers, hotel.id, "save10", discount_value=10, max_uses=5
    )
    start = TODAY + timedelta(days=2)
    booking = await add_booking(
        db_session,
        user_id=guest.id,
        hotel_id=hotel.id,
        room_type_id=room.id,
        check_in=start,
        check_out=start + timedelta(days=2),
        price_per_night=5000,
        base_subtotal=10000,
        subtotal=11000,
        discount_amount=1100,
        total_price=9900,
        promo_code_id=promo["id"],
        promo_code="SAVE10",
    )

    response = await client.delete(
        f"/api/v1/owner/promos/{promo['id']}", headers=headers
    )
    assert response.status_code == 204
    assert response.content == b""

    response = await client.get(
        f"/api/v1/owner/hotels/{hotel.id}/promos", headers=headers
    )
    assert response.status_code == 200
    assert response.json() == []

    assert_error(
        await client.delete(
            f"/api/v1/owner/promos/{promo['id']}", headers=headers
        ),
        404,
        "Промокод не найден",
    )

    async with session_factory() as session:
        row = await session.get(Booking, booking.id)
        assert row is not None
        assert row.promo_code_id is None
        assert row.promo_code == "SAVE10"
        assert row.subtotal == Decimal("11000.00")
        assert row.discount_amount == Decimal("1100.00")
        assert row.total_price == Decimal("9900.00")


# ---------------------------------------------------------------------------
# Public price quote
# ---------------------------------------------------------------------------


async def test_price_quote_public_no_seasonal_and_empty_promo(
    client, db_session, make_hotel, make_room_type
) -> None:
    hotel = await make_hotel(name="QuoteHotel")
    room = await make_room_type(hotel, price_per_night=5000)
    response = await client.get(
        f"/api/v1/rooms/{room.id}/price-quote",
        params={
            "check_in": TODAY.isoformat(),
            "check_out": (TODAY + timedelta(days=2)).isoformat(),
            "promo_code": "",
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data == {
        "room_type_id": room.id,
        "check_in": TODAY.isoformat(),
        "check_out": (TODAY + timedelta(days=2)).isoformat(),
        "nights": 2,
        "rooms_count": 1,
        "base_price_per_night": 5000.0,
        "daily_prices": [
            {
                "date": TODAY.isoformat(),
                "base_price": 5000.0,
                "price_per_night": 5000.0,
                "seasonal_price_id": None,
                "seasonal_label": None,
            },
            {
                "date": (TODAY + timedelta(days=1)).isoformat(),
                "base_price": 5000.0,
                "price_per_night": 5000.0,
                "seasonal_price_id": None,
                "seasonal_label": None,
            },
        ],
        "base_subtotal": 10000.0,
        "subtotal": 10000.0,
        "seasonal_adjustment": 0.0,
        "promo": None,
        "discount_amount": 0.0,
        "total_price": 10000.0,
    }


async def test_price_quote_not_found_and_deleted_category(
    client, db_session, make_hotel, make_room_type
) -> None:
    assert_error(
        await client.get(
            "/api/v1/rooms/99999/price-quote",
            params={
                "check_in": TODAY.isoformat(),
                "check_out": (TODAY + timedelta(days=1)).isoformat(),
            },
        ),
        404,
        "Категория номера не найдена",
    )

    hotel = await make_hotel()
    room = await make_room_type(hotel)
    room.deleted_at = datetime.now(UTC)
    db_session.add(room)
    await db_session.commit()

    assert_error(
        await client.get(
            f"/api/v1/rooms/{room.id}/price-quote",
            params={
                "check_in": TODAY.isoformat(),
                "check_out": (TODAY + timedelta(days=1)).isoformat(),
            },
        ),
        404,
        "Категория номера не найдена",
    )


async def test_price_quote_validation_dates_rooms_count_and_promo_length(
    client, make_hotel, make_room_type
) -> None:
    hotel = await make_hotel()
    room = await make_room_type(hotel)
    url = f"/api/v1/rooms/{room.id}/price-quote"

    response = await client.get(
        url,
        params={
            "check_in": (TODAY - timedelta(days=1)).isoformat(),
            "check_out": (TODAY + timedelta(days=1)).isoformat(),
        },
    )
    assert_error(response, 400, "Дата заезда не может быть в прошлом")

    for check_in, check_out in [
        (TODAY, TODAY),
        (TODAY + timedelta(days=2), TODAY + timedelta(days=1)),
    ]:
        response = await client.get(
            url,
            params={
                "check_in": check_in.isoformat(),
                "check_out": check_out.isoformat(),
            },
        )
        assert_error(response, 422, "Дата заезда должна быть раньше даты выезда")

    response = await client.get(
        url,
        params={
            "check_in": TODAY.isoformat(),
            "check_out": (TODAY + timedelta(days=1)).isoformat(),
            "rooms_count": 0,
        },
    )
    assert response.status_code == 422

    response = await client.get(
        url,
        params={
            "check_in": TODAY.isoformat(),
            "check_out": (TODAY + timedelta(days=1)).isoformat(),
            "promo_code": "A" * 33,
        },
    )
    assert response.status_code == 422

    # A 32-character code passes query validation and is looked up normally.
    response = await client.get(
        url,
        params={
            "check_in": TODAY.isoformat(),
            "check_out": (TODAY + timedelta(days=1)).isoformat(),
            "promo_code": "A" * 32,
        },
    )
    assert_error(response, 404, "Промокод не найден")


async def test_price_quote_seasonal_boundaries_rooms_and_adjustment(
    client, db_session, make_hotel, make_room_type
) -> None:
    hotel = await make_hotel()
    room = await make_room_type(hotel, price_per_night=5000)
    start = TODAY + timedelta(days=20)
    seasonal = await add_seasonal(
        db_session,
        room.id,
        start_date=start,
        end_date=start + timedelta(days=2),
        price_per_night=6500.25,
        label="Высокий сезон",
    )

    response = await client.get(
        f"/api/v1/rooms/{room.id}/price-quote",
        params={
            "check_in": (start - timedelta(days=1)).isoformat(),
            "check_out": (start + timedelta(days=3)).isoformat(),
            "rooms_count": 2,
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["nights"] == 4
    assert data["rooms_count"] == 2
    assert data["base_price_per_night"] == 5000.0
    assert [item["date"] for item in data["daily_prices"]] == [
        (start - timedelta(days=1)).isoformat(),
        start.isoformat(),
        (start + timedelta(days=1)).isoformat(),
        (start + timedelta(days=2)).isoformat(),
    ]
    assert [item["base_price"] for item in data["daily_prices"]] == [5000.0] * 4
    assert [item["price_per_night"] for item in data["daily_prices"]] == [
        5000.0,
        6500.25,
        6500.25,
        5000.0,
    ]
    assert [item["seasonal_price_id"] for item in data["daily_prices"]] == [
        None,
        seasonal.id,
        seasonal.id,
        None,
    ]
    assert [item["seasonal_label"] for item in data["daily_prices"]] == [
        None,
        "Высокий сезон",
        "Высокий сезон",
        None,
    ]
    assert data["base_subtotal"] == 40000.0
    assert data["subtotal"] == 46001.0
    assert data["seasonal_adjustment"] == 6001.0
    assert data["promo"] is None
    assert data["discount_amount"] == 0.0
    assert data["total_price"] == 46001.0

    # A cheaper seasonal period produces a negative adjustment.
    await add_seasonal(
        db_session,
        room.id,
        start_date=start + timedelta(days=5),
        end_date=start + timedelta(days=7),
        price_per_night=4000,
        label="Низкий сезон",
    )
    response = await client.get(
        f"/api/v1/rooms/{room.id}/price-quote",
        params={
            "check_in": (start + timedelta(days=5)).isoformat(),
            "check_out": (start + timedelta(days=7)).isoformat(),
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["base_subtotal"] == 10000.0
    assert data["subtotal"] == 8000.0
    assert data["seasonal_adjustment"] == -2000.0
    assert data["total_price"] == 8000.0


async def test_price_quote_percent_promo_normalization_and_used_count_unchanged(
    client, db_session, session_factory, make_hotel, make_room_type
) -> None:
    hotel = await make_hotel()
    room = await make_room_type(hotel, price_per_night=5000)
    start = TODAY + timedelta(days=5)
    await add_seasonal(
        db_session,
        room.id,
        start_date=start,
        end_date=start + timedelta(days=1),
        price_per_night=5000.5,
    )
    promo = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="SAVE7_5",
        discount_type="percent",
        discount_value=7.5,
        used_count=1,
        max_uses=3,
    )

    response = await client.get(
        f"/api/v1/rooms/{room.id}/price-quote",
        params={
            "check_in": start.isoformat(),
            "check_out": (start + timedelta(days=2)).isoformat(),
            "promo_code": "  save7_5  ",
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["base_subtotal"] == 10000.0
    assert data["subtotal"] == 10000.5
    assert data["seasonal_adjustment"] == 0.5
    assert data["promo"] == {
        "code": "SAVE7_5",
        "discount_type": "percent",
        "discount_value": 7.5,
        "discount_amount": 750.04,
    }
    assert data["discount_amount"] == 750.04
    assert data["total_price"] == 9250.46

    async with session_factory() as session:
        stored = await session.get(PromoCode, promo.id)
        assert stored is not None
        assert stored.used_count == 1


async def test_price_quote_fixed_promo_and_cap(
    client, db_session, make_hotel, make_room_type
) -> None:
    hotel = await make_hotel()
    room = await make_room_type(hotel, price_per_night=5000)
    fixed = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="FIXED1500",
        discount_type="fixed",
        discount_value=1500.75,
    )
    huge = await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="FIXEDMAX",
        discount_type="fixed",
        discount_value=100000,
    )
    params = {
        "check_in": TODAY.isoformat(),
        "check_out": (TODAY + timedelta(days=2)).isoformat(),
    }

    response = await client.get(
        f"/api/v1/rooms/{room.id}/price-quote",
        params={**params, "promo_code": fixed.code},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["subtotal"] == 10000.0
    assert data["promo"] == {
        "code": "FIXED1500",
        "discount_type": "fixed",
        "discount_value": 1500.75,
        "discount_amount": 1500.75,
    }
    assert data["discount_amount"] == 1500.75
    assert data["total_price"] == 8499.25

    response = await client.get(
        f"/api/v1/rooms/{room.id}/price-quote",
        params={**params, "promo_code": huge.code},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["promo"]["discount_amount"] == 10000.0
    assert data["discount_amount"] == 10000.0
    assert data["total_price"] == 0.0


async def test_price_quote_promo_errors_found_hotel_active_and_dates(
    client, db_session, make_hotel, make_room_type
) -> None:
    hotel = await make_hotel(name="H1")
    room = await make_room_type(hotel)
    other_hotel = await make_hotel(name="H2")
    params = {
        "check_in": TODAY.isoformat(),
        "check_out": (TODAY + timedelta(days=1)).isoformat(),
    }
    url = f"/api/v1/rooms/{room.id}/price-quote"

    await add_promo(db_session, hotel_id=other_hotel.id, code="OTHER10")
    await add_promo(
        db_session, hotel_id=other_hotel.id, code="OTHEROFF", is_active=False
    )
    await add_promo(
        db_session, hotel_id=hotel.id, code="OFF10", is_active=False
    )
    await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="FUTURE10",
        valid_from=TODAY + timedelta(days=1),
        valid_until=TODAY + timedelta(days=5),
    )
    await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="OLD10",
        valid_from=TODAY - timedelta(days=5),
        valid_until=TODAY - timedelta(days=1),
    )

    assert_error(
        await client.get(url, params={**params, "promo_code": "  nosuch  "}),
        404,
        "Промокод не найден",
    )
    # Hotel mismatch is checked before is_active.
    assert_error(
        await client.get(url, params={**params, "promo_code": "OTHER10"}),
        400,
        "Промокод не действует для этого отеля",
    )
    assert_error(
        await client.get(url, params={**params, "promo_code": "OTHEROFF"}),
        400,
        "Промокод не действует для этого отеля",
    )
    assert_error(
        await client.get(url, params={**params, "promo_code": "OFF10"}),
        400,
        "Промокод неактивен",
    )
    assert_error(
        await client.get(url, params={**params, "promo_code": "FUTURE10"}),
        400,
        "Промокод ещё не действует",
    )
    assert_error(
        await client.get(url, params={**params, "promo_code": "OLD10"}),
        400,
        "Срок действия промокода истёк",
    )


async def test_price_quote_promo_errors_exhausted_and_precedence(
    client, db_session, make_hotel, make_room_type
) -> None:
    hotel = await make_hotel()
    room = await make_room_type(hotel)
    params = {
        "check_in": TODAY.isoformat(),
        "check_out": (TODAY + timedelta(days=1)).isoformat(),
    }
    url = f"/api/v1/rooms/{room.id}/price-quote"

    await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="LIMIT10",
        max_uses=1,
        used_count=1,
    )
    await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="LIMITOLD",
        valid_from=TODAY - timedelta(days=5),
        valid_until=TODAY - timedelta(days=1),
        max_uses=1,
        used_count=1,
    )
    await add_promo(
        db_session,
        hotel_id=hotel.id,
        code="TODAY10",
        valid_from=TODAY,
        valid_until=TODAY,
        max_uses=2,
        used_count=0,
    )

    assert_error(
        await client.get(url, params={**params, "promo_code": "LIMIT10"}),
        409,
        "Лимит использований промокода исчерпан",
    )
    # Expired period is checked before the usage limit.
    assert_error(
        await client.get(url, params={**params, "promo_code": "LIMITOLD"}),
        400,
        "Срок действия промокода истёк",
    )

    # valid_from == valid_until == today is inclusive.
    response = await client.get(
        url, params={**params, "promo_code": "today10"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["promo"]["code"] == "TODAY10"
    assert response.json()["promo"]["discount_amount"] == 500.0


# ---------------------------------------------------------------------------
# Public hotels with seasonal prices
# ---------------------------------------------------------------------------


async def test_hotel_detail_without_dates_seasonal_flags_and_room_sorting(
    client, db_session, make_user, make_hotel, make_room_type
) -> None:
    owner = await make_user(role="owner")
    data = await setup_seasonal_hotel(make_hotel, make_room_type, db_session, owner)
    hotel = data["hotel"]

    response = await client.get(f"/api/v1/hotels/{hotel.id}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert [room["name"] for room in body["room_types"]] == [
        "Стандарт",
        "Комфорт",
        "Семейный",
        "Комфорт Плюс",
        "Люкс",
    ]
    by_name = {room["name"]: room for room in body["room_types"]}
    for room in body["room_types"]:
        assert room["total_price"] is None
        assert room["base_total_price"] is None
        assert room["average_price_per_night"] is None
    assert by_name["Стандарт"]["has_seasonal_prices"] is True
    assert by_name["Стандарт"]["price_per_night"] == 4000.0
    for name in ("Комфорт", "Семейный", "Комфорт Плюс", "Люкс"):
        assert by_name[name]["has_seasonal_prices"] is False
    assert body["min_price"] == 4000.0
    assert body["available"] is True


async def test_hotel_detail_with_dates_seasonal_prices_and_min_price(
    client, db_session, make_user, make_hotel, make_room_type
) -> None:
    owner = await make_user(role="owner")
    data = await setup_seasonal_hotel(make_hotel, make_room_type, db_session, owner)
    hotel = data["hotel"]
    start = data["stay_start"]
    url = f"/api/v1/hotels/{hotel.id}"
    stay = {
        "check_in": start.isoformat(),
        "check_out": (start + timedelta(days=2)).isoformat(),
    }

    response = await client.get(url, params={**stay, "guests": 3})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["available"] is True
    assert body["min_price"] == 4600.0
    by_name = {room["name"]: room for room in body["room_types"]}

    standard = by_name["Стандарт"]
    assert standard["price_per_night"] == 4000.0
    assert standard["total_price"] == 24000.0
    assert standard["base_total_price"] == 16000.0
    assert standard["average_price_per_night"] == 6000.0
    assert standard["has_seasonal_prices"] is True

    comfort = by_name["Комфорт"]
    assert comfort["total_price"] == 18400.0
    assert comfort["base_total_price"] == 18400.0
    assert comfort["average_price_per_night"] == 4600.0
    assert comfort["has_seasonal_prices"] is False

    for name in ("Семейный", "Комфорт Плюс"):
        room = by_name[name]
        assert room["price_per_night"] == 4800.0
        assert room["total_price"] == 19200.0
        assert room["base_total_price"] == 19200.0
        assert room["average_price_per_night"] == 4800.0
        assert room["has_seasonal_prices"] is False

    lux = by_name["Люкс"]
    assert lux["total_price"] == 36000.0
    assert lux["average_price_per_night"] == 9000.0

    # Without guests required_rooms is at least 1.
    response = await client.get(url, params=stay)
    assert response.status_code == 200, response.text
    body = response.json()
    standard = next(r for r in body["room_types"] if r["name"] == "Стандарт")
    assert standard["total_price"] == 12000.0
    assert standard["base_total_price"] == 8000.0
    assert standard["average_price_per_night"] == 6000.0
    assert body["min_price"] == 4600.0


async def test_hotel_detail_with_dates_availability_filter_and_fallback(
    client, db_session, make_user, make_hotel, make_room_type
) -> None:
    owner = await make_user(role="owner")
    data = await setup_seasonal_hotel(make_hotel, make_room_type, db_session, owner)
    hotel = data["hotel"]
    start = data["stay_start"]
    stay = {
        "check_in": start.isoformat(),
        "check_out": (start + timedelta(days=2)).isoformat(),
    }
    url = f"/api/v1/hotels/{hotel.id}"

    # guests=5 requires 3 rooms; "Комфорт" has only 2 total units and is skipped.
    response = await client.get(url, params={**stay, "guests": 5})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["available"] is True
    assert body["min_price"] == 4800.0
    comfort = next(r for r in body["room_types"] if r["name"] == "Комфорт")
    assert comfort["total_price"] == 27600.0
    assert comfort["base_total_price"] == 27600.0
    assert comfort["average_price_per_night"] == 4600.0

    # Nobody can host 20 guests -> unavailable, fallback to base minimum.
    response = await client.get(url, params={**stay, "guests": 20})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["available"] is False
    assert body["min_price"] == 4000.0
    standard = next(r for r in body["room_types"] if r["name"] == "Стандарт")
    assert standard["total_price"] == 120000.0
    assert standard["base_total_price"] == 80000.0
    assert standard["average_price_per_night"] == 6000.0


async def test_hotel_detail_has_seasonal_prices_date_intersection(
    client, db_session, make_user, make_hotel, make_room_type
) -> None:
    owner = await make_user(role="owner")
    data = await setup_seasonal_hotel(make_hotel, make_room_type, db_session, owner)
    hotel = data["hotel"]
    start = data["stay_start"]
    url = f"/api/v1/hotels/{hotel.id}"

    # Seasonal period is [start, start+2); a stay after it has no overlap.
    response = await client.get(
        url,
        params={
            "check_in": (start + timedelta(days=10)).isoformat(),
            "check_out": (start + timedelta(days=12)).isoformat(),
            "guests": 1,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    standard = next(r for r in body["room_types"] if r["name"] == "Стандарт")
    assert standard["has_seasonal_prices"] is False
    assert standard["total_price"] == 8000.0
    assert standard["base_total_price"] == 8000.0
    assert standard["average_price_per_night"] == 4000.0
    assert body["min_price"] == 4000.0

    # Touching the exclusive end date does not count as an intersection.
    response = await client.get(
        url,
        params={
            "check_in": (start + timedelta(days=2)).isoformat(),
            "check_out": (start + timedelta(days=4)).isoformat(),
            "guests": 1,
        },
    )
    assert response.status_code == 200, response.text
    standard = next(
        r for r in response.json()["room_types"] if r["name"] == "Стандарт"
    )
    assert standard["has_seasonal_prices"] is False
    assert standard["total_price"] == 8000.0

    # Partial overlap: one seasonal night and one base night.
    response = await client.get(
        url,
        params={
            "check_in": (start + timedelta(days=1)).isoformat(),
            "check_out": (start + timedelta(days=3)).isoformat(),
            "guests": 1,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    standard = next(r for r in body["room_types"] if r["name"] == "Стандарт")
    assert standard["has_seasonal_prices"] is True
    assert standard["total_price"] == 10000.0
    assert standard["base_total_price"] == 8000.0
    assert standard["average_price_per_night"] == 5000.0
    assert body["min_price"] == 4600.0


async def test_hotels_search_seasonal_min_price_sorting_and_filters(
    client, db_session, make_user, make_hotel, make_room_type
) -> None:
    owner = await make_user(role="owner")
    hotel_x = await make_hotel(owner=owner, name="X")
    room_x = await make_room_type(
        hotel_x, name="X-Стандарт", price_per_night=4000, capacity=2, total_units=5
    )
    hotel_y = await make_hotel(owner=owner, name="Y")
    await make_room_type(
        hotel_y, name="Y-Стандарт", price_per_night=5000, capacity=2, total_units=5
    )
    start = TODAY + timedelta(days=30)
    await add_seasonal(
        db_session,
        room_x.id,
        start_date=start,
        end_date=start + timedelta(days=2),
        price_per_night=8000,
    )
    dates = {
        "check_in": start.isoformat(),
        "check_out": (start + timedelta(days=2)).isoformat(),
        "guests": 2,
    }

    # Without dates ordering uses base min_price.
    response = await client.get("/api/v1/hotels", params={"sort": "price_asc"})
    assert response.status_code == 200
    assert [item["name"] for item in response.json()["items"]] == ["X", "Y"]
    assert [item["min_price"] for item in response.json()["items"]] == [4000.0, 5000.0]

    # With dates X's seasonal average (8000) is higher than Y's base (5000).
    response = await client.get(
        "/api/v1/hotels", params={**dates, "sort": "price_asc"}
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["name"] for item in items] == ["Y", "X"]
    assert [item["min_price"] for item in items] == [5000.0, 8000.0]
    assert all(item["available"] is True for item in items)

    response = await client.get(
        "/api/v1/hotels", params={**dates, "sort": "price_desc"}
    )
    assert [item["name"] for item in response.json()["items"]] == ["X", "Y"]

    # Price filters use the seasonal-aware min_price.
    response = await client.get(
        "/api/v1/hotels", params={**dates, "min_price": 6000}
    )
    assert [item["name"] for item in response.json()["items"]] == ["X"]
    response = await client.get(
        "/api/v1/hotels", params={**dates, "max_price": 6000}
    )
    assert [item["name"] for item in response.json()["items"]] == ["Y"]
    response = await client.get(
        "/api/v1/hotels", params={**dates, "min_price": 4500, "max_price": 8500}
    )
    assert {item["name"] for item in response.json()["items"]} == {"X", "Y"}

    # Without dates min_price filter uses base prices instead.
    response = await client.get("/api/v1/hotels", params={"min_price": 4500})
    assert [item["name"] for item in response.json()["items"]] == ["Y"]

