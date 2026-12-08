# Deploy Episteme-ID v2 (online)

Satu image Docker (`backend/Dockerfile`) dipakai dua service:

| Service | Perintah start | Tugas |
|---|---|---|
| web | bawaan image (`scripts/start_web.sh`) | migrasi database, lalu gunicorn |
| worker | `bash scripts/start_workers.sh` | worker koleksi + worker klasifikasi/ekstraksi AI |

Contoh di bawah memakai Railway. Platform lain yang menerima Dockerfile
(Render, Fly.io, VPS dengan Docker) memakai langkah yang sama.

## 1. Buat project dan database

1. Buat project baru di Railway, sambungkan repo GitHub `subagja/Medintel`.
2. Tambahkan database **PostgreSQL** ke project.

## 2. Service web

1. Service dari repo, branch `improvement/workflow-ui-uat`.
2. Settings → Source → **Root Directory** = `backend` (Dockerfile terdeteksi otomatis).
3. Settings → Networking → **Generate Domain**.
4. Variables:

```
DATABASE_URL=${{Postgres.DATABASE_URL}}
DJANGO_SECRET_KEY=<string acak panjang, minimal 50 karakter>
ANTHROPIC_API_KEY=<kunci Claude>
DJANGO_DEBUG=False
```

`RAILWAY_PUBLIC_DOMAIN` diisi Railway sendiri dan otomatis masuk
`ALLOWED_HOSTS` serta `CSRF_TRUSTED_ORIGINS`. Untuk domain lain, isi
`ALLOWED_HOSTS` dan `CSRF_TRUSTED_ORIGINS` (dengan `https://`).

## 3. Service worker

1. Service kedua dari repo dan branch yang sama, Root Directory `backend`.
2. Settings → Deploy → **Custom Start Command** = `bash scripts/start_workers.sh`.
3. Variables sama dengan web (`DATABASE_URL`, `DJANGO_SECRET_KEY`, `ANTHROPIC_API_KEY`).
   Tanpa `ANTHROPIC_API_KEY`, worker AI menunda pekerjaan.
4. Tidak perlu domain. Worker menunggu sampai web selesai migrasi.

## 4. Isi data

Pilih salah satu.

**Bawa data laptop** (disarankan untuk demo):

```
pg_dump --no-owner --no-acl -Fc -d <database lokal> -f medintel.dump
pg_restore --no-owner --no-acl -d "<DATABASE_URL publik Railway>" medintel.dump
```

**Mulai kosong**: jalankan di service web (Railway CLI `railway run` atau shell):

```
python manage.py seed_role_users --password '<password>'
python manage.py seed_surveillance_diseases
python manage.py seed_indicator_types
python manage.py seed_requirements
python manage.py sync_indonesia_core_locations --apply
python manage.py seed_foreign_locations
```

Sumber OSINT lalu ditambahkan lewat menu Sumber OSINT.

## 5. Cek

- `https://<domain>/login/` terbuka dan bisa login.
- Pengumpulan Artikel menampilkan "Worker koleksi aktif".
- `python manage.py diagnose_maps` menjelaskan bila peta masih kosong.
