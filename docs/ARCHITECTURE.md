# Архитектура StayHub

> Статус: **актуальный архитектурный документ** (контракты API — в [API_CONTRACT.md](./API_CONTRACT.md), схема БД — в [DATA_MODEL.md](./DATA_MODEL.md)).
> Связанные документы: [API_CONTRACT.md](./API_CONTRACT.md), [DATA_MODEL.md](./DATA_MODEL.md), [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md).

## 1. Назначение и продукт

**StayHub** — веб-сервис поиска и бронирования отелей (аналог Booking.com) для рынка РФ.

- UI и все пользовательские тексты — **на русском языке**.
- Валюта — **RUB (₽)**, деньги в API передаются как JSON-числа с округлением до 2 знаков.
- Рейтинг отелей и отзывов — по **10-балльной шкале** (отзыв: целое 1..10; рейтинг отеля: среднее, округлённое до 1 знака, `0.0` при отсутствии отзывов).
- Звёздность отеля — целое **1..5**.
- Роли: **`guest`** (гость) и **`owner`** (владелец отелей).
- Оплата имитируется: бронирование сразу создаётся в статусе `confirmed`, отмена бесплатная.
- Владелец задаёт **сезонные цены** на категории номеров (непересекающиеся периоды, снимок цены фиксируется в брони) и **промокоды** отеля (`percent`/`fixed`, срок действия, лимит использований, счётчик подтверждённых применений).
- Владелец видит и изменяет **только свои** отели, категории номеров, сезонные цены, промокоды, блокировки и бронирования. Для чужих ресурсов возвращается **404** (не раскрываем существование ресурса), для нарушения роли — **403**.

## 2. Технологический стек

| Слой | Технологии |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.x (async), asyncpg, Alembic, Pydantic v2, PyJWT (HS256), Argon2-хеширование паролей (`pwdlib[argon2]`), `python-multipart` не используется, pytest, pytest-asyncio, httpx |
| БД | PostgreSQL 16 |
| Frontend | React 18/19, TypeScript, Vite, React Router, TanStack Query, lucide-react, recharts, plain CSS с CSS-переменными (без Tailwind), Vitest + Testing Library + jsdom |
| Инфраструктура | Docker, docker-compose, Nginx (раздача SPA + reverse proxy `/api` → `backend:8000`), Vite dev proxy `/api` → backend |
| Документация API | Swagger UI `/api/docs`, OpenAPI `/api/openapi.json`, Redoc `/api/redoc` |

## 3. Архитектура монорепозитория

```text
stayhub/
├── backend/                     # FastAPI-приложение
│   ├── app/
│   │   ├── config.py            # Settings (pydantic-settings, env)
│   │   ├── db.py                # async engine, session factory, Base
│   │   ├── models.py            # SQLAlchemy 2 ORM-модели (все таблицы)
│   │   ├── schemas.py           # Pydantic v2-схемы запросов/ответов
│   │   ├── deps.py              # get_db, get_current_user, get_current_user_optional, require_owner
│   │   ├── security.py          # хеширование паролей, JWT encode/decode
│   │   ├── main.py              # FastAPI app, CORS, health, docs, include_router
│   │   ├── seed.py              # идемпотентный seed демо-данных
│   │   ├── routers/             # тонкие HTTP-роутеры (валидация + вызов сервисов)
│   │   │   ├── auth.py
│   │   │   ├── users.py
│   │   │   ├── meta.py
│   │   │   ├── hotels.py
│   │   │   ├── favorites.py
│   │   │   ├── bookings.py
│   │   │   ├── reviews.py
│   │   │   ├── owner_hotels.py
│   │   │   ├── pricing.py
│   │   │   └── owner_dashboard.py
│   │   └── services/            # бизнес-логика и транзакции
│   │       ├── auth_service.py
│   │       ├── hotel_service.py
│   │       ├── owner_hotel_service.py
│   │       ├── pricing_service.py
│   │       ├── owner_pricing_service.py
│   │       ├── booking_service.py
│   │       ├── availability_service.py
│   │       ├── review_service.py
│   │       └── stats_service.py
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       ├── 0001_initial.py
│   │       └── 0002_seasonal_prices_promos.py
│   ├── alembic.ini
│   ├── tests/                   # pytest-тесты (по агентам, см. §9)
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── pyproject.toml
│   ├── Dockerfile
│   ├── .dockerignore
│   └── entrypoint.sh            # alembic upgrade head + (SEED_ON_START) seed + uvicorn
├── frontend/                    # React + TS + Vite SPA
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.ts
│   ├── tsconfig.json / tsconfig.app.json / tsconfig.node.json
│   ├── index.html               # inline-скрипт темы (без мигания)
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── nginx.conf               # SPA fallback + proxy /api -> backend:8000
│   └── src/
│       ├── main.tsx
│       ├── App.tsx              # маршрутизация и guard'ы
│       ├── api/client.ts        # fetch-обёртка, baseURL '/api/v1', Bearer, обработка ошибок
│       ├── types/api.ts         # TS-типы, зеркало docs/API_CONTRACT.md
│       ├── lib/                 # утилиты: даты, деньги, рейтинг, склонения, query keys
│       ├── context/             # AuthContext, ThemeContext
│       ├── styles/              # tokens.css, base.css, components.css, layout.css
│       ├── components/
│       │   ├── layout/          # Header, Footer, Layout, MobileNav, ProtectedRoute
│       │   └── ui/              # Button, Input, Select, Badge, Card, Modal, Skeleton, ...
│       ├── features/
│       │   ├── hotels/          # поиск/карточки/отель/избранное (search-агент)
│       │   ├── auth/            # формы входа/регистрации/профиль (account-агент)
│       │   ├── bookings/        # бронирования гостя (account-агент)
│       │   ├── reviews/         # отзывы (account-агент)
│       │   └── owner/           # кабинет владельца (owner-агент)
│       ├── pages/               # страницы-маршруты (см. §3.1)
│       ├── test/                # setup для Vitest (jsdom, matchMedia, fetch mocks)
│       └── vite-env.d.ts
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API_CONTRACT.md
│   ├── DATA_MODEL.md
│   └── DESIGN_SYSTEM.md
├── scripts/                     # вспомогательные скрипты
│   └── smoke.py                 # E2E HTTP smoke-проверка API (stdlib)
├── docker-compose.yml
├── .gitignore
├── .env.example
└── README.md
```

### 3.1. Маршруты frontend

