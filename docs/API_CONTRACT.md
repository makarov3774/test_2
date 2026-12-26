# Контракт REST API StayHub

> **Статус: source of truth.** Backend и frontend реализуются независимо строго по этому документу.
> Схема БД и seed: [DATA_MODEL.md](./DATA_MODEL.md). Архитектура и конкурентность: [ARCHITECTURE.md](./ARCHITECTURE.md). Дизайн-система: [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md).

## 1. Общие соглашения

| Параметр | Значение |
|---|---|
| Базовый URL приложения (через прокси) | `/api` (Vite/Nginx проксируют `/api` → `backend:8000` **без переписывания пути**) |
| Версия прикладного API | все прикладные маршруты под `/api/v1` |
| Content-Type | `application/json; charset=utf-8` (кроме `204 No Content`) |
| Health-check | `GET /api/health` (вне `/api/v1`) |
| Документация | Swagger UI `/api/docs`, OpenAPI JSON `/api/openapi.json`, Redoc `/api/redoc` |
| Кодировка | UTF-8, тексты и сообщения об ошибках — на русском |
| Валюта | RUB (₽); **деньги — JSON numbers** (не строки), округление до 2 знаков (`ROUND_HALF_UP`) |
| Даты | строка `YYYY-MM-DD` (например `2026-12-26`) |
| Дата-время | строка ISO 8601 UTC с суффиксом `Z`: `YYYY-MM-DDTHH:MM:SSZ` (например `2026-12-26T10:30:00Z`) |
| «Сегодня» | текущая дата UTC (`date.today()` при серверном TZ=UTC) |
| ID | положительные целые числа (`int`) |
| Рейтинг отеля | число `0.0..10.0`, 1 знак после запятой |
| Рейтинг отзыва | целое `1..10` |
| Звёздность отеля | целое `1..5` |

**Сезонные цены и промокоды.** Период сезонной цены `[start_date, end_date)` — `start_date` включительно, `end_date` exclusive (как и ночь выезда). Промокод действует по UTC-дате применения включительно: `valid_from <= сегодня UTC <= valid_until`. Деньги в расчётах округляются до 2 знаков `ROUND_HALF_UP`; в частности, цена каждой ночи округляется до 2 знаков до суммирования.

**Деньги в JSON.** Пример: `"price_per_night": 12500.0`, `"total_price": 37500.0`. Числа округляются до 2 знаков; хвостовые нули в JSON не гарантируются (валидный JSON number). Frontend форматирует деньги для отображения по правилам `DESIGN_SYSTEM.md`.

**Дата-время.** Backend всегда сериализует `datetime` в UTC с `Z` (без миллисекунд). Frontend парсит стандартным `new Date(...)` и отображает в локальном времени.

### 1.1. Префиксы и маршрутизация

- Каждый backend-роутер объявляет пути **без** `/api/v1`; `app/main.py` подключает все роутеры с `prefix="/api/v1"`.
- В таблицах ниже пути указаны **относительно `/api/v1`**, кроме `GET /api/health`.
- Порядок объявления статических и параметрических путей: `/favorites`, `/favorites/ids` не конфликтуют с `/hotels/{hotel_id}` (разные префиксы).

## 2. Аутентификация и авторизация

- Схема: **Bearer JWT**, алгоритм **HS256**, секрет `JWT_SECRET` из env.
- Payload: `sub` = строковое представление `user_id` (например `"15"`), `role` = `"guest"|"owner"`, `iat`, `exp`.
- Срок жизни: **24 часа** (`ACCESS_TOKEN_EXPIRE_MINUTES=1440`).
- Заголовок: `Authorization: Bearer <access_token>`.
- Роли: `guest` | `owner`. Роль задаётся при регистрации (по умолчанию `guest`; `owner` разрешён). Смена роли через API не предусмотрена.
- Пользователь загружается из БД по `sub` при каждом запросе; роль берётся из БД.
- **Публичные эндпоинты с необязательным Bearer**: `GET /hotels`, `GET /hotels/{id}`. Если заголовок `Authorization` отсутствует — анонимный доступ (`is_favorite=false`). Если заголовок передан, но токен невалиден/просрочен — **401**.
- **Публичные эндпоинты без Bearer**: `GET /rooms/{room_type_id}/price-quote` (расчёт цены не требует авторизации; переданный заголовок не используется).
- **Обязательный Bearer** на всех остальных непубличных эндпоинтах: `auth/me`, `users/me`, favorite-эндпоинты, favorites, bookings, reviews, все `/owner/*`.
- **Guard роли**: все `/owner/*` требуют `role=owner`. Аутентифицированный `guest` получает **403** `{"detail": "Недостаточно прав"}`.
- **Владение ресурсами**: чужой отель/категория/сезонная цена/промокод/блок/бронь для владельца или чужая бронь для гостя → **404** (не раскрываем существование ресурса). Исключения: нарушение роли → 403.
- Права отмены брони: владелец брони (гость) **или** владелец отеля, к которому относится бронь.

## 3. Ошибки

### 3.1. Формат

Стандартная ошибка (400/401/403/404/409):

```json
{ "detail": "Человекочитаемое сообщение на русском" }
```

Ошибка валидации 422 бывает двух видов:
- стандартный список Pydantic/FastAPI — для ошибок типов/диапазонов/полей схем и query-параметров;
- строка `{"detail": "..."}` — для прикладных проверок, которые явно возвращают 422 (`POST /reviews` — короткий комментарий; `GET /owner/rooms/{id}/blocks` — только один из `from_date`/`to_date`; `PATCH /users/me` — пустой `full_name`; проверки промокодов/сезонных цен, кроме Pydantic-валидаторов дат и длин).

```json
{
  "detail": [
    {
      "type": "greater_than_equal",
      "loc": ["body", "guests"],
      "msg": "Input should be greater than or equal to 1",
      "input": 0,
      "ctx": { "ge": 1 }
    }
  ]
}
```

Frontend: для 400–409 показывает `detail` (если строка); для 422 — `detail`, если это строка, иначе общее сообщение «Проверьте правильность заполнения полей» (или маппинг по `loc`); для сетевых ошибок — «Не удалось связаться с сервером. Попробуйте ещё раз.».

### 3.2. Коды ответов

| Код | Когда |
|---|---|
| 200 | Успешный GET/PATCH, идемпотентный POST (favorite уже существует) |
| 201 | Создан новый ресурс (register, booking, review, owner hotel/room/block, favorite) |
| 204 | Успешное удаление/снятие из избранного, тело пустое |
| 400 | Бизнес-правило нарушено (гости > вместимость, блок > total_units, отзыв не положен, неактивный/неподходящий промокод, дата сезонной цены в прошлом) |
| 401 | Нет токена, невалидный/просроченный токен, неверные email/пароль |
| 403 | Недостаточно прав по роли (`guest` на `/owner/*`) |
| 404 | Ресурс не найден **или** принадлежит другому пользователю/владельцу (включая сезонные цены, промокоды, неизвестный код промокода) |
| 409 | Конфликт: дубль email, нет доступных номеров, удаление с бронями, дубль отзыва, пересечение сезонных периодов, дубль/исчерпание промокода, лимит меньше использованного |
| 422 | Ошибка валидации Pydantic/query-параметров, а также отдельные прикладные проверки, возвращающие `{"detail": "..."}` |

### 3.3. Точные сообщения (фактические тексты backend)

| Код | Сообщение `detail` | Где |
|---|---|---|
| 400 | `Слишком много гостей для выбранного количества номеров` | `POST /bookings` |
| 400 | `Дата заезда не может быть в прошлом` | `POST /bookings`, `GET /rooms/{id}/price-quote` |
| 400 | `Дата начала не может быть в прошлом` | `POST /owner/rooms/{id}/seasonal-prices`, `PATCH /owner/seasonal-prices/{id}` (если `start_date` передан и изменён на прошедшую дату) |
| 400 | `Параметры check_in и check_out должны передаваться вместе` | `GET /hotels`, `GET /hotels/{id}` |
| 400 | `Дата заезда должна быть раньше даты выезда` | `GET /hotels`, `GET /hotels/{id}` |
| 400 | `Минимальная цена не может быть больше максимальной` | `GET /hotels` |
| 400 | `Промокод не действует для этого отеля` | `POST /bookings`, `GET /rooms/{id}/price-quote` |
| 400 | `Промокод неактивен` | `POST /bookings`, `GET /rooms/{id}/price-quote` |
| 400 | `Промокод ещё не действует` | `POST /bookings`, `GET /rooms/{id}/price-quote` |
| 400 | `Срок действия промокода истёк` | `POST /bookings`, `GET /rooms/{id}/price-quote` |
| 400 | `Неизвестное удобство: <code>` | `POST /owner/hotels`, `PATCH /owner/hotels/{id}` |
| 400 | `Количество блокируемых номеров превышает общее количество номеров категории` | `POST /owner/rooms/{id}/blocks` |
| 400 | `Дата начала блокировки не может быть в прошлом` | `POST /owner/rooms/{id}/blocks` |
| 400 | `Длительность блокировки не может превышать 366 дней` | `POST /owner/rooms/{id}/blocks` |
| 400 | `Дата начала должна быть раньше даты окончания` | `GET /owner/rooms/{id}/blocks` (при `from_date >= to_date`) |
| 400 | `Отзыв можно оставить только после подтверждённого проживания` | `POST /reviews` |
| 400 | `Отзыв можно оставить после окончания проживания` | `POST /reviews` |
| 401 | `Требуется авторизация` | нет/некорректный заголовок `Authorization` |
| 401 | `Недействительный токен` | невалидный JWT / пользователь не найден |
| 401 | `Срок действия токена истёк` | истёкший JWT |
| 401 | `Неверный email или пароль` | `POST /auth/login` |
| 403 | `Недостаточно прав` | `guest` на `/owner/*` |
| 404 | `Отель не найден` | отель не найден/чужой (owner), favorite-операции с отелем, промокоды отеля |
| 404 | `Категория номера не найдена` | категория не найдена/удалена/чужая в комнатах, блокировках и сезонных ценах; `POST /bookings`; `GET /rooms/{id}/price-quote` |
| 404 | `Бронирование не найдено` | бронь не найдена/чужая |
| 404 | `Блокировка не найдена` | удаление блока: не найден/чужой |
| 404 | `Сезонная цена не найдена` | `PATCH`/`DELETE /owner/seasonal-prices/{id}`: нет/чужая категория |
| 404 | `Промокод не найден` | `PATCH`/`DELETE /owner/promos/{id}`; `POST /bookings` и `GET /rooms/{id}/price-quote` при неизвестном коде |
| 409 | `Пользователь с таким email уже зарегистрирован` | `POST /auth/register` |
| 409 | `На выбранные даты нет свободных номеров этой категории` | `POST /bookings` |
| 409 | `Недостаточно доступных номеров для блокировки` | `POST /owner/rooms/{id}/blocks` |
| 409 | `Период сезонной цены пересекается с существующим` | `POST /owner/rooms/{id}/seasonal-prices`, `PATCH /owner/seasonal-prices/{id}` |
| 409 | `Промокод с таким кодом уже существует` | `POST /owner/hotels/{id}/promos`, `PATCH /owner/promos/{id}` |
| 409 | `Лимит использований промокода исчерпан` | `POST /bookings`, `GET /rooms/{id}/price-quote` |
| 409 | `Лимит использований не может быть меньше уже использованного количества` | `PATCH /owner/promos/{id}` |
| 409 | `Нельзя удалить отель, по которому есть бронирования` | `DELETE /owner/hotels/{id}` |
| 409 | `Нельзя удалить категорию: есть активные бронирования` | `DELETE /owner/rooms/{id}` |
| 409 | `Нельзя уменьшить количество номеров: есть активные бронирования или блокировки` | `PATCH /owner/rooms/{id}` |
| 409 | `Вы уже оставили отзыв` | `POST /reviews` |
| 422 | `Поле full_name не может быть пустым` | `PATCH /users/me` (`full_name: null` или пустая строка) |
| 422 | `Дата заезда должна быть раньше даты выезда` | `POST /bookings` (Pydantic-валидатор, `detail` — список); `GET /rooms/{id}/price-quote` (`detail` — строка) |
| 422 | `Дата начала должна быть раньше даты окончания` | `POST /owner/rooms/{id}/blocks` и `POST /owner/rooms/{id}/seasonal-prices` (Pydantic-валидатор, `detail` — список); `PATCH /owner/seasonal-prices/{id}` при нарушении после применения изменений (`detail` — строка) |
| 422 | `Параметры from_date и to_date должны передаваться вместе` | `GET /owner/rooms/{id}/blocks` (`detail` — строка) |
| 422 | `Комментарий должен содержать минимум 3 символа` | `POST /reviews` (`detail` — строка) |
| 422 | `Код должен содержать 3–32 символа: латиница A-Z, цифры, дефис или подчёркивание` | `POST /owner/hotels/{id}/promos`, `PATCH /owner/promos/{id}` (`detail` — строка) |
| 422 | `Скидка в процентах должна быть больше 0 и не превышать 100` | `POST /owner/hotels/{id}/promos`, `PATCH /owner/promos/{id}` (`detail` — строка) |
| 422 | `Фиксированная скидка должна быть больше 0 и не превышать 1 000 000` | `POST /owner/hotels/{id}/promos`, `PATCH /owner/promos/{id}` (`detail` — строка) |
| 422 | `Дата начала действия не может быть позже даты окончания` | `POST /owner/hotels/{id}/promos`, `PATCH /owner/promos/{id}` (`detail` — строка) |

Порядок проверки промокода в `POST /bookings` и `GET /rooms/{id}/price-quote`: найден по нормализованному коду (`404`) → отель промокода совпадает с отелем категории (`400`) → `is_active = true` (`400`) → `valid_from <= сегодня UTC <= valid_until` (`400`) → `max_uses IS NULL OR used_count < max_uses` (`409`). `GET /rooms/{id}/price-quote` — read-only и не увеличивает `used_count`; ошибка промокода в `POST /bookings` откатывает транзакцию и не создаёт бронь.

