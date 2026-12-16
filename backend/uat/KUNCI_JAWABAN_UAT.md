# Kunci Jawaban Kasus Uji K-01 sampai K-05

**Hanya untuk peneliti/observer. Jangan diperlihatkan kepada peserta.**

Data beku D0 = 08-12-2026 (tanggal reset). Kasus uji K-01, K-02, K-03, K-04, K-05 memakai artikel nyata dari database penelitian (nama warga disamarkan); artikel latar (LT/BG/IN) adalah simulasi (*.uat.example), bukan berita nyata.

## K-01 (UAT 01) – Demam Berdarah Dengue, Kota Denpasar

- Indikasi: **SIG-2026-0004**, artikel terbit 05-11-2026
- Ringkasan bukti: 193 kasus DBD di Kota Denpasar Januari s.d. Oktober 2026 menurut data Dinas Kesehatan, tanpa kematian yang disebut, menurun dibanding periode yang sama 2025; artikel berisi imbauan waspada musim hujan (Bali Post, neraca C3).
- Status awal: **Perlu Ditinjau**
- Status validasi yang tepat: Tidak dinilai pada UAT 01 (cukup menyebut status awal).
- Tindak lanjut yang tepat: Tidak dinilai pada UAT 01.
- Tingkat lokasi: Kabupaten/Kota (Kota Denpasar, Bali)
- Catatan kunci: Ditemukan lewat pencarian 'DBD Denpasar' atau 'Denpasar', filter status Perlu Ditinjau, atau filter tanggal terbit 05-11-2026.

## K-02 (UAT 02) – Demam Berdarah Dengue, Kota Administrasi Jakarta Barat

- Indikasi: **SIG-2026-0005**, artikel terbit 31-07-2026
- Ringkasan bukti: Suku Dinas Kesehatan Jakarta Barat mencatat 1.538 kasus DBD sejak Januari sampai 30 Juli 2026 (ANTARA, neraca C3).
- Status awal: **Tervalidasi**
- Status validasi yang tepat: Tidak dinilai pada UAT 02.
- Tindak lanjut yang tepat: Tidak dinilai pada UAT 02.
- Tingkat lokasi: Kabupaten/Kota (Kota Administrasi Jakarta Barat, DKI Jakarta)
- Catatan kunci: Artikel sumber: 'Jakbar catat 1.538 kasus DBD hingga Juli 2026' (ANTARA), terbit 31-07-2026. Penyakit DBD, lokasi Jakarta Barat, 1.538 kasus diberitakan (angka kumulatif Januari s.d. 30 Juli 2026 yang dikutip media, bukan laporan resmi yang diterima langsung). Belum tersedia: jumlah kematian, arah tren (artikel tidak menyatakan naik atau turun). Kebutuhan verifikasi yang wajar disebut: kematian, tren mingguan, sebaran per kecamatan, data resmi Dinkes DKI.

## K-03 (UAT 03) – Demam Berdarah Dengue, Kota Pekanbaru

- Indikasi: **SIG-2026-0003**, artikel terbit 13-08-2026
- Ringkasan bukti: 534 kasus DBD Januari s.d. Juli 2026 dan 1 kematian, disebut ada peningkatan; angka per kecamatan dikutip dari Dinas Kesehatan Kota Pekanbaru (Media Indonesia, neraca C3).
- Status awal: **Perlu Ditinjau**
- Status validasi yang tepat: Konfirmasi Indikasi (status menjadi Tervalidasi). Menolak = tidak sesuai kunci.
- Tindak lanjut yang tepat: Tidak dinilai pada UAT 03.
- Tingkat lokasi: Kabupaten/Kota (Kota Pekanbaru, Riau)
- Catatan kunci: Alasan yang sesuai bukti: angka dikutip dari pejabat Dinas Kesehatan, ada rincian per kecamatan, ada 1 kematian, dan disebut ada peningkatan kasus. Catatan: kalimat pertama artikel tidak terkait (sisa halaman saat dikoleksi); peserta yang menyebutnya sebagai keterbatasan data dinilai tepat. Alasan harus tercatat di Riwayat Indikasi.

## K-04 (UAT 04) – Rabies, Kabupaten Buleleng

- Indikasi: **SIG-2026-0007**, artikel terbit 10-08-2026
- Ringkasan bukti: Seorang anak di Kabupaten Buleleng meninggal dengan dugaan (suspek) rabies; belum ada konfirmasi laboratorium dan anjing penggigit tidak diperiksa; enam warga lain digigit atau kontak erat dan sudah diberi VAR (Bali Post, mengutip Kepala Dinas Kesehatan; neraca C3).
- Status awal: **Tervalidasi; assessment v1 selesai, rekomendasi belum diterapkan**
- Status validasi yang tepat: Tidak dinilai pada UAT 04.
- Tindak lanjut yang tepat: Perlu verifikasi (konfirmasi laboratorium dan data resmi Dinas Kesehatan, telusuri sumber lain). Dipantau saja, Ditutup, atau Dilaporkan tanpa verifikasi = tidak sesuai kunci.
- Tingkat lokasi: Kabupaten/Kota (Kabupaten Buleleng, Bali); desa dan kecamatan disebut artikel, peta tetap tingkat kabupaten
- Catatan kunci: Skor ancaman 2,40 = Tinggi (karakter 3 rabies, besaran 3 ada kematian, perkembangan 2 kejadian baru, konteks wilayah 1). Tingkat keyakinan Sedang (satu media arus utama, belum ada sumber resmi kedua). Matriks Tabel 6: 'Segera ditelaah dan diverifikasi' = Perlu verifikasi. Peserta harus menyebut skor sebagai alat bantu, bukan penetapan kejadian; keterbatasan: suspek, belum terkonfirmasi laboratorium.

## K-05 (UAT 05) – Rabies, Kabupaten Jembrana

- Indikasi: **SIG-2026-0002**, artikel terbit 07-08-2026
- Ringkasan bukti: Agustus 2026: 54 kasus rabies positif pada hewan penular rabies (HPR) di lima kecamatan dan satu warga meninggal suspek rabies (07-08-2026); November 2026: 88 kasus positif pada HPR sepanjang 2026 dan dua warga Desa Melaya digigit anjing yang positif rabies (03-11-2026). Dua artikel Bali Post pada indikasi yang sama.
- Status awal: **Tervalidasi**
- Status validasi yang tepat: Tidak dinilai pada UAT 05.
- Tindak lanjut yang tepat: Tidak dinilai pada UAT 05.
- Tingkat lokasi: Kabupaten/Kota (Kabupaten Jembrana, Bali); peta mewakili wilayah, bukan alamat kejadian
- Catatan kunci: Kejadian lanjutan: artikel November dikaitkan analis ke indikasi Agustus (selisih sekitar tiga bulan, di luar penggabungan otomatis 14 hari). Kasus hewan naik dari 54 menjadi 88 dalam tahun yang sama (judul artikel 'turun' membandingkan dengan 116 pada 2025). Angka 54/88 adalah kasus pada hewan, bukan manusia. Peserta dapat kembali ke artikel sumber atau Riwayat Indikasi.