| Путь | Компонент | Доступ |
|---|---|---|
| `/` | `src/pages/HomePage.tsx` | публичный |
| `/search` | `src/pages/SearchPage.tsx` | публичный |
| `/hotels/:id` | `src/pages/HotelPage.tsx` | публичный |
| `/login` | `src/pages/LoginPage.tsx` | публичный (авторизованного редиректит на `next` или `/`) |
| `/register` | `src/pages/RegisterPage.tsx` | публичный (аналогично) |
| `/favorites` | `src/pages/FavoritesPage.tsx` | только авторизованные (`guest` или `owner`) |
| `/account` | `src/pages/AccountPage.tsx` | только авторизованные |
| `/account/bookings` | `src/pages/BookingsPage.tsx` | только авторизованные |
| `/owner` | `src/pages/owner/OwnerDashboardPage.tsx` | только `role=owner` |
| `/owner/hotels` | `src/pages/owner/OwnerHotelsPage.tsx` | только `role=owner` |
| `/owner/hotels/:id` | `src/pages/owner/OwnerHotelEditPage.tsx` | только `role=owner` |
| `/owner/bookings` | `src/pages/owner/OwnerBookingsPage.tsx` | только `role=owner` |
| `*` | `src/pages/NotFoundPage.tsx` | публичный (404) |

Правила guard'ов:

- Неавторизованный пользователь на защищённом маршруте → редирект на `/login?next=<исходный путь>`.
- Авторизованный `guest` на `/owner*` → редирект на `/` (с toast «Доступ только для владельцев отелей»), не на `/login`.
- После логина/регистрации — переход на `next` (только внутренний путь, начинающийся с `/`, не `//`) или `/`.
- Guard'ы реализуются в `App.tsx` / `components/layout/ProtectedRoute.tsx` (зона frontend-фундамента); feature-агенты не редактируют `App.tsx`.

## 4. Схема компонентов и потоков

```text
Браузер
  │  HTTPS/HTTP
  ▼
┌──────────────────────────────┐
│ Nginx (prod) / Vite (dev)    │
│  • статика SPA (React)       │
│  • fallback index.html       │
│  • proxy /api/* -> backend:8000 (БЕЗ переписывания пути) │
└──────────────┬───────────────┘
               │ /api/...
               ▼
┌──────────────────────────────┐        ┌─────────────────────┐
│ FastAPI (uvicorn :8000)      │        │ PostgreSQL 16       │
│  main.py                     │        │  stayhub            │
│   ├─ GET /api/health         │        │  (asyncpg pool)     │
│   ├─ /api/docs|openapi|redoc │        └──────────┬──────────┘
│   └─ /api/v1/*               │                   │
│       routers → services     │───────────────────┘
│       (SQLAlchemy 2 async)   │   SQL + SELECT ... FOR UPDATE
└──────────────────────────────┘
```

### 4.1. Backend-слои

1. **Routers** (`app/routers/*.py`) — только HTTP: разбор query/path/body, зависимости авторизации (`Depends`), вызов сервиса, `status_code` и `response_model`. Бизнес-логики и прямых SQL-запросов в роутерах нет.
2. **Services** (`app/services/*.py`) — бизнес-логика, транзакции, блокировки, конкурентные проверки доступности, пересчёт рейтинга.
3. **Models** (`app/models.py`) — ORM-модели SQLAlchemy 2 (`Mapped[...]`, `mapped_column`), единые для всех.
4. **Schemas** (`app/schemas.py`) — Pydantic v2-схемы запросов/ответов, единые для всех; имена и поля строго по `API_CONTRACT.md`.
5. **Deps** (`app/deps.py`):
   - `get_db` — `AsyncSession` на запрос;
   - `get_current_user` — обязательный Bearer, 401 при отсутствии/невалидности;
   - `get_current_user_optional` — отсутствие заголовка `Authorization` → `None`; присутствие невалидного/просроченного токена → 401;
   - `require_owner` — зависит от `get_current_user`, при `role != "owner"` → 403 `{"detail": "Недостаточно прав"}`.
6. **Main** (`app/main.py`):
   - `FastAPI(title="StayHub API", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url="/api/redoc")`;
   - `GET /api/health` → `{"status": "ok"}` (вне `/api/v1`);
   - все прикладные роутеры подключаются с `prefix="/api/v1"`;
   - CORS для origin'ов из `CORS_ORIGINS` (dev default `http://localhost:5173`, в Docker Compose — `http://localhost:3000,http://localhost:8000`);
   - обработчики исключений: `HTTPException` → `{"detail": "..."}`; `RequestValidationError` → 422 стандартного формата FastAPI.
7. **Seed** (`app/seed.py`) — отдельный модуль, запускается `python -m app.seed` (идемпотентно; подробно в `DATA_MODEL.md`). В контейнере `entrypoint.sh` запускает его после миграций, если `SEED_ON_START` не отключён (`true` по умолчанию в compose; значения `true`/`1`/`yes` включают seed).

### 4.2. Proxy и пути API

- Backend слушает `/api/health`, `/api/docs`, `/api/openapi.json`, `/api/redoc`, `/api/v1/...`.
- **Vite dev proxy** (`vite.config.ts`): `server.proxy['/api'] = { target: process.env.VITE_API_PROXY_TARGET ?? 'http://localhost:8000', changeOrigin: true }` — путь **не переписывается**.
- **Nginx** (`frontend/nginx.conf`): `location /api/ { proxy_pass http://backend:8000; ... }` — без завершающего слэша у `proxy_pass`, путь **не переписывается**; `location / { try_files $uri $uri/ /index.html; }`.
- Frontend всегда использует относительный base URL `/api/v1` (то же origin).

## 5. Основные пользовательские сценарии

### 5.1. Регистрация и вход

1. `POST /api/v1/auth/register` — email нормализуется к нижнему регистру, пароль хешируется Argon2 (`pwdlib[argon2]`), создаётся пользователь с ролью из запроса (`guest` по умолчанию, `owner` разрешён при регистрации). Дубликат email → 409. Ответ 201: JWT + профиль.
2. `POST /api/v1/auth/login` — проверка email/пароля; неверные данные → 401 `{"detail": "Неверный email или пароль"}`.
3. JWT (HS256, `sub` = строковый `user_id`, срок 24 ч) хранится на frontend в `localStorage` (`stayhub_token`), передаётся в `Authorization: Bearer <token>`.
4. `GET /api/v1/auth/me` при загрузке приложения восстанавливает текущего пользователя; при 401 токен очищается.

### 5.2. Поиск отелей (публичный)