Повторная отмена брони (и гостем через `POST /bookings/{id}/cancel`, и владельцем через `PATCH /owner/bookings/{id}`) **идемпотентна**: возвращается `200` с прежним `cancelled_at`; `409` при этом не используется.

## 4. Общие схемы

### 4.1. Перечисления (enum)

| Enum | Значения |
|---|---|
| `UserRole` | `guest`, `owner` |
| `BookingStatus` | `confirmed`, `cancelled` |
| `HotelSort` | `popular`, `price_asc`, `price_desc`, `rating_desc` |
| `StatsPeriod` | `30`, `90`, `365` (целое; query `period=30\|90\|365`) |
| `PromoDiscountType` | `percent`, `fixed` |

### 4.2. Пагинация

```ts
interface Paginated<T> {
  items: T[];
  total: number;      // всего элементов
  page: number;       // текущая страница (1-based)
  page_size: number;  // размер страницы
  pages: number;      // ceil(total / page_size), 0 если total = 0
}
```

### 4.3. `User`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `id` | int | нет | ID пользователя |
| `email` | string | нет | Email в нижнем регистре |
| `full_name` | string | нет | ФИО / имя |
| `phone` | string | **да** | Телефон или `null` |
| `role` | `UserRole` | нет | Роль |
| `created_at` | datetime | нет | Создан (ISO UTC `Z`) |

`password_hash` никогда не возвращается.

### 4.4. `AuthResponse`

| Поле | Тип | Описание |
|---|---|---|
| `access_token` | string | JWT |
| `token_type` | `"bearer"` | всегда `bearer` |
| `user` | `User` | Профиль |

### 4.5. `Amenity`

| Поле | Тип | Описание |
|---|---|---|
| `id` | int | ID удобства |
| `code` | string | Код (`wifi`, `breakfast`, …) |
| `name` | string | Название на русском («Wi-Fi», «Завтрак», …) |
| `icon` | string | Имя иконки lucide-react (`Wifi`, `Coffee`, …) |

### 4.6. `City`

| Поле | Тип | Описание |
|---|---|---|
| `name` | string | Город |
| `country` | string | Страна (`Россия`) |
| `hotels_count` | int | Количество отелей в городе |

### 4.7. `Photo`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `id` | int | нет | ID фото |
| `url` | string | нет | URL изображения |
| `alt` | string | нет | Alt-текст (может быть `""`) |
| `position` | int | нет | Порядок сортировки (по возрастанию) |

### 4.8. `HotelSummary`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `id` | int | нет | ID отеля |
| `name` | string | нет | Название |
| `city` | string | нет | Город |
| `country` | string | нет | Страна |
| `address` | string | нет | Адрес |
| `stars` | int | нет | Звёздность 1..5 |
| `rating` | number | нет | Рейтинг 0.0..10.0 (1 знак) — среднее отзывов отеля; `0.0` без отзывов |
| `reviews_count` | int | нет | Число отзывов |
| `min_price` | number | нет | Минимальная цена за ночь, ₽ (2 знака). Без дат — минимальная базовая цена среди активных категорий (`0.0` если категорий нет). При датах для доступного (`available=true`) — минимальное `average_price_per_night` среди категорий, у которых `available_units >= ceil(guests / capacity)` (с учётом сезонных цен, см. §4.9); если подходящих категорий нет — базовая минимальная цена среди активных категорий |
| `primary_photo` | string | **да** | URL первого фото (position asc, id asc) или `null` |
| `amenity_codes` | string[] | нет | Коды удобств отеля (сортировка `code ASC`) |
| `is_favorite` | boolean | нет | В избранном у текущего пользователя (`false` для анонима) |
| `available` | boolean | нет | Доступность. Без дат — `true`. С датами — `true`, только если есть активная категория с `available_units >= ceil(guests / capacity)` на весь диапазон (см. §6.1), иначе `false` |

### 4.9. `RoomTypeOut`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `id` | int | нет | ID категории |
| `hotel_id` | int | нет | ID отеля |
| `name` | string | нет | Название категории |
| `description` | string | нет | Описание (может быть `""`) |
| `capacity` | int | нет | Вместимость (гостей в одном номере) |
| `beds` | string | нет | Описание кроватей (например «1 двуспальная кровать») |
| `size_m2` | number | нет | Площадь, м² (1 знак) |
| `price_per_night` | number | нет | Базовая цена за ночь, ₽ (2 знака); всегда `room_types.price_per_night` |
| `total_units` | int | нет | Всего номеров категории |
| `amenities` | string[] | нет | Коды удобств категории (по алфавиту) |
| `available_units` | int | нет | Свободных единиц на весь диапазон `[check_in, check_out)`. Без дат = `total_units`. С датами — минимум свободных номеров по ночам диапазона (не зависит от `guests`; при переполнении — `0`) |
| `total_price` | number | **да** | При заданных датах — итоговая стоимость по сезонным ценам до промокода (subtotal) за требуемое число номеров `ceil(guests / capacity)` (минимум 1; без `guests` — 1): `round(Σ цен ночей × required_rooms, 2)`, где ночь берёт сезонную цену при попадании в период, иначе базовую. Без дат — `null` |
| `base_total_price` | number | **да** | При заданных датах — базовая стоимость без сезонных надбавок за то же число номеров: `round(price_per_night × nights × required_rooms, 2)`. Без дат — `null` |
| `average_price_per_night` | number | **да** | При заданных датах — средняя цена за ночь до скидки по сезонным ценам: `round(total_price / (nights × required_rooms), 2)`. Без дат — `null` |
| `has_seasonal_prices` | boolean | нет | При заданных датах — `true`, если у категории есть сезонная цена, пересекающая `[check_in, check_out)` (`start_date < check_out AND end_date > check_in`); без дат — `true`, если у категории вообще есть сезонные цены |

### 4.10. `HotelDetail`

Все поля `HotelSummary` (включая `description` ниже) плюс:

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `description` | string | нет | Описание отеля (может быть `""`) |
| `photos` | `Photo[]` | нет | Фото, сортировка `position ASC, id ASC` |
| `amenities` | `Amenity[]` | нет | Удобства отеля, сортировка `code ASC` |
| `room_types` | `RoomTypeOut[]` | нет | Активные категории номеров (`deleted_at IS NULL`), сортировка `price_per_night ASC, id ASC` |

Полный набор полей `HotelDetail`: `id, name, city, country, address, stars, rating, reviews_count, min_price, primary_photo, amenity_codes, is_favorite, available, description, photos, amenities, room_types`. `min_price` при датах = минимум `average_price_per_night` среди доступных подходящих категорий (если таких нет — базовая минимальная цена среди активных категорий); без дат — базовая минимальная цена.

### 4.11. `Review`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `id` | int | нет | ID отзыва |
| `hotel_id` | int | нет | ID отеля |
| `user` | `{ id: int, full_name: string }` | нет | Автор отзыва |
| `rating` | int | нет | Оценка 1..10 |
| `comment` | string | нет | Текст отзыва |
| `created_at` | datetime | нет | Дата создания (ISO UTC) |

### 4.12. `Booking`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `id` | int | нет | ID брони |
| `code` | string | нет | Код брони: `STH-XXXXXXXX` (префикс `STH-` + 8 символов `A-Z0-9`), уникальный. Исключение — seed-брони с детерминированными кодами `SH-SEED-BNNN` (см. `DATA_MODEL.md`) |
| `status` | `BookingStatus` | нет | `confirmed` или `cancelled` |
| `hotel` | `{ id, name, city, address, primary_photo }` | нет | Краткие данные отеля (`primary_photo: string \| null`) |
| `room_type` | `{ id, name, capacity, beds }` | нет | Данные категории номера |
| `check_in` | date | нет | Заезд `YYYY-MM-DD` |
| `check_out` | date | нет | Выезд `YYYY-MM-DD` (exclusive) |
| `nights` | int | нет | Число ночей = `(check_out - check_in).days` |
| `guests` | int | нет | Гостей |
| `rooms_count` | int | нет | Номеров |
| `price_per_night` | number | нет | Средняя цена за ночь до скидки на момент брони (2 знака): `round(subtotal / (nights × rooms_count), 2)`. Для старых броней (созданных до миграции 0002) сохраняется прежнее значение |
| `base_subtotal` | number | нет | Базовая стоимость без сезонных надбавок и скидки: `round(base_price × nights × rooms_count, 2)` (для старых броней = `total_price`) |
| `subtotal` | number | нет | Стоимость по сезонным ценам до промокода: `round(Σ цен ночей × rooms_count, 2)` (для старых = `total_price`) |
| `discount_amount` | number | нет | Сумма скидки по промокоду (0 без промокода; для старых = 0) |
| `total_price` | number | нет | Итоговая стоимость `max(0, subtotal - discount_amount)` (2 знака); неизменна после создания брони. Для старых броней = первоначальная стоимость |
| `promo_code` | string | **да** | Снимок применённого кода промокода в UPPER или `null` |
| `daily_prices` | `DailyPrice[]` | нет | Снимок цен по дням, длина `nights`, сортировка `date ASC`. Для старых броней без снимка синтезируется: `base_price = price_per_night`, `price_per_night = price_per_night`, `seasonal_price_id = null`, `seasonal_label = null` |
| `created_at` | datetime | нет | Создана (ISO UTC) |
| `cancelled_at` | datetime | **да** | Отменена (ISO UTC) или `null` |
| `review_id` | int | **да** | ID отзыва или `null` |
| `can_review` | boolean | нет | `true` только если `status == "confirmed"` И `check_out <= сегодня (UTC)` И `review_id == null` |

`total_price`, `base_subtotal`, `subtotal`, `discount_amount`, `price_per_night` и `daily_prices` — снимок расчёта на момент создания брони; изменение/удаление сезонных цен или промокодов не меняет существующую бронь (у брони остаётся `promo_code`, даже если сам промокод удалён).

### 4.13. `OwnerBooking`

`OwnerBooking` = все поля `Booking` **плюс**:

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `hotel_id` | int | нет | ID отеля (дубль `hotel.id` на верхнем уровне) |
| `room_type_id` | int | нет | ID категории (дубль `room_type.id` на верхнем уровне) |
| `guest` | `{ id: int, full_name: string, email: string, phone: string \| null }` | нет | Данные гостя |

### 4.14. `OwnerHotelSummary`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `id` | int | нет | ID отеля |
| `name` | string | нет | Название |
| `city` | string | нет | Город |
| `country` | string | нет | Страна |
| `address` | string | нет | Адрес |
| `stars` | int | нет | Звёздность 1..5 |
| `rating` | number | нет | Рейтинг 0.0..10.0 |
| `reviews_count` | int | нет | Отзывов |
| `min_price` | number | нет | Минимальная цена среди активных категорий (`0.0` если категорий нет) |
| `primary_photo` | string | **да** | Первое фото или `null` |
| `room_types_count` | int | нет | Число активных категорий (`deleted_at IS NULL`) |
| `total_units` | int | нет | Сумма `total_units` активных категорий |
| `active_bookings_count` | int | нет | Брони отеля со статусом `confirmed` и `check_out > сегодня` |
| `created_at` | datetime | нет | Создан |

### 4.15. `RoomBlock`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `id` | int | нет | ID блокировки |
| `room_type_id` | int | нет | ID категории |
| `start_date` | date | нет | Начало `YYYY-MM-DD` (включительно) |
| `end_date` | date | нет | Конец `YYYY-MM-DD` (exclusive) |
| `quantity` | int | нет | Сколько номеров заблокировано |
| `note` | string | **да** | Комментарий или `null` |
| `created_at` | datetime | нет | Создана |

### 4.16. `OwnerStats`

| Поле | Тип | Описание |
|---|---|---|
| `period_days` | int | `30`, `90` или `365` |
| `from_date` | date | Начало периода: `сегодня - (period_days - 1)` |
| `to_date` | date | Конец периода: `сегодня` |
| `total_revenue` | number | Сумма итогового `total_price` подтверждённых броней, созданных в периоде (уже с сезонными ценами и скидкой) |
| `gross_revenue` | number | Сумма `subtotal` (стоимость по сезонным ценам до промокода) подтверждённых броней, созданных в периоде |
| `discounts_total` | number | Сумма `discount_amount` подтверждённых броней, созданных в периоде (`0.0` без скидок) |
| `bookings_with_promo_count` | int | Число подтверждённых броней, созданных в периоде, с `promo_code != null` |
| `revenue_this_month` | number | Сумма итогового `total_price` подтверждённых броней, созданных с 1-го числа текущего месяца по сегодня включительно |
| `bookings_count` | int | Все брони (любой статус), созданные в периоде |
| `active_bookings_count` | int | Подтверждённые брони с `check_out > сегодня` (не ограничено периодом) |
| `cancelled_bookings_count` | int | Отменённые брони, созданные в периоде |
| `occupancy_rate` | number | Загрузка в процентах `0..100`, 1 знак (формула в §7.4) |
| `average_rating` | number | Среднее арифметическое оценок всех отзывов по отелям владельца (1 знак); если отзывов нет — среднее положительных (`> 0`) значений `hotels.rating` по отелям владельца; `0.0` если отелей/отзывов нет |
| `hotels_count` | int | Число отелей владельца |
| `rooms_count` | int | Сумма `total_units` активных категорий номеров всех отелей владельца |
| `revenue_by_day` | `[{ date: string, revenue: number }]` | Каждый день периода `[from_date..to_date]` по возрастанию даты; `revenue` — сумма итогового `total_price` подтверждённых броней этого дня; дни без выручки — `0.0` |
| `bookings_by_status` | `[{ status: "confirmed"\|"cancelled", count: int }]` | Всегда 2 элемента: `confirmed`, затем `cancelled` (брони, созданные в периоде) |
| `occupancy_by_hotel` | `[{ hotel_id, hotel_name, occupancy_rate, revenue, bookings_count }]` | По каждому отелю владельца, сортировка `hotel_id ASC`; `occupancy_rate` — загрузка отеля по той же формуле; `revenue` — сумма итогового `total_price` подтверждённых броней отеля, созданных в периоде; `bookings_count` — все брони отеля, созданные в периоде |
| `top_rooms` | `[{ room_id, room_name, hotel_name, bookings_count, revenue }]` | Топ-5 категорий по подтверждённым броням, созданным в периоде: `revenue` = сумма итогового `total_price`, `bookings_count` = число броней; сортировка `revenue DESC, bookings_count DESC, room_id ASC`; только категории с `bookings_count > 0` |

