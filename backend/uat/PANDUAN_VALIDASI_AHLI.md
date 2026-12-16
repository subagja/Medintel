# Panduan Butir Validasi Ahli (Instrumen A) di Episteme-ID

Data beku D0 = 08-12-2026 (tanggal reset). Kasus uji K-01, K-02, K-03, K-04, K-05 memakai artikel nyata dari database penelitian (nama warga disamarkan); artikel latar (LT/BG/IN) adalah simulasi (*.uat.example), bukan berita nyata.

Ahli masuk dengan akun pakar_1 / pakar_2 / pakar_3 (peran Reviewer) atau uat_pimpinan untuk melihat tampilan hanya-baca.

| Bagian | Butir | Yang dinilai | Letak di aplikasi | Kasus uji / contoh data |
|---|---|---|---|---|
| A1 | 1-3 | Matriks kebutuhan, kriteria dan daftar penyakit prioritas | Menu Kebutuhan Intelijen; Prioritas Penyakit | Dokumen rancangan Bab III |
| A1 | 4-7 | Komponen, bobot, batas nilai, dan ambang skor ancaman; aturan langsung-tinggi | Assessment Ancaman > 'Panduan skor ancaman dan matriks tindak lanjut' | K-04 (2,40 Tinggi); SIG-2026-0010 DBD Bekasi (Sedang) |
| A1 | 8-9 | Pemisahan skor ancaman dan keyakinan; matriks saran tindak lanjut | Assessment Ancaman (kartu hasil: skor ancaman / keyakinan / saran) | K-04 (Tinggi x Sedang = Segera ditelaah dan diverifikasi); SIG-2026-0008 Antraks (Tinggi x Tinggi = Segera ditelaah dan dilaporkan) |
| A1 | 10 | Alur validasi analis dan status tindak lanjut | Indikasi Intelijen (Konfirmasi/Tolak + Riwayat); Assessment Ancaman (Tindak lanjut yang Anda pilih) | K-03, K-04 |
| A1 | 11 | Format laporan singkat intelijen medik | Laporan Intelijen | SIG-2026-0010 DBD Bekasi (peringatan + rekomendasi disetujui) |
| A2 | 1, 6 | Tujuan dan batas fungsi; bukan data resmi/dasar KLB | Catatan kaki semua halaman; keterangan di Indikasi Intelijen dan Assessment | Semua halaman |
| A2 | 2 | Alur artikel sampai produk intelijen | Koleksi > Validasi Artikel > Indikasi > Assessment > Peringatan Dini > Laporan | LT-01 (kotak masuk) s.d. LT-10 (siap laporan) |
| A2 | 3-5 | Kesesuaian informasi dengan sumber; penelusuran; status, keyakinan, data belum tersedia | Indikasi Intelijen > Bukti (Buka artikel sumber, 'Belum tersedia') | K-02, K-05 |
| A2 | 7-8 | Skor sebagai alat bantu; kegunaan keluaran | Assessment Ancaman; Dashboard Eksekutif; Peta Sebaran; Peta Ancaman | K-04, K-05 |
| A3-IM | 1-6 | Siklus intelijen, prioritas, keandalan sumber, laporan, rekomendasi, riwayat | Seluruh alur; Neraca Informasi (Admiralty) di Validasi Artikel; Riwayat Indikasi | K-01..K-05 (C3, batas atas media terbuka), LT-09, LT-10 |
| A3-Epi | 1-2 | Relevansi penyakit; pencocokan sinonim/istilah lokal | Validasi Artikel / Ekstraksi Entitas | LT-02 (rabies + gigitan HPR), LT-01 (DBD) |
| A3-Epi | 3-5 | Batas indikasi vs data resmi; angka diberitakan; ketelitian lokasi | Indikasi Intelijen > Bukti; Peta Sebaran (keterangan tingkat lokasi) | K-02, K-05 |
| A3-Epi | 6 | Penggabungan berita menjadi satu kejadian | Indikasi Intelijen (2 artikel pada satu indikasi); koleksi duplikat | K-05 (Agustus lalu November 2026, dikaitkan manual) |
| A3-SI | 1-4 | Fungsi tanpa galat; navigasi; label dan pesan; waktu muat | Semua menu | Hasil daftar periksa Instrumen F |
| A3-SI | 5 | Pengendalian akses sesuai peran | Login uat_pimpinan (hanya baca) vs uat_analis/uat_reviewer | Tombol ubah hilang untuk Viewer |
| A3-SI | 6 | Riwayat perubahan dan reset salinan kerja | Riwayat Indikasi; reset salinan oleh peneliti di halaman /kontrol/ (Railway, tombol Reset per salinan) | K-03 setelah divalidasi lalu reset |
