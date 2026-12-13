# Data beku untuk Validasi Ahli dan UAT

Data uji ini mengikuti dokumen *Instrumen Validasi Ahli dan UAT* (Instrumen A–F)
dan **selalu sama** setiap kali di-reset.

## Cara pakai (laptop Windows, dari folder `backend`)

```powershell
.\uat.ps1 ekspor-nyata         # SEKALI: salin isi artikel nyata kasus K dari DB penelitian
.\uat.ps1 reset-semua          # reset salinan kerja P1..P5 sekaligus (D0 = hari ini)
.\uat.ps1 server -Copy P1      # salinan peserta P1 di http://127.0.0.1:8001
.\uat.ps1 reset -Copy P1       # reset ulang satu salinan setelah sesinya
.\uat.ps1 reset -Copy AHLI     # salinan untuk validasi ahli (port 8010)
.\uat.ps1 verify -Copy P1      # daftar periksa Instrumen F
.\uat.ps1 tabel                # skenario, kunci jawaban, panduan ahli
.\uat.ps1 multi                # SAMA dengan Railway: /p1/../p50/, /ahli/, /kontrol/ di port 8000
```

- **Salinan kerja** = database SQLite terpisah (`uat/uat_p1.sqlite3` dst., tidak
  di-commit). Validasi peserta P1 tidak muncul di salinan lain, dan data kerja
  di Postgres tidak tersentuh. `uat_reset` menolak berjalan bila nama database
  tidak mengandung `uat`.
- Akun `peserta_p1` .. `peserta_p5` (peran Reviewer) hanya ada di salinannya
  sendiri. Kasus K-01 dan K-03 ditugaskan ke peserta itu.
- Server UAT tidak menjalankan worker koleksi, jadi kasus K-01..K-05 tidak
  berubah selama sesi.
- Password semua akun: `Episteme-UAT-2026` (ganti lewat `MEDINTEL_UAT_PASSWORD`).

**Online (Railway, banyak peserta bersamaan):** satu service dengan salinan
`/p1/` .. `/p50/` dan `/ahli/`, halaman peneliti `/kontrol/` untuk reset,
verify, ekspor Excel/CSV, dan unggah `artikel_nyata.json`. Langkahnya di
`DEPLOY.md` bagian "Mode UAT di Railway" (perintah `manage.py uat_multi`).

## Kasus uji (Instrumen B)

Kelima kasus memakai **artikel nyata** dari database penelitian (subbab 3.4).

| Kasus | Skenario | Artikel nyata | Keadaan setelah reset |
|---|---|---|---|
| K-01 | UAT 01 Menemukan dan membuka indikasi | DBD Kota Denpasar (Bali Post, 05-11-2026) | Perlu Ditinjau |
| K-02 | UAT 02 Menelusuri informasi dan sumber | DBD Jakarta Barat (ANTARA, 31-07-2026) | Tervalidasi; kematian dan tren belum tersedia |
| K-03 | UAT 03 Melakukan validasi indikasi | DBD Kota Pekanbaru (Media Indonesia, 13-08-2026) | Perlu Ditinjau (kunci: dikonfirmasi) |
| K-04 | UAT 04 Menilai assessment dan tindak lanjut | Rabies Kab. Buleleng (Bali Post, 10-08-2026) | Ancaman 2,40 Tinggi, keyakinan Sedang, saran Perlu verifikasi; belum diterapkan |
| K-05 | UAT 05 Dashboard, peta, dan riwayat | Rabies Kab. Jembrana (Bali Post, Agustus + November 2026) | Tervalidasi; 2 artikel = kejadian lanjutan |

**Isi berita tidak disimpan di repositori** (hak cipta penerbit). Repositori hanya
menyimpan metadata dan keputusan analis (`apps/uat/corpus.py`). Isinya disalin
oleh `.\uat.ps1 ekspor-nyata` (perintah `uat_export_real`, hanya membaca
database penelitian dari `backend\.env`) ke `uat/data/artikel_nyata.json`.
Nama warga (korban, kontak) disamarkan memakai daftar lokal
`uat/data/samaran.json` sesuai subbab 3.7. Folder `uat/data/` tidak ikut git.
Tanpa berkas itu `uat_reset` berhenti dengan pesan yang menyuruh menjalankan
ekspor dulu.

Data latar (LT-xx, BG-xx, IN-xx) tetap **simulasi** (`*.uat.example`, berlabel)
dan mengisi kotak masuk validasi, peta, dashboard, dan riwayat: Malaria
Jayapura (peringatan ditutup), Antraks Demak (ancaman tinggi), Pertusis Kab.
Bandung (peringatan Tinggi), DBD Bekasi (peringatan Waspada + rekomendasi
disetujui), tren DBD Malang/Sidoarjo, dan artikel inbox. Jangan sajikan data
latar sebagai data surveilans.

## Skor ancaman (model instrumen)

Mengikuti Bab III proposal: rubrik Tabel 5 (empat komponen bernilai 1–3:
karakter penyakit 35%, besaran 25%, perkembangan 20%, konteks wilayah 20%),
rendah 1,00–1,69, sedang 1,70–2,29, tinggi 2,30–3,00, aturan langsung-tinggi
(kasus pertama di Indonesia atau PHEIC). Tingkat keyakinan dihitung terpisah;
matriks Tabel 6 memberi saran yang dipetakan ke status Ditutup, Dipantau,
Perlu verifikasi, Dilaporkan. Semuanya ada di
`apps/assessments/services/threat.py`.

## Berkas yang dibuat `uat_scenarios`

- `SKENARIO_UAT.md` / `.csv`: Instrumen B dengan kasus dan instruksi terisi.
- `KUNCI_JAWABAN_UAT.md`: kunci K-01..K-05 (hanya untuk peneliti).
- `PANDUAN_VALIDASI_AHLI.md`: letak tiap butir Instrumen A di aplikasi.
- `DAFTAR_PERIKSA_F_Px.md`: hasil pemeriksaan otomatis Instrumen F per salinan,
  termasuk "sidik data" untuk memastikan kelima salinan identik.

## Mode UAT

`MEDINTEL_UAT_MODE=1` (diset otomatis oleh `uat.ps1`):

- **Koleksi**: tidak ada akses internet. Koleksi Terpadu memutar ulang korpus
  beku (`apps/uat/corpus.py`, `INCOMING_ARTICLES`): selalu 4 baru, 1 duplikat,
  1 ditolak, tanpa menyentuh kasus K.
- **AI** (`MEDINTEL_AI_MODE`, bawaan `replay`): jawaban diambil dari
  `uat/ai_cache.json`; bila belum ada, AI tidak dipanggil.
- Pita kuning "Mode UAT · salinan kerja Px" tampil di semua halaman.
