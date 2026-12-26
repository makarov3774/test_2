# Отчёт о локальной интеграционной проверке StayHub

Дата: 2026-12-26. Ветка: `agent/task-11-975d465d`.

## Что проверялось

| Проверка | Команда | Результат |
|---|---|---|
| Backend-тесты | `cd backend && .venv/bin/pytest -q` | **65 passed, 1 skipped** (пропущен `@pytest.mark.postgres` тест конкурентности, т.к. запуск был на SQLite; требуется PostgreSQL) |
| Frontend-сборка | `cd frontend && npm run build` | **успешно** (`tsc -b && vite build`, 2128 модулей; предупреждение Vite о чанке > 500 kB) |
| Frontend-тесты | `cd frontend && npm test -- --run` | **16 файлов, 77 passed** |
| HTTP smoke (чистая SQLite + миграции + seed) | `python3 scripts/smoke.py --base-url http://127.0.0.1:8001` | **Smoke passed: 18 checks** |
| Vite dev + proxy `/api` | `GET http://127.0.0.1:5173/`, `/api/health`, `/api/v1/hotels` | **200 OK**, SPA отдаётся, прокси работает |
| Синтаксис/конфиги | `sh -n backend/entrypoint.sh`, разбор YAML `docker-compose.yml` | **OK** |

## Результат smoke (18 проверок)

```text
[OK] GET /api/health -> 200 {status: ok}
[OK] OpenAPI/Swagger доступны (/api/openapi.json, /api/docs)
[OK] Логин демо-гостя guest@stayhub.ru и GET /auth/me
[OK] Регистрация нового пользователя (201), нормализация email и дубль -> 409
[OK] PATCH /users/me обновляет профиль
[OK] Справочники: /cities (4), /amenities (14)
[OK] Поиск отелей: city+даты+гости+amenities(AND)+sort+пагинация (2 отелей)
[OK] Валидация дат поиска: check_in >= check_out отклоняется
[OK] Карточка отеля #2: room_types, цены за 3 ночи, удобства, фото
[OK] Избранное: POST 201/200, GET /favorites и /ids, DELETE 204 (идемпотентно)
[OK] Отзыв на бронь #12: POST 201, дубль 409, отзыв в списке отеля
[OK] Кабинет владельца: /owner/hotels, /owner/bookings, /owner/stats; guest -> 403
[OK] Owner CRUD: отель -> номер -> блокировка -> удаление блокировки/номера/отеля
[OK] Удаление отеля без броней и категории без броней -> 204/404
[OK] Бронирование последнего номера: 201, повторная попытка -> 409
[OK] Отмена брони -> 200 cancelled, cancelled_at заполнен
[OK] После отмены место освободилось: повторная бронь -> 201
[OK] Без токена приватный эндпоинт возвращает 401

Smoke passed: 18 checks.
```

> Примечание: сценарий отзыва расходует одну из двух seed-броней `guest@stayhub.ru` с `can_review=true`. На уже использованной БД при повторном запуске smoke этот шаг будет пропущен (`[SKIP]`) — это ожидаемо; для полного набора из 18 проверок используйте свежую БД (`docker compose down -v` или новый файл SQLite).

## Что не удалось выполнить в песочнице (ограничения среды)

- **Docker / Docker Compose**: в среде нет Docker CLI и демона — `docker compose build/up`, реальные образы `backend`/`frontend`, healthcheck-и и сеть compose не запускались. Проверены синтаксис YAML, `Dockerfile`/`entrypoint.sh`/`nginx.conf` и локальный запуск тех же команд (Alembic + seed + uvicorn; Vite dev + proxy).
- **PostgreSQL**: сервер PostgreSQL в песочнице отсутствует — live-прогон и backend-тесты выполнены на SQLite (`aiosqlite`), поэтому PostgreSQL-специфичный тест конкурентности `SELECT ... FOR UPDATE` пропущен (`1 skipped`). Код и миграции используют asyncpg/PostgreSQL в compose.
- **Nginx**: бинарник nginx отсутствует — конфигурация проверена чтением/сверкой с маршрутами, проксирование проверено через Vite dev proxy на тех же путях `/api/*` без переписывания.
- **Браузерный UI**: Chromium headless не запускается в песочнице (ENOENT для aarch64-сборки), поэтому UI проверен HTTP-запросами к Vite dev (страница `/` отдаёт 200) и юнит-тестами Vitest/Testing Library (77 тестов); полноценный браузерный E2E не выполнялся.

## Исправленные интеграционные дефекты

- Обновлён устаревший тест `backend/tests/test_foundation.py::test_auth_dependencies_and_endpoint_statuses`: публичные/owner-эндпоинты теперь возвращают 200 (а не 401/403) после реализации всех роутеров.
- Актуализированы `docs/API_CONTRACT.md`, `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md`, `docs/DESIGN_SYSTEM.md` под фактическое поведение (формат кода `STH-XXXXXXXX`, Argon2, лимиты пагинации, подстрочный поиск города, `ceil(guests/capacity)`, статусы/сообщения ошибок, идемпотентная отмена, мета-алиасы, сортировки, fallback `average_rating`).
- Добавлены `docker-compose.yml`, `.env.example`, `.gitignore`, `backend/Dockerfile`, `backend/.dockerignore`, `backend/entrypoint.sh`, `frontend/Dockerfile`, `frontend/.dockerignore`, `frontend/nginx.conf`, `scripts/smoke.py` и полный `README.md`.
