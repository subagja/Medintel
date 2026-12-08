"""Halaman Kinerja Teknis (naskah Bab III 3.1.5 dan 3.2.5).

Hanya-baca: menampilkan metrik teknis sistem (pengumpulan, mutu data,
ketepatan waktu termasuk jeda terbit -> tampil) untuk Bab 4. Penilaian
ahli dan UAT tidak di sini; keduanya memakai instrumen terpisah (Word).
"""
import csv
from datetime import timedelta

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.accounts.permissions import Roles, require_role

from .services import build_quality_report

TECHNICAL_SECTIONS = {"collection", "data_quality", "effectiveness", "timeliness"}


def _period(request):
    today = timezone.localdate()
    period_end = parse_date(request.GET.get("date_to", "")) or today
    period_start = parse_date(request.GET.get("date_from", "")) or (
        period_end - timedelta(days=29)
    )
    if period_end < period_start:
        period_start, period_end = period_end, period_start
    return period_start, period_end


@require_role(*Roles.ALL)
def technical_performance(request: HttpRequest) -> HttpResponse:
    period_start, period_end = _period(request)
    report = build_quality_report(period_start, period_end)
    sections = [s for s in report["sections"] if s["code"] in TECHNICAL_SECTIONS]

    if request.GET.get("format") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            f'attachment; filename="kinerja_teknis_{period_start}_{period_end}.csv"'
        )
        response.write("﻿")
        writer = csv.writer(response, delimiter=";")
        writer.writerow(["Bagian", "Kode", "Metrik", "Nilai", "Satuan", "Pembilang", "Penyebut", "Catatan"])
        for section in sections:
            for metric in section["metrics"]:
                writer.writerow([
                    section["title"], metric["code"], metric["label"], metric.get("value"),
                    metric.get("unit", ""), metric.get("numerator", ""),
                    metric.get("denominator", ""), metric.get("note", ""),
                ])
        return response

    return render(
        request,
        "quality/technical_performance.html",
        {
            "page_title": "Kinerja Teknis",
            "active_menu": "technical-performance",
            "period_start": period_start,
            "period_end": period_end,
            "sections": sections,
        },
    )
