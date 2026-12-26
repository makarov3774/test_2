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
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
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
    check(
        "/api/v1/hotels" in openapi.get("paths", {}),
        "OpenAPI must expose /api/v1/hotels",
    )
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

    print(f"\nSmoke passed: {len(checks)} checks.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SmokeError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        sys.exit(1)
