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
- **Обязательный Bearer** на всех остальных непубличных эндпоинтах: `auth/me`, `users/me`, favorite-эндпоинты, favorites, bookings, reviews, все `/owner/*`.
- **Guard роли**: все `/owner/*` требуют `role=owner`. Аутентифицированный `guest` получает **403** `{"detail": "Недостаточно прав"}`.
- **Владение ресурсами**: чужой отель/номер/блок/бронь для владельца или чужая бронь для гостя → **404** (не раскрываем существование ресурса). Исключения: нарушение роли → 403.
- Права отмены брони: владелец брони (гость) **или** владелец отеля, к которому относится бронь.

## 3. Ошибки

### 3.1. Формат

Стандартная ошибка (400/401/403/404/409):

```json
{ "detail": "Человекочитаемое сообщение на русском" }
```

Ошибка валидации 422 — стандартный формат FastAPI (допускается и строка `detail`, но backend использует список):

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

Frontend: для 400–409 показывает `detail` (если строка); для 422 — общее сообщение «Проверьте правильность заполнения полей» (или маппинг по `loc`), для сетевых ошибок — «Не удалось связаться с сервером. Попробуйте ещё раз.».

### 3.2. Коды ответов

| Код | Когда |
|---|---|
| 200 | Успешный GET/PATCH, идемпотентный POST (favorite уже существует) |
| 201 | Создан новый ресурс (register, booking, review, owner hotel/room/block, favorite) |
| 204 | Успешное удаление/снятие из избранного, тело пустое |
| 400 | Бизнес-правило нарушено (гости > вместимость, блок > total_units, отзыв не положен) |
| 401 | Нет токена, невалидный/просроченный токен, неверные email/пароль |
| 403 | Недостаточно прав по роли (`guest` на `/owner/*`) |
| 404 | Ресурс не найден **или** принадлежит другому пользователю/владельцу |
| 409 | Конфликт: дубль email, нет доступных номеров, удаление с бронями, повторная отмена, дубль отзыва |
| 422 | Ошибка валидации Pydantic/query-параметров |

### 3.3. Точные сообщения (рекомендуемые к использованию backend'ом)

| Код | Сообщение `detail` | Где |
|---|---|---|
| 400 | `Количество гостей превышает вместимость выбранных номеров` | `POST /bookings` |
| 400 | `Количество блокируемых номеров превышает общее количество номеров категории` | `POST /owner/rooms/{id}/blocks` |
| 400 | `Отзыв можно оставить только по подтверждённому бронированию` | `POST /reviews` |
| 400 | `Отзыв можно оставить только после завершения проживания` | `POST /reviews` |
| 401 | `Требуется авторизация` | нет/некорректный заголовок `Authorization` |
| 401 | `Недействительный токен` | невалидный JWT / пользователь не найден |
| 401 | `Срок действия токена истёк` | истёкший JWT |
| 401 | `Неверный email или пароль` | `POST /auth/login` |
| 403 | `Недостаточно прав` | `guest` на `/owner/*` |
| 404 | `Отель не найден` | отель не найден/чужой (owner), `GET /favorites`-операции с отелем |
| 404 | `Категория номера не найдена` | бронь/номер/блокировки не найдены/чужие |
| 404 | `Бронирование не найдено` | бронь не найдена/чужая |
| 404 | `Блокировка не найдена` | удаление блока: не найден/чужой |
| 409 | `Пользователь с таким email уже зарегистрирован` | `POST /auth/register` |
| 409 | `Недостаточно свободных номеров на выбранные даты` | `POST /bookings`, `POST /owner/rooms/{id}/blocks` |
| 409 | `Нельзя удалить отель, по которому есть бронирования` | `DELETE /owner/hotels/{id}` |
| 409 | `Нельзя удалить категорию номера с активными бронированиями` | `DELETE /owner/rooms/{id}` |
| 409 | `Бронирование уже отменено` | `POST /bookings/{id}/cancel`, `PATCH /owner/bookings/{id}` |
| 409 | `Отзыв к этому бронированию уже оставлен` | `POST /reviews` |