`gross_revenue`, `discounts_total`, `bookings_with_promo_count` считаются только по подтверждённым броням, созданным в периоде (отменённые не учитываются). Все метрики выручки (`total_revenue`, `revenue_this_month`, `revenue_by_day`, `occupancy_by_hotel.revenue`, `top_rooms.revenue`) используют итоговый `total_price` (с сезонными ценами и скидкой).

### 4.17. `SeasonalPrice`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `id` | int | нет | ID сезонной цены |
| `room_type_id` | int | нет | ID категории номера |
| `start_date` | date | нет | Начало периода `YYYY-MM-DD` (включительно) |
| `end_date` | date | нет | Конец периода `YYYY-MM-DD` (exclusive); `start_date < end_date` |
| `price_per_night` | number | нет | Сезонная цена за ночь, ₽ (`0..1 000 000`, 2 знака) |
| `label` | string | **да** | Подпись периода (после trim; пустая → `null`) или `null` |
| `created_at` | datetime | нет | Создана (ISO UTC) |
| `updated_at` | datetime | нет | Изменена (ISO UTC) |

### 4.18. Запросы сезонных цен

**`SeasonalPriceCreateRequest`:**

| Поле | Тип | Обязательно | Ограничения |
|---|---|---|---|
| `start_date` | date | да | `YYYY-MM-DD`; `>= сегодня UTC`; `< end_date` |
| `end_date` | date | да | `YYYY-MM-DD`; exclusive; `> start_date` |
| `price_per_night` | number | да | `>= 0 && <= 1 000 000`, 2 знака |
| `label` | string \| null | нет | ≤120 после trim; пустая строка → `null`; по умолчанию `null` |

**`SeasonalPriceUpdateRequest`:** частичное обновление тех же полей (все необязательные). Переданные поля заменяются; `label: null` или пустая строка очищает подпись. `null` в `start_date`/`end_date`/`price_per_night` трактуется как отсутствие поля. После применения изменений должны выполняться `start_date < end_date` и отсутствие пересечений с другими периодами категории; проверка `start_date >= сегодня UTC` выполняется только если `start_date` передан и его значение изменилось.

### 4.19. `PromoCode`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `id` | int | нет | ID промокода |
| `hotel_id` | int | нет | ID отеля |
| `code` | string | нет | Код в UPPER (`^[A-Z0-9_-]{3,32}$`), глобально уникальный |
| `discount_type` | `PromoDiscountType` | нет | `percent` или `fixed` |
| `discount_value` | number | нет | Значение скидки (2 знака): для `percent` `(0, 100]`, для `fixed` `(0, 1 000 000]` |
| `valid_from` | date | нет | Начало действия `YYYY-MM-DD` (включительно, UTC-дата применения) |
| `valid_until` | date | нет | Конец действия `YYYY-MM-DD` (включительно, UTC-дата применения); `valid_from <= valid_until` |
| `max_uses` | int | **да** | Общий лимит использований (`>= 1`) или `null` — без лимита |
| `used_count` | int | нет | Число подтверждённых броней с этим промокодом (`>= 0`); только чтение, через API не изменяется |
| `is_active` | boolean | нет | Активен ли промокод (по умолчанию `true`) |
| `created_at` | datetime | нет | Создан (ISO UTC) |
| `updated_at` | datetime | нет | Изменён (ISO UTC) |

### 4.20. Запросы промокодов

**`PromoCodeCreateRequest`:**

| Поле | Тип | Обязательно | Ограничения |
|---|---|---|---|
| `code` | string | да | После `trim` + `upper` должен соответствовать `^[A-Z0-9_-]{3,32}$`; иначе `422` `Код должен содержать 3–32 символа: латиница A-Z, цифры, дефис или подчёркивание`; дубль (`code` уникален глобально среди всех отелей) → `409` `Промокод с таким кодом уже существует` |
| `discount_type` | `PromoDiscountType` | да | `percent` или `fixed` |
| `discount_value` | number | да | `> 0`; для `percent` `<= 100`, иначе `422` `Скидка в процентах должна быть больше 0 и не превышать 100`; для `fixed` `<= 1 000 000`, иначе `422` `Фиксированная скидка должна быть больше 0 и не превышать 1 000 000`; 2 знака |
| `valid_from` | date | да | `YYYY-MM-DD` |
| `valid_until` | date | да | `YYYY-MM-DD`; `valid_from <= valid_until`, иначе `422` `Дата начала действия не может быть позже даты окончания` |
| `max_uses` | int \| null | нет | `>= 1` или `null` (без лимита); по умолчанию `null` |
| `is_active` | boolean | нет | По умолчанию `true` |

**`PromoCodeUpdateRequest`:** частичное обновление полей `code`, `discount_type`, `discount_value`, `valid_from`, `valid_until`, `max_uses`, `is_active` (все необязательные, с теми же ограничениями и нормализацией). `null` в скалярных полях, кроме `max_uses`, трактуется как отсутствие поля; `max_uses: null` снимает лимит. Поля `used_count` в схеме нет — передача игнорируется, изменить `used_count` через API нельзя. Нельзя установить `max_uses < used_count` → `409` `Лимит использований не может быть меньше уже использованного количества`. Проверки `discount_value`/дат выполняются для итоговых значений после применения изменений. Смена `code` на уже занятый (другим промокодом) → `409` `Промокод с таким кодом уже существует`.

### 4.21. `DailyPrice`

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `date` | date | нет | Ночь диапазона `YYYY-MM-DD` |
| `base_price` | number | нет | Базовая цена категории за ночь (`room_types.price_per_night`), 2 знака |
| `price_per_night` | number | нет | Применённая цена за ночь: сезонная или базовая, 2 знака |
| `seasonal_price_id` | int | **да** | ID применённого сезонного периода или `null` |
| `seasonal_label` | string | **да** | Подпись применённого сезонного периода или `null` |

`daily_prices` в бронях — всегда массив длины `nights`, по одной записи на ночь `[check_in, check_out)`, сортировка `date ASC`. Для старых броней без снимка backend синтезирует записи: `base_price = price_per_night`, `price_per_night = price_per_night`, `seasonal_price_id = null`, `seasonal_label = null`.

### 4.22. `PriceQuote`

Ответ публичного расчёта `GET /rooms/{room_type_id}/price-quote`:

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `room_type_id` | int | нет | ID категории |
| `check_in` | date | нет | Заезд `YYYY-MM-DD` |
| `check_out` | date | нет | Выезд `YYYY-MM-DD` (exclusive) |
| `nights` | int | нет | Число ночей `(check_out - check_in).days` |
| `rooms_count` | int | нет | Число номеров |
| `base_price_per_night` | number | нет | Базовая цена категории за ночь (2 знака) |
| `daily_prices` | `DailyPrice[]` | нет | Детализация по ночам, сортировка `date ASC` |
| `base_subtotal` | number | нет | `round(base_price_per_night × nights × rooms_count, 2)` |
| `subtotal` | number | нет | `round(Σ применённых цен ночей × rooms_count, 2)` (окончание каждой ночи и сумма — до 2 знаков) |
| `seasonal_adjustment` | number | нет | `subtotal - base_subtotal` (может быть отрицательной, если сезонные цены ниже базовых) |
| `promo` | `{ code, discount_type, discount_value, discount_amount } \| null` | **да** | Применённый промокод или `null`; `discount_amount` — рассчитанная скидка |
| `discount_amount` | number | нет | Итоговая скидка (`0`, если промокод не применён; равна `promo.discount_amount`) |
| `total_price` | number | нет | `max(0, subtotal - discount_amount)` |

`promo.discount_amount`: для `percent` — `round(subtotal × discount_value / 100, 2)`; для `fixed` — `min(round(discount_value, 2), subtotal)`. `PriceQuote` не проверяет доступность номеров и не увеличивает `used_count`; при переданном `promo_code` он проходит те же проверки существования/отеля/активности/сроков/лимита, что и в `POST /bookings`.

## 5. Эндпоинты

### 5.0. Health

#### `GET /api/health`

Без авторизации. Ответ `200`:

```json
{ "status": "ok" }
```

---

### 5.1. Auth

#### `POST /api/v1/auth/register`

Без авторизации. Создаёт пользователя и сразу выдаёт токен.

**Body (`RegisterRequest`):**

