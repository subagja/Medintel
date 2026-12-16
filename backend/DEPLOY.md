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

## Mode UAT di Railway

Untuk uji coba pengguna (UAT) dan validasi ahli. **Satu service** berisi
**banyak salinan data beku**, satu file SQLite per peserta.

**Cara utama: alamat biasa, akun menentukan salinan.** Semua peserta membuka
`https://<domain>/` (diarahkan ke `/login/`) seperti aplikasi biasa:

| Akun yang login | Salinan |
|---|---|
| `peserta_p1` .. `peserta_p50` | P1 .. P50 (akun hanya ada di salinannya) |
| `pakar_1` .. `pakar_3` dan akun lain (`uat_analis`, `uat_admin`, ...) | AHLI |

Pilihan salinan disimpan di cookie bertanda tangan `uat_salinan` sampai
logout. Satu browser = satu akun; untuk pindah akun, logout dulu.

**Cadangan: link per salinan** (tetap jalan): `https://<domain>/p1/` ..
`/p50/` dan `/ahli/`, berguna bila satu browser perlu membuka beberapa
salinan sekaligus. Halaman peneliti: `https://<domain>/kontrol/`.

- Password semua akun: `Episteme-UAT-2026` (atau nilai `MEDINTEL_UAT_PASSWORD`).
  Akun lain di setiap salinan: `uat_analis`, `uat_reviewer`, `uat_pimpinan`, `uat_admin`.
- Tindakan peserta (validasi, status, tindak lanjut) hanya tersimpan di file
  salinannya. Satu browser boleh membuka beberapa salinan sekaligus (cookie
  login dibatasi per link).
- Isi tiap salinan identik (K-01..K-05 + data latar); `uat_verify` menampilkan
  **sidik data** yang harus sama di semua salinan peserta setelah reset.
- Tidak ada Postgres, tidak ada worker koleksi, AI memakai jawaban rekaman
  (`uat/ai_cache.json`). Bila `DATABASE_URL` Postgres terpasang, service
  menolak start.

### 1. Buat service (project Railway terpisah)

Pakai **project Railway baru**, bukan project produksi, supaya variabel
Postgres produksi tidak mungkin ikut terpasang.

1. New Project → Deploy from GitHub repo `subagja/Medintel`, branch yang
   memuat fitur ini (setelah PR digabung: `improvement/workflow-ui-uat`).
2. Settings → Source → **Root Directory** = `backend`.
3. Klik kanan service → **Attach Volume**, mount path **`/data`** (1 GB cukup).
4. Settings → Networking → **Generate Domain**.
5. Variables (hanya ini; **jangan** isi `DATABASE_URL` dan `ANTHROPIC_API_KEY`):

```
MEDINTEL_UAT_MULTI=1
MEDINTEL_UAT_COPIES=50
MEDINTEL_UAT_ADMIN_PASSWORD=<password halaman /kontrol/, panjang dan acak>
DJANGO_SECRET_KEY=<string acak panjang, minimal 50 karakter>
DJANGO_DEBUG=False
```

Opsional: `MEDINTEL_UAT_PASSWORD` (ganti password akun uji),
`MEDINTEL_UAT_DATA_DIR` (bawaan `/data/uat`), `WEB_CONCURRENCY` (bawaan 2) dan
`GUNICORN_THREADS` (bawaan 8).

**Cek bahwa service ini memang mode UAT:** buka `https://<domain>/status-uat/`.
Service UAT menjawab `{"mode": "uat-multi-salinan", ...}`, dan halaman depan
`https://<domain>/` berbunyi "Buka link salinan yang diberikan peneliti".
Service produksi tidak punya alamat itu (404 atau diarahkan ke login).

**Settings → Deploy → Custom Start Command harus kosong** (jangan pakai
perintah lama `python manage.py migrate ... && gunicorn ...`). Bila diisi,
gunicorn wajib memakai `--bind 0.0.0.0:$PORT`; tanpa itu Railway menampilkan
"Application failed to respond".

