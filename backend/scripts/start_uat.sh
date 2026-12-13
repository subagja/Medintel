#!/usr/bin/env bash
# Service UAT online Episteme-ID (Railway): satu service, banyak salinan SQLite
# beku di Volume (/p1/ .. /pN/, /ahli/). Tidak ada worker, tidak ada Postgres.
# Lihat DEPLOY.md bagian "Mode UAT di Railway".
set -eu

cd "$(dirname "$0")/.."

export MEDINTEL_UAT_MULTI=1
export MEDINTEL_UAT_DATA_DIR="${MEDINTEL_UAT_DATA_DIR:-/data/uat}"

case "${DATABASE_URL:-}" in
    ""|sqlite*) ;;
    *)
        echo "DATABASE_URL Postgres terpasang di service UAT. Hapus variabel itu: database riset tidak boleh tersentuh." >&2
        exit 1
        ;;
esac

# Migrasi salinan yang sudah ada (tidak mengubah data); salinan baru dibuat
# lewat /kontrol/ atau `uat_multi reset`.
python manage.py uat_multi siapkan

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --threads "${GUNICORN_THREADS:-8}" \
    --worker-class gthread \
    --timeout 120
