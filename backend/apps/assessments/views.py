from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.accounts.permissions import Roles, require_role_by_method

from apps.signals.models import Signal

from .forms import (
    ApplyAssessmentRecommendationForm,
    SignalThreatAssessmentForm,
)
from .models import SignalAssessment
from .services import (
    SignalAssessmentInput,
    apply_assessment_recommendation,
    assessment_recommendation_is_applied,
    create_signal_assessment,
    sync_signal_evaluations_from_information_balance,
)
from .services.threat import (
    CONFIDENCE_RULE_TEXT,
    DIRECT_HIGH_RULE_TEXT,
    FOLLOW_UP_EXPLANATIONS,
    THREAT_AID_NOTICE,
    THREAT_COMPONENT_LABELS,
    THREAT_CONFIDENCE_MATRIX,
    THREAT_LEVEL_LABELS,
    FOLLOW_UP_LABELS,
    suggest_threat_components,
)


ASSESSABLE_SIGNAL_STATUSES = (
    Signal.Status.VALIDATED,
    Signal.Status.CORRECTED,
    Signal.Status.ESCALATED,
)

THREAT_FORM_FIELDS = (
    "threat_disease_character",
    "threat_magnitude",
    "threat_development",
    "threat_regional_context",
    "threat_direct_high",
    "threat_direct_high_reason",
)

ASSESSMENT_FORM_FIELDS = (
    *THREAT_FORM_FIELDS,
    "information_completeness_score",
    "evidence_consistency_score",
    "analytical_judgement",
    "implications",
    "recommended_actions",
    "assumptions",
    "limitations",
)


def _workspace_url(signal_id=None) -> str:
    url = reverse("dashboard:threat-assessment")
    if signal_id:
        return f"{url}?signal={signal_id}"
    return url


def _actor(request: HttpRequest):
    if request.user.is_authenticated:
        return request.user
    return None


def _assessable_signals():
    return (
        Signal.objects.filter(status__in=ASSESSABLE_SIGNAL_STATUSES)
        .select_related("primary_disease", "primary_location")
        .prefetch_related(
            "assessments",
            "signal_articles__article__source",
            "signal_articles__article__validation_assessment",
            "signal_indicators__indicator__indicator_type",
        )
        .order_by("-last_updated_at")
    )


def _threat_suggestion_initial(signal: Signal) -> dict:
    suggestion = suggest_threat_components(signal)
    return {
        "threat_disease_character": suggestion.components["disease_character"],
        "threat_magnitude": suggestion.components["magnitude"],
        "threat_development": suggestion.components["development"],
        "threat_regional_context": suggestion.components["regional_context"],
        "threat_direct_high": suggestion.direct_high,
        "threat_direct_high_reason": suggestion.direct_high_reason,
    }


def _threat_context(signal, assessment) -> dict:
    from .services.threat import THREAT_RUBRIC, THREAT_WEIGHTS

    levels = ("high", "medium", "low")
    confidences = ("high", "medium", "low")
    context = {
        "threat_aid_notice": THREAT_AID_NOTICE,
        "direct_high_rule": DIRECT_HIGH_RULE_TEXT,
        "confidence_rule": CONFIDENCE_RULE_TEXT,
        "threat_rubric_rows": [
            {
                "label": THREAT_COMPONENT_LABELS[key],
                "weight": round(weight * 100),
                "v1": THREAT_RUBRIC[key][1],
                "v2": THREAT_RUBRIC[key][2],
                "v3": THREAT_RUBRIC[key][3],
            }
            for key, weight in THREAT_WEIGHTS.items()
        ],
        "threat_matrix_rows": [
            {
                "label": THREAT_LEVEL_LABELS[level],
                "cells": [
                    THREAT_CONFIDENCE_MATRIX[(level, conf)][0]
                    + " ("
                    + FOLLOW_UP_LABELS[THREAT_CONFIDENCE_MATRIX[(level, conf)][1]]
                    + ")"
                    for conf in confidences
                ],
            }
            for level in levels
        ],
        "follow_up_explanation": (
            FOLLOW_UP_EXPLANATIONS.get(assessment.follow_up_suggestion, "")
            if assessment
            else ""
        ),
        "threat_suggestion": None,
        "threat_suggestion_reasons": [],
    }
    if signal is not None:
        suggestion = suggest_threat_components(signal)
        reasons = [
            f"{THREAT_COMPONENT_LABELS[key]} = {suggestion.components[key]}: "
            f"{suggestion.reasons.get(key, '')}"
            for key in THREAT_WEIGHTS
        ]
        if suggestion.direct_high:
            reasons.append(
                f"Aturan langsung-tinggi berlaku: {suggestion.direct_high_reason}"
            )
        context["threat_suggestion"] = suggestion
        context["threat_suggestion_reasons"] = reasons
    return context


