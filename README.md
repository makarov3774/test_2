# StayHub

**StayHub** — веб-сервис поиска и бронирования отелей (аналог Booking.com): каталог отелей с фильтрами и отзывами, бронирование номеров, избранное, личный кабинет гостя и кабинет владельца отеля со статистикой.

- UI и все тексты — на русском языке.
- Валюта — RUB (₽), рейтинг отелей и отзывов — по 10-балльной шкале, звёздность отеля — 1–5.
- Роли: `guest` (гость) и `owner` (владелец отелей).
- Бронирование создаётся сразу подтверждённым (оплата имитируется), отмена бесплатная.

## Стек

| Часть | Технологии |
|---|---|
| `backend/` | Python 3.12, FastAPI, SQLAlchemy 2 async + asyncpg, Alembic, Pydantic v2, JWT (PyJWT), PostgreSQL 16, pytest/pytest-asyncio/httpx |
| `frontend/` | React 18/19, TypeScript, Vite, React Router, TanStack Query, lucide-react, recharts, plain CSS (CSS-переменные), Vitest + Testing Library + jsdom |
| Инфраструктура | Docker Compose, Nginx (SPA + прокси `/api` → `backend:8000`) |

## Документация (контракты — source of truth)

| Документ | Содержание |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Архитектура монорепо, схема компонентов, сценарии, безопасность, защита от двойного бронирования (`SELECT ... FOR UPDATE`), структура каталогов и **матрица владения файлами** между агентами |
| [docs/API_CONTRACT.md](docs/API_CONTRACT.md) | Полный контракт REST API `/api/v1`: все эндпоинты, схемы запросов/ответов, query-параметры, коды и формат ошибок, примеры JSON |
| [docs/DATA_MODEL.md](docs/DATA_MODEL.md) | Схема БД PostgreSQL: таблицы, колонки, типы, enum'ы, индексы, каскады, конкурентность и идемпотентные seed-данные (демо-пользователи, 6 отелей, номера, брони, отзывы, избранное) |
| [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) | Дизайн-система и UX-гайд: палитра light/dark (CSS-переменные), типографика, компоненты, брейкпоинты, паттерны страниц, тексты и тональность на русском |

## Структура репозитория

```text
backend/    # FastAPI + PostgreSQL (app/, alembic/, tests/, Dockerfile)
frontend/   # React + TS + Vite (src/, Dockerfile, nginx.conf)
docs/       # контракты и гайды (см. таблицу выше)
scripts/    # вспомогательные скрипты
```

Детальная структура каталогов и зоны ответственности агентов — в [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (§3 и §9).

## Демо-аккаунты (seed)

| Email | Пароль | Роль |
|---|---|---|
| `guest@stayhub.ru` | `Guest123!` | гость |
| `anna@stayhub.ru` | `Guest123!` | гость |
| `owner@stayhub.ru` | `Owner123!` | владелец (4 отеля) |
| `owner2@stayhub.ru` | `Owner123!` | владелец (2 отеля) |

Seed создаёт 6 отелей в Москве, Санкт-Петербурге, Сочи и Казани, категории номеров, фото, удобства, отзывы, прошедшие и будущие бронирования и избранное. Подробности — в [docs/DATA_MODEL.md](docs/DATA_MODEL.md) (§7).

## Запуск

> Полная инструкция запуска (Docker Compose, локальная разработка, миграции, seed, тесты) будет добавлена на этапе интеграции в этот README и в `scripts/`. Контракты API и БД уже зафиксированы в `docs/`.

Кратко о планируемом запуске: `docker compose up --build` поднимает PostgreSQL, backend (Alembic-миграции + идемпотентный seed + uvicorn на `:8000`) и frontend (Nginx на `:80`, прокси `/api` → `backend:8000`). Swagger — `/api/docs`, OpenAPI — `/api/openapi.json`, Redoc — `/api/redoc`, health — `/api/health`.
