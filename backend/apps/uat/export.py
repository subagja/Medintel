"""Ekspor hasil kerja satu salinan UAT (data penelitian) ke Excel atau CSV.

Dipanggil di dalam salinan yang aktif (``multi.use_copy``) atau, di laptop,
pada database UAT dari DATABASE_URL. Isi:

* Tindakan     : satu baris per tindakan (riwayat validasi artikel, status
                 sinyal, peringatan dini, rekomendasi/tindak lanjut, laporan,
                 tinjauan) plus keadaan terakhir assessment dan penilaian.
                 Kolom "Asal" = "peserta" bila waktunya setelah reset selesai.
* Status akhir : keadaan kasus K-01..K-05 saat diekspor.
* Info         : salinan, D0, waktu reset, waktu ekspor, sidik data.
* Mentah-*     : semua kolom tabel riwayat, untuk analisis lanjutan.
"""
from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass, field
from datetime import datetime

from django.utils import timezone

PARTICIPANT = "peserta"
SEED = "data awal"

ACTION_COLUMNS = [
    "Waktu", "Asal", "Akun", "Kasus", "Jenis", "Objek", "Tindakan",
    "Status sebelum", "Status sesudah", "Alasan / catatan", "Rincian",
]


@dataclass
class Sheet:
    name: str
    columns: list[str]
    rows: list[list] = field(default_factory=list)


def _local(value):
    if not value:
        return ""
    if isinstance(value, datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return str(value)


def _username(user):
    return getattr(user, "username", "") if user else ""


def _display(obj, field_name):
    value = getattr(obj, field_name, "")
    getter = getattr(obj, f"get_{field_name}_display", None)
    if value and getter:
        return f"{getter()} ({value})"
    return value or ""


def _plain(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return _local(value)
    if isinstance(value, (dict, list)):
        import json

        return json.dumps(value, ensure_ascii=False, default=str)
    if hasattr(value, "_meta"):
        return getattr(value, "username", None) or str(value)
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)  # UUID, Decimal, date, dll.


def _changes(before, after):
    """Ringkas before/after JSON tinjauan: hanya kolom yang berubah."""
    before, after = before or {}, after or {}
    keys = [k for k in sorted(set(before) | set(after)) if before.get(k) != after.get(k)]
    return "; ".join(f"{k}: {before.get(k)!s} -> {after.get(k)!s}" for k in keys)


class _Cases:
    """Petakan artikel/sinyal ke kode kasus K-xx dan kunci data beku."""

    def __init__(self):
        from apps.articles.models import Article

        from .scenarios import CASES

        by_fixture = {item.fixture: item.code for item in CASES}
        self.article_key = {}
        self.article_case = {}
        for pk, meta in Article.objects.values_list("pk", "raw_metadata"):
            key = (meta or {}).get("uat_fixture", "")
            self.article_key[pk] = key
            if key in by_fixture:
                self.article_case[pk] = by_fixture[key]
        from apps.signals.models import SignalArticle

        self.signal_case = {}
        for signal_id, article_id in SignalArticle.objects.values_list("signal_id", "article_id"):
            code = self.article_case.get(article_id)
            if code:
                self.signal_case.setdefault(signal_id, set()).add(code)

    def of_article(self, article_id):
        return self.article_case.get(article_id, "")

    def of_signal(self, signal_id):
        return ", ".join(sorted(self.signal_case.get(signal_id, ())))


def _uuid(value):
    import uuid

    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError):
        return None


def _origin(when, reset_at):
    if not when or not reset_at:
        return ""
    return PARTICIPANT if when > reset_at else SEED


def _signal_label(signal):
    return f"{signal.code} {signal.title}".strip() if signal else ""


