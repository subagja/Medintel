# Image Episteme-ID v2, dipakai service web dan worker.
# Web  : perintah bawaan (scripts/start_web.sh)
# Worker: ganti perintah start menjadi "bash scripts/start_workers.sh"
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Kunci statis sementara hanya untuk build; nilai asli dari variabel hosting.
RUN DJANGO_SECRET_KEY=build-only DATABASE_URL=sqlite:////tmp/build.db \
    python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["bash", "scripts/start_web.sh"]