1. `GET /api/v1/amenities` и `GET /api/v1/cities` заполняют фильтры.
2. `GET /api/v1/hotels` с фильтрами `city`, `check_in`/`check_out`, `guests`, `min_price`/`max_price`, `min_rating`, `amenities` (AND), сортировкой и пагинацией.
3. При заданных датах backend считает доступность по каждой категории на весь диапазон ночей, сезонную стоимость (`total_price` по сезонным ценам, `base_total_price`, `average_price_per_night`, `has_seasonal_prices`) и возвращает все отели, прошедшие остальные фильтры, с флагом `available` (`true`, если есть категория, где `available_units >= ceil(guests / capacity)` на весь диапазон). Для доступного отеля `min_price` — минимальная `average_price_per_night` среди подходящих категорий (с учётом сезонных цен); для недоступного или без дат — базовая минимальная цена. Фильтры и сортировка по цене используют этот итоговый `min_price`.
4. Если передан Bearer — в каждом `HotelSummary` вычисляется `is_favorite`; без токена — `false`. Невалидный переданный токен → 401.
5. `GET /api/v1/hotels/{id}` — карточка отеля с фото, удобствами, категориями номеров, доступностью, сезонными ценами за выбранные ночи и итогами по категориям.
6. `GET /api/v1/hotels/{id}/reviews` — пагинированные отзывы.
7. `GET /api/v1/rooms/{room_type_id}/price-quote` — публичный предварительный расчёт по ночам (сезонные цены, `daily_prices`, `base_subtotal`, `subtotal`, `seasonal_adjustment`), с необязательным промокодом (`promo`) и итогом `total_price`; доступность номеров не проверяется, `used_count` не увеличивается.

### 5.3. Бронирование

1. Авторизованный гость на карточке отеля выбирает категорию, даты и число номеров; может ввести промокод.
2. `POST /api/v1/bookings`:
   - валидация дат: `check_in < check_out` → 422, `check_in >= сегодня (UTC)` → 400;
   - сервис открывает транзакцию, делает `SELECT ... FOR UPDATE` по строке `room_types` (см. §7), считает доступность на каждую ночь диапазона, при нехватке → 409 `На выбранные даты нет свободных номеров этой категории`, затем проверяет `guests <= capacity * rooms_count` (иначе 400 `Слишком много гостей для выбранного количества номеров`);
   - если передан `promo_code`, под блокировкой строки `promo_codes FOR UPDATE` проверяет промокод в порядке: найден (404) → отель совпадает (400) → `is_active` (400) → `valid_from..valid_until` по сегодня UTC включительно (400) → `max_uses` (409); ошибка откатывает транзакцию и бронь не создаётся; при успехе `used_count += 1`;
   - считает цену по формулам `API_CONTRACT.md` §6.4: `base_subtotal`, `subtotal`, `discount_amount`, `total_price = max(0, subtotal - discount_amount)`, `price_per_night = round(subtotal / (nights * rooms_count), 2)`; сохраняет снимки `promo_code_id`, `promo_code`, `daily_prices` и создаёт `Booking` со статусом `confirmed`, уникальным кодом `STH-XXXXXXXX`; ответ 201 `Booking`. Сезонные цены и промокод в дальнейшем могут меняться/удаляться — снимок брони неизменен.
3. `GET /api/v1/bookings` — список бронирований пользователя (опционально фильтр `status`), отсортирован по `created_at DESC, id DESC`. В ответе `base_subtotal`, `subtotal`, `discount_amount`, `promo_code`, `daily_prices`; для старых броней без снимка `daily_prices` синтезируется по `price_per_night`.
4. `POST /api/v1/bookings/{id}/cancel` — отмена доступна владельцу брони (гостю) или владельцу отеля, которому принадлежит бронь. Статус `cancelled`, `cancelled_at = now()`. Если отменяется подтверждённая бронь с промокодом, в той же транзакции под `FOR UPDATE` промокода `used_count` уменьшается на 1 (не ниже 0). Отмена идемпотентна: повторный вызов возвращает 200 с прежним `cancelled_at` и не уменьшает `used_count` повторно. Чужая бронь → 404.
5. После отмены занятость номеров освобождается: доступность считается только по `status='confirmed'`.

### 5.4. Отзыв

1. `POST /api/v1/reviews` доступен только владельцу брони при условиях: `status='confirmed'`, `check_out <= сегодня (UTC)`, отзыв ещё не создан.
2. Нарушения: комментарий после trim короче 3 символов → 422 (проверяется до поиска брони); бронь не найдена/чужая → 404; не подтверждена или проживание не завершено → 400; отзыв уже есть → 409; рейтинг вне 1..10 / комментарий длиннее 2000 → 422.
3. В той же транзакции пересчитываются `hotels.rating = ROUND(AVG(reviews.rating), 1)` (0.0 без отзывов) и `hotels.reviews_count`.
4. В `Booking.can_review=true` ровно при `status='confirmed' AND check_out <= сегодня AND review_id IS NULL`.

### 5.5. Избранное

- `POST /api/v1/hotels/{id}/favorite` — идемпотентно: 201 при добавлении, 200 если уже в избранном; тело `{"hotel_id": id, "is_favorite": true}`.
- `DELETE /api/v1/hotels/{id}/favorite` — 204 (идемпотентно), 404 если отель не существует.
- `GET /api/v1/favorites` — `HotelSummary[]` (по убыванию даты добавления); `GET /api/v1/favorites/ids` — `int[]`.

### 5.6. Кабинет владельца

1. Регистрация/вход с `role=owner`; все `/api/v1/owner/*` требуют Bearer и `role=owner` (иначе 401/403).
2. Отели: список, создание, просмотр, редактирование (включая замену фото и удобств), удаление. Удаление отеля с любыми бронированиями → 409.
3. Категории номеров: создание/редактирование/удаление в рамках своего отеля. Удаление категории с активными бронями (`confirmed` и `check_out > сегодня`) → 409; при наличии только исторических/отменённых броней выполняется soft-delete (`deleted_at`), чтобы история броней оставалась консистентной.
4. Блокировки дат (`room_blocks`): создание уменьшает доступность на `quantity` в диапазоне `[start_date, end_date)` под той же блокировкой `FOR UPDATE`; удаление освобождает доступность.
5. Сезонные цены (`seasonal_prices`): список/создание/частичное изменение/удаление в рамках своей категории. Создание и изменение проверяют `start_date < end_date`, дату начала не в прошлом (для PATCH — только если `start_date` изменён на прошлое) и отсутствие пересечений периодов одной категории под блокировкой строки `room_types FOR UPDATE`.
6. Промокоды (`promo_codes`): список/создание/частичное изменение/физическое удаление в рамках своего отеля. Код нормализуется `trim+upper` и глобально уникален; тип скидки `percent|fixed`, срок `valid_from..valid_until`, лимит `max_uses`; `used_count` меняется только созданием/отменой подтверждённой брони и через API не редактируется. Удаление промокода не меняет снимки в существующих бронях (`ON DELETE SET NULL` для FK).
7. Бронирования отелей владельца: пагинированный список с фильтрами, идемпотентная отмена через `PATCH /api/v1/owner/bookings/{id} {"status": "cancelled"}` (повторная отмена → 200 с прежним `cancelled_at`; при первой отмене подтверждённой брони с промокодом `used_count` уменьшается на 1).
8. Дашборд: `GET /api/v1/owner/stats?period=30|90|365` — выручка (`total_revenue` по итоговому `total_price`), `gross_revenue` (по `subtotal`), `discounts_total`, `bookings_with_promo_count`, бронирования, загрузка, рейтинг, разрезы по дням/статусам/отелям/топ номеров (формулы в `API_CONTRACT.md`).

