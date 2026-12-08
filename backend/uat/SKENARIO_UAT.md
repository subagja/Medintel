# Instrumen B. Skenario UAT Episteme-ID (data beku)

Data beku D0 = 08-12-2026 (tanggal reset). Semua artikel dan sumber adalah simulasi (*.uat.example), bukan berita nyata.

Isi instruksi sudah disesuaikan dengan kasus uji pada salinan kerja. Kunci jawaban ada di KUNCI_JAWABAN_UAT.md (jangan diberikan kepada peserta).

## Akun

| Akun | Peran | Kegunaan |
|---|---|---|
| uat_master | Admin | Master Admin (superuser): menyetujui saran AI langsung, kelola semua |
| uat_admin | Admin | Admin: kelola pengguna, sumber, koleksi |
| uat_analis | Analyst | Analis: koleksi, validasi artikel, bentuk sinyal, assessment |
| uat_reviewer | Reviewer | Reviewer: konfirmasi sinyal, terbitkan peringatan, setujui rekomendasi |
| uat_pimpinan | Viewer | Pimpinan/eksekutif (hanya baca): dashboard eksekutif, peta, laporan |
| pakar_1 | Reviewer | Validator ahli 1 |
| pakar_2 | Reviewer | Validator ahli 2 |
| pakar_3 | Reviewer | Validator ahli 3 |
| peserta_p1 | Reviewer | Peserta UAT P1: menelusuri, memvalidasi indikasi, menerapkan assessment |

Akun peserta_p1 .. peserta_p5 hanya ada di salinan kerjanya sendiri (P1..P5 memakai database terpisah).

## Skenario

| Skenario | Tujuan | Kasus uji | Instruksi kepada peserta | Kriteria berhasil |
|---|---|---|---|---|
| UAT 01. Menemukan dan Membuka Indikasi | Menilai apakah peserta dapat menemukan indikasi tertentu dan memahami status awalnya. | K-01 (SIG-2026-0004) | “Temukan indikasi mengenai Chikungunya di Kota Depok yang terbit pada 03-12-2026, lalu buka rinciannya. Sebutkan status indikasi tersebut saat ini.” | Kasus yang dibuka adalah K-01 (SIG-2026-0004) pada salinan kerja peserta. • Peserta dapat menyebutkan status awal kasus. • Tidak memerlukan bantuan substantif. |
| UAT 02. Menelusuri Informasi dan Sumber | Menilai apakah peserta dapat menelusuri informasi indikasi sampai ke artikel sumber dan membedakan isi artikel dari hasil interpretasi sistem. | K-02 (SIG-2026-0005) | “Untuk indikasi SIG-2026-0005 (Campak, Kota Makassar), tunjukkan artikel sumbernya, waktu terbit, penyakit, lokasi, dan jumlah kasus yang diberitakan. Sebutkan informasi apa yang belum tersedia.” | Peserta membuka artikel sumber dan menunjukkan waktu, penyakit, lokasi, dan fakta utama. • Peserta menyebutkan bahwa jumlah kasus adalah angka yang diberitakan, bukan angka resmi. • Peserta mengenali unsur yang belum tersedia sebagai kebutuhan verifikasi. |
| UAT 03. Melakukan Validasi Indikasi | Menilai apakah peserta dapat memvalidasi indikasi berdasarkan bukti, bukan sekadar menekan tombol. | K-03 (SIG-2026-0003) | “Tinjau bukti pada indikasi SIG-2026-0003 (Difteri, Kabupaten Garut), lalu tetapkan status validasi yang menurut Anda paling tepat dan tuliskan alasannya.” | Peserta menemukan dan menyelesaikan fungsi validasi pada salinan kerjanya. • Status yang dipilih sesuai dengan bukti pada kunci kasus K-03. • Alasan singkat tertulis dan tercatat pada riwayat. |
| UAT 04. Menilai Assessment dan Tindak Lanjut | Menilai apakah peserta memahami skor ancaman dan tingkat keyakinan sebagai alat bantu serta dapat menentukan tindak lanjut awal. | K-04 (SIG-2026-0007) | “Baca penilaian ancaman dan tingkat keyakinan pada indikasi SIG-2026-0007 (Rabies, Kabupaten Manggarai Barat). Jelaskan artinya, lalu tentukan tindak lanjut yang Anda sarankan.” | Peserta menjelaskan skor sebagai alat bantu, bukan penetapan kejadian. • Peserta mengenali keterbatasan informasi (misalnya keyakinan rendah). • Tindak lanjut yang dipilih (verifikasi, pantau, telusuri sumber lain, atau laporkan) sesuai dengan kunci kasus. |
| UAT 05. Memahami Dashboard, Peta, dan Riwayat | Menilai apakah peserta dapat memakai dashboard, peta, dan riwayat untuk memahami konteks kejadian tanpa salah menafsirkan lokasi. | K-05 (SIG-2026-0002) | “Gunakan dashboard, peta, atau riwayat untuk menjelaskan konteks indikasi SIG-2026-0002 (DBD, Kota Bandung): apakah kejadian baru atau lanjutan, dan di wilayah mana diberitakan.” | Peserta menunjukkan konteks tambahan yang relevan, bukan sekadar membuka tampilan. • Peserta memahami bahwa titik peta mewakili tingkat wilayah yang disebut artikel, bukan alamat kejadian. • Peserta dapat kembali ke sumber atau riwayat perubahan status. |
