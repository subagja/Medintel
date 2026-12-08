from datetime import timedelta
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from apps.accounts.permissions import Roles, require_role

from .services.disease_priority import (
    ATTENTION_LEVELS,
    build_disease_priority_dataset,
)


def _valid_uuid(value: str) -> str:
    try:
        return str(UUID(value))
    except (TypeError, ValueError, AttributeError):
        return ""


@require_role(*Roles.ALL)
def disease_priority_workspace(request: HttpRequest) -> HttpResponse:
    as_of = timezone.now()
    all_items = build_disease_priority_dataset(as_of=as_of)

    selected_category = request.GET.get("category", "").strip()
    valid_categories = {
        item["category"]
        for item in all_items
        if item["category"]
    }
    if selected_category not in valid_categories:
        selected_category = ""

    selected_attention = request.GET.get("attention", "").strip()
    if selected_attention not in ATTENTION_LEVELS:
        selected_attention = ""

    query = request.GET.get("q", "").strip()[:100]
    normalized_query = query.casefold()

    items = []
    for item in all_items:
        if selected_category and item["category"] != selected_category:
            continue
        if (
            selected_attention
            and item["attention"]["key"] != selected_attention
        ):
            continue
        if normalized_query:
            searchable = " ".join(
                [
                    item["name"],
                    item["canonical_name"],
                    item["category_label"],
                    " ".join(item["programs"]),
                ]
            ).casefold()
            if normalized_query not in searchable:
                continue
        items.append(item)

    selected_disease_id = _valid_uuid(request.GET.get("disease", ""))
    selected_item = next(
        (
            item
            for item in items
            if item["id"] == selected_disease_id
        ),
        items[0] if items else None,
    )

    category_choices = sorted(
        {
            (item["category"], item["category_label"])
            for item in all_items
            if item["category"]
        },
        key=lambda choice: choice[1],
    )
    attention_choices = [
        (key, value["label"])
        for key, value in sorted(
            ATTENTION_LEVELS.items(),
            key=lambda pair: -pair[1]["severity"],
        )
    ]

    summary = {
        "monitored": len(all_items),
        "active_diseases": sum(
            item["active_signal_count"] > 0 for item in all_items
        ),
        "active_warnings": sum(
            item["active_warning_count"] for item in all_items
        ),
        "needs_assessment": sum(
            item["active_signal_count"] > 0
            and item["attention"]["key"] == "unassessed"
            for item in all_items
        ),
        "high_attention": sum(
            item["attention"]["key"] in {"high", "critical"}
            for item in all_items
        ),
    }

    trend_chart_data = None
    if selected_item:
        from apps.signals.models import Signal

        trend_labels = []
        trend_values = []
        for offset in range(6, -1, -1):
            day = as_of.date() - timedelta(days=offset)
            trend_labels.append(day.strftime("%d %b"))
            trend_values.append(
                Signal.objects.filter(
                    primary_disease_id=selected_item["id"],
                    first_detected_at__date=day,
                ).count()
            )
        trend_chart_data = {
            "labels": trend_labels,
            "values": trend_values,
        }

    disease_brief = None
    disease_profile_rows = []
    disease_info_sections = []
    disease_images = []
    disease_explainer_data = {}
    disease_photo_data = None
    disease_context_data = {}
    if selected_item:
        from apps.assessments.services.disease_brief import build_disease_brief
        from apps.entities.disease_profiles import disease_profile
        from apps.entities.models import Disease

        disease_obj = Disease.objects.filter(pk=selected_item["id"]).first()
        if disease_obj is not None:
            from apps.entities.disease_infographic import (
                disease_explainer,
                disease_illustrations,
                disease_photo,
                disease_infographic,
            )

            disease_brief = build_disease_brief(disease_obj, as_of=as_of)
            disease_info_sections = disease_infographic(disease_obj)
            disease_images = disease_illustrations(disease_obj)
            disease_explainer_data = disease_explainer(disease_obj)
            disease_photo_data = disease_photo(disease_obj)
            from apps.entities.disease_context import disease_context

            disease_context_data = disease_context(disease_obj)
            disease_profile_rows = disease_profile(disease_obj)
            if disease_obj.description:
                disease_profile_rows.insert(0, ("Ringkasan", disease_obj.description))

    return render(
        request,
        "assessments/disease_priority_workspace.html",
        {
            "page_title": "Penyakit Prioritas",
            "active_menu": "disease_priority",
            "items": items,
            "selected_item": selected_item,
            "summary": summary,
            "category_choices": category_choices,
            "attention_choices": attention_choices,
            "selected_category": selected_category,
            "selected_attention": selected_attention,
            "query": query,
            "as_of": as_of,
            "current_window_start": as_of - timedelta(days=7),
            "previous_window_start": as_of - timedelta(days=14),
            "trend_chart_data": trend_chart_data,
            "disease_brief": disease_brief,
            "disease_brief_chart": disease_brief["chart"] if disease_brief else None,
            "disease_profile_rows": disease_profile_rows,
            "disease_info_sections": disease_info_sections,
            "disease_images": disease_images,
            "disease_explainer": disease_explainer_data,
            "disease_photo": disease_photo_data,
            "disease_context": disease_context_data,
        },
    )