### 5.7. Сезонные цены и промокоды в интерфейсе

Составные части UI (без вёрстки; подробнее в `DESIGN_SYSTEM.md`):

- **Панель владельца `/owner/hotels/:id`:** у каждой категории номера — блок «Сезонные цены» (список периодов: даты, цена за ночь, подпись; создание/редактирование/удаление с показом ошибок 400/409/422); на уровне отеля — блок «Промокоды отеля» (список: код, тип и значение скидки, срок действия, `max_uses`/`used_count`, статус активности; создание/редактирование/удаление; `used_count` только для чтения).
- **Карточка отеля `/hotels/:id` и модалка бронирования:** категории показывают базовую цену `price_per_night`, признак `has_seasonal_prices`, при выбранных датах — `total_price`, `base_total_price`, `average_price_per_night`; в модалке — выбор дат/гостей/номеров, поле ввода промокода и кнопка «Применить» (вызывает `GET /rooms/{id}/price-quote`), детализация по дням (`daily_prices`: дата, базовая цена, применённая цена, метка сезонного периода), сводка `base_subtotal`, `subtotal`, `seasonal_adjustment`, скидка/промокод, `discount_amount`, `total_price`; ошибки промокода показываются без создания брони.
- **Карточки брони** (`/account/bookings`, `/owner/bookings`): отображают промокод и `discount_amount`; раскрываемая детализация по дням (`daily_prices`) и итоги `base_subtotal`, `subtotal`, `discount_amount`, `total_price`; для старых броней backend возвращает синтезированные дни.
- **Дашборд владельца `/owner`:** карточки новых метрик `gross_revenue` («Выручка до скидок»), `discounts_total` («Скидки»), `bookings_with_promo_count` («Брони с промокодом»); существующие графики/метрики выручки используют итоговый `total_price`.

## 6. Безопасность

- **Пароли**: хранятся только Argon2-хеши (`password_hash`, `pwdlib[argon2]`), никогда не возвращаются в API. Минимальная длина пароля 8 символов.
- **JWT**: HS256, секрет `JWT_SECRET` из env (не коммитится; `.env.example` содержит placeholder). Payload: `sub` (строка с `user_id`), `role`, `iat`, `exp` (`now + 24h`). При каждом запросе токен проверяется, пользователь загружается из БД по `sub`; роль берётся из БД.
- **Авторизация**:
  - обязательный Bearer на всех приватных эндпоинтах;
  - `require_owner` на `/api/v1/owner/*`: `guest` → 403;
  - проверка владения ресурсом в сервисах: чужой отель/номер/блок/бронь → **404** (не раскрываем существование);
  - отмена брони: только владелец брони или владелец отеля этой брони;
  - отзыв: только к своей брони.
- **Валидация входа**: Pydantic v2 (email, длины, enum, диапазоны, даты). SQL-запросы только через SQLAlchemy с параметрами (без конкатенации пользовательских строк).
- **CORS**: whitelist из `CORS_ORIGINS` (dev default: `http://localhost:5173`; в compose: `http://localhost:3000,http://localhost:8000`), методы `GET/POST/PATCH/DELETE/OPTIONS`, заголовки `Authorization/Content-Type/Accept/Origin`.
- **Секреты**: только env (`DATABASE_URL`, `JWT_SECRET`, `POSTGRES_*`); `.env` в `.gitignore`; в репозитории только `.env.example`.
- **Nginx**: SPA + proxy; заголовки `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`; статика кешируется, `index.html` — no-cache.
- **Ошибки**: 400/401/403/404/409/422, сообщения на русском, без stack trace и SQL-деталей. 409 не раскрывает чужие данные (только факт нехватки доступности/конфликта).
- **Известные ограничения (вне рамок MVP)**: нет refresh-токенов, rate limiting, CAPTCHA, подтверждения email, реальной оплаты, загрузки файлов (фото задаются URL).

## 7. Конкурентные бронирования и доступность

### 7.1. Модель доступности

- `room_types.total_units` — общее число номеров категории.
- Активные брони: `bookings.status = 'confirmed'`; на каждую ночь `d` диапазона `[check_in, check_out)` вычитают `rooms_count`.
- Блокировки: `room_blocks` вычитают `quantity` на каждую ночь `[start_date, end_date)`.
- Пересечение диапазонов: `check_in < end AND check_out > start` (для построчной проверки ночей эквивалентно `check_in <= night < check_out`).
- Свободно на ночь `d`: `GREATEST(total_units - SUM(rooms_count активных броней, покрывающих d) - SUM(quantity блокировок, покрывающих d), 0)`.
- `available_units` категории на диапазон `[ci, co)` = **минимум** свободных номеров по всем ночам `d ∈ {ci, ..., co-1}`. Без дат = `total_units`.
- Бронь на `rooms_count` номеров возможна, только если `available_units >= rooms_count` (подтверждается под блокировкой строки).

Пример SQL расчёта доступности для категории `$3` на диапазоне `[$1, $2)`:

```sql
WITH nights AS (
    SELECT generate_series($1::date, $2::date - 1, interval '1 day')::date AS night
),
calc AS (
    SELECT n.night,
           r.total_units
             - COALESCE((
                 SELECT SUM(b.rooms_count)
                 FROM bookings b
                 WHERE b.room_type_id = r.id
                   AND b.status = 'confirmed'
                   AND b.check_in <= n.night
                   AND b.check_out > n.night
               ), 0)
             - COALESCE((
                 SELECT SUM(bl.quantity)
                 FROM room_blocks bl
                 WHERE bl.room_type_id = r.id
                   AND bl.start_date <= n.night
                   AND bl.end_date > n.night
               ), 0) AS free
    FROM nights n
    CROSS JOIN room_types r
    WHERE r.id = $3
)
SELECT COALESCE(MIN(GREATEST(free, 0)), 0) AS available_units
FROM calc;
```

