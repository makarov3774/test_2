# Отчёт о финальной интеграционной проверке StayHub

Дата: 2026-12-26. Ветка: `main` (интеграция задач #13–#20: сезонные цены и промокоды; ветка задачи #20 `agent/task-20-9c2ac3fe` + финальная доработка конкурентности промокодов).

## Сводка проверок

| Проверка | Команда | Результат |
|---|---|---|
| Backend-тесты (SQLite) | `cd backend && .venv/bin/pytest -q` | **152 passed, 2 skipped**; пропущены 2 теста с `@pytest.mark.postgres` (нужен `TEST_DATABASE_URL`) |
| Backend-тесты (PostgreSQL 16) | `TEST_DATABASE_URL=postgresql+asyncpg://stayhub@127.0.0.1:5433/stayhub_test .venv/bin/pytest -q` | **154 passed** (включая оба `@pytest.mark.postgres` теста конкурентности: последний номер и `max_uses=1`) |
| Миграции SQLite | `alembic upgrade head` → `downgrade base` → `upgrade head` | **OK**, итоговая ревизия `0002_seasonal_prices_promos` |
| Миграции PostgreSQL | `alembic upgrade head` → `downgrade base` → `upgrade head` на чистой БД | **OK**: `promo_discount_type` enum, `JSONB`, `ON DELETE SET NULL`, backfill и downgrade работают |
| Seed (SQLite и PostgreSQL) | `python -m app.seed` дважды после миграций | **OK, идемпотентно**: второй запуск данные не дублирует |
| Seed counts | SQL-проверка после двойного seed | users **4**, hotels **6**, room_types **21**, bookings **28** (27 базовых + `SH-SEED-B028` с промокодом), reviews **19**, amenities **14**, favorites **4**, seasonal_prices **5**, promo_codes **3** (`NEWYEAR10`, `FIX1000`, `SUMMER5`) |
| Frontend-сборка | `cd frontend && npm run build` | **успешно**: `tsc -b && vite build`, 2134 модуля, предупреждение Vite о чанке > 500 kB |
| Frontend-тесты | `cd frontend && npm test -- --run` | **20 файлов, 123 passed** (Vitest + Testing Library + jsdom) |
| HTTP smoke (PostgreSQL: миграции + seed + uvicorn `127.0.0.1:8123`) | `python3 scripts/smoke.py --base-url http://127.0.0.1:8123` | **Smoke passed: 31 checks** |
| HTTP smoke (свежая SQLite, прогон задачи #20) | `python3 scripts/smoke.py --base-url http://127.0.0.1:8124` | **Smoke passed: 31 checks**; повторный запуск на той же БД — 31, третий — 30 (ожидаемый `[SKIP]` сценария отзыва после исчерпания двух seed-броней) |
| Документация API | `GET /api/docs`, `GET /api/openapi.json` на живом backend | **200 OK**; OpenAPI содержит все новые эндпоинты сезонных цен, промокодов и `price-quote` |
| Конфиги | парсер YAML `docker-compose.yml`, `sh -n backend/entrypoint.sh`, визуальная сверка Dockerfile/nginx | **OK**: сервисы `db`, `backend`, `frontend`, volume `pgdata`; синтаксис entrypoint корректен |

## Что проверяет расширенный `scripts/smoke.py`

Сохранены все 18 исходных проверок (health/docs/OpenAPI, демо-гость, регистрация/профиль, справочники, поиск/фильтры/сортировка, карточка отеля, избранное, отзыв, кабинет владельца, CRUD отеля/номера/блокировки, конфликт последнего номера, отмена/повторная бронь, 401 без токена). Добавлены сквозные проверки фичи:

- сезонная цена на будущий период (`today + 500…3000` дней, свободный от других периодов): создание `201`, список, `PATCH`, пересечение с существующим периодом → `409`, дата начала в прошлом → `400`;
- промокоды `percent` и `fixed` с уникальными кодами: создание `201`, нормализация `trim + UPPER`, дубль → `409`, `PATCH`, деактивация/активация, неактивный код → `400`, чужой промокод другого владельца → `400`;
- публичный `GET /rooms/{id}/price-quote`: `daily_prices` по ночам, границы сезонного периода `[start_date, end_date)` (последняя ночь вне периода — базовая), `base_subtotal`/`subtotal`/`seasonal_adjustment`, скидки `percent` и `fixed`, `discount_amount`/`total_price`, ошибки неизвестного (`404`), чужого (`400`) и неактивного (`400`) кодов;
- `GET /hotels/{id}?check_in&check_out&guests`: `total_price`, `base_total_price`, `average_price_per_night`, `has_seasonal_prices=True`, `min_price` отеля;
- бронь гостем с сезонной ценой и промокодом: `base_subtotal`, `subtotal`, `discount_amount`, `promo_code`, `total_price`, `price_per_night`, `daily_prices`; рост `used_count`; повторная бронь/quote при `max_uses=1` → `409`; отмена → `used_count=0`; повторная бронь → `201`;
- неизменность снимка брони: после `PATCH` сезонной цены и промокода, отмены, удаления промокода (`204`, `promo_code` в снимке сохраняется) и сезонной цены (`204`, `daily_prices` сохраняется) `GET /bookings/{id}` возвращает прежние суммы и детализацию; после удаления сезонной цены `price-quote` снова базовый;
- `GET /owner/stats?period=30`: `gross_revenue`, `discounts_total`, `bookings_with_promo_count` присутствуют, имеют корректные типы, `gross_revenue >= total_revenue`, `gross_revenue - discounts_total ≈ total_revenue`, есть рост по созданной подтверждённой брони с промокодом;
- очистка созданных промокодов/сезонных цен и `404` на удалённый промокод.

## Результат smoke (31 проверка на свежей БД)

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
[OK] Сезонные цены: создание/список/PATCH, пересечение -> 409, прошлое -> 400
[OK] Промокоды: percent/fixed создание и нормализация, дубль 409, PATCH, неактивный и чужой коды
[OK] Price-quote: daily_prices и границы сезонного периода [start, end), base_subtotal/subtotal/seasonal_adjustment
[OK] Price-quote: скидки percent (12%) и fixed (1500), нормализация кода, discount_amount и total_price
[OK] Price-quote: неизвестный (404), чужой (400) и неактивный (400) промокоды
[OK] GET /hotels/{id} с датами: total_price/base_total_price/average_price_per_night/has_seasonal_prices и min_price
[OK] Бронь с сезонной ценой и промокодом: base_subtotal/subtotal/discount_amount/promo_code/total_price/price_per_night/daily_prices
[OK] Промокод max_uses=1: used_count=1, повторная бронь и price-quote -> 409
[OK] Отмена брони вернула used_count=0, повторная бронь с промокодом -> 201
[OK] Снимок брони не меняется после PATCH сезонной цены и промокода
[OK] Owner stats: gross_revenue/discounts_total/bookings_with_promo_count присутствуют, согласованы и растут после брони с промокодом
[OK] Снимок брони неизменен после удаления сезонной цены и промокода; удаление -> 204, quote снова базовый
[OK] Очистка промокодов: DELETE 204, удалённый код -> 404

Smoke passed: 31 checks.
```

> Примечание: сценарий отзыва расходует одну из двух seed-броней `guest@stayhub.ru` с `can_review=true`. Поэтому второй запуск smoke на той же БД ещё проходит полностью (31 проверка), а начиная с третьего этот шаг будет пропущен (`[SKIP]`) — это ожидаемо; для полного набора из 31 проверки используйте свежую БД (`docker compose down -v` или новый файл SQLite). Остальные проверки, включая все проверки сезонных цен/промокодов, устойчивы к повторному запуску: используются уникальные коды/имена и будущие даты, созданные сущности удаляются.

## Конкурентность промокодов на PostgreSQL

При финальной проверке на PostgreSQL выявился дефект: из-за `lazy="selectin"` у связей `PromoCode`/`Hotel` объект промокода мог попасть в identity map сессии до `SELECT ... FOR UPDATE`, и при ожидании блокировки ORM возвращал устаревший `used_count=0`. Два параллельных бронирования с `max_uses=1` оба получали `201`, счётчик терял одно использование.

Исправление: в `pricing_service.resolve_promo` запрос выполняется с `execution_options(populate_existing=True)`, поэтому результат `FOR UPDATE` обновляет атрибуты уже загруженного экземпляра. После исправления `test_concurrent_promo_max_uses_one_on_postgres` и полный PostgreSQL-прогон (154 passed) зелёные.

## Известные ограничения среды

- **PostgreSQL**: проверен локальный PostgreSQL 16 из `/tmp/pgroot` на `127.0.0.1:5433` — на нём выполнены backend-тесты (154 passed, включая оба `@pytest.mark.postgres`), миграции `upgrade/downgrade/upgrade`, двойной seed и живой smoke (31 checks). Других ограничений по PostgreSQL нет.
- **Docker / Docker Compose**: CLI и демон Docker в среде отсутствуют — `docker compose build/up`, реальные образы `backend`/`frontend`, healthcheck-и и сеть compose не запускались. Проверены YAML-структура `docker-compose.yml`, синтаксис `entrypoint.sh`, Dockerfile и `nginx.conf` визуально; локально выполнены те же шаги (Alembic + seed + uvicorn, Vite build/test).
- **Nginx**: бинарник `nginx` отсутствует — конфигурация проверена чтением/сверкой с маршрутами, проксирование `/api` проверено на uvicorn напрямую и ранее через Vite dev proxy.
- **Браузер / Chromium**: Chromium/Chrome в среде отсутствуют — полноценный браузерный E2E не выполнялся; UI проверен сборкой и 123 Vitest-тестами.

## Изменения задачи №20

- `scripts/smoke.py`: расширен с 18 до 31 проверки (все исходные проверки сохранены), добавлены сквозные сценарии сезонных цен, промокодов, `price-quote`, карточки отеля с датами, брони со снимком, `used_count`, неизменности снимка после изменения/удаления справочников и новых полей статистики владельца; сценарий устойчив к повторному запуску.
- `docs/SMOKE_REPORT.md`: актуализирован по результатам финальной проверки.
- `README.md`, `docs/API_CONTRACT.md`, `docs/DATA_MODEL.md`, `docs/ARCHITECTURE.md`, `docs/DESIGN_SYSTEM.md`: синхронизированы с фактической реализацией сезонных цен/промокодов (описание возможностей, seed-данных, эндпоинтов, контрактов и фактических расчётов).

## Финальная доработка при интеграции в `main`

- `backend/app/services/pricing_service.py`: `resolve_promo` выполняет запрос с `populate_existing=True`, чтобы блокировка `FOR UPDATE` не теряла свежий `used_count` из-за заранее загруженного identity map (исправление гонки `max_uses=1` на PostgreSQL).
- `docs/SMOKE_REPORT.md`: добавлены результаты реального PostgreSQL-прогона (154 passed, миграции, seed, smoke 31 checks).