def action_rows(reset_at=None) -> list[list]:
    from apps.assessments.models import (
        ArticleValidationHistory,
        EarlyWarningHistory,
        InformationEvaluation,
        InformationGap,
        IntelligenceRecommendationHistory,
        IntelligenceReportHistory,
        SignalAssessment,
        SourceEvaluation,
    )
    from apps.entities.models import ExtractionReviewLog
    from apps.indicators.models import IndicatorReviewLog
    from apps.requirements.models import RequirementHistory
    from apps.signals.models import SignalHistory

    cases = _Cases()
    rows = []

    def add(when, user, case, kind, obj, action, before, after, notes, detail=""):
        rows.append([
            when, _origin(when, reset_at), _username(user), case, kind, obj, action,
            before, after, notes or "", detail,
        ])

    for h in ArticleValidationHistory.objects.select_related("assessment__article", "changed_by"):
        article = h.assessment.article
        key = cases.article_key.get(article.pk, "")
        detail = []
        if h.previous_source_reliability != h.new_source_reliability:
            detail.append(f"reliabilitas sumber {h.previous_source_reliability or '-'} -> {h.new_source_reliability or '-'}")
        if h.previous_information_credibility != h.new_information_credibility:
            detail.append(
                f"kredibilitas informasi {h.previous_information_credibility or '-'} -> "
                f"{h.new_information_credibility or '-'}"
            )
        add(h.changed_at, h.changed_by, cases.of_article(article.pk), "Validasi artikel",
            f"{key + ' ' if key else ''}{article.title}", "Ubah validasi",
            _display(h, "previous_status"), _display(h, "new_status"), h.change_notes, "; ".join(detail))

    for h in SignalHistory.objects.select_related("signal", "changed_by"):
        add(h.changed_at, h.changed_by, cases.of_signal(h.signal_id), "Status sinyal",
            _signal_label(h.signal), "Ubah status", _display(h, "from_status"),
            _display(h, "to_status"), h.reason, _plain(h.metadata) if h.metadata else "")

    for h in EarlyWarningHistory.objects.select_related("warning__signal", "changed_by"):
        add(h.changed_at, h.changed_by, cases.of_signal(h.warning.signal_id), "Peringatan dini",
            f"{h.warning.code} ({_signal_label(h.warning.signal)})", h.get_action_display(),
            _display(h, "from_status"), _display(h, "to_status"), h.notes)

    for h in IntelligenceRecommendationHistory.objects.select_related(
        "recommendation__signal", "changed_by"
    ):
        rec = h.recommendation
        add(h.changed_at, h.changed_by, cases.of_signal(rec.signal_id), "Rekomendasi / tindak lanjut",
            f"{rec.code} {rec.title}", h.get_action_display(), _display(h, "from_status"),
            _display(h, "to_status"), h.notes)

    for h in IntelligenceReportHistory.objects.select_related("report", "changed_by"):
        add(h.changed_at, h.changed_by, "", "Laporan intelijen", str(h.report),
            h.get_action_display(), _display(h, "from_status"), _display(h, "to_status"), h.notes)

    for h in RequirementHistory.objects.select_related("requirement", "changed_by"):
        add(h.changed_at, h.changed_by, "", "Kebutuhan informasi", str(h.requirement),
            h.get_action_display(), _display(h, "from_status"), _display(h, "to_status"), h.notes)

    for h in ExtractionReviewLog.objects.select_related("reviewer"):
        add(h.reviewed_at, h.reviewer, cases.of_article(_uuid((h.after_data or {}).get("article_id"))),
            "Tinjauan ekstraksi", f"{h.object_type} {h.object_id}", _display(h, "action"),
            (h.before_data or {}).get("validation_status", ""),
            (h.after_data or {}).get("validation_status", ""), h.notes,
            _changes(h.before_data, h.after_data))

    for h in IndicatorReviewLog.objects.select_related("indicator", "reviewer"):
        add(h.reviewed_at, h.reviewer, "", "Tinjauan indikator", str(h.indicator),
            _display(h, "action"), (h.before_data or {}).get("status", ""),
            (h.after_data or {}).get("status", ""), h.notes, _changes(h.before_data, h.after_data))

    # Keadaan terakhir penilaian yang tidak punya tabel riwayat sendiri.
    for a in SignalAssessment.objects.select_related("signal", "assessed_by"):
        detail = (
            f"skor ancaman {a.threat_score} {a.threat_level}; keyakinan {a.recommended_confidence}; "
            f"saran {_display(a, 'follow_up_suggestion') or '-'}; keputusan tindak lanjut "
            f"{_display(a, 'follow_up_decision') or '-'}; aktif={'ya' if a.is_current else 'tidak'}"
        )
        add(a.updated_at, a.assessed_by, cases.of_signal(a.signal_id), "Assessment ancaman (keadaan terakhir)",
            f"{_signal_label(a.signal)} v{a.version}", "Assessment", "", _display(a, "status"),
            a.analytical_judgement, detail)

    for gap in InformationGap.objects.select_related("assessment__signal", "resolved_by"):
        if not gap.resolved_at:
            continue
        add(gap.resolved_at, gap.resolved_by, cases.of_signal(gap.assessment.signal_id),
            "Celah informasi", gap.description[:120], "Selesaikan celah", "", _display(gap, "status"),
            gap.resolution_notes)

    for ev in SourceEvaluation.objects.select_related("signal", "source", "evaluated_by"):
        add(ev.updated_at, ev.evaluated_by, cases.of_signal(ev.signal_id), "Evaluasi sumber (keadaan terakhir)",
            f"{_signal_label(ev.signal)} / {ev.source}", "Evaluasi", "", _display(ev, "reliability_level"),
            ev.notes, f"skor {ev.reliability_score}")

    for ev in InformationEvaluation.objects.select_related("signal", "article", "evaluated_by"):
        add(ev.updated_at, ev.evaluated_by, cases.of_signal(ev.signal_id), "Evaluasi informasi (keadaan terakhir)",
            f"{_signal_label(ev.signal)} / {ev.article.title if ev.article_id else '-'}", "Evaluasi", "",
            _display(ev, "credibility_level"), ev.notes, f"skor {ev.credibility_score}")

    rows.sort(key=lambda r: (r[0] or timezone.now(), r[4]))
    for row in rows:
        row[0] = _local(row[0])
    return rows


