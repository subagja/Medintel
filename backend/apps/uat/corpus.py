"""Korpus beku untuk validasi ahli dan UAT Episteme-ID.

Dua jenis artikel:

* Kasus uji K-01..K-05 adalah ARTIKEL NYATA (subbab 3.4 naskah: "lima
  working copy dibuat dari kasus nyata") yang sudah dikoleksi aplikasi ke
  database penelitian. Di repositori hanya disimpan metadata (sumber, URL,
  judul, waktu terbit) dan keputusan analis. Isi beritanya TIDAK disimpan di
  repositori (hak cipta penerbit); isi dibaca dari berkas lokal
  uat/data/artikel_nyata.json yang dibuat di komputer peneliti oleh
  `python manage.py uat_export_real` dari database penelitian, dengan nama
  warga disamarkan (uat/data/samaran.json, naskah 3.7). Kedua berkas itu
  tidak ikut git.
* Artikel latar (LT-xx, BG-xx) dan korpus koleksi (IN-xx) adalah SIMULASI:
  nama sumber diberi label "(Simulasi)", domainnya *.uat.example, dan
  setiap teks diakhiri catatan bahwa artikel bukan berita nyata.

Tanggal artikel simulasi disimpan RELATIF terhadap D0 (tanggal reset),
sedangkan artikel nyata memakai waktu terbit aslinya.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, time, timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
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

# Sumber nyata untuk kasus K (didaftarkan seed bila belum ada; koleksi
# otomatisnya dimatikan pada database UAT).
REAL_SOURCES = (
    {
        "code": "antara",
        "name": "ANTARA News",
        "domain": "antaranews.com",
        "source_type": "national_media",
        "allow": "/berita/",
    },
    {
        "code": "media-indonesia",
        "name": "Media Indonesia",
        "domain": "mediaindonesia.com",
        "source_type": "national_media",
        "allow": "/nusantara/",
    },
    {
        "code": "bali-post",
        "name": "Bali Post",
        "domain": "balipost.com",
        "source_type": "local_media",
        "allow": "/news/",
    },
)

# --------------------------------------------------------------------------
# Tahap (stage) artikel yang disiapkan oleh seed
# --------------------------------------------------------------------------
# inbox            : sudah dikoleksi + diekstraksi sistem, saran kategori AI
#                    (tersimpan), BELUM divalidasi analis.
# validated        : divalidasi analis (Valid, neraca, penyakit/lokasi utama,
#                    fakta, kategori) tapi belum dibentuk indikasi.
# signal           : + indikasi dibentuk (status Perlu Ditinjau).
# signal_validated : + indikasi divalidasi Reviewer.
# assessed         : + assessment selesai dan rekomendasinya diterapkan.
# warned           : + Peringatan Dini diterbitkan.
# recommended      : + Rekomendasi Intelijen ditetapkan (disetujui).
# closed_warning   : peringatan diterbitkan lalu ditutup (riwayat).
# merged           : artikel tervalidasi lalu digabung ke indikasi yang sudah ada
#                    (artikel lanjutan; tidak membentuk indikasi baru).
# attached         : artikel tervalidasi lalu dikaitkan analis secara manual ke
#                    indikasi kasus `attach_to` (artikel lanjutan yang terbit di
#                    luar jendela penggabungan otomatis).
STAGES = (
    "inbox",
    "validated",
    "merged",
    "attached",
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


def _real(**kwargs):
    """Artikel nyata dari database penelitian (isi dibaca dari berkas lokal)."""
    kwargs["real"] = True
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
        analyst=dict(category="case_event", admiralty=("C", 3), disease="demam-berdarah-dengue",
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
        analyst=dict(category="case_event", admiralty=("C", 3), disease="demam-berdarah-dengue",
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
        analyst=dict(category="case_event", admiralty=("C", 3), disease="demam-berdarah-dengue",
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
        analyst=dict(category="case_event", admiralty=("C", 3), disease="demam-berdarah-dengue",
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
        analyst=dict(category="case_event", admiralty=("C", 3), disease="malaria",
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
    # ---- LT-06: artikel valid, siap dibentuk indikasi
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
        analyst=dict(category="case_event", admiralty=("C", 3), disease="leptospirosis",
                     location="33.74", fact=dict(case_count=14, death_count=2, trend="unknown")),
    ),
    # ---- K-05 (UAT 05): indikasi rabies Kabupaten Jembrana (Agustus 2026) dan
    # artikel lanjutan November 2026 yang dikaitkan analis ke indikasi yang
    # sama (terbit di luar jendela penggabungan otomatis 14 hari).
    # Angka 54 dan 88 adalah kasus rabies positif pada HEWAN penular rabies
    # (HPR); fakta manusia: 1 warga meninggal suspek rabies (Agustus) dan
    # 2 warga digigit anjing yang positif rabies (November).
    _real(
        key="K-05", source="bali-post", stage="signal_validated",
        db_id="ce5e611a-deba-44c0-8aad-c2e93b9ad350",
        published="2026-08-06T17:12:25+00:00",
        url="https://balipost.com/news/2026/08/06/572064/Kasus-Rabies-di-Jembrana-Capai...html",
        title="Kasus Rabies di Jembrana Capai 54, Desa Diminta Intensifkan Pendataan HPR",
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("C", 3), disease="rabies",
                     location="51.01", fact=dict(
                         case_count=1, death_count=1, trend="spreading",
                         event_date="2026-08-06",
                         fact_text=("Hingga awal Agustus 2026 tercatat 54 kasus rabies "
                                    "positif pada HPR di lima kecamatan Kabupaten Jembrana; "
                                    "satu warga meninggal suspek rabies."))),
    ),
    _real(
        key="K-05B", source="bali-post", stage="attached", attach_to="K-05",
        db_id="ab307533-791a-40d1-92c9-1b1aa9e7f878",
        published="2026-11-02T18:54:28+00:00",
        url="https://balipost.com/news/2026/11/02/593914/Kasus-Rabies-Jembrana-Turun,dari...html",
        title="Kasus Rabies Jembrana Turun, dari 116 Jadi 88",
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("C", 3), disease="rabies",
                     location="51.01", fact=dict(
                         case_count=2, death_count=None, trend="increasing",
                         event_date="2026-11-02",
                         fact_text=("Sepanjang 2026 tercatat 88 kasus rabies positif pada "
                                    "HPR di Kabupaten Jembrana (naik dari 54 pada Agustus); "
                                    "dua warga Desa Melaya digigit anjing yang positif rabies."))),
    ),
    # ---- K-03 (UAT 03): indikasi DBD Kota Pekanbaru Perlu Ditinjau; angka
    # resmi Dinas Kesehatan dikutip jelas -> kunci: Tervalidasi.
    _real(
        key="K-03", source="media-indonesia", stage="signal",
        db_id="51736a56-c4b1-478c-8251-85ac18c649bc",
        published="2026-08-13T12:42:23+00:00",
        url=("https://mediaindonesia.com/nusantara/921565/"
             "534-kasus-dbd-di-pekanbaru-hingga-juli-satu-orang-meninggal-dunia"),
        title="534 Kasus DBD di Pekanbaru hingga Juli, Satu Orang Meninggal Dunia",
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("C", 3), disease="demam-berdarah-dengue",
                     location="14.71", fact=dict(case_count=534, death_count=1, trend="increasing",
                                                 event_date="2026-08-13")),
    ),
    # ---- K-01 (UAT 01): indikasi DBD Kota Denpasar Perlu Ditinjau yang harus
    # ditemukan peserta (193 kasus Januari-Oktober 2026, tanpa kematian,
    # menurun dibanding periode yang sama 2025).
    _real(
        key="K-01", source="bali-post", stage="signal",
        db_id="c4e451c5",
        published="2026-11-05",
        url="https://balipost.com/news/2026/11/05/594721/Musim-Hujan,Masyarakat-Diimbau-Waspada...html",
        title="Musim Hujan, Masyarakat Diimbau Waspada DBD",
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("C", 3), disease="demam-berdarah-dengue",
                     location="51.71", fact=dict(case_count=193, death_count=None, trend="decreasing",
                                                 event_date="2026-10-31")),
    ),
    # ---- K-02 (UAT 02): indikasi DBD Jakarta Barat tervalidasi, ditelusuri ke
    # artikel sumber; jumlah kematian tidak disebut artikel ("Belum tersedia").
    _real(
        key="K-02", source="antara", stage="signal_validated",
        db_id="df7684aa-b240-449c-9d69-9249d58ae10b",
        published="2026-07-31T14:07:05+00:00",
        url="https://antaranews.com/berita/5674955/jakbar-catat-1538-kasus-dbd-hingga-juli-2026",
        title="Jakbar catat 1.538 kasus DBD hingga Juli 2026",
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("C", 3), disease="demam-berdarah-dengue",
                     location="31.73", fact=dict(case_count=1538, death_count=None, trend="unknown",
                                                 event_date="2026-07-30")),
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
        analyst=dict(category="case_event", admiralty=("C", 3), disease="diare-akut",
                     location="32.03", fact=dict(case_count=18, death_count=None, trend="unknown")),
    ),
    # ---- K-04 (UAT 04): assessment selesai, rekomendasi BELUM diterapkan.
    # Satu anak meninggal suspek rabies di Kabupaten Buleleng (belum ada
    # konfirmasi laboratorium); satu media lokal yang mengutip Kepala Dinas
    # Kesehatan -> ancaman Tinggi, keyakinan Sedang -> Perlu verifikasi.
    _real(
        key="K-04", source="bali-post", stage="assessed",
        apply_recommendation=False,
        scores=threat(completeness=0.6, consistency=0.6),
        db_id="884e19c3-ac60-4062-81bd-579a0de26a8d",
        published="2026-08-09T19:27:54+00:00",
        url="https://balipost.com/news/2026/08/09/572673/Bocah-7-Tahun-di-Bubunan...html",
        title="Bocah 7 Tahun di Bubunan Meninggal Diduga Suspek Rabies",
        ai_category="case_event",
        analyst=dict(category="case_event", admiralty=("C", 3), disease="rabies",
                     location="51.08", fact=dict(case_count=1, death_count=1, trend="new_occurrence",
                                                 event_date="2026-08-07")),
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
        analyst=dict(category="case_event", admiralty=("C", 3), disease="antraks",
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
        analyst=dict(category="case_event", admiralty=("C", 3), disease="pertusis",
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
        analyst=dict(category="case_event", admiralty=("C", 3), disease="demam-berdarah-dengue",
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


# --------------------------------------------------------------------------
# Isi artikel nyata (berkas lokal, tidak ikut git)
# --------------------------------------------------------------------------
REAL_FILE_ENV = "MEDINTEL_UAT_REAL_FILE"
MASK_FILE_ENV = "MEDINTEL_UAT_MASK_FILE"


def _uat_data_dir() -> Path:
    return Path(settings.BASE_DIR) / "uat" / "data"


def real_file_path() -> Path:
    if os.environ.get(REAL_FILE_ENV):
        return Path(os.environ[REAL_FILE_ENV])
    from .multi import multi_enabled, real_file

    if multi_enabled():
        # Online: diunggah lewat /kontrol/ (atau scp) ke Volume, bukan ke image.
        return real_file()
    return _uat_data_dir() / "artikel_nyata.json"


def mask_file_path() -> Path:
    return Path(os.environ.get(MASK_FILE_ENV) or _uat_data_dir() / "samaran.json")


def real_specs():
    return [spec for spec in ARTICLES if spec.get("real")]


def content_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_REAL_CACHE: dict = {}


def load_real_contents() -> dict:
    """{db_id: isi artikel tersamar} dari berkas lokal hasil uat_export_real."""
    return {key: item["content"] for key, item in load_real_items().items()}


def load_real_items() -> dict:
    """{db_id: {content, published_at, ...}} dari berkas lokal."""
    path = real_file_path()
    try:
        stamp = path.stat().st_mtime_ns
    except FileNotFoundError as exc:
        raise ImproperlyConfigured(
            f"Isi artikel nyata kasus K belum ada ({path}). Jalankan dulu "
            "`python manage.py uat_export_real` di komputer yang memegang "
            "database penelitian."
        ) from exc
    cached = _REAL_CACHE.get(str(path))
    if cached and cached[0] == stamp:
        return cached[1]
    data = json.loads(path.read_text(encoding="utf-8"))
    contents = {}
    for spec in real_specs():
        item = data.get("articles", {}).get(spec["db_id"])
        if not item or not item.get("content"):
            raise ImproperlyConfigured(
                f"{path} tidak memuat artikel {spec['key']} ({spec['db_id']}). "
                "Jalankan ulang `python manage.py uat_export_real`."
            )
        contents[spec["db_id"]] = item
    _REAL_CACHE[str(path)] = (stamp, contents)
    return contents


def article_content(spec) -> str:
    if spec.get("real"):
        return load_real_contents()[spec["db_id"]]
    return f"{spec['content']}\n\n{SIM_NOTE}"


def published_at_for(spec, *, now=None, anchor=None):
    """Artikel nyata: waktu terbit asli. Simulasi: (D0 - days_ago) pukul
    `hour` waktu lokal."""
    tz = timezone.get_current_timezone()
    if spec.get("real"):
        # Waktu terbit persis dari berkas ekspor; korpus menyimpan cadangannya.
        exact = load_real_items()[spec["db_id"]].get("published_at")
        value = datetime.fromisoformat(exact or spec["published"])
        if timezone.is_naive(value):
            value = timezone.make_aware(datetime.combine(value.date(), time(8, 0)), tz)
        return value
    if spec.get("published"):
        value = datetime.fromisoformat(spec["published"])
        if timezone.is_naive(value):
            value = timezone.make_aware(value, tz)
        return value
    if anchor is None:
        now = now or timezone.now()
        anchor = timezone.localtime(now, tz).date()
    day = anchor - timedelta(days=spec["days_ago"])
    return timezone.make_aware(datetime.combine(day, time(spec.get("hour", 8), 0)), tz)


def published_date(spec, anchor):
    return timezone.localtime(published_at_for(spec, anchor=anchor)).date()


def article_by_key(key):
    for spec in ARTICLES:
        if spec["key"] == key:
            return spec
    raise KeyError(key)