def _assessment_initial(signal: Signal, assessment):
    if assessment and assessment.threat_disease_character is not None:
        return {
            field_name: getattr(assessment, field_name)
            for field_name in ASSESSMENT_FORM_FIELDS
        }

    initial = _threat_suggestion_initial(signal)
    if assessment:
        initial.update(
            {
                field_name: getattr(assessment, field_name)
                for field_name in ASSESSMENT_FORM_FIELDS
                if field_name not in THREAT_FORM_FIELDS
            }
        )
        return initial

    initial.update(
        {
            "analytical_judgement": signal.analyst_judgement,
            "implications": signal.implication,
            "recommended_actions": signal.recommended_action,
            "limitations": signal.information_gaps,
        }
    )
    return initial


def _create_assessment(request, signal, form):
    actor = _actor(request)
    sync_signal_evaluations_from_information_balance(
        signal=signal,
        evaluator=actor,
    )
    cleaned = form.cleaned_data
    return create_signal_assessment(
        signal=signal,
        assessor=actor,
        assessment_input=SignalAssessmentInput(
            threat_disease_character=cleaned["threat_disease_character"],
            threat_magnitude=cleaned["threat_magnitude"],
            threat_development=cleaned["threat_development"],
            threat_regional_context=cleaned["threat_regional_context"],
            threat_direct_high=cleaned["threat_direct_high"],
            threat_direct_high_reason=cleaned["threat_direct_high_reason"],
            information_completeness_score=cleaned[
                "information_completeness_score"
            ],
            evidence_consistency_score=cleaned[
                "evidence_consistency_score"
            ],
            analytical_judgement=cleaned["analytical_judgement"],
            implications=cleaned["implications"],
            recommended_actions=cleaned["recommended_actions"],
            assumptions=cleaned["assumptions"],
            limitations=cleaned["limitations"],
        ),
    )


