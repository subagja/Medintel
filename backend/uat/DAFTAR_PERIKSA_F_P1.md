# Instrumen F. Daftar Periksa Uji Coba Skenario – salinan P1

Data beku D0 = 08-12-2026 (tanggal reset). Kasus uji K-01, K-02, K-03, K-04, K-05 memakai artikel nyata dari database penelitian (nama warga disamarkan); artikel latar (LT/BG/IN) adalah simulasi (*.uat.example), bukan berita nyata.
Sidik data: `3766f38c2737` (harus sama di semua salinan yang direset dengan D0 yang sama).

| Skenario | Butir pemeriksaan | Cek otomatis | Hasil sistem | Peneliti | Percobaan |
|---|---|---|---|---|---|
| Umum | Kelima salinan kerja memiliki kondisi awal identik dan dapat direset. | Lolos | salinan P1 (uat_p1.sqlite3), D0 08-12-2026, sidik data 3766f38c2737 (40 baris). Bandingkan sidik antarsalinan: harus sama. | [  ] | [  ] |
| Umum | Data uji terkunci sebagai snapshot dan tidak berubah oleh penjadwal selama sesi. | Lolos | koleksi korpus beku: baru 4, duplikat 1, ditolak 1, gagal 0; kasus K-01..K-05 tidak berubah: True | [  ] | [  ] |
| Umum | Kunci jawaban K-01 sampai K-05 sudah ditulis (status awal, status validasi yang tepat, tindak lanjut yang tepat, tingkat lokasi). | Lolos | kunci jawaban K-01..K-05 lengkap (status awal, status validasi, tindak lanjut, tingkat lokasi); status awal sesuai data: True | [  ] | [  ] |
| Umum | Akun peserta aktif dan hanya dapat mengakses salinan kerjanya sendiri. | Lolos | peserta_p1 aktif dengan peran Reviewer; akun peserta lain di salinan ini: 0 (salinan kerja = database terpisah) | [  ] | [  ] |
| Umum | Instruksi setiap skenario dapat dipahami tanpa penjelasan tambahan. | Manual | diperiksa manual oleh peneliti/peserta percobaan | [  ] | [  ] |
| UAT 01 | K-01 dapat ditemukan melalui filter atau pencarian, dan status awalnya tampil. | Lolos | SIG-2026-0004 ditemukan via pencarian/filter status/filter tanggal: [True, True, True]; status awal tampil: Perlu Ditinjau | [  ] | [  ] |
| UAT 02 | Tautan artikel sumber K-02 dapat dibuka. Waktu terbit, penyakit, lokasi, dan jumlah kasus tampil. Unsur yang kosong ditandai belum tersedia. | Lolos | SIG-2026-0005: semua unsur tampil | [  ] | [  ] |
| UAT 03 | Validasi pada K-03 dapat disimpan beserta alasan, tercatat di riwayat, tidak muncul di salinan kerja lain, dan dapat direset. | Lolos | SIG-2026-0003: awal needs_review -> setelah validasi validated (HTTP 302), alasan di riwayat: True; setelah reset kembali needs_review | [  ] | [  ] |
| UAT 04 | Skor ancaman, tingkat keyakinan, dan saran tindak lanjut K-04 tampil beserta penjelasan bahwa skor adalah alat bantu. | Lolos | SIG-2026-0007: ancaman 2.40 (Tinggi), keyakinan Sedang, saran Perlu verifikasi | [  ] | [  ] |
| UAT 05 | Peta menampilkan K-05 pada tingkat wilayah yang benar beserta keterangan tingkat lokasinya. Dashboard dan riwayat dapat dibuka. | Lolos | SIG-2026-0002: 2 artikel (kejadian lanjutan); Kabupaten Jembrana di data peta kab/kota: True; keterangan tingkat lokasi tampil; dashboard HTTP 200; riwayat tampil: True | [  ] | [  ] |
| Waktu | Seluruh skenario dapat diselesaikan peserta percobaan dalam ± 30–40 menit. | Manual | diperiksa manual oleh peneliti/peserta percobaan | [  ] | [  ] |
| Waktu | Tidak ada galat, halaman kosong, atau waktu muat yang mengganggu selama uji coba. | Lolos | 7/7 halaman HTTP 200; terlama signal-workspace 0.1 dtk | [  ] | [  ] |
