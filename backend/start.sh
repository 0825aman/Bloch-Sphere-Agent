#!/bin/sh
set -eu

# Ensure persistent SQLite directory exists when DATABASE_URL targets /var/data or ./data
mkdir -p /app/backend/data /app/backend/data/backups
if [ -d /var/data ]; then
  mkdir -p /var/data/backups
fi

python -m alembic upgrade head

exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --proxy-headers \
  --forwarded-allow-ips="*" \
  --timeout-graceful-shutdown 15