Сообщения 422 (кастомные валидаторы) — на русском, например:
- `Параметры check_in и check_out должны передаваться вместе`
- `Дата заезда должна быть раньше даты выезда`
- `Дата заезда не может быть в прошлом`
- `Дата начала должна быть раньше даты окончания`
- `Дата начала блокировки не может быть в прошлом`
- `Параметры from_date и to_date должны передаваться вместе`
- `Минимальная цена не может быть больше максимальной`
- `Неизвестный код удобства: <code>`

## 4. Общие схемы

### 4.1. Перечисления (enum)

| Enum | Значения |
|---|---|
| `UserRole` | `guest`, `owner` |
| `BookingStatus` | `confirmed`, `cancelled` |
| `HotelSort` | `popular`, `price_asc`, `price_desc`, `rating_desc` |
| `StatsPeriod` | `30`, `90`, `365` (целое; query `period=30\|90\|365`) |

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
| `rating` | number | нет | Рейтинг 0.0..10.0 (1 знак), `0.0` без отзывов |
| `reviews_count` | int | нет | Число отзывов |
| `min_price` | number | нет | Минимальная цена за ночь, ₽ (2 знака). Без дат / для недоступного отеля — минимальная базовая цена среди активных категорий (`0.0` если категорий нет); при датах для доступного (`available=true`) — минимальная цена доступной категории, подходящей по вместимости (`capacity >= guests`) |
| `primary_photo` | string | **да** | URL первого фото (position asc, id asc) или `null` |
| `amenity_codes` | string[] | нет | Коды удобств отеля (сортировка `code ASC`) |
| `is_favorite` | boolean | нет | В избранном у текущего пользователя (`false` для анонима) |
| `available` | boolean | нет | Доступность. Без дат — `true`. С датами — `true`, только если есть активная категория с `capacity >= guests` и `available_units >= 1` на весь диапазон (см. §6.1), иначе `false` |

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
| `price_per_night` | number | нет | Цена за ночь, ₽ (2 знака) |
| `total_units` | int | нет | Всего номеров категории |
| `amenities` | string[] | нет | Коды удобств категории (по алфавиту) |
| `available_units` | int | нет | Свободных единиц на весь диапазон `[check_in, check_out)`. Без дат = `total_units`. С датами — минимум свободных номеров по ночам диапазона (не зависит от `guests`; при переполнении — `0`) |
| `total_price` | number | **да** | `price_per_night × nights` (за 1 номер) при заданных датах, иначе `null` |

### 4.10. `HotelDetail`

Все поля `HotelSummary` (включая `description` ниже) плюс:

| Поле | Тип | Nullable | Описание |
|---|---|---|---|
| `description` | string | нет | Описание отеля (может быть `""`) |
| `photos` | `Photo[]` | нет | Фото, сортировка `position ASC, id ASC` |
| `amenities` | `Amenity[]` | нет | Удобства отеля, сортировка `code ASC` |
| `room_types` | `RoomTypeOut[]` | нет | Активные категории номеров (`deleted_at IS NULL`), сортировка `price_per_night ASC, id ASC` |

