#!/usr/bin/env python3
"""End-to-end HTTP smoke test for StayHub.

Uses only the Python standard library. Start a backend instance first, then run:

    python scripts/smoke.py --base-url http://127.0.0.1:8000

The script is safe to re-run against the same database: it creates uniquely named
records and only uses API calls (no direct DB access).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any


class SmokeError(AssertionError):
    pass


@dataclass
class Response:
    status: int
    body: Any
    headers: dict[str, str]


class Client:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def request(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        json_body: Any = None,
        params: list[tuple[str, Any]] | dict[str, Any] | None = None,
    ) -> Response:
        url = f"{self.base_url}{path}"
        if params:
            items = params.items() if isinstance(params, dict) else params
            pairs: list[tuple[str, str]] = []
            for key, value in items:
                if value is None:
                    continue
                if isinstance(value, (list, tuple)):
                    pairs.extend((key, str(item)) for item in value if item is not None)
                else:
                    pairs.append((key, str(value)))
            query = urllib.parse.urlencode(pairs)
            if query:
                url = f"{url}?{query}"

        data = None
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read()
                status = resp.status
                resp_headers = dict(resp.headers.items())
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            status = exc.code
            resp_headers = dict(exc.headers.items())

        parsed: Any = None
        if raw:
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except ValueError:
                parsed = raw.decode("utf-8", errors="replace")
        return Response(status=status, body=parsed, headers=resp_headers)

    def get(self, path: str, **kwargs: Any) -> Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Response:
        return self.request("POST", path, **kwargs)

    def patch(self, path: str, **kwargs: Any) -> Response:
        return self.request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> Response:
        return self.request("DELETE", path, **kwargs)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise SmokeError(message)


def money(value: Any) -> float:
    """Round a money-like value to 2 decimals with ROUND_HALF_UP."""
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def approx(actual: Any, expected: Any, message: str, tolerance: float = 0.011) -> None:
    check(
        isinstance(actual, (int, float, Decimal)) and not isinstance(actual, bool),
        f"{message}: expected number, got {actual!r}",
    )
    check(
        abs(float(actual) - float(expected)) <= tolerance,
        f"{message}: expected {expected!r}, got {actual!r}",
    )


def error_detail(response: Response, message: str) -> str:
    body = response.body
    check(
        isinstance(body, dict) and isinstance(body.get("detail"), str),
        f"{message}: expected string detail, got {body!r}",
    )
    return str(body["detail"])


def expect(response: Response, status: int | tuple[int, ...], label: str) -> Any:
    allowed = (status,) if isinstance(status, int) else status
    if response.status not in allowed:
        raise SmokeError(
            f"{label}: expected status {allowed}, got {response.status}: {response.body!r}"
        )
    return response.body


def login(client: Client, email: str, password: str) -> tuple[str, dict[str, Any]]:
    body = expect(
        client.post("/api/v1/auth/login", json_body={"email": email, "password": password}),
        200,
        f"login {email}",
    )
    check(body.get("token_type") == "bearer", "login: token_type must be bearer")
    check(bool(body.get("access_token")), "login: access_token must be non-empty")
    return body["access_token"], body["user"]


def main() -> int:
    parser = argparse.ArgumentParser(description="StayHub HTTP smoke test")
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="Backend base URL (default: http://127.0.0.1:8000)",
    )
    args = parser.parse_args()
    client = Client(args.base_url)

    today = datetime.now(UTC).date()
    suffix = uuid.uuid4().hex[:8]
    checks: list[str] = []

    def passed(label: str) -> None:
        checks.append(label)
        print(f"[OK] {label}")

    # 1. Health and docs/OpenAPI.
    health = expect(client.get("/api/health"), 200, "health")
    check(health == {"status": "ok"}, f"unexpected health payload: {health!r}")
    passed("GET /api/health -> 200 {status: ok}")

    openapi = expect(client.get("/api/openapi.json"), 200, "openapi")
    openapi_paths = openapi.get("paths", {})
    expected_paths = {
        "/api/v1/hotels",
        "/api/v1/rooms/{room_type_id}/price-quote",
        "/api/v1/owner/rooms/{room_type_id}/seasonal-prices",
        "/api/v1/owner/seasonal-prices/{seasonal_price_id}",
        "/api/v1/owner/hotels/{hotel_id}/promos",
        "/api/v1/owner/promos/{promo_id}",
    }
    missing_paths = sorted(expected_paths - set(openapi_paths))
    check(not missing_paths, f"OpenAPI missing paths: {missing_paths}")
    expect(client.get("/api/docs"), 200, "swagger docs")
    passed("OpenAPI/Swagger доступны (/api/openapi.json, /api/docs)")

    # 2. Demo guest login + registration + profile + duplicate email.
    guest_token, guest = login(client, "guest@stayhub.ru", "Guest123!")
    check(guest["role"] == "guest", "seed guest must have role=guest")
    me = expect(client.get("/api/v1/auth/me", token=guest_token), 200, "auth/me")
    check(me["email"] == "guest@stayhub.ru", "auth/me email mismatch")
    passed("Логин демо-гостя guest@stayhub.ru и GET /auth/me")

    new_email = f"smoke.guest.{suffix}@example.com"
    register_payload = {
        "email": f"  {new_email.upper()}  ",
        "password": "SmokePass123!",
        "full_name": "  Smoke Tester  ",
        "phone": "+7 900 000-00-00",
    }
    registered = expect(
        client.post("/api/v1/auth/register", json_body=register_payload),
        201,
        "register new guest",
    )
    check(registered["user"]["email"] == new_email, "register must normalize email")
    check(registered["user"]["full_name"] == "Smoke Tester", "register must trim full_name")
    new_guest_token = registered["access_token"]

    duplicate = client.post(
        "/api/v1/auth/register",
        json_body={**register_payload, "email": new_email, "full_name": "Duplicate"},
    )
    check(duplicate.status == 409, f"duplicate register expected 409, got {duplicate.status}")
    passed("Регистрация нового пользователя (201), нормализация email и дубль -> 409")

    updated = expect(
        client.patch(
            "/api/v1/users/me",
            token=new_guest_token,
            json_body={"full_name": "Smoke Tester Updated", "phone": None},
        ),
        200,
        "patch profile",
    )
    check(updated["full_name"] == "Smoke Tester Updated", "profile update failed")
    check(updated["phone"] is None, "profile phone clear failed")
    passed("PATCH /users/me обновляет профиль")

    # 3. Meta directories.
    cities = expect(client.get("/api/v1/cities"), 200, "cities")
    check(isinstance(cities, list) and len(cities) > 0, "cities must be non-empty list")
    check(any(city["name"] == "Москва" for city in cities), "Москва missing in /cities")
    amenities = expect(client.get("/api/v1/amenities"), 200, "amenities")
    check(isinstance(amenities, list) and len(amenities) >= 10, "amenities list too small")
    check(any(item["code"] == "wifi" for item in amenities), "wifi missing in /amenities")
    passed(f"Справочники: /cities ({len(cities)}), /amenities ({len(amenities)})")

    # 4. Public search with filters, repeated amenities, sorting, pagination.
    search_in = today + timedelta(days=45)
    search_out = today + timedelta(days=48)
    search_params = [
        ("city", "Москва"),
        ("check_in", search_in.isoformat()),
        ("check_out", search_out.isoformat()),
        ("guests", 2),
        ("amenities", "wifi"),
        ("amenities", "breakfast"),
        ("sort", "price_asc"),
        ("page", 1),
        ("page_size", 12),
    ]
    search = expect(
        client.get("/api/v1/hotels", params=search_params, token=guest_token),
        200,
        "hotel search",
    )
    check(search["page"] == 1 and search["page_size"] == 12, "search pagination echo mismatch")
    check(search["total"] == len(search["items"]), "search total mismatch for single page")
    check(search["total"] > 0, "seed search in Москва returned no hotels")
    prices = [item["min_price"] for item in search["items"]]
    check(prices == sorted(prices), f"price_asc sorting violated: {prices}")
    for item in search["items"]:
        check(item["city"] == "Москва", f"city filter violated: {item['city']}")
        check("wifi" in item["amenity_codes"], "amenities AND filter violated (wifi)")
        check("breakfast" in item["amenity_codes"], "amenities AND filter violated (breakfast)")
        check(isinstance(item["is_favorite"], bool), "is_favorite must be bool")
    passed(
        f"Поиск отелей: city+даты+гости+amenities(AND)+sort+пагинация "
        f"({search['total']} отелей)"
    )

    invalid_dates = client.get(
        "/api/v1/hotels",
        params={"check_in": search_out.isoformat(), "check_out": search_in.isoformat()},
    )
    check(
        invalid_dates.status in (400, 422),
        f"reversed dates expected 400/422, got {invalid_dates.status}",
    )
    passed("Валидация дат поиска: check_in >= check_out отклоняется")

    # 5. Hotel detail with dates/guests.
    hotel_id = search["items"][0]["id"]
    detail = expect(
        client.get(
            f"/api/v1/hotels/{hotel_id}",
            params={
                "check_in": search_in.isoformat(),
                "check_out": search_out.isoformat(),
                "guests": 2,
            },
            token=guest_token,
        ),
        200,
        "hotel detail",
    )
    check(detail["id"] == hotel_id, "hotel detail id mismatch")
    check(isinstance(detail["room_types"], list) and len(detail["room_types"]) > 0, "no room types")
    check("amenities" in detail and "photos" in detail, "hotel detail missing nested fields")
    for room in detail["room_types"]:
        check(room["total_price"] is not None, "room total_price must be set with dates")
        check(
            room["total_price"] >= room["price_per_night"] * 3,
            "room total_price looks invalid for 3 nights",
        )
    passed(f"Карточка отеля #{hotel_id}: room_types, цены за 3 ночи, удобства, фото")

    # 6. Favorites: add (201), repeat (200), list, ids, delete (204), idempotent delete.
    expect(
        client.post(f"/api/v1/hotels/{hotel_id}/favorite", token=new_guest_token),
        201,
        "add favorite",
    )
    repeat = expect(
        client.post(f"/api/v1/hotels/{hotel_id}/favorite", token=new_guest_token),
        200,
        "repeat favorite",
    )
    check(repeat == {"hotel_id": hotel_id, "is_favorite": True}, "favorite state mismatch")
    favorites = expect(
        client.get("/api/v1/favorites", token=new_guest_token), 200, "list favorites"
    )
    check(
        any(item["id"] == hotel_id and item["is_favorite"] for item in favorites),
        "hotel missing in favorites",
    )
    favorite_ids = expect(
        client.get("/api/v1/favorites/ids", token=new_guest_token), 200, "favorite ids"
    )
    check(favorite_ids == sorted(favorite_ids), "favorite ids must be sorted asc")
    check(hotel_id in favorite_ids, "hotel id missing in /favorites/ids")
    expect(
        client.delete(f"/api/v1/hotels/{hotel_id}/favorite", token=new_guest_token),
        204,
        "remove favorite",
    )
    expect(
        client.delete(f"/api/v1/hotels/{hotel_id}/favorite", token=new_guest_token),
        204,
        "remove favorite twice",
    )
    favorite_ids_after = expect(
        client.get("/api/v1/favorites/ids", token=new_guest_token), 200, "favorite ids after"
    )
    check(hotel_id not in favorite_ids_after, "hotel still in favorites after delete")
    passed("Избранное: POST 201/200, GET /favorites и /ids, DELETE 204 (идемпотентно)")

    # 7. Reviewer flow: login guest, review completed booking, duplicate -> 409.
    bookings_body = expect(
        client.get("/api/v1/bookings", token=guest_token), 200, "guest bookings"
    )
    check(isinstance(bookings_body, list) and len(bookings_body) > 0, "seed bookings missing")
    reviewable = next(
        (
            booking
            for booking in bookings_body
            if booking["can_review"] and booking["review_id"] is None
        ),
        None,
    )
    if reviewable is None:
        print("[SKIP] Нет подтверждённой завершённой брони без отзыва для сценария отзыва")
    else:
        review_comment = f"Smoke отзыв {suffix}: всё понравилось, рекомендуем."
        review = expect(
            client.post(
                "/api/v1/reviews",
                token=guest_token,
                json_body={
                    "booking_id": reviewable["id"],
                    "rating": 10,
                    "comment": review_comment,
                },
            ),
            201,
            "create review",
        )
        check(review["hotel_id"] == reviewable["hotel"]["id"], "review hotel mismatch")
        check(review["rating"] == 10, "review rating mismatch")
        duplicate_review = client.post(
            "/api/v1/reviews",
            token=guest_token,
            json_body={
                "booking_id": reviewable["id"],
                "rating": 9,
                "comment": "Повторный отзыв не должен пройти.",
            },
        )
        check(
            duplicate_review.status == 409,
            f"duplicate review expected 409, got {duplicate_review.status}",
        )
        reviews_page = expect(
            client.get(
                f"/api/v1/hotels/{reviewable['hotel']['id']}/reviews",
                params={"page": 1, "page_size": 50},
            ),
            200,
            "hotel reviews",
        )
        check(
            any(item["id"] == review["id"] for item in reviews_page["items"]),
            "created review not returned by GET /hotels/{id}/reviews",
        )
        passed(
            f"Отзыв на бронь #{reviewable['id']}: POST 201, дубль 409, отзыв в списке отеля"
        )

    # 8. Owner login, dashboard endpoints and 403 guard.
    owner_token, owner = login(client, "owner@stayhub.ru", "Owner123!")
    check(owner["role"] == "owner", "seed owner must have role=owner")
    owner_hotels = expect(
        client.get("/api/v1/owner/hotels", token=owner_token), 200, "owner hotels"
    )
    check(isinstance(owner_hotels, list) and len(owner_hotels) > 0, "owner has no seed hotels")
    owner_bookings = expect(
        client.get(
            "/api/v1/owner/bookings",
            token=owner_token,
            params={"page": 1, "page_size": 10},
        ),
        200,
        "owner bookings",
    )
    check(
        {"items", "total", "page", "page_size", "pages"} <= set(owner_bookings),
        "owner bookings pagination envelope invalid",
    )
    owner_stats = expect(
        client.get("/api/v1/owner/stats", token=owner_token, params={"period": 30}),
        200,
        "owner stats",
    )
    for key in (
        "period_days",
        "from_date",
        "to_date",
        "total_revenue",
        "revenue_by_day",
        "bookings_by_status",
        "occupancy_by_hotel",
        "top_rooms",
    ):
        check(key in owner_stats, f"owner stats missing key {key}")
    check(len(owner_stats["bookings_by_status"]) == 2, "bookings_by_status must have 2 entries")
    forbidden = client.get("/api/v1/owner/hotels", token=new_guest_token)
    check(
        forbidden.status == 403 and forbidden.body == {"detail": "Недостаточно прав"},
        f"guest on /owner/hotels expected 403, got {forbidden.status} {forbidden.body!r}",
    )
    passed("Кабинет владельца: /owner/hotels, /owner/bookings, /owner/stats; guest -> 403")

    # 9. Owner CRUD lifecycle: hotel -> room -> block -> delete all.
    owner_hotel_name = f"Smoke Hotel {suffix}"
    created_hotel = expect(
        client.post(
            "/api/v1/owner/hotels",
            token=owner_token,
            json_body={
                "name": owner_hotel_name,
                "city": "Тестоград",
                "country": "Россия",
                "address": "ул. Смоук, 1",
                "stars": 3,
                "description": "Отель, созданный smoke-тестом.",
                "amenity_codes": ["wifi", "breakfast"],
                "photos": [
                    {
                        "url": "https://example.com/smoke-hotel.jpg",
                        "alt": "Smoke Hotel",
                        "position": 0,
                    }
                ],
            },
        ),
        201,
        "owner create hotel",
    )
    owner_hotel_id = created_hotel["id"]
    check(created_hotel["name"] == owner_hotel_name, "owner hotel name mismatch")
    check(created_hotel["available"] is True, "new hotel must be available without dates")

    patched_hotel = expect(
        client.patch(
            f"/api/v1/owner/hotels/{owner_hotel_id}",
            token=owner_token,
            json_body={"stars": 4, "description": "Обновлённое описание smoke-отеля."},
        ),
        200,
        "owner patch hotel",
    )
    check(patched_hotel["stars"] == 4, "owner hotel patch failed")
    fetched_owner_hotel = expect(
        client.get(f"/api/v1/owner/hotels/{owner_hotel_id}", token=owner_token),
        200,
        "owner get hotel",
    )
    check(fetched_owner_hotel["id"] == owner_hotel_id, "owner get hotel mismatch")

    room = expect(
        client.post(
            f"/api/v1/owner/hotels/{owner_hotel_id}/rooms",
            token=owner_token,
            json_body={
                "name": "Стандарт Smoke",
                "description": "Номер для smoke-теста",
                "capacity": 2,
                "beds": "1 двуспальная кровать",
                "size_m2": 25.5,
                "price_per_night": 5500,
                "total_units": 2,
                "amenities": ["wifi", "breakfast"],
            },
        ),
        201,
        "owner create room",
    )
    room_id = room["id"]
    check(room["available_units"] == 2, "new room available_units mismatch")
    check(room["total_price"] is None, "new room total_price must be null")

    patched_room = expect(
        client.patch(
            f"/api/v1/owner/rooms/{room_id}",
            token=owner_token,
            json_body={"price_per_night": 6000, "capacity": 3},
        ),
        200,
        "owner patch room",
    )
    check(patched_room["price_per_night"] == 6000, "owner room patch failed")

    block_start = today + timedelta(days=100)
    block_end = today + timedelta(days=102)
    block = expect(
        client.post(
            f"/api/v1/owner/rooms/{room_id}/blocks",
            token=owner_token,
            json_body={
                "start_date": block_start.isoformat(),
                "end_date": block_end.isoformat(),
                "quantity": 2,
                "note": "Smoke-блокировка",
            },
        ),
        201,
        "owner create block",
    )
    block_id = block["id"]
    blocks = expect(
        client.get(
            f"/api/v1/owner/rooms/{room_id}/blocks",
            token=owner_token,
            params={
                "from_date": block_start.isoformat(),
                "to_date": block_end.isoformat(),
            },
        ),
        200,
        "owner list blocks",
    )
    check(any(item["id"] == block_id for item in blocks), "created block missing in list")
    blocked_booking = client.post(
        "/api/v1/bookings",
        token=new_guest_token,
        json_body={
            "room_type_id": room_id,
            "check_in": block_start.isoformat(),
            "check_out": block_end.isoformat(),
            "guests": 2,
            "rooms_count": 1,
        },
    )
    check(
        blocked_booking.status == 409,
        f"booking during full block expected 409, got {blocked_booking.status}",
    )
    expect(
        client.delete(f"/api/v1/owner/blocks/{block_id}", token=owner_token),
        204,
        "owner delete block",
    )
    blocks_after = expect(
        client.get(f"/api/v1/owner/rooms/{room_id}/blocks", token=owner_token),
        200,
        "owner list blocks after delete",
    )
    check(all(item["id"] != block_id for item in blocks_after), "block still listed after delete")
    passed("Owner CRUD: отель -> номер -> блокировка -> удаление блокировки/номера/отеля")

    expect(
        client.delete(f"/api/v1/owner/rooms/{room_id}", token=owner_token),
        204,
        "owner delete room",
    )
    expect(
        client.delete(f"/api/v1/owner/hotels/{owner_hotel_id}", token=owner_token),
        204,
        "owner delete hotel",
    )
    missing_hotel = client.get(f"/api/v1/owner/hotels/{owner_hotel_id}", token=owner_token)
    check(missing_hotel.status == 404, "deleted hotel expected 404")
    passed("Удаление отеля без броней и категории без броней -> 204/404")

    # 10. Last-unit booking conflict -> cancel -> rebook.
    all_hotels = expect(
        client.get("/api/v1/hotels", params={"page": 1, "page_size": 50}, token=guest_token),
        200,
        "all hotels",
    )
    last_unit_room: dict[str, Any] | None = None
    last_unit_hotel_id: int | None = None
    for item in all_hotels["items"]:
        hotel_card = expect(
            client.get(f"/api/v1/hotels/{item['id']}", token=guest_token),
            200,
            f"hotel card {item['id']}",
        )
        for candidate in hotel_card["room_types"]:
            if candidate["total_units"] == 1 and candidate["capacity"] >= 2:
                last_unit_room = candidate
                last_unit_hotel_id = item["id"]
                break
        if last_unit_room is not None:
            break
    check(last_unit_room is not None, "seed has no room with total_units=1 for conflict test")

    conflict_in = today + timedelta(days=120)
    conflict_out = today + timedelta(days=122)
    booking_payload = {
        "room_type_id": last_unit_room["id"],
        "check_in": conflict_in.isoformat(),
        "check_out": conflict_out.isoformat(),
        "guests": 2,
        "rooms_count": 1,
    }
    created_booking = expect(
        client.post("/api/v1/bookings", token=new_guest_token, json_body=booking_payload),
        201,
        "create booking last unit",
    )
    booking_id = created_booking["id"]
    check(
        re.fullmatch(r"[A-Z]{2,3}-[A-Z0-9]{8}", created_booking["code"]) is not None,
        f"booking code has unexpected format: {created_booking['code']!r}",
    )
    check(
        created_booking["total_price"]
        == round(last_unit_room["price_per_night"] * 2 * 1, 2),
        "booking total_price mismatch",
    )
    conflict = client.post(
        "/api/v1/bookings", token=guest_token, json_body=booking_payload
    )
    check(
        conflict.status == 409,
        f"second booking on last unit expected 409, got {conflict.status}: {conflict.body!r}",
    )
    passed("Бронирование последнего номера: 201, повторная попытка -> 409")

    cancelled = expect(
        client.post(f"/api/v1/bookings/{booking_id}/cancel", token=new_guest_token),
        200,
        "cancel booking",
    )
    check(cancelled["status"] == "cancelled", "cancel status mismatch")
    check(cancelled["cancelled_at"] is not None, "cancelled_at must be set")
    check(cancelled["can_review"] is False, "cancelled booking cannot be reviewable")
    passed("Отмена брони -> 200 cancelled, cancelled_at заполнен")

    rebooked = expect(
        client.post("/api/v1/bookings", token=guest_token, json_body=booking_payload),
        201,
        "rebook after cancel",
    )
    check(rebooked["id"] != booking_id, "rebooking must create a new booking")
    expect(
        client.post(f"/api/v1/bookings/{rebooked['id']}/cancel", token=guest_token),
        200,
        "cancel rebooking",
    )
    check(
        last_unit_hotel_id is not None,
        "hotel id for last-unit room must be set",
    )
    passed("После отмены место освободилось: повторная бронь -> 201")

    # 11. Unauthorized access to a private endpoint.
    unauthorized = client.get("/api/v1/bookings")
    check(unauthorized.status == 401, f"expected 401 without token, got {unauthorized.status}")
    passed("Без токена приватный эндпоинт возвращает 401")

    # 12. Seasonal prices, promo codes and public price-quote.
    pricing_owner_hotels = expect(
        client.get("/api/v1/owner/hotels", token=owner_token),
        200,
        "owner hotels for pricing",
    )
    seeded_pricing_hotel = next(
        (item for item in pricing_owner_hotels if item["name"] == "Балтика Палас"),
        None,
    )
    fallback_room_id: int | None = None
    fallback_hotel_id: int | None = None
    pricing_room: dict[str, Any] | None = None

    if seeded_pricing_hotel is not None:
        pricing_hotel_id = int(seeded_pricing_hotel["id"])
        pricing_hotel_detail = expect(
            client.get(
                f"/api/v1/owner/hotels/{pricing_hotel_id}", token=owner_token
            ),
            200,
            "owner pricing hotel detail",
        )
        rooms = pricing_hotel_detail["room_types"]
        pricing_room = next((room for room in rooms if room["name"] == "Классик"), None)
        if pricing_room is None:
            pricing_room = next(
                (
                    room
                    for room in rooms
                    if room["capacity"] >= 2 and room["total_units"] >= 2
                ),
                None,
            )

    if pricing_room is None:
        if seeded_pricing_hotel is None:
            created_pricing_hotel = expect(
                client.post(
                    "/api/v1/owner/hotels",
                    token=owner_token,
                    json_body={
                        "name": f"Smoke Pricing Hotel {suffix}",
                        "city": "Тестоград",
                        "country": "Россия",
                        "address": "ул. Расчётная, 1",
                        "stars": 3,
                        "description": "Отель для smoke-проверки сезонных цен.",
                        "amenity_codes": ["wifi"],
                        "photos": [],
                    },
                ),
                201,
                "create fallback pricing hotel",
            )
            pricing_hotel_id = int(created_pricing_hotel["id"])
            fallback_hotel_id = pricing_hotel_id
        pricing_room = expect(
            client.post(
                f"/api/v1/owner/hotels/{pricing_hotel_id}/rooms",
                token=owner_token,
                json_body={
                    "name": f"Smoke Pricing Room {suffix}",
                    "description": "Номер для smoke-проверки цен",
                    "capacity": 2,
                    "beds": "1 двуспальная кровать",
                    "size_m2": 25.0,
                    "price_per_night": 7000,
                    "total_units": 5,
                    "amenities": ["wifi"],
                },
            ),
            201,
            "create fallback pricing room",
        )
        fallback_room_id = int(pricing_room["id"])

    pricing_room_id = int(pricing_room["id"])
    base_price = money(pricing_room["price_per_night"])
    capacity = max(int(pricing_room["capacity"]), 1)

    existing_seasonals = expect(
        client.get(
            f"/api/v1/owner/rooms/{pricing_room_id}/seasonal-prices",
            token=owner_token,
        ),
        200,
        "existing seasonal prices",
    )
    chosen_day: date | None = None
    for _ in range(80):
        offset = 500 + (int(uuid.uuid4().hex[:6], 16) % 2500)
        candidate = today + timedelta(days=offset)
        stay_end = candidate + timedelta(days=4)
        if all(
            not (
                date.fromisoformat(period["start_date"]) < stay_end
                and date.fromisoformat(period["end_date"]) > candidate
            )
            for period in existing_seasonals
        ):
            chosen_day = candidate
            break
    check(chosen_day is not None, "could not find free future dates for seasonal price")
    d0 = chosen_day
    seasonal_start = d0
    seasonal_end = d0 + timedelta(days=3)
    quote_in = d0 + timedelta(days=1)
    quote_out = d0 + timedelta(days=4)
    quote_params = {
        "check_in": quote_in.isoformat(),
        "check_out": quote_out.isoformat(),
        "rooms_count": 1,
    }

    seasonal_price = money(Decimal(str(base_price)) * Decimal("1.5") + 1000)
    seasonal_label = f"Smoke season {suffix}"
    created_seasonal = expect(
        client.post(
            f"/api/v1/owner/rooms/{pricing_room_id}/seasonal-prices",
            token=owner_token,
            json_body={
                "start_date": seasonal_start.isoformat(),
                "end_date": seasonal_end.isoformat(),
                "price_per_night": seasonal_price,
                "label": f"  {seasonal_label}  ",
            },
        ),
        201,
        "create seasonal price",
    )
    seasonal_id = int(created_seasonal["id"])
    check(
        created_seasonal["room_type_id"] == pricing_room_id,
        "seasonal room_type_id mismatch",
    )
    check(created_seasonal["start_date"] == seasonal_start.isoformat(), "seasonal start mismatch")
    check(created_seasonal["end_date"] == seasonal_end.isoformat(), "seasonal end mismatch")
    approx(created_seasonal["price_per_night"], seasonal_price, "seasonal price mismatch")
    check(created_seasonal["label"] == seasonal_label, "seasonal label must be trimmed")

    seasonal_list = expect(
        client.get(
            f"/api/v1/owner/rooms/{pricing_room_id}/seasonal-prices",
            token=owner_token,
        ),
        200,
        "list seasonal prices",
    )
    check(
        any(
            item["id"] == seasonal_id
            and item["label"] == seasonal_label
            and abs(float(item["price_per_night"]) - seasonal_price) < 0.011
            for item in seasonal_list
        ),
        "created seasonal price missing in owner list",
    )

    patched_seasonal_price = money(Decimal(str(seasonal_price)) + 1700)
    patched_seasonal_label = f"Smoke season patched {suffix}"
    patched_seasonal = expect(
        client.patch(
            f"/api/v1/owner/seasonal-prices/{seasonal_id}",
            token=owner_token,
            json_body={
                "price_per_night": patched_seasonal_price,
                "label": patched_seasonal_label,
            },
        ),
        200,
        "patch seasonal price",
    )
    approx(
        patched_seasonal["price_per_night"],
        patched_seasonal_price,
        "patched seasonal price mismatch",
    )
    check(patched_seasonal["label"] == patched_seasonal_label, "patched seasonal label mismatch")

    overlap_response = client.post(
        f"/api/v1/owner/rooms/{pricing_room_id}/seasonal-prices",
        token=owner_token,
        json_body={
            "start_date": (d0 + timedelta(days=2)).isoformat(),
            "end_date": (d0 + timedelta(days=5)).isoformat(),
            "price_per_night": money(seasonal_price + 500),
            "label": "Overlap",
        },
    )
    check(
        overlap_response.status == 409,
        f"overlapping seasonal price expected 409, got {overlap_response.status}: "
        f"{overlap_response.body!r}",
    )
    check(
        error_detail(overlap_response, "overlap seasonal")
        == "Период сезонной цены пересекается с существующим",
        f"unexpected overlap error: {overlap_response.body!r}",
    )

    past_response = client.post(
        f"/api/v1/owner/rooms/{pricing_room_id}/seasonal-prices",
        token=owner_token,
        json_body={
            "start_date": (today - timedelta(days=2)).isoformat(),
            "end_date": (today - timedelta(days=1)).isoformat(),
            "price_per_night": seasonal_price,
            "label": "Past",
        },
    )
    check(
        past_response.status == 400,
        f"past seasonal price expected 400, got {past_response.status}: "
        f"{past_response.body!r}",
    )
    check(
        error_detail(past_response, "past seasonal")
        == "Дата начала не может быть в прошлом",
        f"unexpected past-date error: {past_response.body!r}",
    )
    passed("Сезонные цены: создание/список/PATCH, пересечение -> 409, прошлое -> 400")

    # 13. Promo codes: percent/fixed CRUD, normalization, duplicate and inactive/foreign errors.
    tag = suffix.upper()
    percent_code = f"QA10{tag}"
    fixed_code = f"QAFIX{tag}"
    valid_from = today
    valid_until = today + timedelta(days=365)

    created_percent = expect(
        client.post(
            f"/api/v1/owner/hotels/{pricing_hotel_id}/promos",
            token=owner_token,
            json_body={
                "code": f"  {percent_code.lower()}  ",
                "discount_type": "percent",
                "discount_value": 10,
                "valid_from": valid_from.isoformat(),
                "valid_until": valid_until.isoformat(),
                "max_uses": 5,
                "is_active": True,
            },
        ),
        201,
        "create percent promo",
    )
    percent_promo_id = int(created_percent["id"])
    check(created_percent["code"] == percent_code, "percent promo code must normalize to UPPER")
    check(created_percent["hotel_id"] == pricing_hotel_id, "percent promo hotel mismatch")
    check(created_percent["discount_type"] == "percent", "percent promo type mismatch")
    approx(created_percent["discount_value"], 10, "percent promo value mismatch")
    check(created_percent["used_count"] == 0, "new promo used_count must be 0")
    check(created_percent["max_uses"] == 5, "percent promo max_uses mismatch")
    check(created_percent["is_active"] is True, "new promo must be active")

    duplicate_promo = client.post(
        f"/api/v1/owner/hotels/{pricing_hotel_id}/promos",
        token=owner_token,
        json_body={
            "code": percent_code.lower(),
            "discount_type": "percent",
            "discount_value": 10,
            "valid_from": valid_from.isoformat(),
            "valid_until": valid_until.isoformat(),
        },
    )
    check(
        duplicate_promo.status == 409,
        f"duplicate promo expected 409, got {duplicate_promo.status}: {duplicate_promo.body!r}",
    )
    check(
        error_detail(duplicate_promo, "duplicate promo")
        == "Промокод с таким кодом уже существует",
        f"unexpected duplicate promo error: {duplicate_promo.body!r}",
    )

    patched_percent = expect(
        client.patch(
            f"/api/v1/owner/promos/{percent_promo_id}",
            token=owner_token,
            json_body={"discount_value": 12},
        ),
        200,
        "patch percent promo",
    )
    approx(patched_percent["discount_value"], 12, "patched percent promo value mismatch")

    deactivated_percent = expect(
        client.patch(
            f"/api/v1/owner/promos/{percent_promo_id}",
            token=owner_token,
            json_body={"is_active": False},
        ),
        200,
        "deactivate percent promo",
    )
    check(deactivated_percent["is_active"] is False, "percent promo must be inactive")
    inactive_quote_response = client.get(
        f"/api/v1/rooms/{pricing_room_id}/price-quote",
        params={**quote_params, "promo_code": percent_code},
    )
    check(
        inactive_quote_response.status == 400,
        f"inactive promo quote expected 400, got {inactive_quote_response.status}: "
        f"{inactive_quote_response.body!r}",
    )
    check(
        error_detail(inactive_quote_response, "inactive promo")
        == "Промокод неактивен",
        f"unexpected inactive promo error: {inactive_quote_response.body!r}",
    )
    reactivated_percent = expect(
        client.patch(
            f"/api/v1/owner/promos/{percent_promo_id}",
            token=owner_token,
            json_body={"is_active": True},
        ),
        200,
        "reactivate percent promo",
    )
    check(reactivated_percent["is_active"] is True, "percent promo must be active again")

    created_fixed = expect(
        client.post(
            f"/api/v1/owner/hotels/{pricing_hotel_id}/promos",
            token=owner_token,
            json_body={
                "code": fixed_code.lower(),
                "discount_type": "fixed",
                "discount_value": 1000,
                "valid_from": valid_from.isoformat(),
                "valid_until": valid_until.isoformat(),
                "max_uses": 1,
                "is_active": True,
            },
        ),
        201,
        "create fixed promo",
    )
    fixed_promo_id = int(created_fixed["id"])
    check(created_fixed["code"] == fixed_code, "fixed promo code must normalize to UPPER")
    check(created_fixed["discount_type"] == "fixed", "fixed promo type mismatch")
    check(created_fixed["max_uses"] == 1, "fixed promo max_uses mismatch")
    check(created_fixed["used_count"] == 0, "new fixed promo used_count must be 0")

    patched_fixed = expect(
        client.patch(
            f"/api/v1/owner/promos/{fixed_promo_id}",
            token=owner_token,
            json_body={"discount_value": 1500},
        ),
        200,
        "patch fixed promo",
    )
    approx(patched_fixed["discount_value"], 1500, "patched fixed promo value mismatch")

    owner2_token, owner2 = login(client, "owner2@stayhub.ru", "Owner123!")
    check(owner2["role"] == "owner", "seed owner2 must have role=owner")
    owner2_hotels = expect(
        client.get("/api/v1/owner/hotels", token=owner2_token),
        200,
        "owner2 hotels",
    )
    check(len(owner2_hotels) > 0, "owner2 must have at least one hotel")
    foreign_hotel_id = int(owner2_hotels[0]["id"])
    foreign_code = f"QAFOR{tag}"
    created_foreign = expect(
        client.post(
            f"/api/v1/owner/hotels/{foreign_hotel_id}/promos",
            token=owner2_token,
            json_body={
                "code": foreign_code,
                "discount_type": "fixed",
                "discount_value": 100,
                "valid_from": valid_from.isoformat(),
                "valid_until": valid_until.isoformat(),
            },
        ),
        201,
        "create foreign promo",
    )
    foreign_promo_id = int(created_foreign["id"])

    promo_list = expect(
        client.get(
            f"/api/v1/owner/hotels/{pricing_hotel_id}/promos",
            token=owner_token,
        ),
        200,
        "list owner promos",
    )
    promo_ids = {int(item["id"]) for item in promo_list}
    check(percent_promo_id in promo_ids, "percent promo missing in owner list")
    check(fixed_promo_id in promo_ids, "fixed promo missing in owner list")
    passed(
        "Промокоды: percent/fixed создание и нормализация, дубль 409, PATCH, "
        "неактивный и чужой коды"
    )

    # 14. Public price quote: daily prices, boundaries, adjustments and discounts.
    quote = expect(
        client.get(
            f"/api/v1/rooms/{pricing_room_id}/price-quote",
            params=quote_params,
        ),
        200,
        "price quote without promo",
    )
    check(quote["room_type_id"] == pricing_room_id, "quote room_type_id mismatch")
    check(quote["check_in"] == quote_in.isoformat(), "quote check_in mismatch")
    check(quote["check_out"] == quote_out.isoformat(), "quote check_out mismatch")
    check(quote["nights"] == 3, "quote nights mismatch")
    check(quote["rooms_count"] == 1, "quote rooms_count mismatch")
    expected_dates = [
        (d0 + timedelta(days=1)).isoformat(),
        (d0 + timedelta(days=2)).isoformat(),
        (d0 + timedelta(days=3)).isoformat(),
    ]
    daily_prices = quote["daily_prices"]
    check(
        isinstance(daily_prices, list) and len(daily_prices) == 3,
        f"quote daily_prices must have 3 nights, got {daily_prices!r}",
    )
    check(
        [item["date"] for item in daily_prices] == expected_dates,
        f"quote daily_prices dates mismatch: {[item['date'] for item in daily_prices]}",
    )
    for index, item in enumerate(daily_prices):
        approx(item["base_price"], base_price, f"daily[{index}] base_price")
        if index < 2:
            approx(
                item["price_per_night"],
                patched_seasonal_price,
                f"daily[{index}] seasonal price",
            )
            check(
                item["seasonal_price_id"] == seasonal_id,
                f"daily[{index}] seasonal_price_id mismatch",
            )
            check(
                item["seasonal_label"] == patched_seasonal_label,
                f"daily[{index}] seasonal_label mismatch",
            )
        else:
            approx(
                item["price_per_night"],
                base_price,
                f"daily[{index}] base price after seasonal end (exclusive)",
            )
            check(
                item["seasonal_price_id"] is None,
                f"daily[{index}] seasonal_price_id must be null outside period",
            )
            check(
                item["seasonal_label"] is None,
                f"daily[{index}] seasonal_label must be null outside period",
            )

    expected_base_subtotal = money(Decimal(str(base_price)) * 3)
    expected_subtotal = money(
        (Decimal(str(patched_seasonal_price)) * 2 + Decimal(str(base_price)))
    )
    expected_adjustment = money(
        Decimal(str(expected_subtotal)) - Decimal(str(expected_base_subtotal))
    )
    approx(quote["base_price_per_night"], base_price, "quote base_price_per_night mismatch")
    approx(quote["base_subtotal"], expected_base_subtotal, "quote base_subtotal mismatch")
    approx(quote["subtotal"], expected_subtotal, "quote subtotal mismatch")
    approx(
        quote["seasonal_adjustment"],
        expected_adjustment,
        "quote seasonal_adjustment mismatch",
    )
    check(expected_adjustment > 0, "seasonal_adjustment must be positive for higher seasonal price")
    check(quote["promo"] is None, "quote promo must be null without promo code")
    approx(quote["discount_amount"], 0, "quote discount_amount without promo")
    approx(quote["total_price"], expected_subtotal, "quote total_price without promo")
    passed(
        "Price-quote: daily_prices и границы сезонного периода [start, end), "
        "base_subtotal/subtotal/seasonal_adjustment"
    )

    percent_quote = expect(
        client.get(
            f"/api/v1/rooms/{pricing_room_id}/price-quote",
            params={**quote_params, "promo_code": percent_code.lower()},
        ),
        200,
        "price quote percent promo",
    )
    expected_percent_discount = money(
        Decimal(str(expected_subtotal)) * Decimal("12") / Decimal("100")
    )
    expected_percent_total = money(
        Decimal(str(expected_subtotal)) - Decimal(str(expected_percent_discount))
    )
    check(
        isinstance(percent_quote["promo"], dict)
        and percent_quote["promo"]["code"] == percent_code,
        "percent quote promo code mismatch",
    )
    check(percent_quote["promo"]["discount_type"] == "percent", "percent quote type mismatch")
    approx(percent_quote["promo"]["discount_value"], 12, "percent quote discount_value")
    approx(
        percent_quote["promo"]["discount_amount"],
        expected_percent_discount,
        "percent quote promo discount_amount",
    )
    approx(
        percent_quote["discount_amount"],
        expected_percent_discount,
        "percent quote discount_amount",
    )
    approx(percent_quote["total_price"], expected_percent_total, "percent quote total_price")

    fixed_quote = expect(
        client.get(
            f"/api/v1/rooms/{pricing_room_id}/price-quote",
            params={**quote_params, "promo_code": f"  {fixed_code.lower()}  "},
        ),
        200,
        "price quote fixed promo",
    )
    expected_fixed_discount = money(
        min(Decimal("1500"), Decimal(str(expected_subtotal)))
    )
    expected_fixed_total = money(
        Decimal(str(expected_subtotal)) - Decimal(str(expected_fixed_discount))
    )
    check(
        isinstance(fixed_quote["promo"], dict) and fixed_quote["promo"]["code"] == fixed_code,
        "fixed quote promo code mismatch",
    )
    check(fixed_quote["promo"]["discount_type"] == "fixed", "fixed quote type mismatch")
    approx(fixed_quote["promo"]["discount_value"], 1500, "fixed quote discount_value")
    approx(
        fixed_quote["discount_amount"],
        expected_fixed_discount,
        "fixed quote discount_amount",
    )
    approx(fixed_quote["total_price"], expected_fixed_total, "fixed quote total_price")
    passed(
        "Price-quote: скидки percent (12%) и fixed (1500), нормализация кода, "
        "discount_amount и total_price"
    )

    unknown_quote_response = client.get(
        f"/api/v1/rooms/{pricing_room_id}/price-quote",
        params={**quote_params, "promo_code": f"NOSUCH{tag}"},
    )
    check(
        unknown_quote_response.status == 404,
        f"unknown promo quote expected 404, got {unknown_quote_response.status}: "
        f"{unknown_quote_response.body!r}",
    )
    check(
        error_detail(unknown_quote_response, "unknown promo") == "Промокод не найден",
        f"unexpected unknown promo error: {unknown_quote_response.body!r}",
    )
    foreign_quote_response = client.get(
        f"/api/v1/rooms/{pricing_room_id}/price-quote",
        params={**quote_params, "promo_code": foreign_code},
    )
    check(
        foreign_quote_response.status == 400,
        f"foreign promo quote expected 400, got {foreign_quote_response.status}: "
        f"{foreign_quote_response.body!r}",
    )
    check(
        error_detail(foreign_quote_response, "foreign promo")
        == "Промокод не действует для этого отеля",
        f"unexpected foreign promo error: {foreign_quote_response.body!r}",
    )
    passed("Price-quote: неизвестный (404), чужой (400) и неактивный (400) промокоды")

    # 15. Hotel detail with dates exposes seasonal room prices and min_price.
    hotel_card = expect(
        client.get(
            f"/api/v1/hotels/{pricing_hotel_id}",
            params={
                "check_in": quote_in.isoformat(),
                "check_out": quote_out.isoformat(),
                "guests": 2,
            },
        ),
        200,
        "hotel detail with dates",
    )
    room_row = next(
        (room for room in hotel_card["room_types"] if room["id"] == pricing_room_id),
        None,
    )
    check(room_row is not None, "pricing room missing in hotel detail")
    required_rooms = max(1, math.ceil(2 / capacity))
    expected_room_subtotal = money(
        (Decimal(str(patched_seasonal_price)) * 2 + Decimal(str(base_price)))
        * required_rooms
    )
    expected_room_base = money(
        Decimal(str(base_price)) * 3 * required_rooms
    )
    expected_room_average = money(
        Decimal(str(expected_room_subtotal)) / Decimal(3 * required_rooms)
    )
    approx(room_row["total_price"], expected_room_subtotal, "hotel room total_price")
    approx(room_row["base_total_price"], expected_room_base, "hotel room base_total_price")
    approx(
        room_row["average_price_per_night"],
        expected_room_average,
        "hotel room average_price_per_night",
    )
    check(room_row["has_seasonal_prices"] is True, "room has_seasonal_prices must be true")
    qualifying = [
        room["average_price_per_night"]
        for room in hotel_card["room_types"]
        if room["average_price_per_night"] is not None
        and room["available_units"] >= max(1, math.ceil(2 / max(int(room["capacity"]), 1)))
    ]
    check(bool(qualifying), "hotel detail has no available qualifying rooms")
    approx(hotel_card["min_price"], min(qualifying), "hotel min_price mismatch")
    check(hotel_card["available"] is True, "pricing hotel must be available")
    passed(
        "GET /hotels/{id} с датами: total_price/base_total_price/average_price_per_night/"
        "has_seasonal_prices и min_price"
    )

    # 16. Booking with seasonal price and promo code freezes the snapshot.
    stats_before = expect(
        client.get(
            "/api/v1/owner/stats", token=owner_token, params={"period": 30}
        ),
        200,
        "owner stats before promo booking",
    )
    for key in ("gross_revenue", "discounts_total", "bookings_with_promo_count"):
        check(key in stats_before, f"owner stats missing new key {key}")
    for key in ("total_revenue", "gross_revenue", "discounts_total"):
        check(
            isinstance(stats_before[key], (int, float))
            and not isinstance(stats_before[key], bool),
            f"owner stats {key} must be numeric",
        )
    check(
        isinstance(stats_before["bookings_with_promo_count"], int),
        "owner stats bookings_with_promo_count must be int",
    )
    check(
        stats_before["gross_revenue"] >= stats_before["total_revenue"] - 0.011,
        "owner stats gross_revenue must be >= total_revenue",
    )
    check(
        stats_before["discounts_total"] >= 0,
        "owner stats discounts_total must be non-negative",
    )

    booking_payload = {
        "room_type_id": pricing_room_id,
        "check_in": quote_in.isoformat(),
        "check_out": quote_out.isoformat(),
        "guests": 2,
        "rooms_count": 1,
        "promo_code": f"  {fixed_code.lower()}  ",
    }
    created_pricing_booking = expect(
        client.post(
            "/api/v1/bookings",
            token=new_guest_token,
            json_body=booking_payload,
        ),
        201,
        "create booking with seasonal price and promo",
    )
    pricing_booking_id = int(created_pricing_booking["id"])
    check(
        created_pricing_booking["status"] == "confirmed",
        "promo booking must be confirmed",
    )
    check(
        created_pricing_booking["promo_code"] == fixed_code,
        "booking promo_code must be normalized snapshot",
    )
    approx(
        created_pricing_booking["base_subtotal"],
        expected_base_subtotal,
        "booking base_subtotal",
    )
    approx(
        created_pricing_booking["subtotal"],
        expected_subtotal,
        "booking subtotal",
    )
    approx(
        created_pricing_booking["discount_amount"],
        expected_fixed_discount,
        "booking discount_amount",
    )
    approx(
        created_pricing_booking["total_price"],
        expected_fixed_total,
        "booking total_price",
    )
    expected_price_per_night = money(
        Decimal(str(expected_subtotal)) / Decimal(3 * 1)
    )
    approx(
        created_pricing_booking["price_per_night"],
        expected_price_per_night,
        "booking price_per_night",
    )
    check(
        len(created_pricing_booking["daily_prices"]) == 3,
        "booking must contain 3 daily_prices entries",
    )
    for index, (actual_day, expected_day) in enumerate(
        zip(created_pricing_booking["daily_prices"], daily_prices)
    ):
        check(actual_day["date"] == expected_day["date"], f"booking daily[{index}] date mismatch")
        approx(actual_day["base_price"], expected_day["base_price"], f"booking daily[{index}] base")
        approx(
            actual_day["price_per_night"],
            expected_day["price_per_night"],
            f"booking daily[{index}] price",
        )
        check(
            actual_day["seasonal_price_id"] == expected_day["seasonal_price_id"],
            f"booking daily[{index}] seasonal_price_id mismatch",
        )
        check(
            actual_day["seasonal_label"] == expected_day["seasonal_label"],
            f"booking daily[{index}] seasonal_label mismatch",
        )
    passed(
        "Бронь с сезонной ценой и промокодом: base_subtotal/subtotal/discount_amount/"
        "promo_code/total_price/price_per_night/daily_prices"
    )

    promos_after_booking = expect(
        client.get(
            f"/api/v1/owner/hotels/{pricing_hotel_id}/promos",
            token=owner_token,
        ),
        200,
        "promos after booking",
    )
    fixed_after_booking = next(
        item for item in promos_after_booking if int(item["id"]) == fixed_promo_id
    )
    percent_after_booking = next(
        item for item in promos_after_booking if int(item["id"]) == percent_promo_id
    )
    check(
        fixed_after_booking["used_count"] == 1,
        f"fixed promo used_count expected 1, got {fixed_after_booking['used_count']}",
    )
    check(
        percent_after_booking["used_count"] == 0,
        "unused percent promo used_count must stay 0",
    )

    exhausted_booking = client.post(
        "/api/v1/bookings",
        token=new_guest_token,
        json_body=booking_payload,
    )
    check(
        exhausted_booking.status == 409,
        f"second booking with max_uses=1 promo expected 409, got {exhausted_booking.status}: "
        f"{exhausted_booking.body!r}",
    )
    check(
        error_detail(exhausted_booking, "exhausted promo booking")
        == "Лимит использований промокода исчерпан",
        f"unexpected exhausted promo error: {exhausted_booking.body!r}",
    )
    exhausted_quote = client.get(
        f"/api/v1/rooms/{pricing_room_id}/price-quote",
        params={**quote_params, "promo_code": fixed_code},
    )
    check(
        exhausted_quote.status == 409,
        f"quote with max_uses=1 promo expected 409, got {exhausted_quote.status}: "
        f"{exhausted_quote.body!r}",
    )
    check(
        error_detail(exhausted_quote, "exhausted promo quote")
        == "Лимит использований промокода исчерпан",
        f"unexpected exhausted quote error: {exhausted_quote.body!r}",
    )
    passed("Промокод max_uses=1: used_count=1, повторная бронь и price-quote -> 409")

    cancelled_first_booking = expect(
        client.post(
            f"/api/v1/bookings/{pricing_booking_id}/cancel",
            token=new_guest_token,
        ),
        200,
        "cancel first promo booking",
    )
    check(
        cancelled_first_booking["status"] == "cancelled",
        "first promo booking must be cancelled",
    )
    promos_after_cancel = expect(
        client.get(
            f"/api/v1/owner/hotels/{pricing_hotel_id}/promos",
            token=owner_token,
        ),
        200,
        "promos after cancel",
    )
    fixed_after_cancel = next(
        item for item in promos_after_cancel if int(item["id"]) == fixed_promo_id
    )
    check(
        fixed_after_cancel["used_count"] == 0,
        f"fixed promo used_count expected 0 after cancel, got "
        f"{fixed_after_cancel['used_count']}",
    )

    rebooked_pricing = expect(
        client.post(
            "/api/v1/bookings",
            token=new_guest_token,
            json_body=booking_payload,
        ),
        201,
        "rebook with restored promo",
    )
    rebooking_id = int(rebooked_pricing["id"])
    check(rebooking_id != pricing_booking_id, "rebooking must create a new booking")
    promos_after_rebook = expect(
        client.get(
            f"/api/v1/owner/hotels/{pricing_hotel_id}/promos",
            token=owner_token,
        ),
        200,
        "promos after rebook",
    )
    fixed_after_rebook = next(
        item for item in promos_after_rebook if int(item["id"]) == fixed_promo_id
    )
    check(
        fixed_after_rebook["used_count"] == 1,
        f"fixed promo used_count expected 1 after rebook, got "
        f"{fixed_after_rebook['used_count']}",
    )
    passed("Отмена брони вернула used_count=0, повторная бронь с промокодом -> 201")

    def assert_booking_snapshot(
        current: dict[str, Any], original: dict[str, Any], label: str
    ) -> None:
        for key in (
            "promo_code",
            "nights",
            "rooms_count",
            "subtotal",
            "base_subtotal",
            "discount_amount",
            "total_price",
            "price_per_night",
        ):
            if isinstance(original[key], (int, float)) and not isinstance(
                original[key], bool
            ):
                approx(current[key], original[key], f"{label}: {key}")
            else:
                check(
                    current[key] == original[key],
                    f"{label}: {key} changed {original[key]!r} -> {current[key]!r}",
                )
        check(
            len(current["daily_prices"]) == len(original["daily_prices"]),
            f"{label}: daily_prices length changed",
        )
        for index, (cur_day, orig_day) in enumerate(
            zip(current["daily_prices"], original["daily_prices"])
        ):
            check(
                cur_day["date"] == orig_day["date"],
                f"{label}: daily[{index}] date changed",
            )
            approx(cur_day["base_price"], orig_day["base_price"], f"{label}: daily[{index}] base")
            approx(
                cur_day["price_per_night"],
                orig_day["price_per_night"],
                f"{label}: daily[{index}] price",
            )
            check(
                cur_day["seasonal_price_id"] == orig_day["seasonal_price_id"],
                f"{label}: daily[{index}] seasonal_price_id changed",
            )
            check(
                cur_day["seasonal_label"] == orig_day["seasonal_label"],
                f"{label}: daily[{index}] seasonal_label changed",
            )

    changed_seasonal = expect(
        client.patch(
            f"/api/v1/owner/seasonal-prices/{seasonal_id}",
            token=owner_token,
            json_body={
                "price_per_night": money(Decimal(str(patched_seasonal_price)) + 4000)
            },
        ),
        200,
        "change seasonal price after booking",
    )
    approx(
        changed_seasonal["price_per_night"],
        money(Decimal(str(patched_seasonal_price)) + 4000),
        "changed seasonal price mismatch",
    )
    changed_promo = expect(
        client.patch(
            f"/api/v1/owner/promos/{fixed_promo_id}",
            token=owner_token,
            json_body={"discount_value": 250},
        ),
        200,
        "change promo after booking",
    )
    approx(changed_promo["discount_value"], 250, "changed promo value mismatch")
    snapshot_after_patch = expect(
        client.get(f"/api/v1/bookings/{rebooking_id}", token=new_guest_token),
        200,
        "booking snapshot after changing price and promo",
    )
    assert_booking_snapshot(snapshot_after_patch, rebooked_pricing, "after patch snapshot")
    passed("Снимок брони не меняется после PATCH сезонной цены и промокода")

    # 17. Owner stats new fields and growth from the confirmed promo booking.
    stats_after = expect(
        client.get(
            "/api/v1/owner/stats", token=owner_token, params={"period": 30}
        ),
        200,
        "owner stats after promo booking",
    )
    for key in ("gross_revenue", "discounts_total", "bookings_with_promo_count"):
        check(key in stats_after, f"owner stats after missing key {key}")
    for key in ("total_revenue", "gross_revenue", "discounts_total"):
        check(
            isinstance(stats_after[key], (int, float))
            and not isinstance(stats_after[key], bool),
            f"owner stats {key} must be numeric",
        )
    check(
        isinstance(stats_after["bookings_with_promo_count"], int),
        "owner stats bookings_with_promo_count must be int",
    )
    check(
        stats_after["gross_revenue"] >= stats_after["total_revenue"] - 0.011,
        "owner stats gross_revenue must be >= total_revenue",
    )
    check(
        stats_after["discounts_total"] >= 0,
        "owner stats discounts_total must be non-negative",
    )
    approx(
        Decimal(str(stats_after["gross_revenue"]))
        - Decimal(str(stats_after["discounts_total"])),
        Decimal(str(stats_after["total_revenue"])),
        "owner stats identity gross_revenue - discounts_total == total_revenue",
        tolerance=0.05,
    )
    check(
        stats_after["gross_revenue"]
        >= stats_before["gross_revenue"] + expected_subtotal - 0.05,
        "owner stats gross_revenue must grow by booking subtotal",
    )
    check(
        stats_after["total_revenue"]
        >= stats_before["total_revenue"] + expected_fixed_total - 0.05,
        "owner stats total_revenue must grow by booking total_price",
    )
    check(
        stats_after["discounts_total"]
        >= stats_before["discounts_total"] + expected_fixed_discount - 0.05,
        "owner stats discounts_total must grow by booking discount",
    )
    check(
        stats_after["bookings_with_promo_count"]
        >= stats_before["bookings_with_promo_count"] + 1,
        "owner stats bookings_with_promo_count must grow by 1",
    )
    passed(
        "Owner stats: gross_revenue/discounts_total/bookings_with_promo_count "
        "присутствуют, согласованы и растут после брони с промокодом"
    )

    # 18. Cancel second booking and verify snapshots survive promo/seasonal deletion.
    cancelled_second = expect(
        client.post(
            f"/api/v1/bookings/{rebooking_id}/cancel",
            token=new_guest_token,
        ),
        200,
        "cancel second promo booking",
    )
    check(cancelled_second["status"] == "cancelled", "second promo booking must be cancelled")
    assert_booking_snapshot(cancelled_second, rebooked_pricing, "after cancel snapshot")
    promos_after_second_cancel = expect(
        client.get(
            f"/api/v1/owner/hotels/{pricing_hotel_id}/promos",
            token=owner_token,
        ),
        200,
        "promos after second cancel",
    )
    fixed_after_second_cancel = next(
        item
        for item in promos_after_second_cancel
        if int(item["id"]) == fixed_promo_id
    )
    check(
        fixed_after_second_cancel["used_count"] == 0,
        "fixed promo used_count must return to 0 after second cancel",
    )

    expect(
        client.delete(f"/api/v1/owner/promos/{fixed_promo_id}", token=owner_token),
        204,
        "delete fixed promo",
    )
    snapshot_after_promo_delete = expect(
        client.get(f"/api/v1/bookings/{rebooking_id}", token=new_guest_token),
        200,
        "booking snapshot after promo delete",
    )
    assert_booking_snapshot(
        snapshot_after_promo_delete, rebooked_pricing, "after promo delete snapshot"
    )
    check(
        snapshot_after_promo_delete["promo_code"] == fixed_code,
        "promo_code snapshot must remain after promo deletion",
    )

    expect(
        client.delete(
            f"/api/v1/owner/seasonal-prices/{seasonal_id}", token=owner_token
        ),
        204,
        "delete seasonal price",
    )
    seasonals_after_delete = expect(
        client.get(
            f"/api/v1/owner/rooms/{pricing_room_id}/seasonal-prices",
            token=owner_token,
        ),
        200,
        "seasonal list after delete",
    )
    check(
        all(int(item["id"]) != seasonal_id for item in seasonals_after_delete),
        "deleted seasonal price still in list",
    )
    snapshot_after_seasonal_delete = expect(
        client.get(f"/api/v1/bookings/{rebooking_id}", token=new_guest_token),
        200,
        "booking snapshot after seasonal delete",
    )
    assert_booking_snapshot(
        snapshot_after_seasonal_delete,
        rebooked_pricing,
        "after seasonal delete snapshot",
    )
    base_only_quote = expect(
        client.get(
            f"/api/v1/rooms/{pricing_room_id}/price-quote",
            params=quote_params,
        ),
        200,
        "base-only quote after seasonal delete",
    )
    approx(base_only_quote["subtotal"], expected_base_subtotal, "base-only subtotal")
    approx(base_only_quote["seasonal_adjustment"], 0, "base-only seasonal_adjustment")
    approx(base_only_quote["total_price"], expected_base_subtotal, "base-only total_price")
    check(
        all(day["seasonal_price_id"] is None for day in base_only_quote["daily_prices"]),
        "base-only quote must not reference deleted seasonal price",
    )
    passed(
        "Снимок брони неизменен после удаления сезонной цены и промокода; "
        "удаление -> 204, quote снова базовый"
    )

    # 19. Cleanup remaining promo codes and fallback entities.
    expect(
        client.delete(f"/api/v1/owner/promos/{percent_promo_id}", token=owner_token),
        204,
        "delete percent promo",
    )
    expect(
        client.delete(f"/api/v1/owner/promos/{foreign_promo_id}", token=owner2_token),
        204,
        "delete foreign promo",
    )
    quote_after_delete = client.get(
        f"/api/v1/rooms/{pricing_room_id}/price-quote",
        params={**quote_params, "promo_code": percent_code},
    )
    check(
        quote_after_delete.status == 404,
        f"deleted promo quote expected 404, got {quote_after_delete.status}: "
        f"{quote_after_delete.body!r}",
    )
    check(
        error_detail(quote_after_delete, "deleted promo quote") == "Промокод не найден",
        f"unexpected deleted promo error: {quote_after_delete.body!r}",
    )
    passed("Очистка промокодов: DELETE 204, удалённый код -> 404")

    if fallback_room_id is not None:
        delete_room_response = client.delete(
            f"/api/v1/owner/rooms/{fallback_room_id}", token=owner_token
        )
        check(
            delete_room_response.status in (204, 409),
            f"fallback room cleanup expected 204/409, got {delete_room_response.status}",
        )
        if fallback_hotel_id is not None and delete_room_response.status == 204:
            delete_hotel_response = client.delete(
                f"/api/v1/owner/hotels/{fallback_hotel_id}", token=owner_token
            )
            check(
                delete_hotel_response.status in (204, 409),
                f"fallback hotel cleanup expected 204/409, got {delete_hotel_response.status}",
            )

    print(f"\nSmoke passed: {len(checks)} checks.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SmokeError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        sys.exit(1)