### 7.2. Защита от двойного бронирования (`SELECT ... FOR UPDATE`)

Уровень изоляции транзакций — **PostgreSQL READ COMMITTED** (по умолчанию).

**Создание брони** (`booking_service`, внутри одной транзакции):

```text
BEGIN;
1. SELECT id, hotel_id, price_per_night, capacity, beds, name,
          total_units, deleted_at
     FROM room_types
    WHERE id = :room_type_id
      FOR UPDATE;                       -- блокируем строку категории ДО расчёта
   -- нет строки или deleted_at IS NOT NULL → ROLLBACK, 404
2. Рассчитать доступность на [check_in, check_out) (SQL выше).
   -- если available_units < rooms_count → ROLLBACK, 409
3. Проверить гостей: guests <= capacity * rooms_count → иначе ROLLBACK, 400.
4. Если передан promo_code (нормализованный trim+upper):
   SELECT * FROM promo_codes WHERE code = :code FOR UPDATE;
   -- нет → ROLLBACK, 404
   -- promo.hotel_id != room_type.hotel_id → ROLLBACK, 400
   -- is_active = false → ROLLBACK, 400
   -- today UTC < valid_from → ROLLBACK, 400 «ещё не действует»
   -- today UTC > valid_until → ROLLBACK, 400 «срок истёк»
   -- max_uses IS NOT NULL AND used_count >= max_uses → ROLLBACK, 409
   -- иначе used_count = used_count + 1 (в этой же транзакции)
5. Рассчитать цену по сезонным ценам и промокоду (API_CONTRACT §6.4),
   сохранить base_subtotal, subtotal, discount_amount, total_price,
   price_per_night (средняя до скидки), promo_code_id, promo_code, daily_prices.
6. INSERT INTO bookings (status='confirmed', ...) ...
7. COMMIT;                               -- блокировки снимаются, used_count зафиксирован
```

**Создание/изменение/удаление сезонной цены** (`owner_hotel_service`, внутри одной транзакции):

```text
BEGIN;
1. SELECT rt.* FROM room_types rt
     JOIN hotels h ON h.id = rt.hotel_id
    WHERE rt.id = :room_type_id
      AND h.owner_id = :owner_id
      AND rt.deleted_at IS NULL
      FOR UPDATE OF rt;                 -- блокируем строку категории
   -- нет строки (для PATCH: сезонная цена не найдена/чужой отель) → ROLLBACK, 404
2. Проверить start_date < end_date (PATCH — для итоговых значений),
   start_date >= сегодня UTC (PATCH — только если start_date передан и изменён на прошлое).
3. SELECT ... FROM seasonal_prices
    WHERE room_type_id = :room_type_id
      AND id <> COALESCE(:seasonal_price_id, 0)
      AND start_date < :new_end
      AND end_date > :new_start
    LIMIT 1;
   -- найдено → ROLLBACK, 409 «Период сезонной цены пересекается с существующим»
4. INSERT/UPDATE/DELETE seasonal_prices; COMMIT.
```

**Создание блокировки** (`owner_hotel_service`, внутри одной транзакции):

```text
BEGIN;
1. SELECT rt.* FROM room_types rt
     JOIN hotels h ON h.id = rt.hotel_id
    WHERE rt.id = :room_type_id AND h.owner_id = :current_user_id
      AND rt.deleted_at IS NULL
      FOR UPDATE OF rt;                 -- блокируем строку категории
   -- нет строки → ROLLBACK, 404
2. Проверить quantity <= total_units → иначе ROLLBACK, 400.
3. Рассчитать доступность на [start_date, end_date) с учётом текущих броней и блокировок.
   -- если available_units < quantity → ROLLBACK, 409
4. INSERT INTO room_blocks (...);
5. COMMIT;
```

**Отмена брони с промокодом** (`booking_service` / `stats_service`):

```text
BEGIN;
1. SELECT * FROM bookings WHERE id = :booking_id ... FOR UPDATE;  -- с проверкой прав
   -- уже cancelled → COMMIT, вернуть 200 с прежним cancelled_at (used_count не трогаем)
2. UPDATE bookings SET status='cancelled', cancelled_at=now();
3. Если promo_code_id IS NOT NULL:
   SELECT * FROM promo_codes WHERE id = :promo_code_id FOR UPDATE;
   -- если строка ещё существует:
   UPDATE promo_codes
      SET used_count = GREATEST(used_count - 1, 0), updated_at = now()
    WHERE id = :promo_code_id;
4. COMMIT.
```

**Почему это гарантирует отсутствие овербукинга и согласованность промокодов:**