Полный набор полей `HotelDetail`: `id, name, city, country, address, stars, rating, reviews_count, min_price, primary_photo, amenity_codes, is_favorite, available, description, photos, amenities, room_types`.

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
| `code` | string | нет | Код брони: `SH-XXXXXXXX` (8 символов `A-Z0-9`), уникальный. Исключение — seed-брони с детерминированными кодами `SH-SEED-BNNN` (см. `DATA_MODEL.md`) |
| `status` | `BookingStatus` | нет | `confirmed` или `cancelled` |
| `hotel` | `{ id, name, city, address, primary_photo }` | нет | Краткие данные отеля (`primary_photo: string \| null`) |
| `room_type` | `{ id, name, capacity, beds }` | нет | Данные категории номера |
| `check_in` | date | нет | Заезд `YYYY-MM-DD` |
| `check_out` | date | нет | Выезд `YYYY-MM-DD` (exclusive) |
| `nights` | int | нет | Число ночей = `(check_out - check_in).days` |
| `guests` | int | нет | Гостей |
| `rooms_count` | int | нет | Номеров |
| `price_per_night` | number | нет | Цена за номер за ночь на момент брони (2 знака) |
| `total_price` | number | нет | `price_per_night × nights × rooms_count` (2 знака) |
| `created_at` | datetime | нет | Создана (ISO UTC) |
| `cancelled_at` | datetime | **да** | Отменена (ISO UTC) или `null` |
| `review_id` | int | **да** | ID отзыва или `null` |
| `can_review` | boolean | нет | `true` только если `status == "confirmed"` И `check_out <= сегодня (UTC)` И `review_id == null` |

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
| `total_revenue` | number | Сумма `total_price` подтверждённых броней, созданных в периоде |
| `revenue_this_month` | number | Сумма `total_price` подтверждённых броней, созданных с 1-го числа текущего месяца по сегодня включительно |
| `bookings_count` | int | Все брони (любой статус), созданные в периоде |
| `active_bookings_count` | int | Подтверждённые брони с `check_out > сегодня` (не ограничено периодом) |
| `cancelled_bookings_count` | int | Отменённые брони, созданные в периоде |
| `occupancy_rate` | number | Загрузка в процентах `0..100`, 1 знак (формула в §7.4) |
| `average_rating` | number | Среднее `hotels.rating` по отелям владельца, 1 знак; `0.0` если отелей нет |
| `hotels_count` | int | Число отелей владельца |
| `rooms_count` | int | Сумма `total_units` активных категорий номеров всех отелей владельца |
| `revenue_by_day` | `[{ date: string, revenue: number }]` | Каждый день периода `[from_date..to_date]` по возрастанию даты; дни без выручки — `0.0` |
| `bookings_by_status` | `[{ status: "confirmed"\|"cancelled", count: int }]` | Всегда 2 элемента: `confirmed`, затем `cancelled` (брони, созданные в периоде) |
| `occupancy_by_hotel` | `[{ hotel_id, hotel_name, occupancy_rate, revenue, bookings_count }]` | По каждому отелю владельца, сортировка `hotel_id ASC`; `occupancy_rate` — загрузка отеля по той же формуле; `revenue` — подтверждённые, созданные в периоде; `bookings_count` — все брони отеля, созданные в периоде |
| `top_rooms` | `[{ room_id, room_name, hotel_name, bookings_count, revenue }]` | Топ-5 категорий по подтверждённым броням, созданным в периоде: `revenue` = сумма `total_price`, `bookings_count` = число броней; сортировка `revenue DESC, bookings_count DESC, room_id ASC`; только категории с `bookings_count > 0` |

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

Без авторизации. Справочник удобств. Сортировка `code ASC`.

**Ответ `200`:** `Amenity[]`

```json
[
  { "id": 7, "code": "air_conditioning", "name": "Кондиционер", "icon": "Wind" },
  { "id": 11, "code": "airport_shuttle", "name": "Трансфер из аэропорта", "icon": "Plane" },
  { "id": 9, "code": "bar", "name": "Бар", "icon": "Wine" },
  { "id": 2, "code": "breakfast", "name": "Завтрак", "icon": "Coffee" }
]
```

Полный список кодов и названий — в `DATA_MODEL.md` (§6.1).

#### `GET /api/v1/cities`

Без авторизации. Города, в которых есть отели. Сортировка `name ASC`.

**Ответ `200`:** `City[]`

```json
[
  { "name": "Казань", "country": "Россия", "hotels_count": 1 },
  { "name": "Москва", "country": "Россия", "hotels_count": 2 },
  { "name": "Санкт-Петербург", "country": "Россия", "hotels_count": 2 },
  { "name": "Сочи", "country": "Россия", "hotels_count": 1 }
]
```

