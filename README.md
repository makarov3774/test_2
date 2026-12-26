# StayHub

**StayHub** — веб-сервис поиска и бронирования отелей (аналог Booking.com) для рынка РФ: каталог отелей с фильтрами и отзывами, бронирование номеров, избранное, личный кабинет гостя и кабинет владельца отеля со статистикой.

- UI и все пользовательские тексты — на русском языке.
- Валюта — RUB (₽), рейтинг отелей и отзывов — по 10-балльной шкале, звёздность отеля — 1–5.
- Роли: `guest` (гость) и `owner` (владелец отелей).
- Бронирование создаётся сразу подтверждённым (оплата имитируется), отмена бесплатная.
- Защита от двойного бронирования — транзакции с `SELECT ... FOR UPDATE` по строке категории номера (PostgreSQL).

## Содержание

- [Возможности](#возможности)
- [Стек](#стек)
- [Архитектура и структура](#архитектура-и-структура)
- [Быстрый старт (Docker Compose)](#быстрый-старт-docker-compose)
- [Демо-аккаунты и данные seed](#демо-аккаунты-и-данные-seed)
- [Переменные окружения](#переменные-окружения)
- [Локальная разработка без Docker](#локальная-разработка-без-docker)
- [Тесты и проверки](#тесты-и-проверки)
- [Обзор API](#обзор-api)
- [Документация](#документация)
- [Ограничения и troubleshooting](#ограничения-и-troubleshooting)

## Возможности

**Гость**
- регистрация/вход, JWT-авторизация, редактирование профиля;
- поиск отелей: город (регистронезависимая подстрока), даты, число гостей, диапазон цен, рейтинг, удобства (AND), сортировки (`popular`, `price_asc`, `price_desc`, `rating_desc`), пагинация;
- карточка отеля: фото, удобства, категории номеров, расчёт доступности и итоговой цены на даты с учётом сезонных цен (`has_seasonal_prices`, `total_price`, `base_total_price`, `average_price_per_night`, `min_price`);
- публичный предварительный расчёт `price-quote` по датам и промокоду (без проверки доступности и без увеличения счётчика использований);
- бронирование номера с сезонными ценами и промокодом (`percent`/`fixed`): в брони сохраняется снимок расчёта (`base_subtotal`, `subtotal`, `discount_amount`, `promo_code`, `daily_prices`, `total_price`), неизменный после изменения/удаления сезонных цен и промокодов;
- список своих броней, бесплатная идемпотентная отмена (с возвратом `used_count` промокода);
- отзыв о завершённом проживании (1–10, комментарий 3–2000 символов), пересчёт рейтинга отеля;
- избранное.

**Владелец отеля**
- CRUD своих отелей (фото, удобства), категорий номеров и блокировок дат;
- управление сезонными ценами категорий (непересекающиеся периоды `[start_date, end_date)`, `PATCH`/`DELETE`) и промокодами отеля (`percent`/`fixed`, срок действия, `max_uses`, активация; код нормализуется `trim + UPPER`);
- список и отмена броней своих отелей, защита от уменьшения/удаления категории с активными бронями;
- дашборд со статистикой за 30/90/365 дней: итоговая выручка (`total_revenue`), выручка до скидок (`gross_revenue`), скидки (`discounts_total`), число броней с промокодом (`bookings_with_promo_count`), бронирования, загрузка, средний рейтинг, разрезы по дням, статусам, отелям и топ категорий.

**Качество и инфраструктура**
- строгие контракты API/БД, тесты backend (pytest) и frontend (Vitest), сборка `tsc + vite`;
- Docker Compose: PostgreSQL 16 + backend (FastAPI/uvicorn) + frontend (Nginx со SPA fallback и прокси `/api`);
- идемпотентные миграции и seed демо-данных при старте контейнера;
- HTTP smoke-скрипт `scripts/smoke.py`.

## Стек

| Часть | Технологии |
|---|---|
| `backend/` | Python 3.12, FastAPI, SQLAlchemy 2 async, asyncpg (+ aiosqlite для тестов/локального запуска), Alembic, Pydantic v2, PyJWT (HS256), `pwdlib[argon2]` (Argon2), pytest/pytest-asyncio/httpx |
| `frontend/` | React 18, TypeScript, Vite, React Router, TanStack Query, lucide-react, recharts, plain CSS (CSS-переменные), Vitest + Testing Library + jsdom |
| Инфраструктура | Docker Compose, PostgreSQL 16, Nginx 1.27 (SPA + прокси `/api` → `backend:8000`), Vite dev proxy |

## Архитектура и структура

```text
stayhub/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI app, CORS, /api/health, docs, роутеры
│   │   ├── config.py        # настройки из env (pydantic-settings)
│   │   ├── db.py            # async engine/session
│   │   ├── models.py        # ORM-модели
│   │   ├── schemas.py       # Pydantic-схемы
│   │   ├── deps.py          # get_db, auth-зависимости, require_owner
│   │   ├── security.py      # Argon2, JWT
│   │   ├── seed.py          # идемпотентный seed демо-данных
│   │   ├── routers/         # тонкие HTTP-роутеры
│   │   └── services/        # бизнес-логика, транзакции, доступность
│   ├── alembic/             # миграции (0001_initial, 0002_seasonal_prices_promos)
│   ├── tests/               # pytest-тесты
│   ├── Dockerfile
│   ├── entrypoint.sh        # alembic upgrade head → seed (SEED_ON_START) → uvicorn
│   └── requirements*.txt
├── frontend/
│   ├── src/                 # pages, features, components, api, lib, context, styles
│   ├── Dockerfile           # multi-stage: node:22 build → nginx:1.27
│   ├── nginx.conf           # SPA fallback, gzip, security-заголовки, proxy /api
│   └── package.json
├── docs/                    # контракты и гайды (см. ниже)
├── scripts/smoke.py         # E2E HTTP smoke-проверка
├── docker-compose.yml       # db + backend + frontend
├── .env.example             # пример переменных окружения
└── README.md
```

Схема компонентов в Docker Compose:

```text
браузер → http://localhost:3000 (frontend/nginx:80)
            ├── статика React SPA (try_files → /index.html)
            └── /api/* → http://backend:8000 (FastAPI)
                              └── PostgreSQL db:5432 (asyncpg)
```

## Быстрый старт (Docker Compose)

Требуется Docker с плагином Compose (Docker Desktop / Docker Engine + `docker compose`).

```bash
# 1. (необязательно) создать .env из примера и поменять JWT_SECRET/пароли
cp .env.example .env

# 2. Собрать и запустить все сервисы в фоне
docker compose up --build -d

# 3. Дождаться healthy-статуса backend (и frontend)
docker compose ps

# 4. Открыть приложение
# UI:          http://localhost:3000
# Swagger:     http://localhost:3000/api/docs  (или http://localhost:8000/api/docs)
# OpenAPI:     http://localhost:3000/api/openapi.json
# Redoc:       http://localhost:3000/api/redoc
# Health:      http://localhost:3000/api/health  → {"status":"ok"}
```

Работа **без `.env`** поддерживается: в `docker-compose.yml` заданы значения по умолчанию (порты `3000/8000/5432`, PostgreSQL `stayhub/stayhub/stayhub`, dev-секрет JWT). Для production обязательно создайте `.env` и замените `JWT_SECRET`, `POSTGRES_PASSWORD` (и при необходимости `DATABASE_URL`).

Что происходит при старте:
1. `db` (PostgreSQL 16) поднимается с healthcheck `pg_isready`, данные хранятся в volume `pgdata`.
2. `backend` ждёт `db` (`condition: service_healthy`), затем `entrypoint.sh` (`set -e`):
   - `alembic upgrade head` — применяет миграции;
   - `python -m app.seed` — идемпотентно создаёт демо-данные (если `SEED_ON_START` включён; ошибки seed не скрываются);
   - `exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1`.
3. `frontend` собирается multi-stage и раздаётся Nginx; стартует после healthy-backend; проксирует `/api/` на `backend:8000` без переписывания пути.

Полезные команды:

```bash
docker compose logs -f backend       # логи backend (миграции/seed/uvicorn)
docker compose logs -f frontend      # логи nginx
docker compose restart backend       # перезапуск backend
docker compose down                  # остановить, сохранить данные БД
docker compose down -v               # остановить и удалить volume БД (полный сброс)
```

### Проверка после запуска

```bash
# health через nginx и напрямую
curl -s http://localhost:3000/api/health
curl -s http://localhost:8000/api/health

# полный HTTP smoke по API (создаёт временных пользователей/брони)
python3 scripts/smoke.py --base-url http://localhost:3000
```

Smoke-скрипт использует только стандартную библиотеку Python, проверяет health/OpenAPI, вход демо-гостя, регистрацию, профиль, каталог и фильтры, карточку отеля (включая сезонные цены и `min_price`), избранное, бронирование, отмену, отзыв, owner-эндпоинты и статистику, а также сквозные сценарии сезонных цен, промокодов `percent`/`fixed`, публичный `price-quote`, бронь со снимком цены, лимит `max_uses`, возврат `used_count` при отмене, неизменность снимка после изменения/удаления сезонной цены и промокода и новые поля статистики владельца (`gross_revenue`, `discounts_total`, `bookings_with_promo_count`). Для проверки напрямую (без nginx) укажите `--base-url http://localhost:8000` (по умолчанию).

## Демо-аккаунты и данные seed

| Email | Пароль | Роль |
|---|---|---|
| `guest@stayhub.ru` | `Guest123!` | гость |
| `anna@stayhub.ru` | `Guest123!` | гость |
| `owner@stayhub.ru` | `Owner123!` | владелец (4 отеля) |
| `owner2@stayhub.ru` | `Owner123!` | владелец (2 отеля) |

Seed создаёт 6 отелей в Москве, Санкт-Петербурге, Сочи и Казани (15 фото, 14 стандартных удобств, 21 категория номеров), 28 броней (`SH-SEED-B001`…`SH-SEED-B027` — базовые суммы без сезонных надбавок и скидок, `SH-SEED-B028` — бронь с сезонной ценой и промокодом `NEWYEAR10`), 19 отзывов и 4 записи избранного. Даты броней и отзывов (кроме фиксированной `SH-SEED-B028`) рассчитываются относительно текущей даты (`T`), поэтому у `guest@stayhub.ru` всегда есть завершённые брони для отзыва (`can_review=true`) и будущие брони.

Дополнительно seed создаёт:

- **5 сезонных цен** (фиксированные периоды 2027 года): «Гранд Аврора Москва» — «Люкс» и «Стандарт» на `2027-12-25..2028-01-10` («Новогодние праздники»); «Сочи Ривьера Резорт» — «Стандарт» на `2027-05-01..2027-05-10` и «Семейный» на `2027-07-01..2027-08-31`; «Казань Кремль Отель» — «Стандарт» на `2027-07-01..2027-08-31` («Летняя скидка»).
- **3 промокода**: `NEWYEAR10` («Гранд Аврора Москва», `percent` 10%, без лимита использований; использован в `SH-SEED-B028` → `used_count=1`), `FIX1000` («Сочи Ривьера Резорт», `fixed` 1000 ₽, без лимита), `SUMMER5` («Казань Кремль Отель», `percent` 5%, `max_uses=2`). Сроки действия — `2026-01-01..2028-12-31` (`SUMMER5` — до `2027-09-30`).

Seed идемпотентен: повторный запуск не дублирует данные и сверяет `used_count` промокодов с подтверждёнными seed-бронями. Сбросить демо-данные можно удалением volume: `docker compose down -v && docker compose up --build -d`.

Подробное описание данных — в [docs/DATA_MODEL.md](docs/DATA_MODEL.md) (§7).

## Переменные окружения

Все переменные читаются backend из окружения (или `.env` в `backend/` при локальном запуске). В Docker Compose значения берутся из `.env` (если создан) или из дефолтов в `docker-compose.yml`.

| Переменная | Назначение | Значение по умолчанию |
|---|---|---|
| `POSTGRES_DB` | имя БД PostgreSQL | `stayhub` |
| `POSTGRES_USER` | пользователь PostgreSQL | `stayhub` |
| `POSTGRES_PASSWORD` | пароль PostgreSQL | `stayhub` |
| `DATABASE_URL` | async DSN SQLAlchemy для backend | в compose: `postgresql+asyncpg://stayhub:stayhub@db:5432/stayhub`; в `config.py`: `...@localhost:5432/stayhub` |
| `JWT_SECRET` | секрет подписи JWT (HS256); замените в production | dev-значение в `config.py`/compose |
| `JWT_ALGORITHM` | алгоритм JWT | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | срок жизни access-токена | `1440` (24 ч) |
| `CORS_ORIGINS` | разрешённые origin'ы через запятую | `config.py`: `http://localhost:5173`; compose: `http://localhost:3000,http://localhost:8000` |
| `ENVIRONMENT` | окружение (`development`/`test`/`production`) | `development` |
| `APP_ENV` | опциональный алиас/переопределение окружения | `null`; в compose `production` |
| `SEED_ON_START` | запускать seed при старте контейнера (`true`/`1`/`yes` — включён) | `config.py`: `false`; compose/entrypoint: `true` |
| `POSTGRES_PORT` | порт PostgreSQL на хосте | `5432` |
| `BACKEND_PORT` | порт backend на хосте | `8000` |
| `FRONTEND_PORT` | порт frontend (nginx) на хосте | `3000` |
| `VITE_API_PROXY_TARGET` | цель Vite dev proxy (только локальная разработка frontend) | `http://localhost:8000` |

Секреты не коммитятся: `.env`, `.env.*` (кроме `.env.example`), `*.db`, `node_modules/`, `.venv/`, `dist/`, логи и кэши добавлены в `.gitignore`.

## Локальная разработка без Docker

### Backend

Требуется Python 3.12.

```bash
cd backend
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt

# Вариант A: PostgreSQL (как в production)
export DATABASE_URL="postgresql+asyncpg://stayhub:stayhub@localhost:5432/stayhub"

# Вариант B: SQLite для быстрого локального запуска без PostgreSQL
# export DATABASE_URL="sqlite+aiosqlite:///./dev.db"

# JWT_SECRET можно не задавать для локальной разработки (есть dev-дефолт),
# но лучше задать свой:
export JWT_SECRET="local-dev-secret-change-me-32-chars-min"

# Миграции и демо-данные
alembic upgrade head
python -m app.seed

# Запуск API
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Проверка: `curl -s http://127.0.0.1:8000/api/health` → `{"status":"ok"}`, Swagger — http://127.0.0.1:8000/api/docs.

> Примечание: PostgreSQL — целевая БД. На SQLite приложение и большинство тестов работают, но конкурентный тест `SELECT ... FOR UPDATE` выполняется только на PostgreSQL (на SQLite он пропускается). Для полноценной проверки конкурентности бронирований используйте PostgreSQL (`TEST_DATABASE_URL`).

### Frontend

Требуется Node.js 22 (используется в Docker-сборке; подойдёт и Node 20+ с npm).

```bash
cd frontend
npm ci
npm run dev
```

Vite поднимет dev-сервер на http://localhost:5173 и проксирует `/api` на `http://localhost:8000` (переопределяется `VITE_API_PROXY_TARGET`). Убедитесь, что backend запущен.

Production-сборка:

```bash
npm run build     # tsc -b && vite build → dist/
npm run preview   # локальный просмотр dist/ (без прокси /api)
```

В production frontend обслуживается Nginx из `frontend/Dockerfile`; локально роль прокси выполняет Vite dev server.

## Тесты и проверки

### Backend (pytest)

```bash
cd backend
. .venv/bin/activate
pytest
```

- По умолчанию тесты используют временную SQLite-БД на каждый тест (`aiosqlite`) — PostgreSQL для запуска не нужен.
- Для проверки на PostgreSQL задайте `TEST_DATABASE_URL=postgresql+asyncpg://...` (тест конкурентного бронирования выполнится на реальной БД; на SQLite он пропускается).
- Покрытие: foundation (health/docs/OpenAPI/статусы/seed/миграции), auth/профиль/избранное, отели/фильтры/owner CRUD/блокировки, бронирования/отмена/отзывы/конкурентность, owner-дашборд, расчёт цен (`pricing_service`), сезонные цены, промокоды, `price-quote`, карточка отеля с датами, снимки расчёта в бронях и новые метрики статистики.

### Frontend (Vitest + сборка)

```bash
cd frontend
npm test -- --run      # vitest run
npm run build          # tsc -b && vite build
```

### E2E HTTP smoke

Скрипт проверяет живой стенд (backend напрямую или через nginx):

```bash
python3 scripts/smoke.py --base-url http://127.0.0.1:8000
# или через frontend/nginx:
python3 scripts/smoke.py --base-url http://localhost:3000
```

Скрипт создаёт временные данные (пользователя с уникальным email, бронь, отзыв, уникальные сезонные цены и промокоды, временные сущности удаляет/отменяет), не требуя ручной очистки БД; для повторного запуска достаточно живого backend с seed-данными. При повторных запусках на одной БД сценарий отзыва может быть пропущен (`[SKIP]`), если обе seed-брони для отзыва уже использованы; полный набор проверок — на свежей БД.

## Обзор API

Базовый префикс прикладных эндпоинтов — `/api/v1`. Health и документация — вне префикса: `/api/health`, `/api/docs`, `/api/openapi.json`, `/api/redoc`.

| Метод | Путь | Доступ | Назначение |
|---|---|---|---|
| GET | `/api/health` | публичный | проверка живости |
| POST | `/api/v1/auth/register` | публичный | регистрация (роль `guest`/`owner`) |
| POST | `/api/v1/auth/login` | публичный | вход, JWT |
| GET | `/api/v1/auth/me` | Bearer | текущий пользователь |
| PATCH | `/api/v1/users/me` | Bearer | профиль |
| GET | `/api/v1/amenities`, `/api/v1/meta/amenities` | публичный | справочник удобств |
| GET | `/api/v1/cities`, `/api/v1/meta/cities` | публичный | города с числом отелей |
| GET | `/api/v1/hotels` | публичный/opt. Bearer | поиск с фильтрами, сортировкой, пагинацией |
| GET | `/api/v1/hotels/{id}` | публичный/opt. Bearer | карточка отеля, доступность и цены (с датами — сезонный расчёт, `has_seasonal_prices`, `min_price`) |
| GET | `/api/v1/rooms/{id}/price-quote` | публичный | предварительный расчёт цены по датам, числу номеров и промокоду (без проверки доступности и без расхода `used_count`) |
| GET | `/api/v1/hotels/{id}/reviews` | публичный | отзывы отеля (пагинация) |
| POST/DELETE | `/api/v1/hotels/{id}/favorite` | Bearer | добавить/убрать из избранного |
| GET | `/api/v1/favorites` | Bearer | список избранного |
| GET | `/api/v1/favorites/ids` | Bearer | id избранных отелей |
| POST | `/api/v1/bookings` | Bearer | создать бронь |
| GET | `/api/v1/bookings` | Bearer | мои брони |
| GET | `/api/v1/bookings/{id}` | Bearer | бронь по id |
| POST | `/api/v1/bookings/{id}/cancel` | Bearer | отменить (идемпотентно) |
| POST | `/api/v1/reviews` | Bearer | оставить отзыв |
| GET | `/api/v1/owner/hotels` | owner | отели владельца |
| POST | `/api/v1/owner/hotels` | owner | создать отель |
| GET/PATCH/DELETE | `/api/v1/owner/hotels/{id}` | owner | карточка/редактирование/удаление |
| POST | `/api/v1/owner/hotels/{id}/rooms` | owner | создать категорию номера |
| PATCH/DELETE | `/api/v1/owner/rooms/{id}` | owner | изменить/удалить категорию |
| GET/POST | `/api/v1/owner/rooms/{id}/seasonal-prices` | owner | список/создание сезонных цен категории |
| PATCH/DELETE | `/api/v1/owner/seasonal-prices/{id}` | owner | изменить/удалить сезонную цену |
| GET/POST | `/api/v1/owner/hotels/{id}/promos` | owner | список/создание промокодов отеля |
| PATCH/DELETE | `/api/v1/owner/promos/{id}` | owner | изменить/удалить промокод |
| POST | `/api/v1/owner/rooms/{id}/blocks` | owner | заблокировать номера на даты |
| GET | `/api/v1/owner/rooms/{id}/blocks` | owner | список блокировок |
| DELETE | `/api/v1/owner/blocks/{id}` | owner | снять блокировку |
| GET | `/api/v1/owner/bookings` | owner | брони отелей владельца |
| PATCH | `/api/v1/owner/bookings/{id}` | owner | отменить бронь (`{"status":"cancelled"}`, идемпотентно) |
| GET | `/api/v1/owner/stats` | owner | статистика (`period=30|90|365`): `total_revenue`, `gross_revenue`, `discounts_total`, `bookings_with_promo_count`, загрузка, рейтинг, разрезы |

Полные схемы запросов/ответов, коды ошибок и сообщения — в [docs/API_CONTRACT.md](docs/API_CONTRACT.md).

## Документация

| Документ | Содержание |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | архитектура, стек, схема компонентов, сценарии, безопасность, защита от двойного бронирования, конфигурация, тестирование |
| [docs/API_CONTRACT.md](docs/API_CONTRACT.md) | полный контракт REST API: эндпоинты, схемы, параметры, статусы, сообщения, примеры |
| [docs/DATA_MODEL.md](docs/DATA_MODEL.md) | схема БД PostgreSQL, enum'ы, индексы, каскады, конкурентность, seed-данные |
| [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) | дизайн-система и UX-гайд: палитра light/dark, типографика, компоненты, тексты |

## Ограничения и troubleshooting

- **Оплата имитируется**, реальные платёжные интеграции, email/SMS, загрузка файлов (фото задаются URL), восстановление пароля и refresh-токены вне рамок MVP.
- **Валюта и язык**: только RUB и русский UI.
- **`docker compose up` не стартует**: проверьте, что установлен Docker Compose v2 (`docker compose version`) и свободны порты `3000`, `8000`, `5432` (или переопределите `FRONTEND_PORT`, `BACKEND_PORT`, `POSTGRES_PORT` в `.env`). Логи: `docker compose logs db backend frontend`.
- **Backend unhealthy / падает при старте**: чаще всего неверный `DATABASE_URL` или недоступна БД; `entrypoint.sh` выполняет `alembic upgrade head` и при ошибке завершает контейнер (ошибки не скрываются). Проверьте `docker compose logs backend`.
- **Ошибки seed**: seed идемпотентен, но при ошибке контейнер не запустится (по дизайну). Для пропуска seed установите `SEED_ON_START=false`.
- **CORS**: при открытии frontend с другого origin (не `http://localhost:3000`/`5173`) добавьте его в `CORS_ORIGINS`.
- **Локальный запуск с SQLite**: конкурентный тест на `SELECT ... FOR UPDATE` на SQLite пропускается; для проверки конкурентности используйте PostgreSQL.
- **`smoke.py`**: требует запущенный backend с применёнными миграциями и seed-данными (`guest@stayhub.ru` и т.д.); при запуске через `http://localhost:3000` проверяется также проксирование nginx.
