"""Korpus beku untuk validasi ahli dan UAT Episteme-ID.

SEMUA artikel di sini adalah SIMULASI yang ditulis untuk pengujian: nama
sumber diberi label "(Simulasi)", domainnya *.uat.example (domain contoh
yang tidak pernah ada di internet), dan setiap teks diakhiri catatan bahwa
artikel bukan berita nyata. Jangan menyajikannya sebagai data surveilans.

Tanggal disimpan RELATIF terhadap D0 (tanggal reset). Dengan begitu grafik
"7 hari terakhir", tren, dan peta selalu menampilkan pola yang sama setiap
kali data di-reset, kapan pun pengujian dilakukan.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta

from django.utils import timezone

SIM_NOTE = "(Artikel simulasi untuk pengujian Episteme-ID; bukan berita nyata.)"

# --------------------------------------------------------------------------
# Sumber simulasi
# --------------------------------------------------------------------------
SOURCES = (
    {
        "code": "uat-dinkes",
        "name": "Dinas Kesehatan Provinsi (Simulasi)",
        "domain": "dinkes.uat.example",
        "source_type": "government",
        "rss": True,
    },
    {
        "code": "uat-kabar",
        "name": "Kabar Nasional (Simulasi)",
        "domain": "kabarnasional.uat.example",
        "source_type": "national_media",
        "rss": False,
    },
    {
        "code": "uat-warta",
        "name": "Warta Daerah (Simulasi)",
        "domain": "wartadaerah.uat.example",
        "source_type": "local_media",
        "rss": True,
    },
    {
        "code": "uat-forum",
        "name": "Forum Warga Online (Simulasi)",
        "domain": "forumwarga.uat.example",
        "source_type": "other",
        "rss": False,
    },
)

# --------------------------------------------------------------------------
# Tahap (stage) artikel yang disiapkan oleh seed
# --------------------------------------------------------------------------
# inbox            : sudah dikoleksi + diekstraksi sistem, saran kategori AI
#                    (tersimpan), BELUM divalidasi analis.
# validated        : divalidasi analis (Valid, neraca, penyakit/lokasi utama,
#                    fakta, kategori) tapi belum dibentuk sinyal.
# signal           : + sinyal dibentuk (status Perlu Ditinjau).
# signal_validated : + sinyal divalidasi Reviewer.
# assessed         : + assessment selesai dan rekomendasinya diterapkan.
# warned           : + Peringatan Dini diterbitkan.
# recommended      : + Rekomendasi Intelijen ditetapkan (disetujui).
# closed_warning   : peringatan diterbitkan lalu ditutup (riwayat).
# merged           : artikel tervalidasi lalu digabung ke sinyal yang sudah ada
#                    (artikel lanjutan; tidak membentuk sinyal baru).
STAGES = (
    "inbox",
    "validated",
    "merged",
    "signal",
    "signal_validated",
    "assessed",
    "warned",
    "recommended",
    "closed_warning",
)


def _url(source_domain: str, slug: str) -> str:
    return f"https://{source_domain}/berita/{slug}"


_DOMAIN = {s["code"]: s["domain"] for s in SOURCES}


def _a(**kwargs):
    kwargs.setdefault("url", _url(_DOMAIN[kwargs["source"]], kwargs["key"].lower()))
    kwargs.setdefault("hour", 8)
    return kwargs


# Assessment memakai skor ancaman model instrumen (4 komponen, nilai 1-3).
# Nilai komponen diambil dari saran sistem (suggest_threat_components) lalu
# ditimpa oleh `override` bila analis menilai lain. completeness/consistency
# dipakai untuk skor keyakinan (terpisah dari skor ancaman).
def threat(completeness=0.8, consistency=0.8, **override):
    return dict(completeness=completeness, consistency=consistency, override=override)


# --------------------------------------------------------------------------
# Artikel yang dimuat oleh seed (urutan = urutan proses = urutan kode)
# --------------------------------------------------------------------------
# analyst: keputusan analis yang diterapkan seed untuk tahap >= validated
#   category  : case_event | risk_indicator | prevention_response
#   admiralty : (reliabilitas A-F, kredibilitas 1-6)
#   disease   : kode Disease utama
#   location  : kode Location utama
#   fact      : nilai fakta setelah koreksi analis
ARTICLES = (
    # ---- Latar tren DBD Jawa Timur (mengisi peta, tren, prioritas penyakit)
    _a(
        key="BG-01", source="uat-warta", days_ago=12, stage="validated",
        title="Kasus DBD di Kota Malang tercatat 30 kasus dalam sepekan",
        content=(
            "MALANG - Dinas Kesehatan Kota Malang mencatat 30 kasus demam "
            "berdarah dengue (DBD) dalam sepekan terakhir. Jumlah ini relatif "
            "stabil dibanding pekan sebelumnya. Petugas puskesmas terus "
            "melakukan pemantauan jentik di permukiman warga."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("B", 2), disease="demam-berdarah-dengue",
                     location="35.73", fact=dict(case_count=30, death_count=None, trend="stable")),
    ),
    _a(
        key="BG-02", source="uat-warta", days_ago=10, stage="validated",
        title="Sidoarjo laporkan 25 kasus demam berdarah",
        content=(
            "SIDOARJO - Dinas Kesehatan Kabupaten Sidoarjo melaporkan 25 kasus "
            "demam berdarah dengue sepanjang pekan ini. Belum ada laporan "
            "kematian. Warga diminta menguras penampungan air secara rutin."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("B", 2), disease="demam-berdarah-dengue",
                     location="35.15", fact=dict(case_count=25, death_count=None, trend="stable")),
    ),
    _a(
        key="BG-03", source="uat-kabar", days_ago=4, stage="validated",
        title="Kasus DBD di Sidoarjo naik menjadi 58 kasus",
        content=(
            "SIDOARJO - Kasus demam berdarah dengue di Kabupaten Sidoarjo "
            "meningkat menjadi 58 kasus dalam sepekan, naik dua kali lipat dari "
            "pekan sebelumnya. Dinas Kesehatan menambah kegiatan fogging di "
            "kecamatan dengan kasus terbanyak."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("B", 2), disease="demam-berdarah-dengue",
                     location="35.15", fact=dict(case_count=58, death_count=None, trend="increasing")),
    ),
    _a(
        key="BG-04", source="uat-kabar", days_ago=2, stage="validated",
        title="DBD Kota Malang melonjak, 61 kasus dan satu pasien meninggal",
        content=(
            "MALANG - Kasus demam berdarah dengue di Kota Malang melonjak "
            "menjadi 61 kasus dalam sepekan. Satu pasien anak meninggal dunia. "
            "Dinas Kesehatan Kota Malang menyiagakan rumah sakit rujukan."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("B", 2), disease="demam-berdarah-dengue",
                     location="35.73", fact=dict(case_count=61, death_count=1, trend="increasing")),
    ),
    # ---- Riwayat: peringatan yang sudah ditutup
    _a(
        key="BG-05", source="uat-dinkes", days_ago=13, stage="closed_warning", issued_days_ago=12,
        scores=threat(completeness=0.7, consistency=0.7),
        title="Malaria di Kabupaten Jayapura: 64 kasus dalam sebulan",
        content=(
            "SENTANI - Dinas Kesehatan Kabupaten Jayapura mencatat 64 kasus "
            "malaria dalam sebulan terakhir, meningkat setelah musim hujan. "
            "Kelambu berinsektisida dibagikan kepada warga."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("A", 2), disease="malaria",
                     location="91.03", fact=dict(case_count=64, death_count=None, trend="increasing")),
    ),
    # ---- LT-01..05: latar, kotak masuk Validasi Artikel (bahan butir ahli)
    _a(
        key="LT-01", source="uat-warta", days_ago=1, stage="inbox",
        title="Kasus DBD di Surabaya melonjak, dua anak meninggal",
        content=(
            "SURABAYA - Dinas Kesehatan Kota Surabaya mencatat 120 kasus demam "
            "berdarah dengue (DBD) sepanjang pekan ini, meningkat dibanding "
            "pekan sebelumnya yang hanya 64 kasus. Dua pasien anak meninggal "
            "dunia. Kepala Dinas Kesehatan mengimbau warga melakukan "
            "pemberantasan sarang nyamuk. Fogging dilakukan di tiga kecamatan."
        ),
        ai_category="case_event",
    ),
    _a(
        key="LT-02", source="uat-dinkes", days_ago=1, stage="inbox",
        title="Empat kasus rabies di Kabupaten Sikka, tiga meninggal",
        content=(
            "MAUMERE - Dinas Kesehatan Kabupaten Sikka, Nusa Tenggara Timur, "
            "mengonfirmasi 4 kasus rabies pada manusia, tiga di antaranya "
            "meninggal dunia. Selain itu tercatat 45 kasus gigitan hewan "
            "penular rabies selama bulan ini. Pemerintah daerah menyiapkan "
            "vaksinasi anjing secara massal."
        ),
        ai_category="case_event",
    ),
    _a(
        key="LT-03", source="uat-kabar", days_ago=1, stage="inbox",
        title="Tips menjaga daya tahan tubuh saat musim hujan",
        content=(
            "JAKARTA - Musim hujan identik dengan cuaca lembap. Ahli gizi "
            "menyarankan konsumsi buah dan sayur, tidur cukup, serta olahraga "
            "ringan agar daya tahan tubuh tetap terjaga. Minum air putih "
            "minimal delapan gelas sehari juga dianjurkan."
        ),
        ai_category="uncertain",
    ),
    _a(
        key="LT-04", source="uat-warta", days_ago=2, stage="inbox",
        title="Cakupan imunisasi campak-rubella di Kabupaten Bogor capai 92 persen",
        content=(
            "BOGOR - Dinas Kesehatan Kabupaten Bogor menyebut cakupan "
            "imunisasi campak-rubella pada anak usia sekolah telah mencapai 92 "
            "persen. Kegiatan imunisasi kejar dilanjutkan di sekolah dan "
            "posyandu hingga akhir bulan."
        ),
        ai_category="prevention_response",
    ),
    _a(
        key="LT-05", source="uat-forum", days_ago=1, stage="inbox",
        title="Warga Garut resah, isu banyak warga diare usai hajatan",
        content=(
            "Beredar pesan berantai bahwa puluhan warga di Kabupaten Garut "
            "mengalami diare setelah menghadiri hajatan. Belum ada keterangan "
            "resmi dari puskesmas maupun dinas kesehatan. Sejumlah warga "
            "menyebut kabar tersebut belum tentu benar."
        ),
        ai_category="uncertain",
    ),
    # ---- LT-06: artikel valid, siap dibentuk sinyal
    _a(
        key="LT-06", source="uat-dinkes", days_ago=2, stage="validated",
        title="Leptospirosis di Kota Semarang: 14 kasus, 2 meninggal",
        content=(
            "SEMARANG - Dinas Kesehatan Kota Semarang mencatat 14 kasus "
            "leptospirosis pascabanjir, dua di antaranya meninggal dunia. "
            "Warga diminta memakai sepatu bot saat membersihkan rumah dan "
            "segera berobat bila demam."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("A", 2), disease="leptospirosis",
                     location="33.74", fact=dict(case_count=14, death_count=2, trend="unknown")),
    ),
    # ---- K-05 (UAT 05): sinyal DBD Kota Bandung + artikel lanjutan yang
    # sudah digabung ke sinyal yang sama (kejadian lanjutan).
    _a(
        key="K-05", source="uat-kabar", days_ago=6, stage="signal_validated",
        title="Kasus DBD di Kota Bandung meningkat jadi 40 kasus",
        content=(
            "BANDUNG - Kasus demam berdarah dengue di Kota Bandung meningkat "
            "menjadi 40 kasus dalam sepekan. Dinas Kesehatan Kota Bandung "
            "meminta warga mewaspadai genangan air."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("B", 2), disease="demam-berdarah-dengue",
                     location="32.73", fact=dict(case_count=40, death_count=None, trend="increasing")),
    ),
    _a(
        key="K-05B", source="uat-dinkes", days_ago=3, stage="merged",
        title="Dinkes Kota Bandung: kasus DBD bertambah menjadi 52",
        content=(
            "BANDUNG - Dinas Kesehatan Kota Bandung mencatat 52 kasus demam "
            "berdarah dengue hingga pekan ini, bertambah dari laporan "
            "sebelumnya. Pemeriksaan jentik diperluas ke seluruh kelurahan."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("A", 2), disease="demam-berdarah-dengue",
                     location="32.73", fact=dict(case_count=52, death_count=None, trend="increasing")),
    ),
    # ---- K-03 (UAT 03): sinyal Perlu Ditinjau, bukti kuat -> kunci: Tervalidasi
    _a(
        key="K-03", source="uat-dinkes", days_ago=3, stage="signal",
        title="Tiga kasus difteri di Kabupaten Garut, satu anak meninggal",
        content=(
            "GARUT - Dinas Kesehatan Kabupaten Garut mengonfirmasi 3 kasus "
            "difteri pada anak usia sekolah, satu di antaranya meninggal "
            "dunia. Penyelidikan epidemiologi dan pemberian profilaksis kepada "
            "kontak erat sedang dilakukan."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("A", 1), disease="difteri",
                     location="32.05", fact=dict(case_count=3, death_count=1, trend="new_occurrence")),
    ),
    # ---- K-01 (UAT 01): sinyal Perlu Ditinjau yang harus ditemukan peserta
    _a(
        key="K-01", source="uat-warta", days_ago=5, stage="signal",
        title="Lima warga Depok diduga terserang chikungunya",
        content=(
            "DEPOK - Lima warga di satu RW di Kota Depok diduga terserang "
            "chikungunya setelah mengalami demam dan nyeri sendi. Puskesmas "
            "setempat belum memastikan diagnosis karena hasil laboratorium "
            "belum keluar."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("C", 3), disease="chikungunya",
                     location="32.76", fact=dict(case_count=5, death_count=None, trend="unknown")),
    ),
    # ---- K-02 (UAT 02): sinyal tervalidasi, ditelusuri ke artikel sumber;
    # LT-07: sinyal tervalidasi latar
    _a(
        key="K-02", source="uat-kabar", days_ago=4, stage="signal_validated",
        title="Kasus campak di Kota Makassar meningkat jadi 37 kasus",
        content=(
            "MAKASSAR - Dinas Kesehatan Kota Makassar mencatat 37 kasus campak "
            "pada anak, meningkat dibanding bulan lalu. Sebagian besar kasus "
            "belum mendapat imunisasi lengkap. Imunisasi kejar disiapkan."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("B", 2), disease="campak",
                     location="73.71", fact=dict(case_count=37, death_count=None, trend="increasing")),
    ),
    _a(
        key="LT-07", source="uat-warta", days_ago=3, stage="signal_validated",
        title="18 warga Cianjur dirawat karena diare akut",
        content=(
            "CIANJUR - Sebanyak 18 warga Kabupaten Cianjur dirawat di puskesmas "
            "karena diare akut. Petugas mengambil sampel air sumur untuk "
            "diperiksa. Kondisi seluruh pasien dilaporkan membaik."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("B", 3), disease="diare-akut",
                     location="32.03", fact=dict(case_count=18, death_count=None, trend="unknown")),
    ),
    # ---- K-04 (UAT 04): assessment selesai, rekomendasi BELUM diterapkan.
    # Ancaman tinggi (rabies + kematian, aturan langsung-tinggi) tetapi
    # keyakinan rendah (forum warga, belum ada keterangan resmi).
    _a(
        key="K-04", source="uat-forum", days_ago=2, stage="assessed",
        apply_recommendation=False,
        scores=threat(completeness=0.4, consistency=0.4),
        title="Warga Manggarai Barat meninggal, diduga rabies setelah digigit anjing",
        content=(
            "LABUAN BAJO - Seorang warga Kabupaten Manggarai Barat meninggal "
            "dunia, diduga akibat rabies setelah digigit anjing dua pekan lalu. "
            "Keluarga menyebut korban sempat demam dan takut air. Ini kematian "
            "pertama yang diduga rabies di desa tersebut tahun ini. Belum ada "
            "keterangan resmi dari puskesmas maupun dinas kesehatan setempat."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("D", 4), disease="rabies",
                     location="53.15", fact=dict(case_count=1, death_count=1, trend="new_occurrence")),
    ),
    # ---- LT-08: assessment ancaman tinggi diterapkan, menunggu penerbitan PD
    _a(
        key="LT-08", source="uat-dinkes", days_ago=2, stage="assessed",
        scores=threat(),
        title="Antraks meluas di Kabupaten Demak, 12 kasus dan 2 meninggal",
        content=(
            "DEMAK - Dinas Kesehatan Kabupaten Demak mencatat 12 kasus antraks "
            "pada manusia, dua di antaranya meninggal dunia. Kasus meluas ke "
            "tiga desa setelah warga mengonsumsi daging ternak sakit. "
            "Pemerintah daerah menutup sementara lalu lintas ternak."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("A", 2), disease="antraks",
                     location="33.21", fact=dict(case_count=12, death_count=2, trend="spreading")),
    ),
    # ---- LT-09: Peringatan Dini Tinggi sudah terbit, menunggu rekomendasi
    _a(
        key="LT-09", source="uat-dinkes", days_ago=6, stage="warned", issued_days_ago=5,
        scores=threat(regional_context=3),
        title="Pertusis di Kabupaten Bandung: 22 kasus, satu bayi meninggal",
        content=(
            "SOREANG - Dinas Kesehatan Kabupaten Bandung melaporkan 22 kasus "
            "pertusis, satu bayi meninggal dunia. Kasus terpusat di dua "
            "kecamatan dengan cakupan imunisasi rendah."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("A", 2), disease="pertusis",
                     location="32.04", fact=dict(case_count=22, death_count=1, trend="increasing")),
    ),
    # ---- LT-10: PD Waspada + rekomendasi disetujui, siap dibuat laporan
    _a(
        key="LT-10", source="uat-kabar", days_ago=8, stage="recommended", issued_days_ago=7,
        scores=threat(completeness=0.7, consistency=0.7),
        title="Kasus DBD di Kota Bekasi meningkat jadi 75 kasus",
        content=(
            "BEKASI - Kasus demam berdarah dengue di Kota Bekasi meningkat "
            "menjadi 75 kasus dalam sepekan. Dinas Kesehatan Kota Bekasi "
            "menggencarkan gerakan satu rumah satu jumantik."
        ),
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("B", 2), disease="demam-berdarah-dengue",
                     location="32.75", fact=dict(case_count=75, death_count=None, trend="increasing")),
    ),

)


# --------------------------------------------------------------------------
# Korpus koleksi: BELUM ada di database; diputar ulang oleh crawler
# beku ketika penguji menjalankan Koleksi Terpadu pada mode UAT.
# --------------------------------------------------------------------------
INCOMING_ARTICLES = (
    _a(
        key="IN-01", source="uat-dinkes", days_ago=0,
        title="Dua kasus difteri ditemukan di Kabupaten Cianjur",
        content=(
            "CIANJUR - Dinas Kesehatan Kabupaten Cianjur menemukan 2 kasus "
            "difteri pada anak. Kontak erat diberi profilaksis dan imunisasi "
            "ulang dijadwalkan."
        ),
    ),
    _a(
        key="IN-02", source="uat-dinkes", days_ago=1,
        title="Satu kasus difteri dilaporkan di Kota Depok",
        content=(
            "DEPOK - Dinas Kesehatan Kota Depok melaporkan 1 kasus difteri "
            "pada anak usia tujuh tahun. Pasien dirawat di rumah sakit rujukan "
            "dan dalam kondisi stabil."
        ),
    ),
    _a(
        key="IN-03", source="uat-warta", days_ago=0,
        title="Kasus DBD di Kota Surabaya bertambah, rumah sakit siaga",
        content=(
            "SURABAYA - Rumah sakit di Kota Surabaya menyiagakan ruang rawat "
            "tambahan karena kasus demam berdarah dengue terus bertambah. "
            "Dinas Kesehatan mencatat 134 kasus pekan ini."
        ),
    ),
    _a(
        key="IN-04", source="uat-warta", days_ago=1,
        title="Puskesmas di Kota Bekasi gelar imunisasi kejar difteri",
        content=(
            "BEKASI - Puskesmas di Kota Bekasi menggelar imunisasi kejar "
            "difteri untuk anak sekolah dasar. Orang tua diminta membawa buku "
            "kesehatan ibu dan anak."
        ),
    ),
    # Duplikat: URL sama dengan artikel latar LT-06 yang sudah ada
    # (bukan kasus K, sehingga kasus uji tidak tersentuh koleksi).
    _a(
        key="IN-05", source="uat-dinkes", days_ago=2,
        url=_url("dinkes.uat.example", "lt-06"),
        title="Leptospirosis di Kota Semarang: 14 kasus, 2 meninggal",
        content=(
            "SEMARANG - Dinas Kesehatan Kota Semarang mencatat 14 kasus "
            "leptospirosis pascabanjir, dua di antaranya meninggal dunia. "
            "Warga diminta memakai sepatu bot saat membersihkan rumah dan "
            "segera berobat bila demam."
        ),
    ),
    # Ditolak: URL halaman indeks/tag, bukan artikel (di luar pola allow).
    _a(
        key="IN-06", source="uat-warta", days_ago=0,
        url="https://wartadaerah.uat.example/tag/kesehatan",
        title="Kumpulan berita kesehatan",
        content=(
            "Halaman indeks berisi daftar tautan berita kesehatan terbaru dari "
            "berbagai daerah tanpa isi artikel."
        ),
    ),
)


def article_content(spec) -> str:
    return f"{spec['content']}\n\n{SIM_NOTE}"


def published_at_for(spec, *, now=None, anchor=None):
    """Waktu terbit = (D0 - days_ago) pukul `hour` waktu lokal."""
    tz = timezone.get_current_timezone()
    if anchor is None:
        now = now or timezone.now()
        anchor = timezone.localtime(now, tz).date()
    day = anchor - timedelta(days=spec["days_ago"])
    return timezone.make_aware(datetime.combine(day, time(spec.get("hour", 8), 0)), tz)


def article_by_key(key):
    for spec in ARTICLES:
        if spec["key"] == key:
            return spec
    raise KeyError(key)