def final_state_rows() -> list[list]:
    from apps.assessments.models import ArticleValidationAssessment

    from .scenarios import CASES, article, signal_of

    rows = []
    for item in CASES:
        try:
            art = article(item.fixture)
        except Exception:  # noqa: BLE001 - kasus hilang = tampilkan kosong
            rows.append([item.code, item.scenario, "(artikel tidak ditemukan)"] + [""] * 10)
            continue
        sig = signal_of(item.fixture)
        validation = ArticleValidationAssessment.objects.filter(article=art).first()
        current = sig.assessments.filter(is_current=True).order_by("-version").first() if sig else None
        warning = sig.early_warnings.order_by("-version", "-created_at").first() if sig else None
        rec = sig.intelligence_recommendations.order_by("-version", "-created_at").first() if sig else None
        rows.append([
            item.code,
            item.scenario,
            art.title,
            _display(validation, "validation_status") if validation else "",
            sig.code if sig else "",
            _display(sig, "status") if sig else "",
            _display(sig, "priority_level") if sig else "",
            _display(sig, "confidence_level") if sig else "",
            f"{current.threat_score} {current.threat_level}" if current else "",
            _display(current, "follow_up_suggestion") if current else "",
            _display(current, "follow_up_decision") if current else "",
            f"{warning.code} {_display(warning, 'status')}" if warning else "",
            f"{rec.code} {_display(rec, 'status')}" if rec else "",
        ])
    return rows


FINAL_COLUMNS = [
    "Kasus", "Skenario", "Artikel", "Validasi artikel", "Sinyal", "Status sinyal", "Prioritas",
    "Keyakinan", "Ancaman (skor, tingkat)", "Saran tindak lanjut", "Keputusan tindak lanjut",
    "Peringatan dini terakhir", "Rekomendasi terakhir",
]


