#!/usr/bin/env bash
# Service web Episteme-ID: migrasi database lalu jalankan gunicorn.
set -eu

cd "$(dirname "$0")/.."

# Service UAT online: tanpa Postgres, banyak salinan SQLite (scripts/start_uat.sh).
case "${MEDINTEL_UAT_MULTI:-}" in
    1|true|True|TRUE|yes|on) exec bash scripts/start_uat.sh ;;
esac

python manage.py migrate --noinput

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --timeout 120