- Все транзакции, меняющие занятость одной категории (создание брони, создание блокировки), сначала захватывают **исключительную блокировку строки** `room_types` через `SELECT ... FOR UPDATE`.
- Вторая одновременная транзакция блокируется на этом `SELECT` до завершения первой. После снятия блокировки она выполняет запрос доступности, который при READ COMMITTED видит уже закоммиченные изменения первой транзакции, и получает 409, если мест не хватает.
- Таким образом, две одновременные заявки на последний номер не могут обе пройти проверку: они сериализуются на строке категории.
- Блокировка берётся **до** запроса доступности; без неё обе транзакции увидели бы одинаковое свободное количество и обе вставили бы бронь.
- Транзакция захватывает только одну строку `room_types` — взаимоблокировки между бронированием и блокировкой исключены.
- **Сезонные цены:** владелец при создании/изменении/удалении сезонной цены блокирует строку `room_types FOR UPDATE` и только под этой блокировкой проверяет пересечение периодов (при удалении — владение и существование). Две конкурентные вставки пересекающихся периодов одной категории сериализуются: вторая после коммита первой увидит её период и получит 409. Периоды разных категорий не конфликтуют и не блокируют друг друга.
- **Промокоды при бронировании:** после захвата `room_types` бронирование блокирует строку `promo_codes FOR UPDATE`, проверяет лимит и увеличивает `used_count` в той же транзакции до вставки брони. Две одновременные брони с последним лимитом сериализуются на строке промокода: первая увеличивает `used_count`, вторая видит исчерпанный лимит и получает 409; при откате любой ошибки инкремент откатывается вместе с транзакцией. Порядок захвата — `room_types` → `promo_codes`.
- **Отмена:** блокирует строку брони `FOR UPDATE`, затем (если есть промокод) строку `promo_codes FOR UPDATE` и уменьшает `used_count` на 1 не ниже 0. Повторная отмена идемпотентна и не уменьшает счётчик повторно; отмена и бронирование одной категории/промокода сериализуются без циклических зависимостей (`room_types` → `promo_codes` vs `bookings` → `promo_codes`). Если промокод удалён (`promo_code_id IS NULL`), уменьшение пропускается, снимок `promo_code` в брони сохраняется. Изменение/удаление промокода владельцем также выполняется под блокировкой строки промокода `FOR UPDATE`, чтобы проверка `max_uses >= used_count` и удаление не гонялись с бронированием/отменой.
- **Отмена без промокода** освобождает инвентарь безопасно: если конкурентная бронь считает доступность до коммита отмены, она может консервативно получить 409, но овербукинга не будет.
- **Удаление категории номера**: транзакция блокирует строку `room_types ... FOR UPDATE`, затем проверяет активные брони (`status='confirmed' AND check_out > сегодня`). Это сериализует удаление с созданием новых броней. Если активных броней нет, но есть любые исторические брони — выставляется `deleted_at = now()` (soft-delete), иначе строка удаляется физически (каскадно удаляются её `seasonal_prices`, связи с удобствами и `room_blocks`).
- **Удаление отеля**: транзакция блокирует все строки `room_types` этого отеля (`ORDER BY id FOR UPDATE`), затем проверяет наличие любых броней; если есть → 409. Сериализация с созданием брони не даёт вставить бронь в удаляемый отель; каскадно удаляются и `promo_codes` отеля (в бронях `promo_code_id` обнуляется, снимки сохраняются).
- **Отзыв**: транзакция блокирует бронь (`FOR UPDATE`), проверяет условия, вставляет отзыв (плюс `UNIQUE(booking_id)` в БД), затем блокирует строку отеля `FOR UPDATE` и пересчитывает `rating`/`reviews_count` по всем отзывам. Двойной отзыв невозможен даже при гонке: один запрос получит 409.
- **Избранное**: `INSERT ... ON CONFLICT (user_id, hotel_id) DO NOTHING` — идемпотентность при гонке; 201 если вставлено, 200 если уже было.

## 8. Структура БД и миграции (кратко)

Полная схема — в [DATA_MODEL.md](./DATA_MODEL.md). Основные таблицы:

- `users` — пользователи (роль `guest|owner`);
- `amenities` — справочник удобств (14 стандартных кодов из seed; может дополняться произвольными кодами из удобств категорий);
- `hotels`, `hotel_photos`, `hotel_amenities`;
- `room_types`, `room_type_amenities`, `seasonal_prices` (сезонные цены категорий);
- `bookings` — бронирования (`confirmed|cancelled`, снимки стоимости `base_subtotal`/`subtotal`/`discount_amount`/`daily_prices` и промокода);
- `promo_codes` — промокоды отелей (`percent|fixed`, срок, лимит и `used_count`);
- `reviews` — отзывы (`UNIQUE(booking_id)`, рейтинг 1..10);
- `favorites` — избранное (`PK(user_id, hotel_id)`);
- `room_blocks` — блокировки номеров владельцем.

Миграции — Alembic: `0001_initial` создаёт enum-типы `user_role`, `booking_status`, таблицы, индексы и ограничения; `0002` добавляет enum `promo_discount_type`, таблицы `seasonal_prices`/`promo_codes`, колонки и снимки в `bookings` и заполняет существующие брони (`base_subtotal = subtotal = total_price`, `discount_amount = 0`, `promo_code_id = promo_code = daily_prices = NULL`). `backend/entrypoint.sh` (`set -e`) при старте контейнера выполняет `alembic upgrade head`, затем при включённом `SEED_ON_START` (по умолчанию `true` в compose; `true`/`1`/`yes`) — `python -m app.seed` (ошибки seed не скрываются; seed идемпотентно добавляет сезонные периоды, 3 промокода и согласованную с промокодом бронь `SH-SEED-B028`), затем `exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1`.

## 9. Матрица владения файлами

Матрица отражает распределение файлов между агентами на этапе параллельной разработки (историческая справка). После интеграции все стабы заменены реализацией; для дальнейших изменений действует обычное правило: не ломать контракты и тесты.

### 9.1. Зоны backend

| Агент | Файлы (владелец) | Примечания |
|---|---|---|
| **backend-foundation** | `backend/app/__init__.py`, `backend/app/config.py`, `backend/app/db.py`, `backend/app/models.py`, `backend/app/schemas.py`, `backend/app/deps.py`, `backend/app/security.py`, `backend/app/main.py`, `backend/app/routers/__init__.py`, `backend/app/routers/*.py` (**только начальные СТАБЫ всех роутеров**), `backend/app/services/__init__.py`, `backend/alembic/**`, `backend/alembic.ini`, `backend/app/seed.py`, `backend/requirements.txt`, `backend/requirements-dev.txt`, `backend/requirements*.txt`, `backend/pyproject.toml`, `backend/tests/__init__.py`, `backend/tests/conftest.py`, `backend/tests/test_foundation.py` | После создания стабов право на конкретные файлы роутеров переходит feature-агентам (см. ниже). `models.py`, `schemas.py`, `main.py`, `deps.py`, `security.py`, `db.py`, `config.py`, `conftest.py` — **никогда** не редактируются feature-агентами. |
| **auth-agent** | `backend/app/routers/auth.py`, `backend/app/routers/users.py`, `backend/app/routers/favorites.py`, `backend/app/services/auth_service.py`, `backend/tests/test_auth_profile_favorites.py` | Заменяет стабы `auth`, `users`, `favorites` на реализацию. `favorites.py` обслуживает `POST/DELETE /hotels/{hotel_id}/favorite`, `GET /favorites`, `GET /favorites/ids` (роутер без общего префикса). |
| **hotels-agent** | `backend/app/routers/hotels.py`, `backend/app/routers/meta.py`, `backend/app/routers/owner_hotels.py`, `backend/app/services/hotel_service.py`, `backend/app/services/owner_hotel_service.py`, `backend/tests/test_hotels_owner.py` | Заменяет стабы `hotels`, `meta`, `owner_hotels` на реализацию. |
| **bookings-agent** | `backend/app/routers/bookings.py`, `backend/app/routers/reviews.py`, `backend/app/services/booking_service.py`, `backend/app/services/availability_service.py`, `backend/app/services/review_service.py`, `backend/tests/test_bookings_concurrency_reviews.py` | Заменяет стабы `bookings`, `reviews` на реализацию. |
| **owner-stats-agent** | `backend/app/routers/owner_dashboard.py`, `backend/app/services/stats_service.py`, `backend/tests/test_owner_dashboard.py` | Заменяет стаб `owner_dashboard` на реализацию. |