@require_role_by_method(
    read_roles=Roles.ALL,
    write_roles=Roles.CONTRIBUTORS,
)
def threat_assessment_workspace(
    request: HttpRequest,
) -> HttpResponse:
    signals = list(_assessable_signals())
    selected_signal = None
    assessment_form = None
    decision_form = None

    selected_id = request.GET.get("signal")
    if request.method == "POST":
        selected_id = request.POST.get("signal_id")

    if selected_id:
        selected_signal = get_object_or_404(
            _assessable_signals(),
            pk=selected_id,
        )
    elif signals:
        selected_signal = signals[0]

    if selected_signal:
        current_assessment = (
            selected_signal.assessments.filter(is_current=True)
            .order_by("-version")
            .first()
        )
        assessment_form = SignalThreatAssessmentForm(
            initial=_assessment_initial(
                selected_signal,
                current_assessment,
            )
        )
        decision_form = ApplyAssessmentRecommendationForm(
            initial={
                "follow_up_decision": (
                    current_assessment.follow_up_suggestion
                    if current_assessment
                    and current_assessment.follow_up_suggestion
                    else "verify"
                )
            }
        )

        if request.method == "POST":
            action = request.POST.get("action")

            if action == "create_assessment":
                assessment_form = SignalThreatAssessmentForm(
                    request.POST
                )
                if assessment_form.is_valid():
                    try:
                        assessment = _create_assessment(
                            request,
                            selected_signal,
                            assessment_form,
                        )
                    except ValidationError as exc:
                        assessment_form.add_error(None, exc)
                    else:
                        messages.success(
                            request,
                            (
                                f"Assessment v{assessment.version} untuk "
                                f"{selected_signal.code} berhasil dibuat."
                            ),
                        )
                        if assessment_form.cleaned_data.get(
                            "apply_recommendation_now"
                        ):
                            # Satu langkah: buat assessment sekaligus terima
                            # rekomendasinya atas nama analis yang sama.
                            try:
                                apply_assessment_recommendation(
                                    assessment=assessment,
                                    analyst=_actor(request),
                                    notes=(
                                        assessment_form.cleaned_data[
                                            "analytical_judgement"
                                        ]
                                    ),
                                )
                            except ValidationError as exc:
                                messages.warning(
                                    request,
                                    "Rekomendasi belum diterapkan: "
                                    + "; ".join(exc.messages),
                                )
                            else:
                                messages.info(
                                    request,
                                    "Rekomendasi prioritas dan keyakinan "
                                    "langsung diterapkan. Langkah berikutnya: "
                                    "Peringatan Dini.",
                                )
                        return redirect(
                            _workspace_url(selected_signal.pk)
                        )

            elif action == "apply_recommendation":
                decision_form = ApplyAssessmentRecommendationForm(
                    request.POST
                )
                assessment = get_object_or_404(
                    SignalAssessment,
                    pk=request.POST.get("assessment_id"),
                    signal=selected_signal,
                    is_current=True,
                )
                if decision_form.is_valid():
                    try:
                        apply_assessment_recommendation(
                            assessment=assessment,
                            analyst=_actor(request),
                            notes=decision_form.cleaned_data[
                                "decision_notes"
                            ],
                            follow_up_decision=decision_form.cleaned_data[
                                "follow_up_decision"
                            ],
                        )
                    except ValidationError as exc:
                        decision_form.add_error(None, exc)
                    else:
                        messages.success(
                            request,
                            (
                                "Rekomendasi assessment diterapkan setelah "
                                "konfirmasi analis."
                            ),
                        )
                        return redirect(
                            _workspace_url(selected_signal.pk)
                        )

        current_assessment = (
            selected_signal.assessments.filter(is_current=True)
            .order_by("-version")
            .first()
        )
        assessment_history = list(
            selected_signal.assessments.order_by("-version")[:10]
        )
        recommendation_applied = (
            assessment_recommendation_is_applied(current_assessment)
            if current_assessment
            else False
        )
    else:
        current_assessment = None
        assessment_history = []
        recommendation_applied = False

    assessed_signal_ids = {
        assessment.signal_id
        for assessment in SignalAssessment.objects.filter(
            is_current=True,
            signal__status__in=ASSESSABLE_SIGNAL_STATUSES,
        ).only("signal_id")
    }
    summary = {
        "assessable": len(signals),
        "not_assessed": sum(
            1 for signal in signals if signal.pk not in assessed_signal_ids
        ),
        "assessed": len(assessed_signal_ids),
        "high_priority": SignalAssessment.objects.filter(
            is_current=True,
            signal__status__in=ASSESSABLE_SIGNAL_STATUSES,
            recommended_priority__in=[
                SignalAssessment.RecommendedPriority.HIGH,
                SignalAssessment.RecommendedPriority.CRITICAL,
            ],
        ).count(),
    }

    return render(
        request,
        "assessments/threat_assessment_workspace.html",
        {
            "page_title": "Assessment Ancaman",
            "active_menu": "assessment",
            "signals": signals,
            "selected_signal": selected_signal,
            "current_assessment": current_assessment,
            "assessment_history": assessment_history,
            "assessment_form": assessment_form,
            "decision_form": decision_form,
            "recommendation_applied": recommendation_applied,
            "summary": summary,
            **_threat_context(selected_signal, current_assessment),
        },
    )