Perintah start tidak perlu diubah: `scripts/start_web.sh` otomatis beralih ke
`scripts/start_uat.sh` bila `MEDINTEL_UAT_MULTI=1`. Saat start, salinan yang
sudah ada hanya dimigrasi (datanya tidak diubah).

### 2. Masukkan artikel_nyata.json (tanpa commit)

Isi berita kasus K tidak boleh masuk git maupun image. Di laptop penelitian:

```powershell
cd backend
.\uat.ps1 ekspor-nyata      # membuat uat\data\artikel_nyata.json (nama sudah disamarkan)
```

Lalu pilih salah satu:

- **Halaman kontrol** (disarankan): buka `https://<domain>/kontrol/`, masuk
  dengan `MEDINTEL_UAT_ADMIN_PASSWORD`, bagian *Artikel nyata kasus K* →
  pilih berkas → **Unggah**. Berkas diperiksa (kelima kasus harus ada) lalu
  disimpan di Volume `/data/uat/artikel_nyata.json`. Halaman hanya
  menampilkan sha256-nya; isinya tidak bisa diunduh balik.
- **SSH**: `railway link` ke project UAT, lalu salin dengan `scp` lewat
  `ssh.railway.com` ke `/data/uat/artikel_nyata.json` (langkah dan nama host
  ada di <https://docs.railway.com/cli/ssh>).

### 3. Siapkan semua salinan (reset)

Di `/kontrol/`:

- **Reset semua salinan peserta**: isi D0 (bawaan hari ini), ketik `RESET`,
  klik tombol. P1..P50 dibangun ulang dengan D0 yang sama (3 salinan
  sekaligus, sekitar 17 detik per salinan, jadi sekitar 5–8 menit untuk 50
  salinan). Kemajuan dan ringkasan tampil di *Tugas latar*.
- **Salinan ahli**: tombol Reset di baris AHLI, ketik `AHLI`. Salinan ahli
  tidak pernah ikut "reset semua".

**Menambah jumlah salinan** (mis. dari 30 ke 50): ubah variabel
`MEDINTEL_UAT_COPIES`, deploy, lalu di `/kontrol/` klik **Buat N salinan
yang belum ada**. Hanya salinan baru yang dibangun; salinan lama dan hasil
pesertanya tidak disentuh. Pakai D0 yang sama dengan salinan lama supaya
sidik datanya sama. Maksimal 99 salinan.

Atau lewat Railway CLI (dijalankan di dalam container):

```
railway ssh -- python /app/manage.py uat_multi reset --semua --anchor-date 2026-12-14
railway ssh -- python /app/manage.py uat_multi reset --salinan P7
railway ssh -- python /app/manage.py uat_multi reset --yang-belum-ada --anchor-date 2026-12-14
railway ssh -- python /app/manage.py uat_multi reset --salinan AHLI
```

Bila perintah lewat `railway ssh` menjawab "Mode multi-salinan belum aktif",
awali dengan `env MEDINTEL_UAT_MULTI=1`.

Setiap reset otomatis menjalankan `uat_verify` (Instrumen F) pada salinan itu
dan menampilkan ringkasan per salinan: LOLOS/GAGAL, jumlah butir, dan sidik
data. Baris terakhir menyatakan apakah sidik data semua salinan peserta sama.

### 4. Ekspor hasil peserta (data penelitian)

- `/kontrol/` → kolom *Ekspor* → **Excel** atau **CSV** (zip) per salinan.
- CLI: `railway ssh -- python /app/manage.py uat_multi ekspor --semua` (berkas di
  `/data/uat/ekspor/<waktu>/`, unduh lewat `scp` atau `railway volume browse`).

Isi Excel:

| Lembar | Isi |
|---|---|
| Tindakan | satu baris per tindakan: waktu, asal (`peserta` = setelah reset, `data awal` = isi data beku), akun, kasus K-xx, jenis (validasi artikel, status indikasi, peringatan dini, rekomendasi/tindak lanjut, assessment, evaluasi), objek, tindakan, status sebelum/sesudah, alasan/catatan, rincian |
| Kunjungan | halaman yang dibuka peserta, klik tautan (termasuk "Buka artikel sumber"), bagian yang dibuka (mis. Riwayat Indikasi), tab, filter, dan kata kunci pencarian, dengan waktu, akun, kasus K-xx, dan kode indikasi/artikel |
| Ringkasan per tugas | perkiraan waktu pertama dan terakhir menyentuh K-01..K-05 per akun, jumlah kunjungan, klik, dan tindakan; ditambah Dashboard, Peta, dan Riwayat untuk UAT 05 |
| Status akhir | keadaan K-01..K-05 saat diekspor (validasi, status indikasi, ancaman, saran dan keputusan tindak lanjut, peringatan, rekomendasi) |
| Info | salinan, D0, waktu reset, waktu ekspor, sidik data, jumlah tindakan peserta |
| Mentah-* | semua kolom tabel riwayat untuk analisis lanjutan |

**Log kunjungan** hanya aktif di mode ini (tidak pernah di produksi atau
laptop). Isi formulir dan ketikan lain tidak dicatat, kecuali kata kunci
pencarian. Nilai filter yang berupa teks bebas ditulis `(teks)`. Pita kuning di
setiap halaman memberi tahu peserta bahwa aktivitasnya dicatat untuk
penelitian. Log tersimpan di `/data/uat/kunjungan_<salinan>.jsonl`, ikut
diarsipkan, dan dikosongkan saat salinan direset. Verify tidak tercatat.

**Arsip otomatis:** sebelum salinan direset, file SQLite, Excel hasil, dan
catatan resetnya disimpan ke `/data/uat/arsip/<SALINAN>-<waktu>/` dan bisa
diunduh di bagian *Arsip* halaman kontrol. Jadi hasil peserta tetap ada
meskipun lupa ekspor sebelum reset. Semua file ada di Volume, sehingga tidak
hilang saat redeploy.

### 5. Verify kapan saja

- `/kontrol/` → **Verify** per salinan atau **Verify semua salinan**.
- CLI: `railway ssh -- python /app/manage.py uat_multi verify --semua` dan
  `railway ssh -- python /app/manage.py uat_multi status`.

Verify tidak mengubah data (simulasi tindakan di-rollback). Setelah peserta
bekerja, sidik data salinannya memang berubah.

### 6. Selama sesi

- **Jangan deploy ulang selama sesi.** Service ber-Volume berhenti sebentar
  saat deploy.
- Satu replica saja (Volume tidak bisa dipakai bersama replica lain).
- Perkiraan kebutuhan untuk 50 peserta bersamaan: sekitar 0,4–1 GB RAM dan
  1–2 vCPU saat ramai (naikkan `GUNICORN_THREADS` ke 12 bila halaman terasa
  lambat). Volume: sekitar 3,3 MB per salinan, jadi 50 salinan + arsip tetap
  jauh di bawah 1 GB. Biaya Railway sekitar USD 5–7/bulan bila menyala terus
  (RAM USD 10/GB/bulan, CPU USD 20/vCPU/bulan, Volume USD 0,15/GB/bulan).
- **Laptop/PC dengan tampilan yang sama persis dengan Railway:** dari folder
  `backend`, jalankan `.\uat.ps1 multi` lalu buka `http://127.0.0.1:8000/`
  (login dengan `peserta_p1` dst.) dan `/kontrol/`. Data di `uat\data\multi\` (tidak ikut git),
  `artikel_nyata.json` dari `.\uat.ps1 ekspor-nyata` disalin otomatis, dan
  salinan yang belum ada dibuat sekali di awal (50 salinan, beberapa menit).
  `DATABASE_URL` diarahkan ke SQLite, jadi Postgres riset di `.env` tidak
  dipakai. Password `/kontrol/` = `MEDINTEL_UAT_ADMIN_PASSWORD` di `.env`,
  atau `Episteme-UAT-2026` bila kosong. Cara lama (`.\uat.ps1 server -Copy P1`,
  port 8001..8005) tetap ada.
