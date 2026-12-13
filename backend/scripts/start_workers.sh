#!/usr/bin/env bash
# Worker latar Episteme-ID untuk Railway (service terpisah dari web).
# Menjalankan worker koleksi (termasuk jadwal koleksi) dan worker
# Klasifikasi & Ekstraksi terpadu. Bila salah satu berhenti, skrip keluar
# dengan kode gagal agar Railway me-restart service-nya.
set -u

cd "$(dirname "$0")/.."

# Mode UAT: data kasus harus beku, jadi worker koleksi/AI tidak boleh jalan.
for flag in "${MEDINTEL_UAT_MULTI:-}" "${MEDINTEL_UAT_MODE:-}"; do
    case "$flag" in
        1|true|True|TRUE|yes|on)
            echo "Mode UAT aktif: worker tidak dijalankan (data kasus K-01..K-05 harus beku)." >&2
            exit 1
            ;;
    esac
done

PYTHON="${PYTHON:-python}"
if ! command -v "$PYTHON" >/dev/null 2>&1 && [ -x /app/.venv/bin/python ]; then
    PYTHON=/app/.venv/bin/python
fi

# Migrasi dijalankan oleh service web (scripts/start_web.sh) agar tidak
# berjalan dua kali bersamaan. Worker menunggu sampai migrasi selesai.
for attempt in $(seq 1 60); do
    if "$PYTHON" manage.py migrate --check >/dev/null 2>&1; then
        break
    fi
    echo "Menunggu migrasi database dari service web ($attempt/60)..."
    sleep 5
done

"$PYTHON" manage.py run_collection_worker &
COLLECTION_PID=$!

"$PYTHON" manage.py run_integrated_processing_worker --interval 5 --recover-stale &
INTEGRATED_PID=$!

trap 'kill "$COLLECTION_PID" "$INTEGRATED_PID" 2>/dev/null' TERM INT

wait -n "$COLLECTION_PID" "$INTEGRATED_PID"
echo "Salah satu worker berhenti; keluar agar Railway me-restart service." >&2
kill "$COLLECTION_PID" "$INTEGRATED_PID" 2>/dev/null
exit 1