---

### 5.4. Hotels (публичные)

#### `GET /api/v1/hotels`

Публичный, **необязательный Bearer** (`is_favorite`). Поиск отелей.

**Query-параметры:**

| Параметр | Тип | По умолчанию | Ограничения / семантика |
|---|---|---|---|
| `city` | string | — | Точное совпадение без учёта регистра (`lower(city) = lower(param)`); пустая строка игнорируется |
| `check_in` | date (`YYYY-MM-DD`) | — | Только вместе с `check_out`; `check_in < check_out` |
| `check_out` | date (`YYYY-MM-DD`) | — | Только вместе с `check_in`; exclusive |
| `guests` | int | `1` (при датах) | ≥1; влияет только при заданных датах (иначе игнорируется): категория подходит, если `capacity >= guests` |
| `min_price` | number | — | ≥0; фильтр по итоговому `min_price` отеля |
| `max_price` | number | — | ≥0; `min_price <= max_price` иначе 422 |
| `min_rating` | number | — | 0..10; фильтр `hotels.rating >= min_rating` |
| `amenities` | string[] (повторяющийся параметр) | — | `?amenities=wifi&amenities=pool`; логика **AND**: отель должен иметь все указанные коды; неизвестный код → пустой результат |
| `sort` | `HotelSort` | `popular` | `popular` — `reviews_count DESC, rating DESC, id ASC`; `price_asc` / `price_desc` — по итоговому `min_price`, затем `rating DESC, id ASC`; `rating_desc` — `rating DESC, reviews_count DESC, id ASC` |
| `page` | int | `1` | ≥1 |
| `page_size` | int | `12` | 1..100 |

**Семантика дат и `available`:**

- Если `check_in`/`check_out` **не заданы**: возвращаются все отели, подходящие под остальные фильтры; `available=true`; `min_price` — минимальная базовая цена среди активных категорий; `guests` игнорируется.
- Если даты **заданы**: для каждой категории считается `available_units` на `[check_in, check_out)` (формулы в §6.1). Категория подходит отелю, если `deleted_at IS NULL`, `capacity >= guests`, `available_units >= 1`. Отель считается доступным (`available=true`), если есть хотя бы одна подходящая категория; недоступные отели **не исключаются** из выдачи — они возвращаются с `available=false`. Для доступного отеля `min_price` — минимальная `price_per_night` среди подходящих категорий; для недоступного — базовая минимальная цена среди активных категорий.
- `min_price`/`max_price` применяются к уже вычисленному итоговому `min_price` отеля.
- Сортировка и пагинация применяются после всех фильтров; `total` — число отелей после фильтров.

**Ответы:**
- `200` `Paginated<HotelSummary>`
- `401` передан невалидный/просроченный Bearer
- `422` невалидные даты/числа/enum/пагинация (в т.ч. передан только один из `check_in`/`check_out`, `check_in >= check_out`, `min_price > max_price`)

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
- Возвращаются все активные категории (`deleted_at IS NULL`) независимо от доступности; `available_units` считается по датам (без дат = `total_units`); `total_price = price_per_night × nights` при датах, иначе `null`.
- `available=true`, если без дат; с датами — если есть категория с `capacity >= guests` и `available_units >= 1`.
- `min_price` при датах: минимум `price_per_night` среди подходящих доступных категорий; если таких нет — базовая минимальная цена среди активных категорий.
- `is_favorite` — по текущему пользователю (аноним → `false`).