Правила для backend-агентов:

- Роутеры подключаются в `main.py` с префиксом `/api/v1`; каждый роутер объявляет пути **без** префикса `/api/v1` (например, `router = APIRouter(prefix="/auth", tags=["auth"])`, путь `/register`).
- Feature-агенты **не редактируют** `models.py`, `schemas.py`, `main.py`, `deps.py`, `security.py`, `db.py`, `config.py`, `conftest.py`, `routers/__init__.py`, `services/__init__.py`.
- Если агенту не хватает поля/схемы/зависимости — он использует существующие контракты из `docs/API_CONTRACT.md` и `docs/DATA_MODEL.md`; при реальной нехватке фиксирует это в `result.contractsSummary` (и в идеале заранее согласует через главного агента). Контракт спроектирован полным, чтобы этого не требовалось.
- Сервисы разных агентов могут импортировать друг друга только через публичные функции/классы. `backend/app/services/availability_service.py` принадлежит **bookings-agent** и используется `booking_service`; **hotels-agent** для создания блокировок реализует расчёт доступности в `owner_hotel_service.py` по той же формуле из §7.1 (дублирование формулы допустимо; источник истины — этот документ). Такой контракт позволяет обоим агентам работать параллельно без ожидания чужого сервиса.
- Файл `backend/app/services/availability_service.py` создаётся bookings-agent; до его появления остальные агенты не импортируют его.
- Тесты каждого агента используют общие фикстуры из `tests/conftest.py` (engine/session/app/client, фабрики пользователей и очистка БД). Изменение `conftest.py` — только backend-foundation.

### 9.2. Зоны frontend

| Агент | Файлы (владелец) | Примечания |
|---|---|---|
| **frontend-foundation** | `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/tsconfig.app.json`, `frontend/tsconfig.node.json`, `frontend/index.html`, `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/vite-env.d.ts`, `frontend/src/styles/**`, `frontend/src/types/api.ts`, `frontend/src/lib/**`, `frontend/src/context/**`, `frontend/src/components/layout/**`, `frontend/src/components/ui/**`, `frontend/src/test/**`, `frontend/src/api/client.ts`, `frontend/src/pages/*.tsx` (**только заглушки-страницы верхнего уровня**), `frontend/src/pages/owner/*.tsx` (**только заглушки владельца**) | После создания заглушек право на конкретные страницы переходит feature-агентам. `NotFoundPage.tsx` остаётся у frontend-foundation. |
| **search-agent** | `frontend/src/features/hotels/**`, `frontend/src/pages/HomePage.tsx`, `frontend/src/pages/SearchPage.tsx`, `frontend/src/pages/HotelPage.tsx`, `frontend/src/pages/FavoritesPage.tsx`, тесты этих страниц (`frontend/src/pages/{HomePage,SearchPage,HotelPage,FavoritesPage}.test.tsx`) | Заменяет заглушки страниц на реализацию; тесты фич — в `src/features/hotels/**`. |
| **account-agent** | `frontend/src/features/auth/**`, `frontend/src/features/bookings/**`, `frontend/src/features/reviews/**`, `frontend/src/pages/LoginPage.tsx`, `frontend/src/pages/RegisterPage.tsx`, `frontend/src/pages/AccountPage.tsx`, `frontend/src/pages/BookingsPage.tsx`, тесты этих страниц (`frontend/src/pages/{LoginPage,RegisterPage,AccountPage,BookingsPage}.test.tsx`) | Формы, профиль, «Мои бронирования», модалка/форма отзыва. |
| **owner-agent** | `frontend/src/features/owner/**`, `frontend/src/pages/owner/**` (включая `OwnerDashboardPage.tsx`, `OwnerHotelsPage.tsx`, `OwnerHotelEditPage.tsx`, `OwnerBookingsPage.tsx` и их тесты) | Дашборд с recharts, CRUD отелей/номеров/блокировок, бронирования владельца. |

Правила для frontend-агентов:

- Feature-агенты **не редактируют** `package.json`, `vite.config.ts`, `tsconfig*`, `index.html`, `src/main.tsx`, `src/App.tsx`, `src/types/api.ts`, `src/api/client.ts`, `src/lib/**`, `src/context/**`, `src/components/layout/**`, `src/components/ui/**`, `src/test/**`, `src/styles/**`.
- Страницы-заглушки уже подключены в `App.tsx`; feature-агент реализует компонент с тем же именем и default-экспортом в том же файле, не меняя маршрутизацию.
- Если не хватает UI-компонента — агент создаёт его внутри своей `features/**` зоне (например, `features/hotels/components/HotelCard.tsx`); общие компоненты `components/ui/**` меняет только frontend-foundation (запрос через главного агента / `contractsSummary`).
- Типы API — только из `src/types/api.ts`; сетевые вызовы — через `src/api/client.ts` (или хук/функции в `src/lib/`), не создавая свой `fetch` с другим base URL. Допустимо использовать `apiClient.get/post/patch/delete` из `src/api/client.ts`.
- Стили — plain CSS с CSS-переменными из `src/styles/tokens.css`; без Tailwind и сторонних CSS-фреймворков. Новые CSS-файлы фич импортируются внутри файлов фич.

### 9.3. Зона интеграции

| Агент | Файлы (владелец) |
|---|---|
| **integration-agent** (и архитектурная задача №1) | `docker-compose.yml`, `backend/Dockerfile`, `backend/entrypoint.sh`, `frontend/Dockerfile`, `frontend/nginx.conf`, `.dockerignore`, `.gitignore`, `.env.example`, `README.md`, `docs/**`, `scripts/**` |

### 9.4. Сводные правила владения

