#!/bin/sh
set -e

echo "[entrypoint] Applying database migrations..."
alembic upgrade head

seed_enabled="$(printf '%s' "${SEED_ON_START:-true}" | tr '[:upper:]' '[:lower:]')"
if [ "$seed_enabled" = "true" ] || [ "$seed_enabled" = "1" ] || [ "$seed_enabled" = "yes" ]; then
  echo "[entrypoint] Running idempotent demo seed..."
  python -m app.seed
else
  echo "[entrypoint] SEED_ON_START is disabled; skipping seed."
fi

echo "[entrypoint] Starting uvicorn..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
