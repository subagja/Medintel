"""Brief situasi satu penyakit dari data OSINT tervalidasi (tanpa AI).

Dipakai di detail Penyakit Prioritas: angka ringkas, narasi singkat, dan
data grafik (tren mingguan & lokasi teratas). Angka kasus adalah angka yang
dilaporkan media, bukan data epidemiologis resmi.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.articles.models import Article
from apps.assessments.models import ArticleValidationAssessment
from apps.entities.models import ArticleFact, ValidationStatus
from apps.locations.models import Location

WEEKS = 8
WINDOW_DAYS = 30


def _number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def _article_date(article):
    value = article.published_at or article.crawled_at or article.created_at
    return timezone.localtime(value).date() if value else None


def _province_of(location, cache):
    """Naik ke induk sampai level provinsi; lokasi tanpa provinsi tetap dirinya."""
    if location.pk in cache:
        return cache[location.pk]
    current, seen = location, set()
    while current is not None and current.pk not in seen:
        seen.add(current.pk)
        if current.administrative_level == Location.AdministrativeLevel.PROVINCE:
            break
        current = current.parent
    result = current if current is not None and current.administrative_level == Location.AdministrativeLevel.PROVINCE else location
    cache[location.pk] = result
    return result


def build_disease_brief(disease, *, as_of=None) -> dict:
    today = timezone.localdate() if as_of is None else as_of.date()

    articles = list(
        Article.objects.filter(
            article_diseases__disease=disease,
            validation_assessment__validation_status=(
                ArticleValidationAssessment.ValidationStatus.VALIDATED
            ),
        )
        .distinct()
        .only("pk", "title", "published_at", "crawled_at", "created_at", "original_url")
    )
    article_dates = {article.pk: _article_date(article) for article in articles}

    # Bila 30 hari terakhir kosong, jangkarkan periode ke laporan terakhir
    # agar brief tetap informatif (mis. data koleksi periode penelitian).
    known_dates = [day for day in article_dates.values() if day]
    anchored = False
    if known_dates and max(known_dates) < today - timedelta(days=WINDOW_DAYS):
        today = max(known_dates)
        anchored = True
    window_start = today - timedelta(days=WINDOW_DAYS)

    facts = list(
        ArticleFact.objects.filter(
            disease=disease,
            article_id__in=article_dates.keys(),
        )
        .exclude(validation_status=ValidationStatus.REJECTED)
        .filter(Q(case_count__isnull=False) | Q(death_count__isnull=False))
        .select_related("location", "location__parent", "location__parent__parent")
    )

    # Mingguan: artikel tervalidasi & kasus terlapor (angka terbesar per artikel).
    week_labels, week_articles, week_cases = [], [], []
    for index in range(WEEKS, 0, -1):
        start = today - timedelta(weeks=index) + timedelta(days=1)
        end = start + timedelta(days=6)
        week_labels.append(start.strftime("%d %b"))
        ids = {pk for pk, day in article_dates.items() if day and start <= day <= end}
        week_articles.append(len(ids))
        cases_by_article = defaultdict(int)
        for fact in facts:
            if fact.article_id in ids and fact.case_count:
                cases_by_article[fact.article_id] = max(
                    cases_by_article[fact.article_id], fact.case_count
                )
        week_cases.append(sum(cases_by_article.values()))

    # Lokasi teratas: angka terlapor terbaru per lokasi dalam 30 hari.
    latest_by_location = {}
    deaths_by_location = {}
    for fact in facts:
        day = article_dates.get(fact.article_id)
        if fact.location is None or not day or day < window_start:
            continue
        key = fact.location
        current = latest_by_location.get(key)
        if fact.case_count and (current is None or day >= current[0]):
            latest_by_location[key] = (day, fact.case_count)
        if fact.death_count:
            deaths_by_location[key] = max(deaths_by_location.get(key, 0), fact.death_count)
    top_locations = sorted(
        ((location, value[1]) for location, value in latest_by_location.items()),
        key=lambda item: -item[1],
    )[:5]

    recent = [a for a in articles if (article_dates[a.pk] or today) >= window_start]
    recent.sort(key=lambda a: article_dates[a.pk] or today, reverse=True)
    total_cases = sum(value for _, value in latest_by_location.values())
    total_deaths = sum(deaths_by_location.values())
    last_report = article_dates[recent[0].pk] if recent else None

    this_week, last_week = week_articles[-1], week_articles[-2] if WEEKS > 1 else 0
    if this_week > last_week:
        trend = "meningkat"
    elif this_week < last_week:
        trend = "menurun"
    else:
        trend = "stabil"

    name = disease.name
    if recent:
        period = (
            f"Dalam {WINDOW_DAYS} hari hingga laporan terakhir ({today:%d %b %Y})"
            if anchored
            else f"Dalam {WINDOW_DAYS} hari terakhir"
        )
        sentences = [
            f"{period} terdapat {len(recent)} artikel tervalidasi "
            f"tentang {name}"
            + (f" dari {len(latest_by_location)} lokasi" if latest_by_location else "")
            + "."
        ]
        if top_locations:
            location, value = top_locations[0]
            sentences.append(
                f"Angka terlapor tertinggi berasal dari {location} ({_number(value)} kasus)."
            )
        if total_deaths:
            sentences.append(f"Tercatat {_number(total_deaths)} kematian terlapor.")
        sentences.append(
            f"Jumlah pemberitaan {'minggu terakhir' if anchored else 'minggu ini'} {trend} dibanding minggu sebelumnya "
            f"({this_week} vs {last_week} artikel)."
        )
        narrative = " ".join(sentences)
    else:
        narrative = (
            f"Belum ada artikel tervalidasi tentang {name} dalam {WINDOW_DAYS} hari terakhir."
        )

    # Harian 30 hari: artikel tervalidasi & indikasi baru (untuk grafik tren).
    from apps.signals.models import Signal

    signal_days = defaultdict(int)
    for detected in Signal.objects.filter(
        primary_disease=disease,
        first_detected_at__date__gte=window_start,
        first_detected_at__date__lte=today,
    ).values_list("first_detected_at", flat=True):
        signal_days[timezone.localtime(detected).date()] += 1
    daily_labels, daily_articles, daily_signals = [], [], []
    for offset in range(WINDOW_DAYS - 1, -1, -1):
        day = today - timedelta(days=offset)
        daily_labels.append(day.strftime("%d %b"))
        daily_articles.append(sum(1 for d in article_dates.values() if d == day))
        daily_signals.append(signal_days.get(day, 0))
    previous_start = window_start - timedelta(days=WINDOW_DAYS)
    previous_count = sum(
        1 for d in article_dates.values() if d and previous_start <= d < window_start
    )
    current_count = sum(daily_articles)
    change_pct = (
        round((current_count - previous_count) * 100 / previous_count, 1)
        if previous_count
        else None
    )
    # Top wilayah dijumlahkan per provinsi (kab/kota digabung ke provinsinya).
    province_cache = {}
    cases_by_province = defaultdict(int)
    for location, (_, value) in latest_by_location.items():
        cases_by_province[_province_of(location, province_cache)] += value
    top_regions = [
        {"name": province.name, "cases": value, "cases_label": _number(value)}
        for province, value in sorted(
            cases_by_province.items(), key=lambda item: (-item[1], item[0].name)
        )[:5]
    ]

    return {
        "daily": {
            "labels": daily_labels,
            "articles": daily_articles,
            "signals": daily_signals,
        },
        "total_30": current_count,
        "change_pct": change_pct,
        "top_regions": top_regions,
        "narrative": narrative,
        "anchored": anchored,
        "period_end": today,
        "recent_count": len(recent),
        "location_count": len(latest_by_location),
        "total_cases": total_cases,
        "total_deaths": total_deaths,
        "last_report": last_report,
        "trend": trend,
        "recent_articles": recent[:5],
        "chart": {
            "weeks": week_labels,
            "articles": week_articles,
            "cases": week_cases,
            "locations": [str(location) for location, _ in top_locations],
            "location_cases": [value for _, value in top_locations],
            "daily_labels": daily_labels,
            "daily_articles": daily_articles,
            "daily_signals": daily_signals,
            "change_pct": change_pct,
            # Label penanda di grafik: persen perubahan, atau "Baru" bila
            # 30 hari sebelumnya belum ada laporan.
            "change_label": (
                f"{'+' if change_pct >= 0 else ''}{change_pct}%"
                if change_pct is not None
                else ("Baru" if current_count else None)
            ),
        },
    }