**Ответы:**
- `200` `HotelDetail`
- `401` невалидный/просроченный Bearer
- `404` `{"detail": "Отель не найден"}`
- `422` невалидные даты/`guests`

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
      "total_price": 37500.0
    }
  ]
}
```

#### `GET /api/v1/hotels/{hotel_id}/reviews`

Публичный. Отзывы об отеле, пагинация. Сортировка `created_at DESC, id DESC`.

**Query-параметры:**

| Параметр | Тип | По умолчанию | Ограничения |
|---|---|---|---|
| `page` | int | `1` | ≥1 |
| `page_size` | int | `10` | 1..100 |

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
  "page_size": 10,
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

**Транзакционная логика:** `SELECT ... FOR UPDATE` по `room_types` → проверка вместимости → расчёт доступности на `[check_in, check_out)` → при `available_units < rooms_count` 409 → вставка брони → commit. Подробно в `ARCHITECTURE.md` §7.

**Расчёт цены:** `nights = (check_out - check_in).days`; `price_per_night` = текущая цена категории; `total_price = round(price_per_night × nights × rooms_count, 2)`.

**Ответы:**
- `201` `Booking`
- `400` `Количество гостей превышает вместимость выбранных номеров`
- `401`
- `404` `Категория номера не найдена` (нет категории или soft-deleted)
- `409` `Недостаточно свободных номеров на выбранные даты`
- `422` невалидные даты (`check_in >= check_out`, `check_in < сегодня`), `guests < 1`, `rooms_count < 1`, неверные типы

**Пример запроса:**

```json
{
  "room_type_id": 1,
  "check_in": "2026-12-28",
  "check_out": "2026-12-31",
  "guests": 2,
  "rooms_count": 1
}
```

**Пример ответа `201`:**

```json
{
  "id": 15,
  "code": "SH-7K2M9Q4X",
  "status": "confirmed",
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
  "check_in": "2026-12-28",
  "check_out": "2026-12-31",
  "nights": 3,
  "guests": 2,
  "rooms_count": 1,
  "price_per_night": 12500.0,
  "total_price": 37500.0,
  "created_at": "2026-12-26T10:35:00Z",
  "cancelled_at": null,
  "review_id": null,
  "can_review": false
}
```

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

Требует Bearer. Отменяет бронь. Доступно владельцу брони (гостю) или владельцу отеля этой брони. Отмена бесплатна и возможна для любой брони в статусе `confirmed` (включая завершённые).

**Ответы:**
- `200` `Booking` (статус `cancelled`, `cancelled_at` заполнен, `can_review=false`)
- `401`
- `404` `Бронирование не найдено` (нет брони или нет прав: чужой гость/чужой владелец)
- `409` `Бронирование уже отменено`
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
| `comment` | string | да | 1..2000 после trim; не может быть пустым/из пробелов |

**Проверки (в порядке):**
1. Бронь существует и принадлежит текущему пользователю → иначе `404` `Бронирование не найдено`.
2. `status == "confirmed"` → иначе `400` `Отзыв можно оставить только по подтверждённому бронированию`.
3. `check_out <= сегодня (UTC)` → иначе `400` `Отзыв можно оставить только после завершения проживания`.
4. Отзыва на бронь ещё нет → иначе `409` `Отзыв к этому бронированию уже оставлен`.
5. Транзакция: блокировка брони `FOR UPDATE`, вставка отзыва, блокировка отеля `FOR UPDATE`, пересчёт `hotels.reviews_count` и `hotels.rating = ROUND(AVG(reviews.rating), 1)` (0.0 если отзывов нет).

**Ответы:**
- `201` `Review`
- `400` условия 2/3
- `401`
- `404` условие 1
- `409` условие 4
- `422` `rating` вне 1..10 / не целое, пустой комментарий, слишком длинный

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
| `amenity_codes` | string[] | нет | Коды удобств; по умолчанию `[]`; дубликаты схлопываются; неизвестный код → 422 `Неизвестный код удобства: <code>` |
| `photos` | `PhotoInput[]` | нет | До 20 фото; по умолчанию `[]` |

`PhotoInput`: `{ "url": string (1..500, http/https), "alt"?: string (≤200, по умолчанию ""), "position"?: int (≥0, по умолчанию индекс элемента) }`.

**Ответы:**
- `201` `HotelDetail` (без дат: `available=true`, `available_units=total_units`, `total_price=null`, `is_favorite` по текущему пользователю)
- `401`, `403`, `422`

#### `GET /api/v1/owner/hotels/{hotel_id}`

Карточка своего отеля. Формат — `HotelDetail` без дат (как в `POST`). Чужой/несуществующий → `404` `Отель не найден`.

**Ответы:** `200` `HotelDetail`; `401`, `403`, `404`.

#### `PATCH /api/v1/owner/hotels/{hotel_id}`

Частичное обновление своего отеля. **Body (`OwnerHotelUpdateRequest`):** все поля `OwnerHotelCreateRequest` (`name`, `city`, `country`, `address`, `stars`, `description`, `amenity_codes`, `photos`), но **все необязательные**, с теми же ограничениями. Переданные скалярные поля заменяются; `amenity_codes` заменяет **весь** набор удобств отеля, `photos` заменяет **весь** список фото (новые ID). Пустое тело `{}` допустимо. `rating`/`reviews_count` не редактируются.

**Ответы:**
- `200` `HotelDetail`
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
| `amenities` | string[] | нет | Коды удобств категории; по умолчанию `[]`; неизвестный код → 422 |

**Ответы:**
- `201` `RoomTypeOut` (`available_units = total_units`, `total_price = null`)
- `401`, `403`, `404` `Отель не найден`, `422`

#### `PATCH /api/v1/owner/rooms/{room_type_id}`

Частичное обновление своей категории. Поля — как в `RoomTypeCreateRequest`, все необязательные; `amenities` при передаче заменяет весь набор. Пустое тело `{}` допустимо. При уменьшении `total_units` существующие брони не аннулируются; доступность ограничивается снизу нулём (`GREATEST(..., 0)`).

**Ответы:**
- `200` `RoomTypeOut` (`available_units = total_units`, `total_price = null`)
- `401`, `403`, `404` `Категория номера не найдена` (нет, soft-deleted или чужой отель), `422`

#### `DELETE /api/v1/owner/rooms/{room_type_id}`

Удаляет свою категорию номеров.

- Если есть **активные брони** (`status='confirmed' AND check_out > сегодня`) → `409` `Нельзя удалить категорию номера с активными бронированиями`.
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

**Проверки:**
- категория принадлежит владельцу и не удалена → иначе `404` `Категория номера не найдена`;
- даты: `start_date < end_date`, `start_date >= сегодня` → иначе `422`;
- `quantity > total_units` → `400` `Количество блокируемых номеров превышает общее количество номеров категории`;
- доступность на каждую ночь `[start_date, end_date)` с учётом подтверждённых броней и существующих блокировок: если свободно меньше `quantity` хотя бы в одну ночь → `409` `Недостаточно свободных номеров на выбранные даты`;
- иначе вставка и `commit`.

**Ответы:**
- `201` `RoomBlock`
- `400` (см. выше)
- `401`, `403`, `404`
- `409` нехватка доступности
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
- Если задан только один → `422` `Параметры from_date и to_date должны передаваться вместе`; при `from_date >= to_date` → `422`.
- Сортировка `start_date ASC, id ASC`.

**Ответы:**
- `200` `RoomBlock[]`
- `401`, `403`, `404` `Категория номера не найдена`, `422`

#### `DELETE /api/v1/owner/blocks/{block_id}`

Удаляет свою блокировку (освобождает доступность). Чужая/несуществующая → `404` `Блокировка не найдена`.

**Ответы:** `204` без тела; `401`, `403`, `404`.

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
  "code": "SH-7K2M9Q4X",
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
  "total_price": 37500.0,
  "created_at": "2026-12-26T10:35:00Z",
  "cancelled_at": null,
  "review_id": null,
  "can_review": false
}
```