def raw_sheet(model, name) -> Sheet:
    fields = list(model._meta.concrete_fields)
    sheet = Sheet(name, [f.name for f in fields])
    for obj in model.objects.all():
        sheet.rows.append([_plain(getattr(obj, f.name)) for f in fields])
    return sheet


def build_sheets(copy: str = "", reset_at=None) -> list[Sheet]:
    from apps.assessments.models import (
        ArticleValidationHistory,
        EarlyWarningHistory,
        IntelligenceRecommendationHistory,
        SignalAssessment,
    )
    from apps.signals.models import SignalHistory

    from .scenarios import anchor_date, dataset_fingerprint

    actions = action_rows(reset_at)
    fingerprint, count = dataset_fingerprint()
    participant_rows = [r for r in actions if r[1] == PARTICIPANT]
    info = Sheet("Info", ["Butir", "Nilai"], [
        ["Salinan", copy or "-"],
        ["D0 (tanggal acuan data beku)", str(anchor_date())],
        ["Reset selesai", _local(reset_at) or "tidak diketahui"],
        ["Diekspor", _local(timezone.now())],
        ["Sidik data saat ekspor", f"{fingerprint} ({count} baris)"],
        ["Jumlah tindakan peserta", len(participant_rows)],
        ["Catatan", "Asal 'peserta' = tindakan setelah reset selesai; 'data awal' = isi data beku. "
                    "Baris '(keadaan terakhir)' menunjukkan isian terakhir, bukan riwayat lengkap."],
    ])
    sheets = [
        Sheet("Tindakan", ACTION_COLUMNS, actions),
        Sheet("Status akhir", FINAL_COLUMNS, final_state_rows()),
        info,
    ]
    for model, name in (
        (ArticleValidationHistory, "Mentah-ValidasiArtikel"),
        (SignalHistory, "Mentah-StatusSinyal"),
        (SignalAssessment, "Mentah-Assessment"),
        (EarlyWarningHistory, "Mentah-PeringatanDini"),
        (IntelligenceRecommendationHistory, "Mentah-Rekomendasi"),
    ):
        sheets.append(raw_sheet(model, name))
    return sheets


def _cell(value):
    # Cegah formula injection saat dibuka di Excel.
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@") and len(value) > 1:
        return "'" + value
    return value


def to_xlsx(sheets: list[Sheet]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    workbook = Workbook()
    workbook.remove(workbook.active)
    for sheet in sheets:
        ws = workbook.create_sheet(sheet.name[:31])
        ws.append(sheet.columns)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for row in sheet.rows:
            ws.append([_cell(_plain(v)) for v in row])
        ws.freeze_panes = "A2"
        for index, column in enumerate(sheet.columns, start=1):
            width = max([len(str(column))] + [len(str(r[index - 1])) for r in sheet.rows[:200]])
            ws.column_dimensions[ws.cell(row=1, column=index).column_letter].width = min(max(width, 8), 60)
    out = io.BytesIO()
    workbook.save(out)
    return out.getvalue()


def to_csv_zip(sheets: list[Sheet]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for sheet in sheets:
            text = io.StringIO()
            writer = csv.writer(text)
            writer.writerow(sheet.columns)
            for row in sheet.rows:
                writer.writerow([_cell(_plain(v)) for v in row])
            # BOM agar Excel membaca UTF-8 dengan benar.
            archive.writestr(f"{sheet.name}.csv", "﻿" + text.getvalue())
    return out.getvalue()


def export_copy(copy: str, fmt: str = "xlsx") -> bytes:
    """Ekspor salinan aktif; waktu reset diambil dari berkas meta salinan."""
    from .multi import read_meta

    meta = read_meta(copy) if copy else {}
    reset_at = None
    if meta.get("reset_at"):
        reset_at = datetime.fromisoformat(meta["reset_at"])
    sheets = build_sheets(copy=copy, reset_at=reset_at)
    return to_csv_zip(sheets) if fmt == "csv" else to_xlsx(sheets)
