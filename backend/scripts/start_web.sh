#!/usr/bin/env bash
# Service web Episteme-ID: migrasi database lalu jalankan gunicorn.
set -eu

cd "$(dirname "$0")/.."

python manage.py migrate --noinput

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --timeout 120