#### `PATCH /api/v1/owner/bookings/{booking_id}`

Владелец отеля может отменить бронь своего отеля.

**Body (`OwnerBookingUpdateRequest`):**

| Поле | Тип | Обязательно | Ограничения |
|---|---|---|---|
| `status` | string | да | Единственное допустимое значение — `"cancelled"`; любое другое → `422` |

**Поведение:** если бронь уже `cancelled` → `409` `Бронирование уже отменено`; иначе `status="cancelled"`, `cancelled_at=now()`. Возвращается `OwnerBooking`.

**Ответы:**
- `200` `OwnerBooking`
- `401`, `403`, `404` `Бронирование не найдено` (нет или бронь чужого отеля)
- `409` уже отменена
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
- `total_revenue` = `SUM(total_price)` броней `confirmed`, созданных в периоде.
- `revenue_this_month` = `SUM(total_price)` броней `confirmed`, созданных с первого дня текущего календарного месяца по `сегодня` включительно.
- `bookings_count` = число всех броней, созданных в периоде; `cancelled_bookings_count` = из них `cancelled`.
- `active_bookings_count` = число броней `confirmed` с `check_out > сегодня` (без ограничения периода).
- `revenue_by_day` = по каждому дню `d` из `[from_date..to_date]`: `SUM(total_price)` подтверждённых броней с `created_at::date = d` (0.0 если нет), по возрастанию даты.
- `bookings_by_status` = `[{status:"confirmed",count},{status:"cancelled",count}]` по броням, созданным в периоде (обе записи всегда присутствуют).
- `occupancy_rate` = `ROUND( SUM_по_confirmed_броням(rooms_count × overlap_nights) / NULLIF(total_units_all × period_days, 0) × 100, 1 )`, где `overlap_nights = max(0, min(check_out, to_date + 1 день) - max(check_in, from_date))` в днях; `total_units_all` = сумма `total_units` активных категорий отелей владельца; если знаменатель 0 → `0.0`. Брони учитываются все подтверждённые (не только созданные в периоде), пересекающиеся с периодом.
- `occupancy_by_hotel`: та же формула в разрезе каждого отеля (его активные категории и его подтверждённые брони); `revenue` — подтверждённые, созданные в периоде; `bookings_count` — все брони отеля, созданные в периоде; сортировка `hotel_id ASC`.
- `average_rating` = `ROUND(AVG(hotels.rating), 1)` по всем отелям владельца, `0.0` если отелей нет.
- `hotels_count` = число отелей владельца; `rooms_count` = сумма `total_units` активных категорий этих отелей.
- `top_rooms`: группировка подтверждённых броней, созданных в периоде, по категории (`room_type_id`): `bookings_count` = число броней, `revenue` = `SUM(total_price)`, `room_name`/`hotel_name` — текущие названия; сортировка `revenue DESC, bookings_count DESC, room_id ASC`, лимит 5, только `bookings_count > 0`.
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

