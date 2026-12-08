"""Daftar skenario uji (lampiran tesis) beserta pemeriksaan otomatisnya.

Setiap skenario punya:
- task      : kode tugas UAT (apps.quality.criteria.UAT_TASKS) atau "dashboard"/"control"
- criterion : kriteria validasi ahli terkait (apps.quality.criteria.EXPERT_CRITERIA)
- account   : akun uji yang menjalankan
- data      : data pemicu (artikel/sinyal beku)
- steps     : langkah penguji
- expected  : hasil yang diharapkan
- check     : fungsi yang memastikan sistem memang menghasilkan hasil itu
              pada data beku (dijalankan `manage.py uat_verify`, perubahan
              selalu di-rollback sehingga data tetap beku).

Teks boleh memuat penanda {sig:KEY}, {pd:KEY}, {ri:KEY} dan {date:N}
yang diganti kode/tanggal sebenarnya saat tabel dibuat dari database.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Callable
from unittest import mock

from django.db import transaction

from .corpus import SCORES_HIGH_UAT, SCORES_LOW


class _Rollback(Exception):
    pass


def in_rollback(func):
    """Jalankan simulasi tindakan penguji lalu batalkan semua perubahannya."""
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


def warning_of(key):
    sig = signal_of(key)
    return sig.early_warnings.order_by("-version").first() if sig else None


def recommendation_of(key):
    sig = signal_of(key)
    return sig.intelligence_recommendations.order_by("-version").first() if sig else None


# --------------------------------------------------------------------------
# Pemeriksaan
# --------------------------------------------------------------------------
def check_collection():
    from apps.collection.models import CollectionJob, CollectionSession
    from apps.collection.services.worker import claim_and_execute_one
    from apps.crawlers.unified import start_unified_collection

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
        return {
            "jobs": jobs.count(),
            "created": sum(j.total_created for j in jobs),
            "duplicate": sum(j.total_duplicate for j in jobs),
            "rejected": sum(j.total_rejected for j in jobs),
            "failed": sum(j.total_failed for j in jobs),
        }

    got = in_rollback(run)
    ok = (got["created"], got["duplicate"], got["rejected"], got["failed"]) == (4, 1, 1, 0)
    return ok, f"{got['jobs']} job; baru {got['created']}, duplikat {got['duplicate']}, ditolak {got['rejected']}, gagal {got['failed']}"


def _facts(key):
    return [
        (f.disease.code if f.disease else None, f.location.code if f.location else None,
         f.case_count, f.death_count, f.trend)
        for f in article(key).facts.order_by("created_at")
    ]


def check_uat02():
    facts = _facts("UAT-02")
    ok = facts == [("demam-berdarah-dengue", None, 120, None, "increasing")]
    return ok, f"fakta sistem: {facts}"


def check_uat03():
    facts = _facts("UAT-03")
    ok = len(facts) == 1 and facts[0][2] == 4 and facts[0][3] is None and facts[0][0] == "rabies"
    diseases = sorted(article("UAT-03").article_diseases.values_list("disease__code", flat=True))
    return ok, f"fakta sistem: {facts}; penyakit terdeteksi: {diseases}"


def check_uat04():
    meta = article("UAT-04").raw_metadata or {}
    relevance = meta.get("relevance_check") or {}
    ok = relevance.get("is_relevant") is False and not article("UAT-04").facts.exists()
    return ok, f"relevance_check.is_relevant={relevance.get('is_relevant')}"


def _validate_like_tester(key, *, category, admiralty, disease, location):
    from apps.assessments.models import ArticleValidationAssessment
    from apps.assessments.services.information_type_review import confirm_information_type
    from apps.entities.models import Disease
    from apps.entities.services.review import set_primary_article_disease, set_primary_article_location
    from apps.locations.models import Location

    analyst = user("uat_analis")
    art = article(key)
    ArticleValidationAssessment.objects.update_or_create(
        article=art,
        defaults=dict(validation_status="validated", source_reliability=admiralty[0],
                      information_credibility=admiralty[1], evaluated_by=analyst),
    )
    if disease:
        set_primary_article_disease(article=art, disease=Disease.objects.get(code=disease),
                                    reviewer=analyst, notes="uji")
    if location:
        set_primary_article_location(article=art, location=Location.objects.get(code=location),
                                     reviewer=analyst, notes="uji")
    confirm_information_type(art.pk, category, "Simulasi keputusan penguji.", analyst)
    art.refresh_from_db()
    return art


def check_uat05():
    from apps.signals.services.formation import evaluate_article_signal_candidate

    def run():
        art = _validate_like_tester("UAT-05", category="prevention_response", admiralty=("B", 2),
                                    disease="campak", location="32.01")
        return evaluate_article_signal_candidate(art)

    candidate = in_rollback(run)
    ok = (not candidate.is_ready) and any("Kategori kejadian penyakit" in b for b in candidate.blockers)
    return ok, "; ".join(candidate.blockers)


def check_uat06():
    from apps.signals.services.formation import evaluate_article_signal_candidate

    candidate = evaluate_article_signal_candidate(article("UAT-06"))
    ok = (not candidate.is_ready) and any("Validasi artikel" in b for b in candidate.blockers)
    loc = article("UAT-06").article_locations.count()
    return ok, f"lokasi terdeteksi: {loc}; penghalang: " + "; ".join(candidate.blockers)


def check_uat07():
    from apps.signals.services import form_signal_from_article

    def run():
        result = form_signal_from_article(
            article=article("UAT-07"), analyst=user("uat_analis"),
            title="Indikasi Leptospirosis Kota Semarang", summary="Uji", notes="Uji UAT-07",
        )
        sig = result.signal
        sig.refresh_from_db()
        codes = sorted(sig.indicators.values_list("indicator_type__code", flat=True))
        return result.created, sig.status, sig.priority_level, codes, sig.code

    created, status, priority, codes, code = in_rollback(run)
    ok = created and status == "needs_review" and priority == "high" and codes == ["case-reported", "death-reported"]
    return ok, f"sinyal baru {code}: status {status}, prioritas awal {priority}, indikator {codes}"


def check_uat08():
    from apps.signals.services import form_signal_from_article

    existing = signal_of("UAT-08A")

    def run():
        result = form_signal_from_article(
            article=article("UAT-08B"), analyst=user("uat_analis"),
            title="Indikasi DBD Kota Bandung", summary="Uji", notes="Uji UAT-08",
        )
        return result.created, result.signal.code, result.signal.signal_articles.count()

    created, code, n_articles = in_rollback(run)
    ok = (not created) and code == existing.code and n_articles == 2
    return ok, f"digabung ke {code} (baru={created}); artikel pendukung {n_articles}"


def check_uat09():
    from apps.signals.services.lifecycle import start_signal_review, validate_signal

    sig = signal_of("UAT-09")
    initial_status, initial_priority = sig.status, sig.priority_level

    def run():
        reviewer = user("uat_reviewer")
        s = sig
        start_signal_review(signal=s, reviewer=reviewer)
        s.refresh_from_db()
        validate_signal(signal=s, reviewer=reviewer, judgement="Bukti resmi, layak.", notes="uji")
        s.refresh_from_db()
        return s.status

    status = in_rollback(run)
    return (initial_status == "needs_review" and status == "validated"), (
        f"{sig.code}: awal {initial_status}, prioritas awal {initial_priority}; setelah divalidasi {status}"
    )


def check_uat10():
    from apps.signals.services.lifecycle import reject_signal

    sig = signal_of("UAT-10")
    initial_priority = sig.priority_level

    def run():
        s = sig
        reject_signal(signal=s, reviewer=user("uat_reviewer"),
                      notes="Kasus masih suspek, belum ada konfirmasi laboratorium.")
        s.refresh_from_db()
        return s.status

    status = in_rollback(run)
    return status == "rejected", f"{sig.code}: prioritas awal {initial_priority}; setelah ditolak {status}"


def _assess(key, scores):
    from apps.assessments.services.assessment import create_signal_assessment
    from apps.assessments.services.workspace import sync_signal_evaluations_from_information_balance
    from .seed import _scores_input

    sig = signal_of(key)

    def run():
        analyst = user("uat_analis")
        sync_signal_evaluations_from_information_balance(signal=sig, evaluator=analyst)
        a = create_signal_assessment(
            signal=sig, assessor=analyst,
            assessment_input=_scores_input({"scores": scores, "title": key}),
        )
        return a.priority_score, a.recommended_priority, a.confidence_score, a.recommended_confidence

    return sig, in_rollback(run)


def check_uat11():
    from apps.assessments.services.early_warning import PRIORITY_TO_WARNING_LEVEL

    sig, (score, priority, conf, conf_level) = _assess("UAT-11", SCORES_HIGH_UAT)
    level = PRIORITY_TO_WARNING_LEVEL[priority]
    ok = abs(score - 0.74) < 1e-6 and priority == "high" and level == "high"
    return ok, f"{sig.code}: skor prioritas {score:.2f} → {priority}, keyakinan {conf:.2f} ({conf_level}), level PD {level}"


def check_uat12():
    from apps.assessments.services.early_warning import PRIORITY_TO_WARNING_LEVEL

    sig, (score, priority, conf, conf_level) = _assess("UAT-12", SCORES_LOW)
    level = PRIORITY_TO_WARNING_LEVEL[priority]
    ok = abs(score - 0.37) < 1e-6 and priority == "low" and level == "monitoring"
    return ok, f"{sig.code}: skor prioritas {score:.2f} → {priority}, keyakinan {conf:.2f} ({conf_level}), level PD {level}"


def check_uat13():
    from apps.assessments.services.early_warning import evaluate_early_warning_eligibility

    sig = signal_of("UAT-13")
    assessment = sig.assessments.get(is_current=True)
    result = evaluate_early_warning_eligibility(assessment)
    ok = result.is_eligible and result.recommended_level == "critical" and abs(assessment.priority_score - 0.94) < 1e-6
    return ok, (
        f"{sig.code}: skor {assessment.priority_score:.2f} ({assessment.recommended_priority}), "
        f"layak terbit={result.is_eligible}, level {result.recommended_level}"
    )


def check_uat14():
    from apps.assessments.services.intelligence_recommendation import (
        evaluate_intelligence_recommendation_eligibility,
    )

    warning = warning_of("UAT-14")
    assessment = warning.assessment
    result = evaluate_intelligence_recommendation_eligibility(assessment)
    ok = warning.level == "high" and warning.status == "issued" and result.is_eligible
    return ok, f"{warning.code} level {warning.level} ({warning.status}); rekomendasi dapat dibuat={result.is_eligible}"


def check_uat15():
    from apps.assessments.services.intelligence_report import evaluate_report_signal

    sig = signal_of("UAT-15")
    warning = warning_of("UAT-15")
    rec = recommendation_of("UAT-15")
    result = evaluate_report_signal(sig)
    ok = warning.level == "advisory" and rec.status == "approved" and result.is_eligible
    return ok, f"{sig.code}: {warning.code} {warning.level}, {rec.code} {rec.status}, laporan dapat dibuat={result.is_eligible}"


def check_dashboard():
    from apps.assessments.models import EarlyWarning
    from apps.assessments.services.executive_dashboard import build_executive_dashboard_dataset

    summary = build_executive_dashboard_dataset()["summary"]
    highest = summary["highest_level"]
    highest_key = highest.get("key") if isinstance(highest, dict) else str(highest)
    closed = EarlyWarning.objects.filter(status="closed").count()
    spread = _spread_map_points()
    ok = summary["active_warning_count"] == 2 and highest_key == "high" and closed == 1 and spread == 15
    return ok, (
        f"peringatan aktif {summary['active_warning_count']} (tertinggi {highest_key}), "
        f"ditutup {closed}, sinyal aktif {summary['active_signal_count']}, titik Peta Sebaran {spread}"
    )


def _spread_map_points():
    import io
    import re

    from django.core.management import call_command

    buffer = io.StringIO()
    call_command("diagnose_maps", stdout=buffer)
    match = re.search(r"(\d+)\s+lokasi utama artikel sudah ditinjau dan sama\s+<- tampil di peta", buffer.getvalue())
    return int(match.group(1)) if match else -1


def check_disease_priority():
    from apps.assessments.services.disease_priority import build_disease_priority_dataset

    rows = build_disease_priority_dataset()
    top = [(r["name"], r["attention"]["key"]) for r in rows[:3]]
    ok = top == [("Antraks", "critical"), ("Pertusis", "high"), ("Demam Berdarah Dengue", "advisory")]
    return ok, "3 teratas: " + ", ".join(f"{n} ({k})" for n, k in top)


def check_rbac():
    from apps.accounts.permissions import Roles, has_role

    viewer = user("uat_pimpinan")
    ok = has_role(viewer, Roles.VIEWER) and not has_role(viewer, *Roles.CONTRIBUTORS)
    return ok, "uat_pimpinan hanya Viewer (tanpa hak ubah)"


def check_ai_mode():
    from apps.assessments.services.ai_information_type import request_suggestion
    from apps.uat.ai_cache import AiDisabledError
    from apps.uat.mode import ai_mode

    mode = ai_mode()
    if mode == "live":
        return False, "MEDINTEL_AI_MODE=live: AI tidak dibekukan"
    try:
        in_rollback(lambda: request_suggestion(article("UAT-04").pk))
    except AiDisabledError as exc:
        return True, f"mode {mode}: {str(exc)[:80]}..."
    return True, f"mode {mode}: jawaban diambil dari cache"


# --------------------------------------------------------------------------
# Skenario
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Scenario:
    id: str
    task: str
    criterion: str
    account: str
    data: str
    steps: str
    expected: str
    check: Callable[[], tuple[bool, str]]


SCENARIOS = (
    Scenario(
        "UAT-01", "directed_collection", "collection_validity", "uat_analis",
        "Korpus koleksi beku (6 artikel masuk dari 2 sumber simulasi RSS)",
        "Buat Kebutuhan Intelijen baru (mis. Difteri di Jawa Barat), lalu jalankan "
        "Koleksi Terpadu cakupan 'Semua sumber siap' tanpa Google News.",
        "Sesi koleksi selesai tanpa akses internet: 4 artikel baru, 1 duplikat "
        "(artikel difteri Garut yang sudah ada), 1 ditolak (URL halaman tag).",
        check_collection,
    ),
    Scenario(
        "UAT-02", "article_validation", "extraction_validity", "uat_analis",
        "Artikel 'Kasus DBD di Surabaya melonjak, dua anak meninggal' ({date:1})",
        "Buka Validasi Artikel, periksa hasil ekstraksi, koreksi fakta, tetapkan "
        "penyakit & lokasi utama, neraca B2, kategori Kejadian penyakit, simpan Tervalidasi.",
        "Sistem mengekstraksi DBD 120 kasus tren meningkat tetapi lokasi fakta kosong dan "
        "kematian tidak terbaca. Setelah koreksi (Kota Surabaya, 2 meninggal) artikel "
        "berstatus Valid dan siap dibentuk sinyal.",
        check_uat02,
    ),
    Scenario(
        "UAT-03", "article_validation", "extraction_validity", "uat_analis",
        "Artikel 'Empat kasus rabies di Kabupaten Sikka, tiga meninggal' ({date:1})",
        "Validasi artikel; pilih Rabies sebagai penyakit utama (Gigitan HPR hanya konteks), "
        "lengkapi jumlah kematian, neraca A2.",
        "Sistem mendeteksi Rabies dan Gigitan HPR, fakta 4 kasus tanpa kematian. "
        "Penguji melengkapi 3 kematian; artikel Valid dan siap dibentuk sinyal.",
        check_uat03,
    ),
    Scenario(
        "UAT-04", "article_validation", "collection_validity", "uat_analis",
        "Artikel 'Tips menjaga daya tahan tubuh saat musim hujan' ({date:1})",
        "Tinjau artikel lalu tandai Tidak Relevan dengan alasan.",
        "Sistem sudah menandai artikel tidak relevan (tidak ada penyakit surveilans) dan tidak "
        "membuat fakta. Setelah ditolak, artikel tidak muncul di kandidat sinyal.",
        check_uat04,
    ),
    Scenario(
        "UAT-05", "article_validation", "signal_validity", "uat_analis",
        "Artikel 'Cakupan imunisasi campak-rubella di Kabupaten Bogor capai 92 persen' ({date:2})",
        "Validasi artikel dengan kategori Pencegahan/respons, lalu coba bentuk sinyal.",
        "Artikel dapat disimpan Valid, tetapi sistem menolak membentuk sinyal: "
        "'Kategori kejadian penyakit belum dikonfirmasi; informasi konteks tidak boleh "
        "membentuk indikasi kasus.'",
        check_uat05,
    ),
    Scenario(
        "UAT-06", "article_validation", "collection_validity", "uat_analis",
        "Artikel forum 'Warga Garut resah, isu banyak warga diare usai hajatan' ({date:1})",
        "Nilai sumber (Forum Warga) dan informasi; putuskan relevansi.",
        "Sistem tidak menemukan lokasi maupun angka kasus; sinyal tidak dapat dibentuk "
        "selama artikel belum divalidasi. Keputusan yang diharapkan: neraca rendah (mis. E5) "
        "atau Tidak Relevan, dan tidak dibentuk sinyal.",
        check_uat06,
    ),
    Scenario(
        "UAT-07", "signal_confirmation", "signal_validity", "uat_analis",
        "Artikel Valid 'Leptospirosis di Kota Semarang: 14 kasus, 2 meninggal' ({date:2})",
        "Di Sinyal Intelijen, pilih kandidat artikel ini lalu Bentuk Sinyal.",
        "Sinyal baru berstatus Perlu Ditinjau, prioritas awal Tinggi (ada kematian), "
        "indikator 'kasus dilaporkan' dan 'kematian dilaporkan'.",
        check_uat07,
    ),
    Scenario(
        "UAT-08", "signal_confirmation", "signal_validity", "uat_analis",
        "Sinyal {sig:UAT-08A} (DBD Kota Bandung, {date:6}) + artikel lanjutan Valid ({date:3})",
        "Bentuk sinyal dari artikel 'Dinkes Kota Bandung: kasus DBD bertambah menjadi 52'.",
        "Tidak ada sinyal baru: artikel digabung sebagai bukti ke {sig:UAT-08A} "
        "(penyakit & lokasi sama dalam jendela 14 hari), artikel pendukung menjadi 2.",
        check_uat08,
    ),
    Scenario(
        "UAT-09", "signal_confirmation", "signal_validity", "uat_reviewer",
        "Sinyal {sig:UAT-09} Difteri Kabupaten Garut (Perlu Ditinjau)",
        "Mulai tinjau, isi judgement, Validasi sinyal.",
        "Status berubah menjadi Tervalidasi dan riwayat keputusan tercatat atas nama Reviewer.",
        check_uat09,
    ),
    Scenario(
        "UAT-10", "signal_confirmation", "signal_validity", "uat_reviewer",
        "Sinyal {sig:UAT-10} Chikungunya Kota Depok (5 kasus suspek, neraca C3)",
        "Tolak sinyal dengan alasan 'kasus masih suspek, belum ada konfirmasi laboratorium'.",
        "Status Ditolak; sinyal tidak muncul di daftar assessment.",
        check_uat10,
    ),
    Scenario(
        "UAT-11", "threat_assessment", "assessment_traceability", "uat_analis",
        "Sinyal {sig:UAT-11} Campak Kota Makassar (Tervalidasi)",
        "Isi assessment: urgensi 4, dampak 4, cakupan wilayah 3, kecepatan 4, kerentanan 3, "
        "kelengkapan 0,8, konsistensi 0,8. Simpan selesai lalu terapkan rekomendasi.",
        "Skor prioritas 0,74 → prioritas Tinggi → usulan level Peringatan Tinggi. "
        "Reliabilitas/kredibilitas terisi otomatis dari neraca B2 artikel.",
        check_uat11,
    ),
    Scenario(
        "UAT-12", "threat_assessment", "assessment_traceability", "uat_analis",
        "Sinyal {sig:UAT-12} Diare Akut Kabupaten Cianjur (Tervalidasi)",
        "Isi assessment: 2, 2, 1, 2, 2; kelengkapan 0,6, konsistensi 0,6.",
        "Skor prioritas 0,37 → prioritas Rendah → usulan level Pemantauan.",
        check_uat12,
    ),
    Scenario(
        "UAT-13", "warning_recommendation", "early_warning_usefulness", "uat_reviewer",
        "Sinyal {sig:UAT-13} Antraks Kabupaten Demak, assessment Kritis sudah diterapkan",
        "Buka Peringatan Dini, periksa draf yang terisi otomatis, Terbitkan.",
        "Peringatan dini baru level Peringatan Kritis (skor 0,94). Dashboard Eksekutif "
        "kemudian menampilkan 3 peringatan aktif dengan level tertinggi Kritis.",
        check_uat13,
    ),
    Scenario(
        "UAT-14", "warning_recommendation", "recommendation_actionability", "uat_analis → uat_reviewer",
        "Peringatan {pd:UAT-14} Pertusis Kabupaten Bandung, level Tinggi (terbit {date:5})",
        "Analis membuat draf Rekomendasi Intelijen dari peringatan ini; Reviewer menyetujui.",
        "Rekomendasi baru berstatus Draf lalu Disetujui, tertaut ke peringatan dan assessment.",
        check_uat14,
    ),
    Scenario(
        "UAT-15", "intelligence_report", "report_accountability", "uat_analis",
        "Sinyal {sig:UAT-15} DBD Kota Bekasi: {pd:UAT-15} Waspada + {ri:UAT-15} disetujui",
        "Buat Laporan Intelijen dari sinyal ini, lengkapi bagian, finalkan, ekspor PDF.",
        "Laporan dapat dibuat dari sinyal, memuat peringatan dan rekomendasi, dan "
        "terunduh sebagai PDF.",
        check_uat15,
    ),
    Scenario(
        "UAT-16", "dashboard", "early_warning_usefulness", "uat_pimpinan",
        "Seluruh data beku",
        "Buka Dashboard Eksekutif, Peta Ancaman, Peta Sebaran, Prioritas Penyakit.",
        "Dashboard Eksekutif: 2 peringatan aktif (tertinggi Tinggi) + 1 riwayat ditutup. "
        "Peta Ancaman menampilkan 2 peringatan aktif. Peta Sebaran menampilkan 15 titik kasus "
        "tervalidasi, termasuk tren DBD Kota Malang dan Kabupaten Sidoarjo ({date:12} s.d. {date:2}).",
        check_dashboard,
    ),
    Scenario(
        "UAT-17", "dashboard", "scope_alignment", "uat_pimpinan",
        "Seluruh sinyal, assessment dan peringatan beku",
        "Buka Prioritas Penyakit dan periksa urutan serta dasar tingkat perhatian.",
        "Tiga teratas: Antraks (Kritis, dari assessment), Pertusis (Tinggi, dari {pd:UAT-14}), "
        "Demam Berdarah Dengue (Waspada, dari {pd:UAT-15}).",
        check_disease_priority,
    ),
    Scenario(
        "UAT-18", "control", "report_accountability", "uat_pimpinan",
        "Akun pimpinan (Viewer)",
        "Coba buka aksi ubah (validasi artikel, bentuk sinyal, terbitkan peringatan).",
        "Tombol aksi tidak tersedia / akses ditolak (403); halaman baca tetap bisa dibuka.",
        check_rbac,
    ),
    Scenario(
        "UAT-19", "control", "collection_validity", "uat_master",
        "Artikel UAT-04 (belum punya jawaban AI di cache)",
        "Minta Rekomendasi AI jenis informasi untuk artikel ini.",
        "Mode UAT: AI tidak dipanggil; muncul pesan bahwa jawaban AI belum ada di cache "
        "sehingga langkah dilakukan manual. Hasil uji tidak bergantung pada AI.",
        check_ai_mode,
    ),
)


def resolve(text: str, anchor=None) -> str:
    """Ganti penanda {sig:KEY} dll. dengan kode/tanggal sebenarnya."""
    import re

    from django.utils import timezone

    anchor = anchor or timezone.localdate()

    def repl(match):
        kind, value = match.group(1), match.group(2)
        try:
            if kind == "sig":
                sig = signal_of(value)
                return sig.code if sig else value
            if kind == "pd":
                warning = warning_of(value)
                return warning.code if warning else value
            if kind == "ri":
                rec = recommendation_of(value)
                return rec.code if rec else value
            if kind == "date":
                return (anchor - timedelta(days=int(value))).strftime("%d-%m-%Y")
        except Exception:  # noqa: BLE001 - tabel tetap dibuat tanpa database
            return f"{kind.upper()}({value})"
        return match.group(0)

    return re.sub(r"\{(sig|pd|ri|date):([^}]+)\}", repl, text)


def run_checks():
    from django.test.utils import override_settings

    with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
        return _run_checks()


def _run_checks():
    results = []
    for scenario in SCENARIOS:
        try:
            ok, observed = scenario.check()
        except Exception as exc:  # noqa: BLE001 - laporkan, jangan berhenti
            ok, observed = False, f"ERROR: {exc.__class__.__name__}: {exc}"
        results.append((scenario, ok, observed))
    return results
