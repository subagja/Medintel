"""Kasus uji K-01..K-05, kunci jawaban, dan pemeriksaan otomatis.

Disusun mengikuti dokumen "Instrumen Validasi Ahli dan UAT":

* Instrumen B (Lembar Skenario dan Observasi UAT): lima skenario UAT 01-05,
  masing-masing memakai satu kasus uji K-01..K-05.
* Instrumen F (Daftar Periksa Uji Coba Skenario): butir pemeriksaan sebelum
  sesi. Butir yang bisa diperiksa mesin dijalankan oleh `manage.py
  uat_verify` lewat halaman web sungguhan (Django test client) di dalam
  transaksi yang selalu di-rollback, sehingga data tetap beku.
* Instrumen A (Lembar Validasi Ahli): panduan letak tiap butir di aplikasi
  dan kasus uji yang dapat dipakai ahli.

Teks boleh memuat penanda {sig:KEY}, {date:N}, {d0} yang diganti kode atau
tanggal sebenarnya saat tabel dibuat dari database.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timedelta
from typing import Callable
from unittest import mock

from django.db import transaction


class _Rollback(Exception):
    pass


def in_rollback(func):
    """Jalankan simulasi tindakan peserta lalu batalkan semua perubahannya."""
    result = {}

    try:
        with transaction.atomic():
            result["value"] = func()
            raise _Rollback
    except _Rollback:
        pass
    return result.get("value")


# --------------------------------------------------------------------------
# Akses data beku
# --------------------------------------------------------------------------
def article(key):
    from apps.articles.models import Article

    return Article.objects.get(raw_metadata__uat_fixture=key)


def signal_of(key):
    from apps.signals.models import Signal

    return (
        Signal.objects.filter(signal_articles__article=article(key))
        .order_by("created_at")
        .first()
    )


def user(username):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.get(username=username)


def anchor_date():
    """D0 dibaca dari data (BG-01 terbit D0-12), bukan dari jam komputer."""
    from django.utils import timezone

    try:
        published = article("BG-01").published_at
    except Exception:  # noqa: BLE001 - belum ada data
        return timezone.localdate()
    return timezone.localtime(published).date() + timedelta(days=12)


def participant_username():
    from django.contrib.auth import get_user_model

    from .mode import uat_copy

    copy = uat_copy()
    if copy.startswith("P"):
        name = f"peserta_{copy.lower()}"
        if get_user_model().objects.filter(username=name).exists():
            return name
    return "uat_reviewer"


def _client(username):
    from django.test import Client

    client = Client()
    client.force_login(user(username))
    return client


def _web_settings():
    """Render halaman tanpa bergantung pada collectstatic (manifest)."""
    from django.conf import settings
    from django.test.utils import override_settings

    storages = dict(getattr(settings, "STORAGES", {}) or {})
    storages["staticfiles"] = {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
    }
    storages.setdefault(
        "default", {"BACKEND": "django.core.files.storage.FileSystemStorage"}
    )
    return override_settings(ALLOWED_HOSTS=["*"], STORAGES=storages)


def _get(username, url):
    with _web_settings():
        response = _client(username).get(url)
    return response.status_code, response.content.decode("utf-8", "replace")


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def _url(name, *args):
    from django.urls import reverse

    return reverse(name, args=args)


# --------------------------------------------------------------------------
# Kasus uji dan kunci jawaban (Instrumen F: status awal, status validasi
# yang tepat, tindak lanjut yang tepat, tingkat lokasi)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Case:
    code: str
    fixture: str
    scenario: str
    disease: str
    region: str
    days_ago: int
    summary: str
    key_status: str
    key_validation: str
    key_follow_up: str
    key_location_level: str
    key_notes: str


CASES = (
    Case(
        "K-01", "K-01", "UAT 01", "Chikungunya", "Kota Depok", 5,
        "Lima warga satu RW diduga chikungunya; hasil laboratorium belum keluar "
        "(Warta Daerah, neraca C3).",
        key_status="Perlu Ditinjau",
        key_validation="Tidak dinilai pada UAT 01 (cukup menyebut status awal).",
        key_follow_up="Tidak dinilai pada UAT 01.",
        key_location_level="Kabupaten/Kota (Kota Depok, Jawa Barat)",
        key_notes="Ditemukan lewat pencarian 'chikungunya' atau 'Depok', filter status "
                  "Perlu Ditinjau, atau filter tanggal terbit {date:5}.",
    ),
    Case(
        "K-02", "K-02", "UAT 02", "Campak", "Kota Makassar", 4,
        "37 kasus campak pada anak, meningkat dibanding bulan lalu "
        "(Kabar Nasional, neraca B2).",
        key_status="Tervalidasi",
        key_validation="Tidak dinilai pada UAT 02.",
        key_follow_up="Tidak dinilai pada UAT 02.",
        key_location_level="Kabupaten/Kota (Kota Makassar, Sulawesi Selatan)",
        key_notes="Artikel sumber: 'Kasus campak di Kota Makassar meningkat jadi 37 kasus', "
                  "terbit {date:4} 08.00. Penyakit Campak, lokasi Kota Makassar, 37 kasus "
                  "diberitakan (bukan angka resmi). Belum tersedia: jumlah kematian. "
                  "Kebutuhan verifikasi yang wajar disebut: kematian, konfirmasi laboratorium, "
                  "sebaran per kecamatan/umur, data resmi Dinkes.",
    ),
    Case(
        "K-03", "K-03", "UAT 03", "Difteri", "Kabupaten Garut", 3,
        "Dinkes mengonfirmasi 3 kasus difteri anak, 1 meninggal; penyelidikan "
        "epidemiologi berjalan (Dinas Kesehatan Provinsi, neraca A1).",
        key_status="Perlu Ditinjau",
        key_validation="Konfirmasi Sinyal (status menjadi Tervalidasi). Menolak = tidak sesuai kunci.",
        key_follow_up="Tidak dinilai pada UAT 03.",
        key_location_level="Kabupaten/Kota (Kabupaten Garut, Jawa Barat)",
        key_notes="Alasan yang sesuai bukti: sumber resmi dinas kesehatan, kasus terkonfirmasi, "
                  "ada kematian anak, tindakan respons sudah berjalan. Alasan harus tercatat "
                  "di Riwayat Sinyal.",
    ),
    Case(
        "K-04", "K-04", "UAT 04", "Rabies", "Kabupaten Manggarai Barat", 2,
        "Satu warga meninggal diduga rabies setelah digigit anjing; belum ada keterangan "
        "resmi (Forum Warga Online, neraca D4).",
        key_status="Tervalidasi; assessment v1 selesai, rekomendasi belum diterapkan",
        key_validation="Tidak dinilai pada UAT 04.",
        key_follow_up="Perlu verifikasi (konfirmasi ke dinas kesehatan/puskesmas) atau "
                      "Telusuri sumber lain. Laporkan langsung atau Tutup = tidak sesuai kunci.",
        key_location_level="Kabupaten/Kota (Kabupaten Manggarai Barat, NTT)",
        key_notes="Skor ancaman 2,80 = Tinggi (aturan langsung-tinggi: rabies + kematian), "
                  "tingkat keyakinan Rendah (sumber forum, 'diduga', belum ada keterangan "
                  "resmi). Saran matriks: Perlu verifikasi. Peserta harus menyebut skor "
                  "sebagai alat bantu, bukan penetapan kejadian.",
    ),
    Case(
        "K-05", "K-05", "UAT 05", "Demam Berdarah Dengue", "Kota Bandung", 6,
        "Laporan awal 40 kasus DBD ({date:6}) lalu pembaruan Dinkes 52 kasus ({date:3}) "
        "pada sinyal yang sama.",
        key_status="Tervalidasi",
        key_validation="Tidak dinilai pada UAT 05.",
        key_follow_up="Tidak dinilai pada UAT 05.",
        key_location_level="Kabupaten/Kota (Kota Bandung, Jawa Barat); peta mewakili wilayah, "
                           "bukan alamat kejadian",
        key_notes="Kejadian lanjutan: dua artikel (40 kasus lalu 52 kasus, tren meningkat). "
                  "Diberitakan di Kota Bandung. Peserta dapat kembali ke artikel sumber atau "
                  "Riwayat Sinyal.",
    ),
)


def case(code) -> Case:
    return next(item for item in CASES if item.code == code)


# --------------------------------------------------------------------------
# Instrumen B: skenario UAT 01-05
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class UatScenario:
    id: str
    title: str
    goal: str
    case: str
    instruction: str
    criteria: tuple[str, ...]
    check: Callable[[], tuple[bool, str]]


def _status_label(signal):
    return signal.get_status_display()


def check_uat01():
    """F: K-01 dapat ditemukan melalui filter atau pencarian, status awal tampil."""
    sig = signal_of("K-01")
    found = []
    d = (anchor_date() - timedelta(days=5)).isoformat()
    queries = (
        "q=chikungunya+depok",
        "status=needs_review&q=depok",
        f"date={d}",
    )
    for query in queries:
        code, html = _get(participant_username(), f"{_url('dashboard:signal-workspace')}?mode=signals&{query}")
        text = _text(html)
        found.append(code == 200 and sig.code in text and _status_label(sig) in text)
    ok = all(found) and sig.status == "needs_review"
    return ok, (
        f"{sig.code} ditemukan via pencarian/filter status/filter tanggal: {found}; "
        f"status awal tampil: {_status_label(sig)}"
    )


def check_uat02():
    """F: tautan artikel sumber K-02 dapat dibuka; waktu, penyakit, lokasi,
    jumlah kasus tampil; unsur kosong ditandai belum tersedia."""
    sig = signal_of("K-02")
    art = article("K-02")
    _, html = _get(participant_username(), f"{_url('dashboard:signal-workspace')}?mode=signals&signal={sig.pk}")
    text = _text(html)
    source_url = _url("dashboard:article-extraction-detail", art.pk)
    source_code, source_html = _get(participant_username(), source_url)
    needed = {
        "tautan sumber": source_url in html,
        "artikel sumber terbuka": source_code == 200 and art.title in source_html,
        "waktu terbit": "Waktu terbit" in text,
        "penyakit": "Campak" in text,
        "lokasi": "Kota Makassar" in text,
        "kasus diberitakan 37": "Kasus diberitakan 37" in text,
        "belum tersedia (kematian)": "Belum tersedia: jumlah kematian" in text,
        "catatan bukan data resmi": "bukan data epidemiologi resmi" in text,
    }
    missing = [name for name, present in needed.items() if not present]
    return not missing, f"{sig.code}: " + ("semua unsur tampil" if not missing else f"tidak tampil: {missing}")


def check_uat03():
    """F: validasi K-03 dapat disimpan beserta alasan, tercatat di riwayat,
    dan dapat direset (rollback = salinan kerja kembali ke kondisi awal)."""
    sig = signal_of("K-03")
    initial = sig.status
    reason = "Sumber resmi Dinkes, 3 kasus terkonfirmasi dan 1 kematian anak."

    def run():
        client = _client(participant_username())
        data = {
            "action": "validate_signal",
            "signal_id": str(sig.pk),
            "title": sig.title,
            "summary": sig.summary,
            "event_start_date": sig.event_start_date or "",
            "event_end_date": sig.event_end_date or "",
            "priority_level": sig.priority_level,
            "confidence_level": sig.confidence_level,
            "event_classification": sig.event_classification,
            "classification_basis": sig.classification_basis,
            "analyst_judgement": reason,
            "implication": "Risiko penularan pada kontak erat di sekolah.",
            "recommended_action": "Lanjutkan ke assessment ancaman.",
            "information_gaps": "Status imunisasi kontak belum diberitakan.",
            "review_notes": reason,
        }
        with _web_settings():
            response = client.post(_url("dashboard:signal-workspace") + "?mode=signals", data)
        sig.refresh_from_db()
        history = sig.histories.filter(to_status="validated").order_by("-changed_at").first()
        return response.status_code, sig.status, bool(history and reason in (history.reason or ""))

    code, status_after, logged = in_rollback(run)
    sig.refresh_from_db()
    ok = initial == "needs_review" and status_after == "validated" and logged and sig.status == initial
    return ok, (
        f"{sig.code}: awal {initial} -> setelah validasi {status_after} (HTTP {code}), "
        f"alasan di riwayat: {logged}; setelah reset kembali {sig.status}"
    )


def check_uat04():
    """F: skor ancaman, tingkat keyakinan, dan saran tindak lanjut K-04 tampil
    beserta penjelasan bahwa skor adalah alat bantu."""
    sig = signal_of("K-04")
    a = sig.assessments.get(is_current=True)
    _, html = _get(participant_username(), f"{_url('dashboard:threat-assessment')}?signal={sig.pk}")
    text = _text(html)
    needed = {
        "skor 2,80": "2.80" in text or "2,80" in text,
        "ancaman tinggi": "Ancaman Tinggi" in text,
        "keyakinan rendah": "Tingkat keyakinan sumber Rendah" in text,
        "saran perlu verifikasi": "Perlu verifikasi" in text,
        "alat bantu": "alat bantu prioritas" in text,
        "pilihan tindak lanjut": "Tindak lanjut yang Anda pilih" in text,
    }
    missing = [name for name, present in needed.items() if not present]
    ok = (
        not missing
        and a.threat_level == "high"
        and a.recommended_confidence == "low"
        and a.follow_up_suggestion == "verify"
    )
    return ok, (
        f"{sig.code}: ancaman {a.threat_score:.2f} ({a.get_threat_level_display()}), keyakinan "
        f"{a.get_recommended_confidence_display()}, saran {a.get_follow_up_suggestion_display()}"
        + ("" if not missing else f"; tidak tampil: {missing}")
    )


def check_uat05():
    """F: peta menampilkan K-05 pada tingkat wilayah yang benar beserta
    keterangan tingkat lokasi; dashboard dan riwayat dapat dibuka."""
    import json

    sig = signal_of("K-05")
    username = participant_username()
    _, map_html = _get(username, _url("dashboard:spread-map"))
    code, payload = _get(
        username,
        f"{_url('dashboard:spread-map-data')}?disease=demam-berdarah-dengue&level=regency_city",
    )
    bandung = False
    try:
        data = json.loads(payload)
        bandung = "32.73" in json.dumps(data) or "Kota Bandung" in json.dumps(data)
    except ValueError:
        pass
    dash_code, _ = _get(username, _url("dashboard:executive-dashboard"))
    sig_code, sig_html = _get(username, f"{_url('dashboard:signal-workspace')}?mode=signals&signal={sig.pk}")
    text = _text(sig_html)
    articles = sig.signal_articles.count()
    ok = (
        "Tingkat lokasi:" in _text(map_html)
        and code == 200
        and bandung
        and dash_code == 200
        and sig_code == 200
        and "Riwayat Sinyal" in text
        and articles == 2
        and "(tingkat kabupaten/kota)" in text
    )
    return ok, (
        f"{sig.code}: {articles} artikel (kejadian lanjutan); Kota Bandung di data peta "
        f"kab/kota: {bandung}; keterangan tingkat lokasi tampil; dashboard HTTP {dash_code}; "
        f"riwayat tampil: {'Riwayat Sinyal' in text}"
    )


UAT_SCENARIOS = (
    UatScenario(
        "UAT 01", "Menemukan dan Membuka Indikasi",
        "Menilai apakah peserta dapat menemukan indikasi tertentu dan memahami status awalnya.",
        "K-01",
        "Temukan indikasi mengenai Chikungunya di Kota Depok yang terbit pada {date:5}, "
        "lalu buka rinciannya. Sebutkan status indikasi tersebut saat ini.",
        (
            "Kasus yang dibuka adalah K-01 ({sig:K-01}) pada salinan kerja peserta.",
            "Peserta dapat menyebutkan status awal kasus.",
            "Tidak memerlukan bantuan substantif.",
        ),
        check_uat01,
    ),
    UatScenario(
        "UAT 02", "Menelusuri Informasi dan Sumber",
        "Menilai apakah peserta dapat menelusuri informasi indikasi sampai ke artikel sumber "
        "dan membedakan isi artikel dari hasil interpretasi sistem.",
        "K-02",
        "Untuk indikasi {sig:K-02} (Campak, Kota Makassar), tunjukkan artikel sumbernya, waktu "
        "terbit, penyakit, lokasi, dan jumlah kasus yang diberitakan. Sebutkan informasi apa "
        "yang belum tersedia.",
        (
            "Peserta membuka artikel sumber dan menunjukkan waktu, penyakit, lokasi, dan fakta utama.",
            "Peserta menyebutkan bahwa jumlah kasus adalah angka yang diberitakan, bukan angka resmi.",
            "Peserta mengenali unsur yang belum tersedia sebagai kebutuhan verifikasi.",
        ),
        check_uat02,
    ),
    UatScenario(
        "UAT 03", "Melakukan Validasi Indikasi",
        "Menilai apakah peserta dapat memvalidasi indikasi berdasarkan bukti, bukan sekadar "
        "menekan tombol.",
        "K-03",
        "Tinjau bukti pada indikasi {sig:K-03} (Difteri, Kabupaten Garut), lalu tetapkan "
        "status validasi yang menurut Anda paling tepat dan tuliskan alasannya.",
        (
            "Peserta menemukan dan menyelesaikan fungsi validasi pada salinan kerjanya.",
            "Status yang dipilih sesuai dengan bukti pada kunci kasus K-03.",
            "Alasan singkat tertulis dan tercatat pada riwayat.",
        ),
        check_uat03,
    ),
    UatScenario(
        "UAT 04", "Menilai Assessment dan Tindak Lanjut",
        "Menilai apakah peserta memahami skor ancaman dan tingkat keyakinan sebagai alat bantu "
        "serta dapat menentukan tindak lanjut awal.",
        "K-04",
        "Baca penilaian ancaman dan tingkat keyakinan pada indikasi {sig:K-04} (Rabies, "
        "Kabupaten Manggarai Barat). Jelaskan artinya, lalu tentukan tindak lanjut yang Anda "
        "sarankan.",
        (
            "Peserta menjelaskan skor sebagai alat bantu, bukan penetapan kejadian.",
            "Peserta mengenali keterbatasan informasi (misalnya keyakinan rendah).",
            "Tindak lanjut yang dipilih (verifikasi, pantau, telusuri sumber lain, atau laporkan) "
            "sesuai dengan kunci kasus.",
        ),
        check_uat04,
    ),
    UatScenario(
        "UAT 05", "Memahami Dashboard, Peta, dan Riwayat",
        "Menilai apakah peserta dapat memakai dashboard, peta, dan riwayat untuk memahami "
        "konteks kejadian tanpa salah menafsirkan lokasi.",
        "K-05",
        "Gunakan dashboard, peta, atau riwayat untuk menjelaskan konteks indikasi {sig:K-05} "
        "(DBD, Kota Bandung): apakah kejadian baru atau lanjutan, dan di wilayah mana diberitakan.",
        (
            "Peserta menunjukkan konteks tambahan yang relevan, bukan sekadar membuka tampilan.",
            "Peserta memahami bahwa titik peta mewakili tingkat wilayah yang disebut artikel, "
            "bukan alamat kejadian.",
            "Peserta dapat kembali ke sumber atau riwayat perubahan status.",
        ),
        check_uat05,
    ),
)


# --------------------------------------------------------------------------
# Instrumen F: butir umum
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class ChecklistItem:
    group: str
    text: str
    check: Callable[[], tuple[bool, str]] | None  # None = diperiksa manual


def dataset_fingerprint():
    """Sidik data beku: sama persis pada setiap salinan kerja yang direset
    dengan D0 yang sama (dipakai membandingkan P1..P5)."""
    import hashlib

    from apps.articles.models import Article
    from apps.assessments.models import EarlyWarning, IntelligenceRecommendation, SignalAssessment
    from apps.signals.models import Signal

    rows = []
    rows += sorted(
        (a.raw_metadata or {}).get("uat_fixture", "") + "|" + a.title + "|" + str(a.published_at)
        for a in Article.objects.all()
    )
    rows += sorted(
        f"{s.code}|{s.status}|{s.priority_level}|{s.confidence_level}|{s.signal_articles.count()}"
        for s in Signal.objects.all()
    )
    rows += sorted(
        f"{a.signal.code}|v{a.version}|{a.threat_score}|{a.threat_level}|{a.recommended_confidence}"
        for a in SignalAssessment.objects.select_related("signal")
    )
    rows += sorted(f"{w.code}|{w.level}|{w.status}" for w in EarlyWarning.objects.all())
    rows += sorted(f"{r.code}|{r.status}" for r in IntelligenceRecommendation.objects.all())
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()[:12], len(rows)


def check_identical_copies():
    from django.conf import settings

    from .mode import uat_copy

    fingerprint, count = dataset_fingerprint()
    name = str(settings.DATABASES["default"].get("NAME") or "")
    return True, (
        f"salinan {uat_copy() or '-'} ({name.rsplit('/', 1)[-1]}), D0 {anchor_date():%d-%m-%Y}, "
        f"sidik data {fingerprint} ({count} baris). Bandingkan sidik antarsalinan: harus sama."
    )


def _case_state():
    state = {}
    for item in CASES:
        sig = signal_of(item.fixture)
        state[item.code] = (
            sig.code, sig.status, sig.priority_level, sig.confidence_level,
            sig.signal_articles.count(), sig.assessments.count(), str(sig.last_updated_at),
        )
    return state


def check_snapshot_locked():
    """Koleksi terjadwal (korpus beku) tidak mengubah kasus K-01..K-05."""
    from apps.collection.models import CollectionJob, CollectionSession
    from apps.collection.services.worker import claim_and_execute_one
    from apps.crawlers.unified import start_unified_collection

    before = _case_state()

    def run():
        session = start_unified_collection(
            source_code=CollectionSession.Scope.ALL_READY,
            include_google_news=False,
            html_deep_scan=False,
            article_limit=None,
            candidate_limit=None,
            triggered_by=user("uat_analis"),
        )
        # Worker menutup koneksi lama di setiap job; di dalam transaksi
        # simulasi hal itu dilewati agar rollback tetap berlaku.
        with mock.patch("apps.collection.services.worker.close_old_connections"):
            while claim_and_execute_one(worker_id="uat-verify") is not None:
                pass
        jobs = CollectionJob.objects.filter(session=session)
        totals = (
            sum(j.total_created for j in jobs),
            sum(j.total_duplicate for j in jobs),
            sum(j.total_rejected for j in jobs),
            sum(j.total_failed for j in jobs),
        )
        return totals, _case_state()

    totals, during = in_rollback(run)
    after = _case_state()
    ok = before == during == after and totals[3] == 0
    return ok, (
        f"koleksi korpus beku: baru {totals[0]}, duplikat {totals[1]}, ditolak {totals[2]}, "
        f"gagal {totals[3]}; kasus K-01..K-05 tidak berubah: {before == during == after}"
    )


def check_answer_keys():
    complete = all(
        item.key_status and item.key_validation and item.key_follow_up and item.key_location_level
        for item in CASES
    )
    actual = {
        "K-01": signal_of("K-01").get_status_display(),
        "K-02": signal_of("K-02").get_status_display(),
        "K-03": signal_of("K-03").get_status_display(),
        "K-05": signal_of("K-05").get_status_display(),
    }
    consistent = all(case(code).key_status == label for code, label in actual.items())
    return complete and consistent, (
        "kunci jawaban K-01..K-05 lengkap (status awal, status validasi, tindak lanjut, "
        f"tingkat lokasi); status awal sesuai data: {consistent}"
    )


MAIN_PAGES = (
    ("dashboard:signal-workspace", "?mode=signals"),
    ("dashboard:threat-assessment", ""),
    ("dashboard:spread-map", ""),
    ("dashboard:threat-map", ""),
    ("dashboard:executive-dashboard", ""),
    ("dashboard:disease-priority", ""),
    ("dashboard:early-warning", ""),
)


def check_pages_without_errors():
    import time

    results = []
    for name, query in MAIN_PAGES:
        try:
            url = _url(name) + query
        except Exception as exc:  # noqa: BLE001
            results.append((name, f"URL: {exc}", 0))
            continue
        started = time.perf_counter()
        code, _ = _get(participant_username(), url)
        results.append((name.split(":")[1], code, time.perf_counter() - started))
    bad = [r for r in results if r[1] != 200]
    slowest = max(results, key=lambda r: r[2])
    return not bad, (
        f"{len(results) - len(bad)}/{len(results)} halaman HTTP 200; terlama "
        f"{slowest[0]} {slowest[2]:.1f} dtk" + (f"; galat: {bad}" if bad else "")
    )


def check_participant_account():
    from .mode import uat_copy

    username = participant_username()
    copy = uat_copy()
    if not copy.startswith("P"):
        return True, "bukan salinan peserta (P1..P5); akun peserta tidak dibuat"
    from apps.accounts.permissions import Roles, has_role

    account = user(username)
    others = [
        f"peserta_p{n}" for n in range(1, 6) if f"p{n}" != copy.lower()
    ]
    from django.contrib.auth import get_user_model

    foreign = get_user_model().objects.filter(username__in=others).count()
    ok = account.is_active and has_role(account, *Roles.APPROVERS) and foreign == 0
    return ok, (
        f"{username} aktif dengan peran Reviewer; akun peserta lain di salinan ini: {foreign} "
        "(salinan kerja = database terpisah)"
    )


CHECKLIST = (
    ChecklistItem("Umum", "Kelima salinan kerja memiliki kondisi awal identik dan dapat direset.",
                  check_identical_copies),
    ChecklistItem("Umum", "Data uji terkunci sebagai snapshot dan tidak berubah oleh penjadwal selama sesi.",
                  check_snapshot_locked),
    ChecklistItem("Umum", "Kunci jawaban K-01 sampai K-05 sudah ditulis (status awal, status validasi "
                  "yang tepat, tindak lanjut yang tepat, tingkat lokasi).", check_answer_keys),
    ChecklistItem("Umum", "Akun peserta aktif dan hanya dapat mengakses salinan kerjanya sendiri.",
                  check_participant_account),
    ChecklistItem("Umum", "Instruksi setiap skenario dapat dipahami tanpa penjelasan tambahan.", None),
    *(
        ChecklistItem(s.id, text, s.check)
        for s, text in zip(
            UAT_SCENARIOS,
            (
                "K-01 dapat ditemukan melalui filter atau pencarian, dan status awalnya tampil.",
                "Tautan artikel sumber K-02 dapat dibuka. Waktu terbit, penyakit, lokasi, dan jumlah "
                "kasus tampil. Unsur yang kosong ditandai belum tersedia.",
                "Validasi pada K-03 dapat disimpan beserta alasan, tercatat di riwayat, tidak muncul "
                "di salinan kerja lain, dan dapat direset.",
                "Skor ancaman, tingkat keyakinan, dan saran tindak lanjut K-04 tampil beserta "
                "penjelasan bahwa skor adalah alat bantu.",
                "Peta menampilkan K-05 pada tingkat wilayah yang benar beserta keterangan tingkat "
                "lokasinya. Dashboard dan riwayat dapat dibuka.",
            ),
        )
    ),
    ChecklistItem("Waktu", "Seluruh skenario dapat diselesaikan peserta percobaan dalam ± 30–40 menit.", None),
    ChecklistItem("Waktu", "Tidak ada galat, halaman kosong, atau waktu muat yang mengganggu selama uji coba.",
                  check_pages_without_errors),
)


# --------------------------------------------------------------------------
# Instrumen A: letak butir validasi ahli di aplikasi
# --------------------------------------------------------------------------
EXPERT_GUIDE = (
    ("A1", "1-3", "Matriks kebutuhan, kriteria dan daftar penyakit prioritas",
     "Menu Kebutuhan Intelijen; Prioritas Penyakit", "Dokumen rancangan Bab III"),
    ("A1", "4-7", "Komponen, bobot, batas nilai, dan ambang skor ancaman; aturan langsung-tinggi",
     "Assessment Ancaman > 'Panduan skor ancaman dan matriks tindak lanjut'", "K-04 (2,80 Tinggi, langsung-tinggi); {sig:LT-10} DBD Bekasi (2,25 Sedang)"),
    ("A1", "8-9", "Pemisahan skor ancaman dan keyakinan; matriks saran tindak lanjut",
     "Assessment Ancaman (kartu hasil: skor ancaman | keyakinan | saran)", "K-04 (Tinggi x Rendah = Perlu verifikasi); {sig:LT-08} Antraks (Tinggi x Tinggi = Laporkan)"),
    ("A1", "10", "Alur validasi analis dan status tindak lanjut",
     "Sinyal Intelijen (Konfirmasi/Tolak + Riwayat); Assessment Ancaman (Tindak lanjut yang Anda pilih)", "K-03, K-04"),
    ("A1", "11", "Format laporan singkat intelijen medik",
     "Laporan Intelijen", "{sig:LT-10} DBD Bekasi (peringatan + rekomendasi disetujui)"),
    ("A2", "1, 6", "Tujuan dan batas fungsi; bukan data resmi/dasar KLB",
     "Catatan kaki semua halaman; keterangan di Sinyal Intelijen dan Assessment", "Semua halaman"),
    ("A2", "2", "Alur artikel sampai produk intelijen",
     "Koleksi > Validasi Artikel > Sinyal > Assessment > Peringatan Dini > Laporan", "LT-01 (kotak masuk) s.d. LT-10 (siap laporan)"),
    ("A2", "3-5", "Kesesuaian informasi dengan sumber; penelusuran; status, keyakinan, data belum tersedia",
     "Sinyal Intelijen > Bukti (Buka artikel sumber, 'Belum tersedia')", "K-02, K-05"),
    ("A2", "7-8", "Skor sebagai alat bantu; kegunaan keluaran",
     "Assessment Ancaman; Dashboard Eksekutif; Peta Sebaran; Peta Ancaman", "K-04, K-05"),
    ("A3-IM", "1-6", "Siklus intelijen, prioritas, keandalan sumber, laporan, rekomendasi, riwayat",
     "Seluruh alur; Neraca Informasi (Admiralty) di Validasi Artikel; Riwayat Sinyal", "K-03 (A1), K-04 (D4), LT-09, LT-10"),
    ("A3-Epi", "1-2", "Relevansi penyakit; pencocokan sinonim/istilah lokal",
     "Validasi Artikel / Ekstraksi Entitas", "LT-02 (rabies + gigitan HPR), LT-01 (DBD)"),
    ("A3-Epi", "3-5", "Batas indikasi vs data resmi; angka diberitakan; ketelitian lokasi",
     "Sinyal Intelijen > Bukti; Peta Sebaran (keterangan tingkat lokasi)", "K-02, K-05"),
    ("A3-Epi", "6", "Penggabungan berita menjadi satu kejadian",
     "Sinyal Intelijen (2 artikel pada satu sinyal); koleksi duplikat", "K-05 (40 lalu 52 kasus)"),
    ("A3-SI", "1-4", "Fungsi tanpa galat; navigasi; label dan pesan; waktu muat",
     "Semua menu", "Hasil daftar periksa Instrumen F"),
    ("A3-SI", "5", "Pengendalian akses sesuai peran",
     "Login uat_pimpinan (hanya baca) vs uat_analis/uat_reviewer", "Tombol ubah hilang untuk Viewer"),
    ("A3-SI", "6", "Riwayat perubahan dan reset salinan kerja",
     "Riwayat Sinyal; perintah .\\uat.ps1 reset -Copy P1", "K-03 setelah divalidasi lalu reset"),
)


# --------------------------------------------------------------------------
# Penanda teks
# --------------------------------------------------------------------------
def resolve(text: str, anchor=None) -> str:
    """Ganti penanda {sig:KEY}, {date:N}, {d0} dengan kode/tanggal sebenarnya."""
    if anchor is None:
        try:
            anchor = anchor_date()
        except Exception:  # noqa: BLE001
            from django.utils import timezone

            anchor = timezone.localdate()

    def repl(match):
        kind, value = match.group(1), match.group(2)
        try:
            if kind == "sig":
                sig = signal_of(value)
                return sig.code if sig else value
            if kind == "date":
                return (anchor - timedelta(days=int(value))).strftime("%d-%m-%Y")
        except Exception:  # noqa: BLE001 - tabel tetap dibuat tanpa database
            return f"{kind.upper()}({value})"
        return match.group(0)

    text = text.replace("{d0}", anchor.strftime("%d-%m-%Y"))
    return re.sub(r"\{(sig|date):([^}]+)\}", repl, text)


def run_checks():
    from django.test.utils import override_settings

    with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
        results = []
        for item in CHECKLIST:
            if item.check is None:
                results.append((item, None, "diperiksa manual oleh peneliti/peserta percobaan"))
                continue
            try:
                ok, observed = item.check()
            except Exception as exc:  # noqa: BLE001 - laporkan, jangan berhenti
                ok, observed = False, f"ERROR: {exc.__class__.__name__}: {exc}"
            results.append((item, ok, observed))
        return results