| Поле | Тип | Обязательно | Ограничения |
|---|---|---|---|
| `email` | string (email) | да | Валидный email, ≤255; нормализуется в lower-case и trim |
| `password` | string | да | 8..128 символов (не trim'ится) |
| `full_name` | string | да | 1..200 после trim, не пустая |
| `phone` | string \| null | нет | ≤32, шаблон `^\+?[0-9\s\-()]{7,32}$`; пустая строка → `null` |
| `role` | `guest` \| `owner` | нет | По умолчанию `guest` |

**Ответы:**
- `201` `AuthResponse`
- `409` `{"detail": "Пользователь с таким email уже зарегистрирован"}`
- `422` ошибка валидации

**Пример запроса:**

```json
{
  "email": "guest@stayhub.ru",
  "password": "Guest123!",
  "full_name": "Иван Петров",
  "phone": "+7 900 123-45-67",
  "role": "guest"
}
```

**Пример ответа `201`:**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwicm9sZSI6Imd1ZXN0IiwiZXhwIjoxNzY2ODQ0MjAwfQ.signature",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "guest@stayhub.ru",
    "full_name": "Иван Петров",
    "phone": "+7 900 123-45-67",
    "role": "guest",
    "created_at": "2026-12-26T10:30:00Z"
  }
}
```

#### `POST /api/v1/auth/login`

Без авторизации.

**Body (`LoginRequest`):** `{ "email": string, "password": string }` (email нормализуется lower-case/trim).

**Ответы:**
- `200` `AuthResponse`
- `401` `{"detail": "Неверный email или пароль"}`
- `422` ошибка валидации

#### `GET /api/v1/auth/me`

Требует Bearer.

**Ответы:**
- `200` `User`
- `401` нет/невалидный/просроченный токен

---

### 5.2. Users

#### `PATCH /api/v1/users/me`

Требует Bearer. Частичное обновление профиля.

**Body (`UserUpdateRequest`):**

| Поле | Тип | Обязательно | Описание |
|---|---|---|---|
| `full_name` | string | нет | 1..200 после trim; если передан — обновляется |
| `phone` | string \| null | нет | ≤32, тот же шаблон; `null` очищает телефон; отсутствие поля — без изменений |

Пустое тело `{}` допустимо — возвращает текущий профиль.

**Ответы:**
- `200` `User`
- `401`, `422`

---

### 5.3. Meta

#### `GET /api/v1/amenities`

Без авторизации. Справочник удобств. Сортировка `id ASC` (порядок вставки; стандартные 14 записей — как в `DATA_MODEL.md` §7.3). Владельцы могут добавлять в справочник произвольные коды удобств номеров (см. `POST /owner/rooms`), поэтому список может быть длиннее 14.

**Ответ `200`:** `Amenity[]`

```json
[
  { "id": 1, "code": "wifi", "name": "Wi-Fi", "icon": "Wifi" },
  { "id": 2, "code": "breakfast", "name": "Завтрак", "icon": "Coffee" },
  { "id": 3, "code": "parking", "name": "Парковка", "icon": "Car" },
  { "id": 4, "code": "pool", "name": "Бассейн", "icon": "Waves" }
]
```

Полный список кодов и названий — в `DATA_MODEL.md` (§7.3).

#### `GET /api/v1/meta/amenities`

Алиас `GET /api/v1/amenities` с тем же ответом.

#### `GET /api/v1/cities`

Без авторизации. Города, в которых есть отели. Сортировка `hotels_count DESC, name ASC, country ASC`.

**Ответ `200`:** `City[]`

```json
[
  { "name": "Москва", "country": "Россия", "hotels_count": 2 },
  { "name": "Санкт-Петербург", "country": "Россия", "hotels_count": 2 },
  { "name": "Казань", "country": "Россия", "hotels_count": 1 },
  { "name": "Сочи", "country": "Россия", "hotels_count": 1 }
]
```

#### `GET /api/v1/meta/cities`

Алиас `GET /api/v1/cities` с тем же ответом.

---

### 5.4. Hotels (публичные)

#### `GET /api/v1/hotels`

Публичный, **необязательный Bearer** (`is_favorite`). Поиск отелей.

**Query-параметры:**

| Параметр | Тип | По умолчанию | Ограничения / семантика |
|---|---|---|---|
| `city` | string | — | Регистронезависимый поиск подстроки (`param.strip().casefold() in city.casefold()`); пустая строка игнорируется |
| `check_in` | date (`YYYY-MM-DD`) | — | Только вместе с `check_out`; `check_in < check_out` |
| `check_out` | date (`YYYY-MM-DD`) | — | Только вместе с `check_in`; exclusive |
| `guests` | int | `1` (при датах) | ≥1; влияет только при заданных датах (иначе игнорируется): категория подходит, если `available_units >= ceil(guests / capacity)` |
| `min_price` | number | — | ≥0; фильтр по итоговому `min_price` отеля (с датами — по сезонному `average_price_per_night` подходящих категорий, см. §4.8) |
| `max_price` | number | — | ≥0; `min_price <= max_price` иначе 400; фильтр по тому же итоговому `min_price` |
| `min_rating` | number | — | 0..10; фильтр по итоговому рейтингу отеля (среднее отзывов) `>= min_rating` |
| `amenities` | string[] (повторяющийся параметр) | — | `?amenities=wifi&amenities=pool`; логика **AND**: отель должен иметь все указанные коды; неизвестный код → пустой результат |
| `sort` | `HotelSort` | `popular` | `popular` и `rating_desc` — `rating DESC, reviews_count DESC, id ASC`; `price_asc` / `price_desc` — по итоговому `min_price`, затем `rating DESC, id ASC` |
| `page` | int | `1` | ≥1 |
| `page_size` | int | `12` | 1..50 |

**Семантика дат и `available`:**

- Если `check_in`/`check_out` **не заданы**: возвращаются все отели, подходящие под остальные фильтры; `available=true`; `min_price` — минимальная базовая цена среди активных категорий; `guests` игнорируется.
- Если даты **заданы**: для каждой категории считается `available_units` на `[check_in, check_out)` (формулы в §6.1), а также `total_price`/`average_price_per_night` по сезонным ценам за `required_rooms = ceil(guests / capacity)` (минимум 1; см. §4.9). Категория подходит отелю, если `deleted_at IS NULL` и `available_units >= required_rooms`. Отель считается доступным (`available=true`), если есть хотя бы одна подходящая категория; недоступные отели **не исключаются** из выдачи — они возвращаются с `available=false`. Для доступного отеля `min_price` — минимальное `average_price_per_night` среди подходящих категорий; для недоступного — базовая минимальная цена среди активных категорий.
- `min_price`/`max_price` применяются к уже вычисленному итоговому `min_price` отеля (с учётом сезонных цен при датах).
- Сортировка `price_asc`/`price_desc` использует этот же итоговый `min_price`; пагинация применяется после всех фильтров; `total` — число отелей после фильтров.

**Ответы:**
- `200` `Paginated<HotelSummary>`
- `400` `Параметры check_in и check_out должны передаваться вместе`, `Дата заезда должна быть раньше даты выезда`, `Минимальная цена не может быть больше максимальной`
- `401` передан невалидный/просроченный Bearer
- `422` невалидные типы/диапазоны query-параметров (`guests < 1`, `min_rating` вне 0..10, неизвестный `sort`, `page < 1`, `page_size` вне 1..50, неверный формат даты)

**Пример запроса:**

```
GET /api/v1/hotels?city=Москва&check_in=2026-12-28&check_out=2026-12-31&guests=2&amenities=wifi&amenities=breakfast&sort=price_asc&page=1&page_size=12
```

**Пример ответа `200`:**

```json
{
  "items": [
    {
      "id": 2,
      "name": "Сити Лофт Хотел",
      "city": "Москва",
      "country": "Россия",
      "address": "ул. Лесная, 45",
      "stars": 4,
      "rating": 8.7,
      "reviews_count": 2,
      "min_price": 6200.0,
      "primary_photo": "https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1200&q=80",
      "amenity_codes": ["air_conditioning", "breakfast", "laundry", "parking", "pet_friendly", "restaurant", "wifi", "workspace"],
      "is_favorite": false,
      "available": true
    },
    {
      "id": 1,
      "name": "Гранд Аврора Москва",
      "city": "Москва",
      "country": "Россия",
      "address": "ул. Тверская, 12",
      "stars": 5,
      "rating": 9.3,
      "reviews_count": 3,
      "min_price": 12500.0,
      "primary_photo": "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&q=80",
      "amenity_codes": ["air_conditioning", "bar", "breakfast", "gym", "parking", "restaurant", "spa", "wifi"],
      "is_favorite": true,
      "available": true
    }
  ],
  "total": 2,
  "page": 1,
  "page_size": 12,
  "pages": 1
}
```

> Числа в примере могут не совпадать с фактическим seed — это иллюстрация формата. Значения seed — в `DATA_MODEL.md`.

#### `GET /api/v1/hotels/{hotel_id}`

Публичный, **необязательный Bearer** (`is_favorite`). Карточка отеля.

**Path:** `hotel_id` (int).

**Query-параметры:**

| Параметр | Тип | По умолчанию | Описание |
|---|---|---|---|
| `check_in` | date | — | Только вместе с `check_out`; `check_in < check_out` |
| `check_out` | date | — | Только вместе с `check_in`; exclusive |
| `guests` | int | `1` (при датах) | ≥1; учитывается в `available` и `min_price` |

**Семантика:**
- Возвращаются все активные категории (`deleted_at IS NULL`) независимо от доступности; `available_units` считается по датам (без дат = `total_units`).
- При датах для каждой категории: `required_rooms = ceil(guests / capacity)` (минимум 1; без `guests` — 1), `total_price` — сезонный subtotal за `required_rooms` номеров (сумма цен ночей с округлением каждой ночи до 2 знаков, умноженная на `required_rooms`, затем округление до 2 знаков), `base_total_price = round(price_per_night × nights × required_rooms, 2)`, `average_price_per_night = round(total_price / (nights × required_rooms), 2)`, `has_seasonal_prices` — пересекает ли хотя бы один сезонный период `[check_in, check_out)`; без дат `total_price = base_total_price = average_price_per_night = null`, а `has_seasonal_prices` показывает наличие любых сезонных цен у категории.
- `available=true`, если без дат; с датами — если есть категория с `available_units >= ceil(guests / capacity)`.
- `min_price` при датах: минимум `average_price_per_night` среди категорий, у которых `available_units >= ceil(guests / capacity)`; если таких нет — базовая минимальная цена среди активных категорий. Без дат — базовая минимальная цена среди активных категорий.
- `is_favorite` — по текущему пользователю (аноним → `false`).
- `room_types` сортируются по базовой `price_per_night ASC, id ASC` (как и раньше).

**Ответы:**
- `200` `HotelDetail`
- `400` `Параметры check_in и check_out должны передаваться вместе`, `Дата заезда должна быть раньше даты выезда`
- `401` невалидный/просроченный Bearer
- `404` `{"detail": "Отель не найден"}`
- `422` невалидные типы/диапазоны (`guests < 1`, неверный формат даты)

**Пример ответа `200`:**

```json
{
  "id": 1,
  "name": "Гранд Аврора Москва",
  "city": "Москва",
  "country": "Россия",
  "address": "ул. Тверская, 12",
  "stars": 5,
  "rating": 9.3,
  "reviews_count": 3,
  "min_price": 12500.0,
  "primary_photo": "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&q=80",
  "amenity_codes": ["air_conditioning", "bar", "breakfast", "gym", "parking", "restaurant", "spa", "wifi"],
  "is_favorite": true,
  "available": true,
  "description": "Пятизвёздочный отель в центре Москвы с панорамным видом на Тверскую улицу, спа-центром и рестораном авторской кухни.",
  "photos": [
    {
      "id": 1,
      "url": "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&q=80",
      "alt": "Гранд Аврора Москва — фасад",
      "position": 0
    },
    {
      "id": 2,
      "url": "https://images.unsplash.com/photo-1551882547-ff40c63fe5fa?auto=format&fit=crop&w=1200&q=80",
      "alt": "Гранд Аврора Москва — номер",
      "position": 1
    }
  ],
  "amenities": [
    { "id": 7, "code": "air_conditioning", "name": "Кондиционер", "icon": "Wind" },
    { "id": 9, "code": "bar", "name": "Бар", "icon": "Wine" },
    { "id": 2, "code": "breakfast", "name": "Завтрак", "icon": "Coffee" },
    { "id": 6, "code": "gym", "name": "Тренажёрный зал", "icon": "Dumbbell" },
    { "id": 3, "code": "parking", "name": "Парковка", "icon": "Car" },
    { "id": 8, "code": "restaurant", "name": "Ресторан", "icon": "Utensils" },
    { "id": 5, "code": "spa", "name": "Спа-центр", "icon": "Sparkles" },
    { "id": 1, "code": "wifi", "name": "Wi-Fi", "icon": "Wifi" }
  ],
  "room_types": [
    {
      "id": 1,
      "hotel_id": 1,
      "name": "Стандарт",
      "description": "Уютный номер с двуспальной кроватью и видом во двор.",
      "capacity": 2,
      "beds": "1 двуспальная кровать",
      "size_m2": 24.0,
      "price_per_night": 12500.0,
      "total_units": 8,
      "amenities": ["air_conditioning", "wifi"],
      "available_units": 8,
      "total_price": 37500.0,
      "base_total_price": 37500.0,
      "average_price_per_night": 12500.0,
      "has_seasonal_prices": false
    }
  ]
}
```

#### `GET /api/v1/rooms/{room_type_id}/price-quote`

Публичный (без авторизации; Bearer не требуется и не влияет). Предварительный расчёт цены категории по сезонным ценам и промокоду **без проверки доступности** и **без увеличения `used_count`**.

**Path:** `room_type_id` (int) — активная категория (`deleted_at IS NULL`).

**Query-параметры:**

| Параметр | Тип | Обязательно | По умолчанию | Ограничения / описание |
|---|---|---|---|---|
| `check_in` | date | да | — | `YYYY-MM-DD`; `>= сегодня UTC`; `< check_out` |
| `check_out` | date | да | — | `YYYY-MM-DD`; exclusive; `> check_in` |
| `rooms_count` | int | нет | `1` | ≥1 |
| `promo_code` | string | нет | — | После `trim` + `upper`; пустая строка игнорируется; ≤32 символа |

**Семантика расчёта:**
- Для каждой ночи `d` из `[check_in, check_out)` цена = цена сезонного периода категории, если `start_date <= d < end_date`, иначе `room_types.price_per_night`; цена ночи округляется до 2 знаков (`ROUND_HALF_UP`).
- `subtotal = round(Σ цен ночей × rooms_count, 2)`; `base_subtotal = round(base_price_per_night × nights × rooms_count, 2)`; `seasonal_adjustment = subtotal - base_subtotal`.
- Промокод (если передан) проверяется в порядке: найден по коду (`404`) → совпадает отель с отелем категории (`400`) → `is_active` (`400`) → `valid_from <= сегодня UTC <= valid_until` (`400`) → `max_uses IS NULL OR used_count < max_uses` (`409`). `used_count` не изменяется.
- Скидка: `percent` → `round(subtotal × discount_value / 100, 2)`; `fixed` → `min(round(discount_value, 2), subtotal)`; `discount_amount` = скидка (`0` без промокода); `total_price = max(0, subtotal - discount_amount)`.

**Ответы:**
- `200` `PriceQuote`
- `400` `Дата заезда не может быть в прошлом`; `Промокод не действует для этого отеля`; `Промокод неактивен`; `Промокод ещё не действует`; `Срок действия промокода истёк`
- `404` `Категория номера не найдена`; `Промокод не найден`
- `409` `Лимит использований промокода исчерпан`
- `422` `Дата заезда должна быть раньше даты выезда` (`detail` — строка); невалидные типы/диапазоны/формат даты, `promo_code` длиннее 32 (`detail` — список)

**Пример запроса:**

```
GET /api/v1/rooms/3/price-quote?check_in=2027-12-27&check_out=2027-12-30&rooms_count=1&promo_code=newyear10
```

**Пример ответа `200`** (H1 / Люкс, сезонный период «Новогодние праздники», `NEWYEAR10`):

```json
{
  "room_type_id": 3,
  "check_in": "2027-12-27",
  "check_out": "2027-12-30",
  "nights": 3,
  "rooms_count": 1,
  "base_price_per_night": 24000.0,
  "daily_prices": [
    {
      "date": "2027-12-27",
      "base_price": 24000.0,
      "price_per_night": 29000.0,
      "seasonal_price_id": 1,
      "seasonal_label": "Новогодние праздники"
    },
    {
      "date": "2027-12-28",
      "base_price": 24000.0,
      "price_per_night": 29000.0,
      "seasonal_price_id": 1,
      "seasonal_label": "Новогодние праздники"
    },
    {
      "date": "2027-12-29",
      "base_price": 24000.0,
      "price_per_night": 29000.0,
      "seasonal_price_id": 1,
      "seasonal_label": "Новогодние праздники"
    }
  ],
  "base_subtotal": 72000.0,
  "subtotal": 87000.0,
  "seasonal_adjustment": 15000.0,
  "promo": {
    "code": "NEWYEAR10",
    "discount_type": "percent",
    "discount_value": 10.0,
    "discount_amount": 8700.0
  },
  "discount_amount": 8700.0,
  "total_price": 78300.0
}
```

#### `GET /api/v1/hotels/{hotel_id}/reviews`

Публичный. Отзывы об отеле, пагинация. Сортировка `created_at DESC, id DESC`.

**Query-параметры:**

| Параметр | Тип | По умолчанию | Ограничения |
|---|---|---|---|
| `page` | int | `1` | ≥1 |
| `page_size` | int | `5` | 1..50 |

**Ответы:**
- `200` `Paginated<Review>`
- `404` `{"detail": "Отель не найден"}`
- `422` невалидная пагинация

**Пример ответа `200`:**

```json
{
  "items": [
    {
      "id": 5,
      "hotel_id": 1,
      "user": { "id": 3, "full_name": "Анна Смирнова" },
      "rating": 10,
      "comment": "Превосходный сервис, завтраки очень разнообразные. Обязательно вернёмся!",
      "created_at": "2026-11-18T09:15:00Z"
    }
  ],
  "total": 3,
  "page": 1,
  "page_size": 5,
  "pages": 1
}
```

#### `POST /api/v1/hotels/{hotel_id}/favorite`

Требует Bearer. Добавляет отель в избранное (идемпотентно).

**Ответы:**
- `201` — отель добавлен впервые; тело `{"hotel_id": 1, "is_favorite": true}`
- `200` — уже был в избранном; тело `{"hotel_id": 1, "is_favorite": true}`
- `401`, `404` `{"detail": "Отель не найден"}`

#### `DELETE /api/v1/hotels/{hotel_id}/favorite`

Требует Bearer. Удаляет из избранного (идемпотентно: если не был — тоже успех).

**Ответы:**
- `204` без тела
- `401`, `404` отель не найден

#### `GET /api/v1/favorites`

Требует Bearer. Избранные отели пользователя (только существующие отели). Формат элементов — `HotelSummary` без дат: `available=true`, `min_price` — базовая минимальная цена, `is_favorite=true`. Сортировка по дате добавления `favorites.created_at DESC, hotel_id ASC`.

**Ответы:**
- `200` `HotelSummary[]`
- `401`

#### `GET /api/v1/favorites/ids`

Требует Bearer. ID избранных отелей.

**Ответ `200`:**

```json
[1, 4]
```

Сортировка `hotel_id ASC`. Ошибки: `401`.

---

### 5.5. Bookings

#### `POST /api/v1/bookings`

Требует Bearer (любая роль может бронировать). Создаёт бронь сразу в статусе `confirmed`.

**Body (`BookingCreateRequest`):**

| Поле | Тип | Обязательно | Ограничения |
|---|---|---|---|
| `room_type_id` | int | да | ID активной категории (`deleted_at IS NULL`) |
| `check_in` | date | да | `YYYY-MM-DD`; `>= сегодня`; `< check_out` |
| `check_out` | date | да | `YYYY-MM-DD`; exclusive |
| `guests` | int | да | ≥1; `guests <= capacity × rooms_count` |
| `rooms_count` | int | нет | ≥1; по умолчанию `1` |
| `promo_code` | string \| null | нет | Необязательный промокод; после `trim` + `upper`, пустая строка → `null`; ≤32 символа. Неизвестный/невалидный код ищется как есть и даёт `404` `Промокод не найден` |

**Транзакционная логика:** `SELECT ... FOR UPDATE` по `room_types` → расчёт доступности на `[check_in, check_out)` (пик занятости с учётом подтверждённых броней и блокировок) → при нехватке `rooms_count` номеров 409 → проверка вместимости `guests <= capacity × rooms_count` (иначе 400) → если передан `promo_code`: `SELECT ... FROM promo_codes WHERE code = :code FOR UPDATE` и проверки промокода в порядке: найден (404) → отель совпадает (400) → `is_active` (400) → `valid_from <= сегодня UTC <= valid_until` (400) → `max_uses IS NULL OR used_count < max_uses` (409) → при успехе `used_count = used_count + 1` в той же транзакции → расчёт цены и вставка брони → commit. Любая ошибка промокода откатывает транзакцию и не создаёт бронь. Подробно в `ARCHITECTURE.md` §7.

**Расчёт цены:** `nights = (check_out - check_in).days`; для каждой ночи `d` из `[check_in, check_out)` цена = сезонная цена категории, если `start_date <= d < end_date` (периоды одной категории не пересекаются), иначе `room_types.price_per_night`; цена ночи округляется до 2 знаков (`ROUND_HALF_UP`). `subtotal = round(Σ цен ночей × rooms_count, 2)`; `base_subtotal = round(base_price × nights × rooms_count, 2)`; `seasonal_adjustment = subtotal - base_subtotal`. Скидка: `percent` → `round(subtotal × discount_value / 100, 2)`; `fixed` → `min(round(discount_value, 2), subtotal)`; `discount_amount` = скидка (`0` без промокода); `total_price = max(0, subtotal - discount_amount)`. `price_per_night = round(subtotal / (nights × rooms_count), 2)` (средняя цена за ночь до скидки). В бронь сохраняются снимки `base_subtotal`, `subtotal`, `discount_amount`, `promo_code`, `daily_prices` (и `promo_code_id` в БД); изменение/удаление сезонных цен и промокодов не меняет бронь.

**Ответы:**
- `201` `Booking`
- `400` `Дата заезда не может быть в прошлом`; `Слишком много гостей для выбранного количества номеров`; `Промокод не действует для этого отеля`; `Промокод неактивен`; `Промокод ещё не действует`; `Срок действия промокода истёк`
- `401`
- `404` `Категория номера не найдена` (нет категории или soft-deleted); `Промокод не найден`
- `409` `На выбранные даты нет свободных номеров этой категории`; `Лимит использований промокода исчерпан`
- `422` невалидные даты (`check_in >= check_out` — `detail` содержит `Дата заезда должна быть раньше даты выезда`), `guests < 1`, `rooms_count < 1`, `promo_code` длиннее 32, неверные типы

**Пример запроса:**

```json
{
  "room_type_id": 3,
  "check_in": "2027-12-27",
  "check_out": "2027-12-30",
  "guests": 3,
  "rooms_count": 1,
  "promo_code": " newyear10 "
}
```

**Пример ответа `201`:**

```json
{
  "id": 15,
  "code": "STH-7K2M9Q4X",
  "status": "confirmed",
  "hotel": {
    "id": 1,
    "name": "Гранд Аврора Москва",
    "city": "Москва",
    "address": "ул. Тверская, 12",
    "primary_photo": "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&q=80"
  },
  "room_type": {
    "id": 3,
    "name": "Люкс",
    "capacity": 3,
    "beds": "1 кровать king-size и диван"
  },
  "check_in": "2027-12-27",
  "check_out": "2027-12-30",
  "nights": 3,
  "guests": 3,
  "rooms_count": 1,
  "price_per_night": 29000.0,
  "base_subtotal": 72000.0,
  "subtotal": 87000.0,
  "discount_amount": 8700.0,
  "total_price": 78300.0,
  "promo_code": "NEWYEAR10",
  "daily_prices": [
    {
      "date": "2027-12-27",
      "base_price": 24000.0,
      "price_per_night": 29000.0,
      "seasonal_price_id": 1,
      "seasonal_label": "Новогодние праздники"
    },
    {
      "date": "2027-12-28",
      "base_price": 24000.0,
      "price_per_night": 29000.0,
      "seasonal_price_id": 1,
      "seasonal_label": "Новогодние праздники"
    },
    {
      "date": "2027-12-29",
      "base_price": 24000.0,
      "price_per_night": 29000.0,
      "seasonal_price_id": 1,
      "seasonal_label": "Новогодние праздники"
    }
  ],
  "created_at": "2026-12-26T10:35:00Z",
  "cancelled_at": null,
  "review_id": null,
  "can_review": false
}
```

Без сезонных цен и промокода пример новых полей: `base_subtotal = subtotal = total_price`, `discount_amount = 0.0`, `promo_code = null`, `daily_prices` — по ночам с `base_price = price_per_night`, `price_per_night = price_per_night`, `seasonal_price_id = null`, `seasonal_label = null`.

#### `GET /api/v1/bookings`

Требует Bearer. Все брони текущего пользователя (включая отменённые и завершённые), без пагинации. Сортировка `created_at DESC, id DESC`.

**Query-параметры:**

| Параметр | Тип | Обязательно | Описание |
|---|---|---|---|
| `status` | `BookingStatus` | нет | Фильтр по статусу: `confirmed` или `cancelled` |

**Ответы:**
- `200` `Booking[]`
- `401`
- `422` невалидный `status`

#### `GET /api/v1/bookings/{booking_id}`

Требует Bearer. Бронь текущего пользователя.

**Ответы:**
- `200` `Booking`
- `401`
- `404` `Бронирование не найдено` (нет брони или она принадлежит другому пользователю)

#### `POST /api/v1/bookings/{booking_id}/cancel`

Требует Bearer. Отменяет бронь. Доступно владельцу брони (гостю) или владельцу отеля этой брони. Отмена бесплатна и возможна для любой брони в статусе `confirmed` (включая завершённые). Повторный вызов для уже отменённой брони **идемпотентен** и возвращает `200` с тем же `cancelled_at`.

**Ответы:**
- `200` `Booking` (статус `cancelled`, `cancelled_at` заполнен, `can_review=false`; если у подтверждённой брони был промокод, `used_count` промокода в той же транзакции уменьшается на 1, не ниже 0; повторная отмена повторно не уменьшает)
- `401`
- `404` `Бронирование не найдено` (нет брони или нет прав: чужой гость/чужой владелец)
- `422` невалидный `booking_id`

---

### 5.6. Reviews

#### `POST /api/v1/reviews`

Требует Bearer. Создаёт отзыв к своей завершённой подтверждённой брони. Ровно один отзыв на бронь.

**Body (`ReviewCreateRequest`):**

| Поле | Тип | Обязательно | Ограничения |
|---|---|---|---|
| `booking_id` | int | да | ID брони текущего пользователя |
| `rating` | int | да | 1..10 (целое) |
| `comment` | string | да | 3..2000 после trim; короче 3 символов → `422` `Комментарий должен содержать минимум 3 символа` |

**Проверки (в порядке):**
1. Комментарий после trim содержит минимум 3 символа → иначе `422` `Комментарий должен содержать минимум 3 символа`.
2. Бронь существует и принадлежит текущему пользователю → иначе `404` `Бронирование не найдено`.
3. `status == "confirmed"` → иначе `400` `Отзыв можно оставить только после подтверждённого проживания`.
4. `check_out <= сегодня (UTC)` → иначе `400` `Отзыв можно оставить после окончания проживания`.
5. Отзыва на бронь ещё нет → иначе `409` `Вы уже оставили отзыв`.
6. Транзакция: блокировка брони `FOR UPDATE`, вставка отзыва, блокировка отеля `FOR UPDATE`, пересчёт `hotels.reviews_count` и `hotels.rating = ROUND(AVG(reviews.rating), 1)` (0.0 если отзывов нет).

**Ответы:**
- `201` `Review`
- `400` условия 3/4
- `401`
- `404` условие 2
- `409` условие 5
- `422` `rating` вне 1..10 / не целое, комментарий короче 3 или длиннее 2000 символов

**Пример ответа `201`:**

```json
{
  "id": 14,
  "hotel_id": 1,
  "user": { "id": 1, "full_name": "Иван Петров" },
  "rating": 9,
  "comment": "Отличный отель, удобное расположение и внимательный персонал.",
  "created_at": "2026-12-26T11:00:00Z"
}
```

---

### 5.7. Owner (все эндпоинты: Bearer + `role=owner`)

Общие ошибки для всех эндпоинтов раздела: `401` (нет/невалидный токен), `403` `Недостаточно прав` (`guest`). Чужие ресурсы → `404` с соответствующим сообщением.

#### `GET /api/v1/owner/hotels`

Список отелей владельца. Сортировка `created_at DESC, id DESC`.

**Ответ `200`:** `OwnerHotelSummary[]`

Пример элемента:

```json
{
  "id": 1,
  "name": "Гранд Аврора Москва",
  "city": "Москва",
  "country": "Россия",
  "address": "ул. Тверская, 12",
  "stars": 5,
  "rating": 9.3,
  "reviews_count": 3,
  "min_price": 12500.0,
  "primary_photo": "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&q=80",
  "room_types_count": 4,
  "total_units": 17,
  "active_bookings_count": 2,
  "created_at": "2026-12-01T08:00:00Z"
}
```

#### `POST /api/v1/owner/hotels`

Создаёт отель, принадлежащий текущему владельцу.

**Body (`OwnerHotelCreateRequest`):**

| Поле | Тип | Обязательно | Ограничения |
|---|---|---|---|
| `name` | string | да | 1..200 после trim |
| `city` | string | да | 1..120 после trim |
| `country` | string | нет | 1..100, по умолчанию `"Россия"` |
| `address` | string | да | 1..255 после trim |
| `stars` | int | да | 1..5 |
| `description` | string | нет | 0..5000, по умолчанию `""` |
| `amenity_codes` | string[] | нет | Коды удобств; по умолчанию `[]`; дубликаты/пустые схлопываются; неизвестный код → 400 `Неизвестное удобство: <code>` |
| `photos` | `PhotoInput[]` | нет | До 20 фото; по умолчанию `[]` |

`PhotoInput`: `{ "url": string (1..500, http/https), "alt"?: string (≤200, по умолчанию ""), "position"?: int (≥0, по умолчанию индекс элемента) }`.

**Ответы:**
- `201` `HotelDetail` (без дат: `available=true`, `available_units=total_units`, `total_price=null`, `is_favorite` по текущему пользователю)
- `400` неизвестный код удобства (`amenity_codes`)
- `401`, `403`, `422`

#### `GET /api/v1/owner/hotels/{hotel_id}`

Карточка своего отеля. Формат — `HotelDetail` без дат (как в `POST`). Чужой/несуществующий → `404` `Отель не найден`.

**Ответы:** `200` `HotelDetail`; `401`, `403`, `404`.

#### `PATCH /api/v1/owner/hotels/{hotel_id}`

Частичное обновление своего отеля. **Body (`OwnerHotelUpdateRequest`):** все поля `OwnerHotelCreateRequest` (`name`, `city`, `country`, `address`, `stars`, `description`, `amenity_codes`, `photos`), но **все необязательные**, с теми же ограничениями. Переданные скалярные поля заменяются; `amenity_codes` заменяет **весь** набор удобств отеля, `photos` заменяет **весь** список фото (новые ID). Пустое тело `{}` допустимо. `rating`/`reviews_count` не редактируются.

**Ответы:**
- `200` `HotelDetail`
- `400` неизвестный код удобства (`amenity_codes`)
- `401`, `403`, `404` `Отель не найден`, `422`

#### `DELETE /api/v1/owner/hotels/{hotel_id}`

Удаляет свой отель, если по нему **нет ни одной брони** (любого статуса). Каскадно удаляются фото, связи с удобствами и категории номеров.

**Ответы:**
- `204` без тела
- `401`, `403`, `404` `Отель не найден`
- `409` `Нельзя удалить отель, по которому есть бронирования`

#### `POST /api/v1/owner/hotels/{hotel_id}/rooms`

Создаёт категорию номеров в своём отеле. `hotel_id` чужой/несуществующий → `404` `Отель не найден`.

**Body (`RoomTypeCreateRequest`):**

| Поле | Тип | Обязательно | Ограничения |
|---|---|---|---|
| `name` | string | да | 1..120 после trim |
| `description` | string | нет | 0..2000, по умолчанию `""` |
| `capacity` | int | да | 1..20 |
| `beds` | string | да | 1..120 после trim |
| `size_m2` | number | да | >0, ≤1000 (1 знак) |
| `price_per_night` | number | да | ≥0, ≤1 000 000 (2 знака) |
| `total_units` | int | да | 1..1000 |
| `amenities` | string[] | нет | Коды удобств категории; по умолчанию `[]`; дубликаты/пустые схлопываются; неизвестные коды принимаются и создаются в справочнике `amenities` с `name=code`, `icon="Sparkles"` |

**Ответы:**
- `201` `RoomTypeOut` (`available_units = total_units`, `total_price = null`)
- `401`, `403`, `404` `Отель не найден`, `422`

#### `PATCH /api/v1/owner/rooms/{room_type_id}`

Частичное обновление своей категории. Поля — как в `RoomTypeCreateRequest`, все необязательные; `amenities` при передаче заменяет весь набор (неизвестные коды добавляются в справочник, как в `POST`). Пустое тело `{}` допустимо; `null` в необязательных полях игнорируется. Если новый `total_units` меньше текущего и меньше пиковой занятости категории (по всем подтверждённым броням и блокировкам на любые даты), возвращается `409` `Нельзя уменьшить количество номеров: есть активные бронирования или блокировки`; иначе `total_units` обновляется, а доступность ограничивается снизу нулём (`GREATEST(..., 0)`).

**Ответы:**
- `200` `RoomTypeOut` (`available_units = total_units`, `total_price = null`)
- `401`, `403`, `404` `Категория номера не найдена` (нет, soft-deleted или чужой отель), `409` уменьшение `total_units` ниже пиковой занятости, `422`

#### `DELETE /api/v1/owner/rooms/{room_type_id}`

Удаляет свою категорию номеров.

- Если есть **активные брони** (`status='confirmed' AND check_out > сегодня`) → `409` `Нельзя удалить категорию: есть активные бронирования`.
- Если активных нет, но есть любые исторические/отменённые брони → soft-delete (`deleted_at = now()`): категория исчезает из выдачи и карточек, история броней сохраняет ссылку.
- Если броней нет вовсе → физическое удаление (каскадно удаляются связи с удобствами и блокировки).

**Ответы:**
- `204` без тела
- `401`, `403`, `404` `Категория номера не найдена`
- `409` активные брони

#### `POST /api/v1/owner/rooms/{room_type_id}/blocks`

Создаёт блокировку номеров своей категории на диапазон `[start_date, end_date)`. Под блокировкой строки `room_types FOR UPDATE` проверяется доступность.

**Body (`RoomBlockCreateRequest`):**

| Поле | Тип | Обязательно | Ограничения |
|---|---|---|---|
| `start_date` | date | да | `YYYY-MM-DD`; `>= сегодня`; `< end_date` |
| `end_date` | date | да | `YYYY-MM-DD`; exclusive |
| `quantity` | int | да | ≥1; `<= total_units` |
| `note` | string \| null | нет | ≤255; пустая строка → `null` |

**Проверки (в порядке выполнения):**
- категория принадлежит владельцу и не удалена → иначе `404` `Категория номера не найдена`;
- `start_date >= end_date` → `422` (Pydantic-валидатор, `detail` — список с текстом `Дата начала должна быть раньше даты окончания`);
- `start_date < сегодня (UTC)` → `400` `Дата начала блокировки не может быть в прошлом`;
- длительность `(end_date - start_date).days > 366` → `400` `Длительность блокировки не может превышать 366 дней`;
- `quantity > total_units` → `400` `Количество блокируемых номеров превышает общее количество номеров категории`;
- доступность на каждую ночь `[start_date, end_date)` с учётом подтверждённых броней и существующих блокировок: если свободно меньше `quantity` хотя бы в одну ночь → `409` `Недостаточно доступных номеров для блокировки`;
- иначе вставка и `commit`.

**Ответы:**
- `201` `RoomBlock`
- `400` (см. выше)
- `401`, `403`, `404`
- `409` `Недостаточно доступных номеров для блокировки`
- `422` невалидные даты/`quantity`/`note`

**Пример ответа `201`:**

```json
{
  "id": 4,
  "room_type_id": 1,
  "start_date": "2027-01-10",
  "end_date": "2027-01-15",
  "quantity": 2,
  "note": "Ремонт на этаже",
  "created_at": "2026-12-26T12:00:00Z"
}
```

#### `GET /api/v1/owner/rooms/{room_type_id}/blocks`

Список блокировок своей категории.

**Query-параметры:**

| Параметр | Тип | Обязательно | Описание |
|---|---|---|---|
| `from_date` | date | нет (только вместе с `to_date`) | Начало фильтра (inclusive) |
| `to_date` | date | нет (только вместе с `from_date`) | Конец фильтра (exclusive); `from_date < to_date` |

- Если оба параметра не заданы — все блокировки категории.
- Если заданы оба — блокировки, пересекающиеся с `[from_date, to_date)`: `block.start_date < to_date AND block.end_date > from_date`.
- Если задан только один → `422` `Параметры from_date и to_date должны передаваться вместе`; при `from_date >= to_date` → `400` `Дата начала должна быть раньше даты окончания`.
- Сортировка `start_date ASC, id ASC`.

**Ответы:**
- `200` `RoomBlock[]`
- `401`, `403`, `404` `Категория номера не найдена`, `422`

#### `DELETE /api/v1/owner/blocks/{block_id}`

Удаляет свою блокировку (освобождает доступность). Чужая/несуществующая → `404` `Блокировка не найдена`.

**Ответы:** `204` без тела; `401`, `403`, `404`.

#### `GET /api/v1/owner/rooms/{room_type_id}/seasonal-prices`

Список сезонных цен активной категории своего отеля. Сортировка `start_date ASC, id ASC`.

**Ответы:**
- `200` `SeasonalPrice[]`
- `401`, `403`, `404` `Категория номера не найдена` (нет, soft-deleted или чужая), `422` невалидный `room_type_id`

#### `POST /api/v1/owner/rooms/{room_type_id}/seasonal-prices`

Создаёт сезонную цену категории. В транзакции блокируется строка `room_types` (`FOR UPDATE`), проверяется владение и пересечение с существующими периодами этой категории.

**Body:** `SeasonalPriceCreateRequest` (см. §4.18).

**Проверки и поведение:**
- категория существует, активна и принадлежит владельцу → иначе `404` `Категория номера не найдена`;
- `start_date < end_date` → иначе `422` (Pydantic-валидатор, `detail` — список с текстом `Дата начала должна быть раньше даты окончания`);
- `start_date >= сегодня (UTC)` → иначе `400` `Дата начала не может быть в прошлом`;
- пересечение с любым существующим периодом этой категории (`existing.start_date < new_end AND existing.end_date > new_start`) → `409` `Период сезонной цены пересекается с существующим`;
- `label` обрезается по краям; пустая строка → `null`; иначе вставка и `commit`.

**Ответы:**
- `201` `SeasonalPrice`
- `400` `Дата начала не может быть в прошлом`
- `401`, `403`
- `404` `Категория номера не найдена`
- `409` `Период сезонной цены пересекается с существующим`
- `422` невалидные даты/`price_per_night`/`label`

**Пример ответа `201`:**

```json
{
  "id": 6,
  "room_type_id": 3,
  "start_date": "2027-03-01",
  "end_date": "2027-03-10",
  "price_per_night": 26000.0,
  "label": "Весенние каникулы",
  "created_at": "2026-12-26T12:30:00Z",
  "updated_at": "2026-12-26T12:30:00Z"
}
```

#### `PATCH /api/v1/owner/seasonal-prices/{seasonal_price_id}`

Частичное обновление своей сезонной цены. **Body:** `SeasonalPriceUpdateRequest` (§4.18); пустое тело `{}` допустимо. В транзакции блокируются строка `room_types` категории этой сезонной цены (`FOR UPDATE`) и сама запись.

**Проверки и поведение:**
- сезонная цена не найдена или её категория чужая/удалена → `404` `Сезонная цена не найдена`;
- если `start_date` передан и его значение изменилось на дату в прошлом (`< сегодня UTC`) → `400` `Дата начала не может быть в прошлом`; если `start_date` не передан (или передан без изменения) — проверка прошлого не выполняется;
- итоговый диапазон после применения изменений должен удовлетворять `start_date < end_date` → иначе `422` `Дата начала должна быть раньше даты окончания` (`detail` — строка);
- пересечение итогового диапазона с другим периодом той же категории (исключая себя) → `409` `Период сезонной цены пересекается с существующим`;
- `label` обрезается; пустая строка или `null` очищают подпись; иначе обновление и `commit`.

**Ответы:**
- `200` `SeasonalPrice`
- `400` `Дата начала не может быть в прошлом`
- `401`, `403`
- `404` `Сезонная цена не найдена`
- `409` `Период сезонной цены пересекается с существующим`
- `422` невалидные поля/итоговый диапазон

#### `DELETE /api/v1/owner/seasonal-prices/{seasonal_price_id}`

Физически удаляет свою сезонную цену в транзакции с блокировкой строки `room_types` категории (`FOR UPDATE`) и проверкой владения. Существующие брони сохраняют снимок цены (`daily_prices`), изменение справочника их не меняет.

**Ответы:**
- `204` без тела
- `401`, `403`
- `404` `Сезонная цена не найдена` (нет, чужая или её категория удалена)

#### `GET /api/v1/owner/hotels/{hotel_id}/promos`

Список промокодов своего отеля (включая неактивные и истёкшие). Сортировка `created_at DESC, id DESC`. Без пагинации.

**Ответы:**
- `200` `PromoCode[]`
- `401`, `403`, `404` `Отель не найден` (нет или чужой), `422` невалидный `hotel_id`

#### `POST /api/v1/owner/hotels/{hotel_id}/promos`

Создаёт промокод отеля. `code` нормализуется `trim` + `upper`; хранится и возвращается в UPPER.

**Body:** `PromoCodeCreateRequest` (см. §4.20).

**Проверки и поведение:**
- отель существует и принадлежит владельцу → иначе `404` `Отель не найден`;
- `code` после нормализации соответствует `^[A-Z0-9_-]{3,32}$` → иначе `422` `Код должен содержать 3–32 символа: латиница A-Z, цифры, дефис или подчёркивание`;
- `code` уникален глобально среди всех промокодов → иначе `409` `Промокод с таким кодом уже существует`;
- `discount_type=percent`: `0 < discount_value <= 100` → иначе `422` `Скидка в процентах должна быть больше 0 и не превышать 100`;
- `discount_type=fixed`: `0 < discount_value <= 1 000 000` → иначе `422` `Фиксированная скидка должна быть больше 0 и не превышать 1 000 000`;
- `valid_from <= valid_until` → иначе `422` `Дата начала действия не может быть позже даты окончания`;
- `max_uses` — `null` или `>= 1`; `used_count` создаётся равным `0`; `is_active` по умолчанию `true`; вставка и `commit`.

**Ответы:**
- `201` `PromoCode`
- `401`, `403`
- `404` `Отель не найден`
- `409` `Промокод с таким кодом уже существует`
- `422` сообщения валидации промокода выше, невалидные типы/диапазоны

**Пример ответа `201`:**

```json
{
  "id": 4,
  "hotel_id": 2,
  "code": "AUTUMN15",
  "discount_type": "percent",
  "discount_value": 15.0,
  "valid_from": "2027-09-01",
  "valid_until": "2027-11-30",
  "max_uses": 100,
  "used_count": 0,
  "is_active": true,
  "created_at": "2026-12-26T12:40:00Z",
  "updated_at": "2026-12-26T12:40:00Z"
}
```

#### `PATCH /api/v1/owner/promos/{promo_id}`

Частичное обновление своего промокода. **Body:** `PromoCodeUpdateRequest` (§4.20); пустое тело `{}` допустимо. Изменение и удаление промокода не меняют снимки в существующих бронях.

**Проверки и поведение:**
- промокод не найден или принадлежит чужому отелю → `404` `Промокод не найден`;
- к полям применяются нормализация и ограничения из §4.20; проверки `discount_value` и дат выполняются для итоговых значений после применения изменений (те же `422`-сообщения);
- смена `code` на уже занятый другим промокодом → `409` `Промокод с таким кодом уже существует`;
- если итоговый `max_uses` не `null` и меньше текущего `used_count` → `409` `Лимит использований не может быть меньше уже использованного количества`;
- `used_count` не редактируется (поля нет в схеме); `hotel_id` менять нельзя; `max_uses: null` снимает лимит; обновление и `commit`.

**Ответы:**
- `200` `PromoCode`
- `401`, `403`
- `404` `Промокод не найден`
- `409` `Промокод с таким кодом уже существует`; `Лимит использований не может быть меньше уже использованного количества`
- `422` сообщения валидации промокода, невалидные типы/диапазоны

#### `DELETE /api/v1/owner/promos/{promo_id}`

Физически удаляет свой промокод. У существующих броней остаются снимки `promo_code`, `discount_amount`, `subtotal`, `total_price`; в БД `bookings.promo_code_id` обнуляется (`ON DELETE SET NULL`).

**Ответы:**
- `204` без тела
- `401`, `403`
- `404` `Промокод не найден`

#### `GET /api/v1/owner/bookings`

Брони отелей владельца, пагинация. Сортировка `created_at DESC, id DESC`.

**Query-параметры:**

| Параметр | Тип | По умолчанию | Ограничения / описание |
|---|---|---|---|
| `hotel_id` | int | — | Фильтр по своему отелю; если отель не существует или чужой → `404` `Отель не найден` |
| `status` | `BookingStatus` | — | `confirmed` или `cancelled` |
| `page` | int | `1` | ≥1 |
| `page_size` | int | `20` | 1..100 |

**Ответы:**
- `200` `Paginated<OwnerBooking>`
- `401`, `403`, `404` (чужой `hotel_id`), `422`

**Пример элемента `OwnerBooking`:**

```json
{
  "id": 15,
  "code": "STH-7K2M9Q4X",
  "status": "confirmed",
  "hotel_id": 1,
  "room_type_id": 1,
  "hotel": {
    "id": 1,
    "name": "Гранд Аврора Москва",
    "city": "Москва",
    "address": "ул. Тверская, 12",
    "primary_photo": "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&q=80"
  },
  "room_type": {
    "id": 1,
    "name": "Стандарт",
    "capacity": 2,
    "beds": "1 двуспальная кровать"
  },
  "guest": {
    "id": 1,
    "full_name": "Иван Петров",
    "email": "guest@stayhub.ru",
    "phone": "+7 900 123-45-67"
  },
  "check_in": "2026-12-28",
  "check_out": "2026-12-31",
  "nights": 3,
  "guests": 2,
  "rooms_count": 1,
  "price_per_night": 12500.0,
  "base_subtotal": 37500.0,
  "subtotal": 37500.0,
  "discount_amount": 0.0,
  "total_price": 37500.0,
  "promo_code": null,
  "daily_prices": [
    {
      "date": "2026-12-28",
      "base_price": 12500.0,
      "price_per_night": 12500.0,
      "seasonal_price_id": null,
      "seasonal_label": null
    },
    {
      "date": "2026-12-29",
      "base_price": 12500.0,
      "price_per_night": 12500.0,
      "seasonal_price_id": null,
      "seasonal_label": null
    },
    {
      "date": "2026-12-30",
      "base_price": 12500.0,
      "price_per_night": 12500.0,
      "seasonal_price_id": null,
      "seasonal_label": null
    }
  ],
  "created_at": "2026-12-26T10:35:00Z",
  "cancelled_at": null,
  "review_id": null,
  "can_review": false
}
```

`OwnerBooking` содержит те же новые поля расчёта и снимки, что и `Booking` (§4.12).

#### `PATCH /api/v1/owner/bookings/{booking_id}`

Владелец отеля может отменить бронь своего отеля.

**Body (`OwnerBookingUpdateRequest`):**

| Поле | Тип | Обязательно | Ограничения |
|---|---|---|---|
| `status` | string | да | Единственное допустимое значение — `"cancelled"`; любое другое/отсутствие поля → `422` (значение проверяется схемой, но на поведение отмены не влияет) |

**Поведение:** идемпотентное. Если бронь ещё `confirmed` → `status="cancelled"`, `cancelled_at=now()`, и если у брони был промокод (`promo_code_id IS NOT NULL`), строка промокода блокируется `FOR UPDATE` и `used_count = GREATEST(used_count - 1, 0)`; если уже `cancelled` → возвращается `200` с прежним `cancelled_at` (без `409`, `used_count` повторно не уменьшается). Возвращается `OwnerBooking`.

**Ответы:**
- `200` `OwnerBooking`
- `401`, `403`, `404` `Бронирование не найдено` (нет или бронь чужого отеля)
- `422` недопустимый `status` / отсутствует поле

#### `GET /api/v1/owner/stats`

Статистика по отелям текущего владельца.

**Query-параметры:**

| Параметр | Тип | По умолчанию | Ограничения |
|---|---|---|---|
| `period` | int | `30` | Только `30`, `90` или `365`; иначе `422` |

**Формулы:**
- `to_date = сегодня (UTC)`; `from_date = to_date - (period_days - 1)`; период `[from_date, to_date]` включительно.
- «Созданные в периоде» = `bookings.created_at::date BETWEEN from_date AND to_date`.
- `total_revenue` = `SUM(total_price)` броней `confirmed`, созданных в периоде (итоговый `total_price` уже включает сезонные цены и скидку промокода).
- `gross_revenue` = `SUM(subtotal)` броней `confirmed`, созданных в периоде (стоимость по сезонным ценам до скидки).
- `discounts_total` = `SUM(discount_amount)` броней `confirmed`, созданных в периоде (`0.0`, если скидок не было).
- `bookings_with_promo_count` = число броней `confirmed`, созданных в периоде, у которых `promo_code IS NOT NULL` (снимок кода сохраняется даже после удаления промокода).
- `revenue_this_month` = `SUM(total_price)` броней `confirmed`, созданных с первого дня текущего календарного месяца по `сегодня` включительно.
- `bookings_count` = число всех броней, созданных в периоде; `cancelled_bookings_count` = из них `cancelled`.
- `active_bookings_count` = число броней `confirmed` с `check_out > сегодня` (без ограничения периода).
- `revenue_by_day` = по каждому дню `d` из `[from_date..to_date]`: `SUM(total_price)` подтверждённых броней с `created_at::date = d` (0.0 если нет), по возрастанию даты.
- `bookings_by_status` = `[{status:"confirmed",count},{status:"cancelled",count}]` по броням, созданным в периоде (обе записи всегда присутствуют).
- `occupancy_rate` = `ROUND( SUM_по_confirmed_броням(rooms_count × overlap_nights) / NULLIF(total_units_all × period_days, 0) × 100, 1 )`, где `overlap_nights = max(0, min(check_out, to_date + 1 день) - max(check_in, from_date))` в днях; `total_units_all` = сумма `total_units` активных категорий отелей владельца; если знаменатель 0 → `0.0`. Брони учитываются все подтверждённые (не только созданные в периоде), пересекающиеся с периодом.
- `occupancy_by_hotel`: та же формула в разрезе каждого отеля (его активные категории и его подтверждённые брони); `revenue` — сумма итогового `total_price` подтверждённых броней, созданных в периоде; `bookings_count` — все брони отеля, созданные в периоде; сортировка `hotel_id ASC`.
- `average_rating` = среднее арифметическое `reviews.rating` по всем отзывам отелей владельца (1 знак); если отзывов нет — среднее положительных (`> 0`) значений `hotels.rating` по отелям владельца; `0.0` если отелей/отзывов нет.
- `hotels_count` = число отелей владельца; `rooms_count` = сумма `total_units` активных категорий этих отелей.
- `top_rooms`: группировка подтверждённых броней, созданных в периоде, по категории (`room_type_id`): `bookings_count` = число броней, `revenue` = `SUM(total_price)` (итоговая стоимость с сезонными ценами и скидкой), `room_name`/`hotel_name` — текущие названия; сортировка `revenue DESC, bookings_count DESC, room_id ASC`, лимит 5, только `bookings_count > 0`.
- `gross_revenue`, `discounts_total`, `bookings_with_promo_count` учитывают только подтверждённые брони, созданные в периоде; отменённые и подтверждённые вне периода не входят.
- В разрезах `occupancy_rate`, `occupancy_by_hotel` и `top_rooms` учитываются только **активные** категории номеров (`deleted_at IS NULL`): их `total_units` идут в знаменатель загрузки, а брони soft-deleted категорий в эти разрезы не входят (при этом входят в `total_revenue`, `revenue_this_month`, `revenue_by_day`, `bookings_count`, `cancelled_bookings_count`, `bookings_by_status` и `occupancy_by_hotel.revenue/bookings_count`).

**Ответы:**
- `200` `OwnerStats`
- `401`, `403`, `422` недопустимый `period`

**Пример ответа `200` (`period=30`):**

```json
{
  "period_days": 30,
  "from_date": "2026-11-27",
  "to_date": "2026-12-26",
  "total_revenue": 486500.0,
  "gross_revenue": 520300.0,
  "discounts_total": 33800.0,
  "bookings_with_promo_count": 4,
  "revenue_this_month": 312000.0,
  "bookings_count": 14,
  "active_bookings_count": 5,
  "cancelled_bookings_count": 2,
  "occupancy_rate": 37.4,
  "average_rating": 8.9,
  "hotels_count": 4,
  "rooms_count": 47,
  "revenue_by_day": [
    { "date": "2026-11-27", "revenue": 0.0 },
    { "date": "2026-11-28", "revenue": 25000.0 },
    { "date": "2026-12-26", "revenue": 37500.0 }
  ],
  "bookings_by_status": [
    { "status": "confirmed", "count": 12 },
    { "status": "cancelled", "count": 2 }
  ],
  "occupancy_by_hotel": [
    {
      "hotel_id": 1,
      "hotel_name": "Гранд Аврора Москва",
      "occupancy_rate": 52.1,
      "revenue": 185000.0,
      "bookings_count": 4
    }
  ],
  "top_rooms": [
    {
      "room_id": 1,
      "room_name": "Стандарт",
      "hotel_name": "Гранд Аврора Москва",
      "bookings_count": 3,
      "revenue": 112500.0
    }
  ]
}
```

> В `revenue_by_day` пример сокращён; фактически массив содержит `period_days` элементов (по одному на каждый день периода, включая нулевые).

## 6. Доступность и бронирование: точные правила

### 6.1. Формула `available_units`

Для категории `r` и диапазона `[ci, co)` (ночи `d = ci, ci+1, …, co-1`):

```
used_bookings(d) = SUM(b.rooms_count) для b: b.room_type_id = r.id
                  AND b.status = 'confirmed' AND b.check_in <= d < b.check_out
