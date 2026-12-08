# Data beku untuk Validasi Ahli dan UAT

Folder ini berisi semua yang dibutuhkan untuk menjalankan Episteme-ID dengan
data uji yang **selalu sama** setiap kali di-reset.

## Cara pakai (laptop Windows, dari folder `backend`)

```powershell
.\uat.ps1 reset     # hapus DB UAT, isi ulang data beku, verifikasi, buat tabel
.\uat.ps1 server    # web + worker koleksi pada mode UAT (http://127.0.0.1:8000)
.\uat.ps1 verify    # cek otomatis 19 skenario
.\uat.ps1 tabel     # perbarui SKENARIO_UAT.md / .csv
```

Hentikan server sebelum `reset`. Database UAT terpisah (`uat/uat.sqlite3`,
tidak di-commit), jadi data kerja di Postgres tidak tersentuh. Perintah
`uat_reset` menolak berjalan bila nama database tidak mengandung `uat`.

Password semua akun uji: `Episteme-UAT-2026` (ganti lewat
`MEDINTEL_UAT_PASSWORD` atau `--password`, wajib diganti bila dipakai online).

## Isi data

- 4 sumber simulasi (`*.uat.example`) dan 20 artikel simulasi. Semua teks
  diakhiri catatan "bukan berita nyata"; jangan disajikan sebagai data surveilans.
- Tanggal relatif terhadap **D0** (tanggal reset), sehingga grafik "7 hari
  terakhir", tren, dan peta tampil sama kapan pun pengujian dilakukan.
  Kunci D0 ke tanggal tertentu dengan `.\uat.ps1 reset -AnchorDate 2026-12-10`.
- Artikel dimasukkan lewat ingestion dan extractor rule-based sistem, lalu
  dimajukan ke tahapnya dengan service aplikasi yang sama dengan halaman web.
  Hasilnya, kode yang terbentuk selalu sama:

| Kode | Isi | Keadaan setelah reset |
|---|---|---|
| SIG-xxxx-0001 / PD-xxxx-0001 | Malaria Kab. Jayapura | Peringatan Waspada, sudah ditutup (riwayat) |
| SIG-xxxx-0002 | DBD Kota Bandung | Tervalidasi (target penggabungan UAT-08) |
| SIG-xxxx-0003 | Difteri Kab. Garut | Perlu Ditinjau (UAT-09) |
| SIG-xxxx-0004 | Chikungunya Kota Depok | Perlu Ditinjau, bukti lemah (UAT-10) |
| SIG-xxxx-0005 | Campak Kota Makassar | Tervalidasi, menunggu assessment (UAT-11) |
| SIG-xxxx-0006 | Diare Akut Kab. Cianjur | Tervalidasi, menunggu assessment (UAT-12) |
| SIG-xxxx-0007 | Antraks Kab. Demak | Assessment Kritis diterapkan, PD belum terbit (UAT-13) |
| SIG-xxxx-0008 / PD-xxxx-0002 | Pertusis Kab. Bandung | Peringatan Tinggi aktif (UAT-14) |
| SIG-xxxx-0009 / PD-xxxx-0003 / RI-xxxx-0001 | DBD Kota Bekasi | Peringatan Waspada + rekomendasi disetujui (UAT-15) |

`xxxx` = tahun saat reset.

## Mode UAT

`MEDINTEL_UAT_MODE=1` (diset otomatis oleh `uat.ps1`):

- **Koleksi**: tidak ada akses internet. Koleksi Terpadu memutar ulang korpus
  beku (`apps/uat/corpus.py`, `INCOMING_ARTICLES`) melalui ingestion sungguhan:
  selalu 4 baru, 1 duplikat, 1 ditolak.
- **AI** (`MEDINTEL_AI_MODE`, bawaan `replay`): jawaban diambil dari
  `uat/ai_cache.json`; bila belum ada, AI tidak dipanggil dan langkah dilakukan
  manual. Untuk merekam jawaban sekali: `MEDINTEL_AI_MODE=record` (butuh
  `ANTHROPIC_API_KEY`), lalu commit `ai_cache.json`. `off` mematikan AI total.
- Pita kuning "Mode UAT" tampil di semua halaman.

## Berkas

- `SKENARIO_UAT.md` / `.csv`: tabel skenario (data pemicu, langkah, hasil yang
  diharapkan, hasil verifikasi sistem, kolom isian penguji) untuk lampiran.
- `ai_cache.json`: cache jawaban AI.
- Kode: `apps/uat/` (`corpus.py` data, `seed.py` pembentuk data,
  `scenarios.py` skenario + pemeriksaan otomatis).