| Правило | Где | Код |
|---|---|---|
| Формат `YYYY-MM-DD` | все даты | 422 |
| `check_in < check_out` | поиск, карточка, `POST /bookings` | 422 |
| `check_in >= сегодня (UTC)` | `POST /bookings` | 422 |
| `start_date < end_date`, `start_date >= сегодня` | `POST /owner/rooms/{id}/blocks` | 422 |
| `from_date < to_date` | `GET /owner/rooms/{id}/blocks` | 422 |
| `check_in`/`check_out` только парой | `GET /hotels`, `GET /hotels/{id}` | 422 |
| `from_date`/`to_date` только парой | `GET /owner/rooms/{id}/blocks` | 422 |

### 6.3. Отмена и отзывы

- Отмена: `confirmed → cancelled`; повторная отмена → 409. Отменять может владелец брони или владелец отеля этой брони; остальным → 404.
- Отзыв: только к своей брони; `status=confirmed`; `check_out <= сегодня`; один отзыв на бронь (`UNIQUE(booking_id)`); рейтинг 1..10; комментарий 1..2000.
- `can_review = (status == "confirmed") AND (check_out <= сегодня) AND (review_id is null)`.
- Рейтинг отеля = `ROUND(AVG(reviews.rating), 1)`, `0.0` при отсутствии отзывов; `reviews_count` = число отзывов.

## 7. Сводная таблица query-параметров

