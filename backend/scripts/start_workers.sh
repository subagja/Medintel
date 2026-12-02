#!/usr/bin/env bash
# Worker latar MEDINTEL untuk Railway (service terpisah dari web).
# Menjalankan worker koleksi (termasuk jadwal koleksi) dan worker
# Klasifikasi & Ekstraksi terpadu. Bila salah satu berhenti, skrip keluar
# dengan kode gagal agar Railway me-restart service-nya.
set -u

cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python}"
if ! command -v "$PYTHON" >/dev/null 2>&1 && [ -x /app/.venv/bin/python ]; then
    PYTHON=/app/.venv/bin/python
fi

"$PYTHON" manage.py migrate --noinput

"$PYTHON" manage.py run_collection_worker &
COLLECTION_PID=$!

"$PYTHON" manage.py run_integrated_processing_worker --interval 5 --recover-stale &
INTEGRATED_PID=$!

trap 'kill "$COLLECTION_PID" "$INTEGRATED_PID" 2>/dev/null' TERM INT

wait -n "$COLLECTION_PID" "$INTEGRATED_PID"
echo "Salah satu worker berhenti; keluar agar Railway me-restart service." >&2
kill "$COLLECTION_PID" "$INTEGRATED_PID" 2>/dev/null
exit 1