1. **Один файл — один владелец.** Если файл не указан ни в одной зоне — его изменение запрещено; вопрос адресуется главному агенту.
2. **Immutable-файлы backend**: `models.py`, `schemas.py`, `main.py`, `deps.py`, `security.py`, `db.py`, `config.py`, `tests/conftest.py`, `routers/__init__.py`, `services/__init__.py` — принадлежат только backend-foundation. Feature-агенты читают их и используют.
3. **Immutable-файлы frontend**: `package.json`, `vite.config.ts`, `tsconfig*`, `index.html`, `src/main.tsx`, `src/App.tsx`, `src/types/api.ts`, `src/api/client.ts`, `src/lib/**`, `src/context/**`, `src/components/**`, `src/styles/**`, `src/test/**` — принадлежат только frontend-foundation.
4. **Стабы роутеров**: на старте backend-foundation создавал все `backend/app/routers/*.py` как заглушки (роутер + пути + коды ответов/`response_model` + `501`), чтобы `main.py` и OpenAPI собирались сразу. На текущий момент 501-стабов не осталось — все роутеры реализованы.
5. **Стабы страниц**: frontend-foundation создаёт все страницы как минимальные заглушки, чтобы приложение собиралось и маршруты работали. Затем право переходит агентам из таблицы 9.2.
6. **Интеграция** (`docker-compose.yml`, Dockerfile'ы, nginx, `.env.example`, `README.md`) не редактируется feature-агентами. Если для запуска нужна новая переменная окружения — она уже перечислена в §10 или согласуется через главного агента.
7. **Контракты** (`docs/API_CONTRACT.md`, `docs/DATA_MODEL.md`) — источник истины. Изменения в них вносятся только через главного агента/пересмотр задачи; агенты адаптируют код под контракт.
8. **Коммиты и ветки**: каждый агент работает в своей ветке, коммитит только свои файлы, не делает force-push и не создаёт MR.

## 10. Конфигурация окружения

| Переменная | Назначение | Пример/значение по умолчанию |
|---|---|---|
| `DATABASE_URL` | async DSN SQLAlchemy | `postgresql+asyncpg://stayhub:stayhub@db:5432/stayhub` |
| `JWT_SECRET` | секрет подписи JWT (HS256) | dev-дефолт в `config.py`/compose; обязателен к замене в production |
| `JWT_ALGORITHM` | алгоритм JWT | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | срок жизни токена | `1440` (24 часа) |
| `CORS_ORIGINS` | разрешённые origin'ы через запятую | dev default `http://localhost:5173`; compose `http://localhost:3000,http://localhost:8000` |
| `ENVIRONMENT` | окружение (`config.py`) | `development` |
| `APP_ENV` | опциональный алиас/переопределение окружения; в compose — `production` | `APP_ENV` или `ENVIRONMENT` |
| `SEED_ON_START` | запускать seed при старте контейнера | `config.py`: `false`; compose/entrypoint: `true` |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | параметры контейнера PostgreSQL | `stayhub` / `stayhub` / `stayhub` |
| `POSTGRES_PORT`, `BACKEND_PORT`, `FRONTEND_PORT` | публикуемые порты compose | `5432` / `8000` / `3000` |
| `VITE_API_PROXY_TARGET` | цель Vite dev proxy (frontend) | `http://localhost:8000` |

Секреты в репозиторий не коммитятся; `.env` создаётся из `.env.example`.

## 11. Тестирование и качество

### Backend

- `pytest`, `pytest-asyncio` (asyncio_mode=auto), `httpx.AsyncClient(transport=ASGITransport(app=app))`.
- Тестовая БД: по умолчанию временный SQLite-файл на каждый тест (`aiosqlite`), при явном `TEST_DATABASE_URL` — PostgreSQL (тест конкурентности `SELECT ... FOR UPDATE` выполняется только на PostgreSQL и пропускается на SQLite).
- `tests/conftest.py` предоставляет: `app`, `client`, `db_session`, фабрики пользователей/отелей/номеров, заголовки авторизации.
- Обязательные проверки:
  - foundation: health, docs, OpenAPI содержит все пути, 404/401 формат;
  - auth: регистрация (в т.ч. дубль 409, role=owner), вход, me, PATCH профиля, избранное 201/200/204/ids;
  - hotels: фильтры, AND по удобствам, сортировки, пагинация, доступность по датам/гостям, ownership в owner-роутерах, 409 при удалении, сезонные цены (`total_price`/`base_total_price`/`average_price_per_night`/`has_seasonal_prices`, `min_price` и сортировка с датами), CRUD сезонных цен (пересечения/прошлое/чужие) и промокодов (уникальность кода, валидация скидок/сроков, `used_count`);
  - bookings: создание/цены/даты, сезонный расчёт и снимки `daily_prices`/`base_subtotal`/`subtotal`/`discount_amount`, применение промокодов и все порядки ошибок, `used_count` при создании/отмене/повторе отмены, публичный `price-quote` без инкремента, отмена (гость и владелец), 404 для чужих, отзывы (условия, дубль 409, пересчёт рейтинга), **конкурентный тест**: два параллельных `POST /bookings` на последний номер через `asyncio.gather` на двух независимых сессиях → ровно один 201, второй 409; аналогично блокировка + бронь; конкурентное применение промокода с `max_uses=1` → один 201, второй 409; конкурентная вставка пересекающихся сезонных периодов → один 201, второй 409; миграция 0002 на существующих бронях;
  - owner dashboard: формулы статистики (включая `gross_revenue`/`discounts_total`/`bookings_with_promo_count` и итоговый `total_price`), period, доступ только владельцу, изоляция чужих данных.
- Линтер/форматтер: `ruff` (настройки в `pyproject.toml`), типизация — по возможности.

### Frontend

- Vitest + Testing Library + jsdom; `src/test/setup.ts` (матчи jest-dom, polyfill `matchMedia`, `ResizeObserver` для recharts).
- Тесты: рендер страниц, формы (валидация, ошибки API), маршрутные guard'ы, переключение темы, карточки/фильтры/пагинация, бронирование и отзыв, сезонные цены/промокоды (ввод промокода, детализация по дням, скидка, панели владельца, новые метрики дашборда), owner-формы и графики (моки API через `vi.mock` или MSW-подобные моки `src/api/client.ts`).
- `npm run build` (tsc + vite build) и `npm test` (`vitest run`) должны проходить.

### E2E smoke

- `scripts/smoke.py` — HTTP-проверка живого стенда (stdlib, без внешних зависимостей): health/docs, регистрация/вход, каталог/фильтры, карточка отеля с датами, избранное, бронирование/отмена, отзыв, owner-эндпоинты и статистика, сезонные цены, промокоды `percent`/`fixed`, публичный `price-quote`, бронь со снимком и `used_count`, неизменность снимка после изменения/удаления сезонной цены и промокода, новые метрики `gross_revenue`/`discounts_total`/`bookings_with_promo_count`. Запуск: `python scripts/smoke.py --base-url http://localhost:8000` (в Docker можно `--base-url http://localhost:3000`, чтобы проверить и nginx-проксирование `/api`).

## 12. Границы MVP

В рамках MVP реализуются все эндпоинты из `API_CONTRACT.md`, seed-данные (включая сезонные цены и промокоды), SPA-маршруты из §3.1, Docker-запуск. Вне рамок: реальные платежи, email/SMS-уведомления, загрузка изображений, смена/восстановление пароля, удаление аккаунта, мультиязычность, отзывы владельца на отзывы, налоги/комиссии.