| Эндпоинт | Параметр | Тип | Default | Ограничения |
|---|---|---|---|---|
| `GET /hotels` | `city` | string | — | Регистронезависимое точное совпадение |
| | `check_in` | date | — | Вместе с `check_out`, `< check_out` |
| | `check_out` | date | — | Вместе с `check_in` |
| | `guests` | int | 1 | ≥1; учитывается только с датами |
| | `min_price` | number | — | ≥0 |
| | `max_price` | number | — | ≥0, ≥ `min_price` |
| | `min_rating` | number | — | 0..10 |
| | `amenities` | string[] (repeat) | — | AND; коды удобств |
| | `sort` | enum | `popular` | `popular\|price_asc\|price_desc\|rating_desc` |
| | `page` | int | 1 | ≥1 |
| | `page_size` | int | 12 | 1..100 |
| `GET /hotels/{id}` | `check_in` | date | — | Вместе с `check_out`, `< check_out` |
| | `check_out` | date | — | Вместе с `check_in` |
| | `guests` | int | 1 | ≥1; учитывается только с датами |
| `GET /hotels/{id}/reviews` | `page` | int | 1 | ≥1 |
| | `page_size` | int | 10 | 1..100 |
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
| GET | `/cities` | — | 200 | — | `City[]` |
| GET | `/hotels` | opt. Bearer | 200 | — | `Paginated<HotelSummary>` |
| GET | `/hotels/{id}` | opt. Bearer | 200 | — | `HotelDetail` |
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
| GET | `/owner/bookings` | owner | 200 | — | `Paginated<OwnerBooking>` |
| PATCH | `/owner/bookings/{id}` | owner | 200 | `{status:"cancelled"}` | `OwnerBooking` |
| GET | `/owner/stats` | owner | 200 | — | `OwnerStats` |

## 9. Инварианты контракта (чек-лист для backend и frontend)

1. Все прикладные пути начинаются с `/api/v1`; health — `/api/health`; docs — `/api/docs`, `/api/openapi.json`, `/api/redoc`.
2. Ошибки 400/401/403/404/409 — `{"detail": "..."}`; 422 — стандартный список FastAPI.
3. Чужой ресурс → 404; `guest` на `/owner/*` → 403.
4. Даты — `YYYY-MM-DD`; `datetime` — ISO 8601 UTC `...Z`; деньги — JSON numbers (2 знака); рейтинг отеля — 1 знак; рейтинг отзыва — целое 1..10.
5. `check_out`/`end_date` exclusive; `nights = check_out - check_in`; `check_in >= сегодня` для новых броней; `start_date >= сегодня` для новых блокировок.
6. `available_units` = минимум свободных номеров по ночам диапазона; бронь/блокировка проверяют доступность под `SELECT ... FOR UPDATE` по `room_types`; нехватка → 409.
7. `Booking.can_review` и `review_id` согласованы с правилами отзыва; один отзыв на бронь (409 при повторе).
8. `HotelSummary.min_price`: при датах у доступного отеля — минимум доступной подходящей категории; без дат / при недоступности — базовая минимальная цена. `GET /hotels` с датами возвращает все отели, прошедшие остальные фильтры, с флагом `available`.
9. `RoomTypeOut.amenities` и `HotelSummary.amenity_codes` — массивы **кодов** удобств (не названий).
10. Пагинация — `{items, total, page, page_size, pages}`, `pages = ceil(total/page_size)` (0 при `total=0`).
11. Статусы: бронь создаётся сразу `confirmed`; отмена бесплатна; `cancelled_at` заполняется только при отмене.
12. `GET /favorites` возвращает `HotelSummary[]` (не пагинацию), отсортированные по дате добавления; `GET /favorites/ids` — `int[]` по возрастанию.
13. Владелец не может удалить отель с любыми бронями (409) и категорию с активными бронями (409); удаление категории с историческими бронями — soft-delete.
14. Все списки имеют детерминированную сортировку (см. разделы выше) — frontend и тесты могут на неё опираться.