used_blocks(d)   = SUM(bl.quantity) для bl: bl.room_type_id = r.id
                  AND bl.start_date <= d < bl.end_date
free(d)          = GREATEST(r.total_units - used_bookings(d) - used_blocks(d), 0)
available_units(r, [ci, co)) = MIN_{d in [ci, co)} free(d)      // 0, если диапазон пуст
```

- Без дат: `available_units = total_units`.
- Для брони на `rooms_count` номеров нужно `available_units >= rooms_count`.
- Для блокировки `quantity` номеров нужно `available_units >= quantity` (до добавления блокировки).
- `check_out`/`end_date` — **exclusive**: ночь выезда не занимается.
- Пересечение брони с диапазоном эквивалентно `check_in < end AND check_out > start`.

### 6.2. Валидация дат

| Правило | Где | Код / сообщение |
|---|---|---|
| Формат `YYYY-MM-DD` | все даты | 422 |
| `check_in < check_out` | поиск, карточка | 400 `Дата заезда должна быть раньше даты выезда` |
| `check_in < check_out` | `POST /bookings` | 422 (Pydantic-валидатор, `Дата заезда должна быть раньше даты выезда`) |
| `check_in < check_out` | `GET /rooms/{id}/price-quote` | 422 `Дата заезда должна быть раньше даты выезда` (`detail` — строка) |
| `check_in >= сегодня (UTC)` | `POST /bookings`, `GET /rooms/{id}/price-quote` | 400 `Дата заезда не может быть в прошлом` |
| `start_date < end_date` | `POST /owner/rooms/{id}/blocks` | 422 (Pydantic-валидатор, `Дата начала должна быть раньше даты окончания`) |
| `start_date < end_date` | `POST /owner/rooms/{id}/seasonal-prices` | 422 (Pydantic-валидатор, `Дата начала должна быть раньше даты окончания`) |
| итоговый `start_date < end_date` | `PATCH /owner/seasonal-prices/{id}` | 422 `Дата начала должна быть раньше даты окончания` (`detail` — строка) |
| `start_date >= сегодня (UTC)` | `POST /owner/rooms/{id}/blocks` | 400 `Дата начала блокировки не может быть в прошлом` |
| `start_date >= сегодня (UTC)` | `POST /owner/rooms/{id}/seasonal-prices`; `PATCH /owner/seasonal-prices/{id}` (если `start_date` передан и изменён на прошлое) | 400 `Дата начала не может быть в прошлом` |
| длительность блокировки > 366 дней | `POST /owner/rooms/{id}/blocks` | 400 `Длительность блокировки не может превышать 366 дней` |
| `from_date < to_date` | `GET /owner/rooms/{id}/blocks` | 400 `Дата начала должна быть раньше даты окончания` |
| `valid_from <= valid_until` | `POST /owner/hotels/{id}/promos`, `PATCH /owner/promos/{id}` | 422 `Дата начала действия не может быть позже даты окончания` |
| `check_in`/`check_out` только парой | `GET /hotels`, `GET /hotels/{id}` | 400 `Параметры check_in и check_out должны передаваться вместе` |
| `from_date`/`to_date` только парой | `GET /owner/rooms/{id}/blocks` | 422 `Параметры from_date и to_date должны передаваться вместе` |
| `min_price <= max_price` | `GET /hotels` | 400 `Минимальная цена не может быть больше максимальной` |

### 6.3. Отмена и отзывы

- Отмена: `confirmed → cancelled`; повторная отмена **идемпотентна** — `200` с прежним `cancelled_at` (и для `POST /bookings/{id}/cancel`, и для `PATCH /owner/bookings/{id}`). Отменять может владелец брони или владелец отеля этой брони; остальным → 404.
- При отмене подтверждённой брони с `promo_code_id`: в той же транзакции строка промокода блокируется `FOR UPDATE`, `used_count = GREATEST(used_count - 1, 0)`. Повторная отмена уже отменённой брони не уменьшает `used_count` повторно. Если промокод был удалён (`promo_code_id IS NULL`), уменьшать нечего; снимок `promo_code` в брони сохраняется.
- Отзыв: только к своей брони; комментарий 3..2000 символов после trim; `status=confirmed`; `check_out <= сегодня`; один отзыв на бронь (`UNIQUE(booking_id)`); рейтинг 1..10; ошибки: 422 для короткого комментария, 400 для статуса/даты, 409 для повтора, 404 для чужой/несуществующей брони.
- `can_review = (status == "confirmed") AND (check_out <= сегодня) AND (review_id is null)`.
- Рейтинг отеля = `ROUND(AVG(reviews.rating), 1)`, `0.0` при отсутствии отзывов; `reviews_count` = число отзывов.

### 6.4. Сезонные цены, промокоды и расчёт стоимости

**Ночь и сезонная цена.** Для `d ∈ [check_in, check_out)` берётся сезонный период категории с `start_date <= d < end_date`; периоды одной категории не пересекаются, поэтому подходит максимум один. Если период найден: `price_per_night(d) = seasonal.price_per_night`, `seasonal_price_id/seasonal_label` — из периода; иначе `price_per_night(d) = room_types.price_per_night`, `seasonal_* = null`.

**Формулы (все округления `ROUND_HALF_UP` до 2 знаков):**

```
night_price(d) = round(price_per_night(d), 2)
base_subtotal  = round(base_price_per_night * nights * rooms_count, 2)
subtotal       = round(SUM_{d} night_price(d) * rooms_count, 2)
seasonal_adjustment = subtotal - base_subtotal
discount_amount(percent) = round(subtotal * discount_value / 100, 2)
discount_amount(fixed)   = min(round(discount_value, 2), subtotal)
discount_amount          = 0, если промокод не применён
total_price              = max(0, subtotal - discount_amount)
```

`price_per_night` в брони для новых броней = `round(subtotal / (nights * rooms_count), 2)` (средняя цена за ночь до скидки); в `RoomTypeOut.average_price_per_night` — то же для требуемого числа номеров. `daily_prices` содержит по элементу на каждую ночь `d` с полями `date`, `base_price`, `price_per_night`, `seasonal_price_id`, `seasonal_label`; для старых броней без снимка `base_price = price_per_night(брони)`, `price_per_night = price_per_night(брони)`, `seasonal_* = null`.

**Проверка и учёт промокода:**

- Код нормализуется `trim` + `upper`; пустой код в `BookingCreateRequest` → `null`; в `price-quote` пустой query-параметр игнорируется.
- Порядок проверки (одинаков для `POST /bookings` и `GET /rooms/{id}/price-quote`): найден (`404`) → `promo.hotel_id == room_type.hotel_id` (`400`) → `is_active` (`400`) → `valid_from <= сегодня UTC <= valid_until` (`400`: до начала — `Промокод ещё не действует`, после окончания — `Срок действия промокода истёк`) → `max_uses IS NULL OR used_count < max_uses` (`409`).
- `used_count` = число подтверждённых броней с этим промокодом. Создание брони под блокировкой `room_types` и строки промокода `FOR UPDATE` увеличивает `used_count` на 1; отмена подтверждённой брони с промокодом под блокировкой брони и промокода `FOR UPDATE` уменьшает на 1 не ниже 0. `price-quote` `used_count` не меняет. Ошибка любой проверки в `POST /bookings` откатывает транзакцию и бронь не создаётся.
- Снимок брони (`base_subtotal`, `subtotal`, `discount_amount`, `total_price`, `promo_code`, `daily_prices`) неизменен после создания; изменение/удаление сезонных цен и промокодов его не меняет.

## 7. Сводная таблица query-параметров

| Эндпоинт | Параметр | Тип | Default | Ограничения |
|---|---|---|---|---|
| `GET /hotels` | `city` | string | — | Регистронезависимая подстрока |
| | `check_in` | date | — | Вместе с `check_out`, `< check_out` |
| | `check_out` | date | — | Вместе с `check_in` |
| | `guests` | int | 1 | ≥1; учитывается только с датами |
| | `min_price` | number | — | ≥0 |
| | `max_price` | number | — | ≥0, ≥ `min_price` |
| | `min_rating` | number | — | 0..10 |
| | `amenities` | string[] (repeat) | — | AND; коды удобств |
| | `sort` | enum | `popular` | `popular\|price_asc\|price_desc\|rating_desc` |
| | `page` | int | 1 | ≥1 |
| | `page_size` | int | 12 | 1..50 |
| `GET /hotels/{id}` | `check_in` | date | — | Вместе с `check_out`, `< check_out` |
| | `check_out` | date | — | Вместе с `check_in` |
| | `guests` | int | 1 | ≥1; учитывается только с датами |
| `GET /hotels/{id}/reviews` | `page` | int | 1 | ≥1 |
| | `page_size` | int | 5 | 1..50 |
| `GET /rooms/{id}/price-quote` | `check_in` | date | — | Обязателен; ≥ сегодня UTC, < `check_out` |
| | `check_out` | date | — | Обязателен; exclusive, > `check_in` |
| | `rooms_count` | int | 1 | ≥1 |
| | `promo_code` | string | — | ≤32; trim+upper; пустая строка игнорируется |
| `GET /bookings` | `status` | enum | — | `confirmed\|cancelled` |
| `GET /owner/rooms/{id}/blocks` | `from_date` | date | — | Вместе с `to_date` |
| | `to_date` | date | — | Вместе с `from_date`, > `from_date` |
| `GET /owner/bookings` | `hotel_id` | int | — | Только свой отель, иначе 404 |
| | `status` | enum | — | `confirmed\|cancelled` |
| | `page` | int | 1 | ≥1 |
| | `page_size` | int | 20 | 1..100 |
| `GET /owner/stats` | `period` | int | 30 | `30\|90\|365` |

## 8. Сводная таблица эндпоинтов

| Метод | Путь (относительно `/api/v1`) | Auth | Успех | Тело запроса | Тело ответа |
|---|---|---|---|---|---|
| GET | `/api/health` (без v1) | — | 200 | — | `{status}` |
| POST | `/auth/register` | — | 201 | `RegisterRequest` | `AuthResponse` |
| POST | `/auth/login` | — | 200 | `LoginRequest` | `AuthResponse` |
| GET | `/auth/me` | Bearer | 200 | — | `User` |
| PATCH | `/users/me` | Bearer | 200 | `UserUpdateRequest` | `User` |
| GET | `/amenities` | — | 200 | — | `Amenity[]` |
| GET | `/meta/amenities` | — | 200 | — | `Amenity[]` (алиас) |
| GET | `/cities` | — | 200 | — | `City[]` |
| GET | `/meta/cities` | — | 200 | — | `City[]` (алиас) |
| GET | `/hotels` | opt. Bearer | 200 | — | `Paginated<HotelSummary>` |
| GET | `/hotels/{id}` | opt. Bearer | 200 | — | `HotelDetail` |
| GET | `/rooms/{id}/price-quote` | — | 200 | — | `PriceQuote` |
| GET | `/hotels/{id}/reviews` | — | 200 | — | `Paginated<Review>` |
| POST | `/hotels/{id}/favorite` | Bearer | 201/200 | — | `{hotel_id, is_favorite}` |
| DELETE | `/hotels/{id}/favorite` | Bearer | 204 | — | — |
| GET | `/favorites` | Bearer | 200 | — | `HotelSummary[]` |
| GET | `/favorites/ids` | Bearer | 200 | — | `int[]` |
| POST | `/bookings` | Bearer | 201 | `BookingCreateRequest` | `Booking` |
| GET | `/bookings` | Bearer | 200 | — | `Booking[]` |
| GET | `/bookings/{id}` | Bearer | 200 | — | `Booking` |
| POST | `/bookings/{id}/cancel` | Bearer | 200 | — | `Booking` |
| POST | `/reviews` | Bearer | 201 | `ReviewCreateRequest` | `Review` |
| GET | `/owner/hotels` | owner | 200 | — | `OwnerHotelSummary[]` |
| POST | `/owner/hotels` | owner | 201 | `OwnerHotelCreateRequest` | `HotelDetail` |
| GET | `/owner/hotels/{id}` | owner | 200 | — | `HotelDetail` |
| PATCH | `/owner/hotels/{id}` | owner | 200 | `OwnerHotelUpdateRequest` | `HotelDetail` |
| DELETE | `/owner/hotels/{id}` | owner | 204 | — | — |
| POST | `/owner/hotels/{id}/rooms` | owner | 201 | `RoomTypeCreateRequest` | `RoomTypeOut` |
| PATCH | `/owner/rooms/{id}` | owner | 200 | `RoomTypeUpdateRequest` | `RoomTypeOut` |
| DELETE | `/owner/rooms/{id}` | owner | 204 | — | — |
| POST | `/owner/rooms/{id}/blocks` | owner | 201 | `RoomBlockCreateRequest` | `RoomBlock` |
| GET | `/owner/rooms/{id}/blocks` | owner | 200 | — | `RoomBlock[]` |
| DELETE | `/owner/blocks/{id}` | owner | 204 | — | — |
| GET | `/owner/rooms/{id}/seasonal-prices` | owner | 200 | — | `SeasonalPrice[]` |
| POST | `/owner/rooms/{id}/seasonal-prices` | owner | 201 | `SeasonalPriceCreateRequest` | `SeasonalPrice` |
| PATCH | `/owner/seasonal-prices/{id}` | owner | 200 | `SeasonalPriceUpdateRequest` | `SeasonalPrice` |
| DELETE | `/owner/seasonal-prices/{id}` | owner | 204 | — | — |
| GET | `/owner/hotels/{id}/promos` | owner | 200 | — | `PromoCode[]` |
| POST | `/owner/hotels/{id}/promos` | owner | 201 | `PromoCodeCreateRequest` | `PromoCode` |
| PATCH | `/owner/promos/{id}` | owner | 200 | `PromoCodeUpdateRequest` | `PromoCode` |
| DELETE | `/owner/promos/{id}` | owner | 204 | — | — |
| GET | `/owner/bookings` | owner | 200 | — | `Paginated<OwnerBooking>` |
| PATCH | `/owner/bookings/{id}` | owner | 200 | `{status:"cancelled"}` | `OwnerBooking` |
| GET | `/owner/stats` | owner | 200 | — | `OwnerStats` |

## 9. Инварианты контракта (чек-лист для backend и frontend)

1. Все прикладные пути начинаются с `/api/v1`; health — `/api/health`; docs — `/api/docs`, `/api/openapi.json`, `/api/redoc`.
2. Ошибки 400/401/403/404/409 — `{"detail": "..."}`; 422 — стандартный список FastAPI, а для прикладных проверок (промокоды, сезонные цены, отзыв, блокировки, профиль) — `{"detail": "..."}` строка.
3. Чужой ресурс → 404; `guest` на `/owner/*` → 403.
4. Даты — `YYYY-MM-DD`; `datetime` — ISO 8601 UTC `...Z`; деньги — JSON numbers (2 знака); рейтинг отеля — 1 знак; рейтинг отзыва — целое 1..10.
5. `check_out`/`end_date` exclusive; `nights = check_out - check_in`; `check_in >= сегодня` для новых броней; `start_date >= сегодня` для новых блокировок.
6. `available_units` = минимум свободных номеров по ночам диапазона; бронь/блокировка проверяют доступность под `SELECT ... FOR UPDATE` по `room_types`; нехватка → 409.
7. `Booking.can_review` и `review_id` согласованы с правилами отзыва; один отзыв на бронь (409 при повторе).
8. `HotelSummary.min_price`: при датах у доступного отеля — минимум доступной подходящей категории; без дат / при недоступности — базовая минимальная цена. `GET /hotels` с датами возвращает все отели, прошедшие остальные фильтры, с флагом `available`.
9. `RoomTypeOut.amenities` и `HotelSummary.amenity_codes` — массивы **кодов** удобств (не названий).
10. Пагинация — `{items, total, page, page_size, pages}`, `pages = ceil(total/page_size)` (0 при `total=0`).
11. Статусы: бронь создаётся сразу `confirmed`; отмена бесплатна и идемпотентна (повторная отмена → 200 с тем же `cancelled_at`); `cancelled_at` заполняется только при отмене.
12. `GET /favorites` возвращает `HotelSummary[]` (не пагинацию), отсортированные по дате добавления; `GET /favorites/ids` — `int[]` по возрастанию.
13. Владелец не может удалить отель с любыми бронями (409) и категорию с активными бронями (409); удаление категории с историческими бронями — soft-delete.
14. Все списки имеют детерминированную сортировку (см. разделы выше) — frontend и тесты могут на неё опираться.
15. Сезонные цены: `start_date` включительно, `end_date` exclusive; периоды одной категории не пересекаются (409); новая/изменённая `start_date` не может быть в прошлом (400); изменение/удаление сезонной цены не меняет существующие брони. В `RoomTypeOut` `price_per_night` всегда базовая цена, `total_price` при датах — сезонный subtotal, `base_total_price`, `average_price_per_night`, `has_seasonal_prices` согласованы с §4.9; `min_price` отелей при датах — минимум `average_price_per_night` подходящих категорий.
16. Промокоды: `code` хранится в UPPER и уникален глобально; `used_count` = число подтверждённых броней с кодом (только чтение через API); `max_uses` можно уменьшить только до значения `>= used_count` (409). Создание брони с валидным промокодом увеличивает `used_count`, отмена подтверждённой брони с промокодом уменьшает его не ниже 0; ошибка промокода не создаёт бронь. Снимки `promo_code`, `discount_amount`, `subtotal`, `base_subtotal`, `daily_prices` брони неизменны после создания даже при изменении/удалении промокода или сезонных цен.
17. `price-quote` — публичный read-only расчёт (без проверки доступности и без увеличения `used_count`); `POST /bookings` и `price-quote` используют одинаковые порядок проверки промокода и формулы округления `ROUND_HALF_UP` (цена каждой ночи округляется до 2 знаков до суммирования).
18. `OwnerStats` содержит `gross_revenue = SUM(subtotal)`, `discounts_total = SUM(discount_amount)`, `bookings_with_promo_count` по подтверждённым броням периода; все метрики выручки (`total_revenue`, `revenue_this_month`, `revenue_by_day`, `occupancy_by_hotel.revenue`, `top_rooms.revenue`) считаются по итоговому `total_price` (уже с сезонными ценами и скидкой).
