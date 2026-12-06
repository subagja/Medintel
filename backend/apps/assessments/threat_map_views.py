from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from apps.accounts.permissions import Roles, require_role

from apps.entities.models import Disease

from .models import EarlyWarning
from .services.threat_map import (
    LEVEL_SEVERITY,
    active_warning_queryset,
    build_news_intensity,
    build_threat_map_dataset,
    history_warning_queryset,
)

NEWS_PERIOD_CHOICES = (30, 90, 365, 0)  # 0 = semua waktu


def _valid_uuid(value: str) -> str:
    try:
        return str(UUID(value))
    except (TypeError, ValueError, AttributeError):
        return ""


@require_role(*Roles.ALL)
def threat_map_workspace(request: HttpRequest) -> HttpResponse:
    all_active = active_warning_queryset()
    active_count = all_active.count()
    history_count = history_warning_queryset().count()

    # Riwayat: "1" tampilkan, "0" sembunyikan, kosong = otomatis
    # (ditampilkan bila tidak ada peringatan aktif sama sekali).
    history_param = request.GET.get("riwayat", "")
    if history_param in ("0", "1"):
        show_history = history_param == "1"
        history_auto = False
    else:
        show_history = active_count == 0 and history_count > 0
        history_auto = show_history
    show_news = request.GET.get("berita", "1") != "0"
    try:
        news_days = int(request.GET.get("periode", "365"))
    except ValueError:
        news_days = 365
    if news_days not in NEWS_PERIOD_CHOICES:
        news_days = 365

    disease_choices = Disease.objects.filter(
        primary_signals__early_warnings__is_current=True,
        primary_signals__early_warnings__status__in=(
            EarlyWarning.Status.ISSUED,
            EarlyWarning.Status.CLOSED,
        ),
    ).distinct().order_by("name")

    selected_disease = _valid_uuid(request.GET.get("disease", ""))
    selected_level = request.GET.get("level", "")
    if selected_level not in LEVEL_SEVERITY:
        selected_level = ""

    filtered = all_active
    if selected_disease:
        filtered = filtered.filter(
            signal__primary_disease_id=selected_disease
        )
    if selected_level:
        filtered = filtered.filter(level=selected_level)

    warnings = list(filtered)
    if show_history:
        history = history_warning_queryset()
        if selected_disease:
            history = history.filter(signal__primary_disease_id=selected_disease)
        if selected_level:
            history = history.filter(level=selected_level)
        warnings += list(history)
    dataset = build_threat_map_dataset(warnings)

    from django.utils.dateparse import parse_datetime
    from django.utils import timezone as django_timezone

    for item in dataset.warnings:
        issued_dt = parse_datetime(item["issued_at"])
        item["issued_at_display"] = (
            django_timezone.localtime(issued_dt).strftime("%d %b %Y %H:%M")
            if issued_dt
            else item["issued_at"]
        )

    selected_warning_id = _valid_uuid(request.GET.get("warning", ""))
    selected_warning = next(
        (
            item
            for item in dataset.warnings
            if item["id"] == selected_warning_id
        ),
        dataset.warnings[0] if dataset.warnings else None,
    )

    active_items = [item for item in dataset.warnings if item["is_active"]]
    highest_province = next(
        (
            province
            for province in dataset.provinces
            if any(item["is_active"] for item in province["warnings"])
        ),
        None,
    )
    news = (
        build_news_intensity(days=news_days, disease_id=selected_disease)
        if show_news
        else {"days": news_days, "provinces": [], "article_total": 0}
    )
    summary = {
        "active": len(active_items),
        "history": len(dataset.warnings) - len(active_items),
        "news_articles": news["article_total"],
        "news_provinces": len(news["provinces"]),
        "provinces": sum(1 for p in dataset.provinces if p["is_active"]),
        "highest_level": (
            highest_province["level_label"]
            if highest_province
            else "Belum ada"
        ),
        "unmapped": len(dataset.unmapped_warnings),
    }

    # Baris tabel "Hotspot Terbaru" -- terpisah dari `warnings` (yang
    # tetap ISO string untuk dikonsumsi JS peta interaktif), supaya
    # tanggalnya bisa ditampilkan human-friendly di tabel.
    from django.utils.dateparse import parse_datetime
    from django.utils import timezone as django_timezone

    hotspot_rows = []
    for warning in dataset.warnings[:10]:
        issued_dt = parse_datetime(warning["issued_at"])
        hotspot_rows.append(
            {
                **warning,
                "issued_at_display": (
                    django_timezone.localtime(issued_dt).strftime(
                        "%d %b %Y %H:%M"
                    )
                    if issued_dt
                    else warning["issued_at"]
                ),
            }
        )

    return render(
        request,
        "assessments/threat_map_workspace.html",
        {
            "page_title": "Peta Ancaman",
            "active_menu": "threat_map",
            "disease_choices": disease_choices,
            "level_choices": EarlyWarning.Level.choices,
            "selected_disease": selected_disease,
            "selected_level": selected_level,
            "hotspot_rows": hotspot_rows,
            "selected_warning": selected_warning,
            "warnings": dataset.warnings,
            "provinces": dataset.provinces,
            "unmapped_warnings": dataset.unmapped_warnings,
            "summary": summary,
            "news": news,
            "news_period_choices": NEWS_PERIOD_CHOICES,
            "show_history": show_history,
            "history_auto": history_auto,
            "history_total": history_count,
            "show_news": show_news,
        },
    )
