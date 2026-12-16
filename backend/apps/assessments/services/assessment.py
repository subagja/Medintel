from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.signals.models import Signal, SignalHistory

from ..models import SignalAssessment
from .evaluation import (
    aggregate_information_credibility,
    aggregate_source_reliability,
)
from .scoring import (
    AssessmentScores,
    calculate_assessment_scores,
    calculate_confidence_score,
    derive_recommended_confidence,
)
from .threat import (
    calculate_threat,
    follow_up_for,
    matrix_cell,
    source_confidence,
    threat_score_to_priority_score,
)


def _uses_threat_model(assessment_input) -> bool:
    return assessment_input.threat_disease_character is not None


def _compute_scores(assessment_input, source_score, information_score, signal=None):
    """Kembalikan (AssessmentScores, ThreatResult|None, ConfidenceResult|None)."""
    if _uses_threat_model(assessment_input):
        threat = calculate_threat(
            disease_character=assessment_input.threat_disease_character,
            magnitude=assessment_input.threat_magnitude,
            development=assessment_input.threat_development,
            regional_context=assessment_input.threat_regional_context,
            direct_high=assessment_input.threat_direct_high,
            direct_high_reason=assessment_input.threat_direct_high_reason,
        )
        confidence_score = calculate_confidence_score(
            source_reliability_score=source_score,
            information_credibility_score=information_score,
            information_completeness_score=(
                assessment_input.information_completeness_score
            ),
            evidence_consistency_score=(
                assessment_input.evidence_consistency_score
            ),
        )
        confidence = source_confidence(signal) if signal is not None else None
        return (
            AssessmentScores(
                priority_score=threat_score_to_priority_score(threat.score),
                confidence_score=confidence_score,
                recommended_priority=threat.level,
                recommended_confidence=(
                    confidence.level
                    if confidence is not None
                    else derive_recommended_confidence(confidence_score)
                ),
            ),
            threat,
            confidence,
        )

    legacy = (
        assessment_input.urgency_score,
        assessment_input.impact_score,
        assessment_input.geographic_scope_score,
        assessment_input.development_speed_score,
        assessment_input.vulnerability_score,
    )
    if any(value is None for value in legacy):
        raise ValidationError(
            "Lengkapi keempat komponen skor ancaman."
        )
    return (
        calculate_assessment_scores(
            urgency_score=assessment_input.urgency_score,
            impact_score=assessment_input.impact_score,
            geographic_scope_score=assessment_input.geographic_scope_score,
            development_speed_score=assessment_input.development_speed_score,
            vulnerability_score=assessment_input.vulnerability_score,
            source_reliability_score=source_score,
            information_credibility_score=information_score,
            information_completeness_score=(
                assessment_input.information_completeness_score
            ),
            evidence_consistency_score=(
                assessment_input.evidence_consistency_score
            ),
        ),
        None,
        None,
    )


@dataclass(frozen=True, kw_only=True)
class SignalAssessmentInput:
    information_completeness_score: float
    evidence_consistency_score: float
    analytical_judgement: str
    # Skor ancaman model instrumen (4 komponen, nilai 1-3). Bila diisi,
    # tingkat prioritas diturunkan dari skor ancaman ini.
    threat_disease_character: int | None = None
    threat_magnitude: int | None = None
    threat_development: int | None = None
    threat_regional_context: int | None = None
    threat_direct_high: bool = False
    threat_direct_high_reason: str = ""
    # Komponen lama skala 1-5 (dipertahankan untuk data lama).
    urgency_score: int | None = None
    impact_score: int | None = None
    geographic_scope_score: int | None = None
    development_speed_score: int | None = None
    vulnerability_score: int | None = None
    implications: str = ""
    recommended_actions: str = ""
    assumptions: str = ""
    limitations: str = ""


def validate_signal_for_assessment(
    signal: Signal,
) -> None:
    allowed_statuses = {
        Signal.Status.VALIDATED,
        Signal.Status.CORRECTED,
        Signal.Status.ESCALATED,
    }

    if signal.status not in allowed_statuses:
        raise ValidationError(
            "Indikasi harus divalidasi, dikoreksi, atau dieskalasi "
            "sebelum dinilai."
        )

    if not signal.signal_articles.exists():
        raise ValidationError(
            "Indikasi tidak memiliki artikel pendukung."
        )

    if not signal.signal_indicators.exists():
        raise ValidationError(
            "Indikasi tidak memiliki indikator pendukung."
        )


@transaction.atomic
def create_signal_assessment(
    *,
    signal: Signal,
    assessor,
    assessment_input: SignalAssessmentInput,
    complete: bool = True,
) -> SignalAssessment:
    locked_signal = (
        Signal.objects.select_for_update()
        .get(pk=signal.pk)
    )

    validate_signal_for_assessment(
        locked_signal
    )

    if not assessment_input.analytical_judgement.strip():
        raise ValidationError(
            "Judgement analitis wajib diisi."
        )

    source_aggregate = (
        aggregate_source_reliability(
            locked_signal
        )
    )

    information_aggregate = (
        aggregate_information_credibility(
            locked_signal
        )
    )

    if source_aggregate.count == 0:
        raise ValidationError(
            "Belum terdapat evaluasi reliabilitas sumber."
        )

    if information_aggregate.count == 0:
        raise ValidationError(
            "Belum terdapat evaluasi kredibilitas informasi."
        )

    scores, threat, confidence = _compute_scores(
        assessment_input,
        source_aggregate.score,
        information_aggregate.score,
        locked_signal,
    )

    previous_assessment = (
        SignalAssessment.objects.filter(
            signal=locked_signal,
            is_current=True,
        )
        .order_by("-version")
        .first()
    )

    if previous_assessment:
        next_version = (
            previous_assessment.version + 1
        )

        previous_assessment.is_current = False
        previous_assessment.status = (
            SignalAssessment.Status.SUPERSEDED
        )

        previous_assessment.save(
            update_fields=[
                "is_current",
                "status",
                "updated_at",
            ]
        )
    else:
        next_version = 1

    assessment = SignalAssessment.objects.create(
        signal=locked_signal,
        version=next_version,
        is_current=True,
        status=(
            SignalAssessment.Status.COMPLETED
            if complete
            else SignalAssessment.Status.DRAFT
        ),
        urgency_score=assessment_input.urgency_score,
        impact_score=assessment_input.impact_score,
        geographic_scope_score=(
            assessment_input.geographic_scope_score
        ),
        development_speed_score=(
            assessment_input.development_speed_score
        ),
        vulnerability_score=(
            assessment_input.vulnerability_score
        ),
        threat_disease_character=(
            threat.components["disease_character"] if threat else None
        ),
        threat_magnitude=(
            threat.components["magnitude"] if threat else None
        ),
        threat_development=(
            threat.components["development"] if threat else None
        ),
        threat_regional_context=(
            threat.components["regional_context"] if threat else None
        ),
        threat_score=threat.score if threat else None,
        threat_level=threat.level if threat else "",
        threat_direct_high=bool(threat and threat.direct_high),
        threat_direct_high_reason=(
            threat.direct_high_reason if threat else ""
        ),
        follow_up_suggestion=(
            follow_up_for(threat.level, scores.recommended_confidence)
            if threat
            else ""
        ),
        follow_up_matrix_text=(
            matrix_cell(threat.level, scores.recommended_confidence)[0]
            if threat
            else ""
        ),
        confidence_basis=confidence.basis if confidence else "",
        source_reliability_score=(
            source_aggregate.score
        ),
        information_credibility_score=(
            information_aggregate.score
        ),
        information_completeness_score=(
            assessment_input.information_completeness_score
        ),
        evidence_consistency_score=(
            assessment_input.evidence_consistency_score
        ),
        priority_score=scores.priority_score,
        confidence_score=scores.confidence_score,
        recommended_priority=(
            scores.recommended_priority
        ),
        recommended_confidence=(
            scores.recommended_confidence
        ),
        analytical_judgement=(
            assessment_input.analytical_judgement.strip()
        ),
        implications=assessment_input.implications.strip(),
        recommended_actions=(
            assessment_input.recommended_actions.strip()
        ),
        assumptions=assessment_input.assumptions.strip(),
        limitations=assessment_input.limitations.strip(),
        assessed_by=assessor,
        completed_at=(
            timezone.now()
            if complete
            else None
        ),
    )

    SignalHistory.objects.create(
        signal=locked_signal,
        from_status=locked_signal.status,
        to_status=locked_signal.status,
        changed_by=assessor,
        reason=(
            f"Signal assessment v{assessment.version} dibuat."
        ),
        metadata={
            "action": "assessment_created",
            "assessment_id": str(assessment.id),
            "assessment_version": assessment.version,
            "priority_score": assessment.priority_score,
            "confidence_score": assessment.confidence_score,
            "recommended_priority": (
                assessment.recommended_priority
            ),
            "recommended_confidence": (
                assessment.recommended_confidence
            ),
            "threat_score": assessment.threat_score,
            "threat_level": assessment.threat_level,
            "follow_up_suggestion": assessment.follow_up_suggestion,
        },
    )

    return assessment


@transaction.atomic
def apply_assessment_recommendation(
    *,
    assessment: SignalAssessment,
    analyst,
    notes: str,
    follow_up_decision: str = "",
) -> Signal:
    if follow_up_decision and follow_up_decision not in (
        SignalAssessment.FollowUp.values
    ):
        raise ValidationError("Pilihan tindak lanjut tidak dikenal.")

    if assessment.status != (
        SignalAssessment.Status.COMPLETED
    ):
        raise ValidationError(
            "Hanya assessment yang selesai dapat diterapkan."
        )

    if not assessment.is_current:
        raise ValidationError(
            "Assessment bukan versi aktif."
        )

    if not notes.strip():
        raise ValidationError(
            "Catatan keputusan analis wajib diisi."
        )

    signal = (
        Signal.objects.select_for_update()
        .get(pk=assessment.signal_id)
    )

    priority_mapping = {
        SignalAssessment.RecommendedPriority.LOW: (
            Signal.PriorityLevel.LOW
        ),
        SignalAssessment.RecommendedPriority.MEDIUM: (
            Signal.PriorityLevel.MEDIUM
        ),
        SignalAssessment.RecommendedPriority.HIGH: (
            Signal.PriorityLevel.HIGH
        ),
        SignalAssessment.RecommendedPriority.CRITICAL: (
            Signal.PriorityLevel.CRITICAL
        ),
    }

    confidence_mapping = {
        SignalAssessment.RecommendedConfidence.LOW: (
            Signal.ConfidenceLevel.LOW
        ),
        SignalAssessment.RecommendedConfidence.MEDIUM: (
            Signal.ConfidenceLevel.MEDIUM
        ),
        SignalAssessment.RecommendedConfidence.HIGH: (
            Signal.ConfidenceLevel.HIGH
        ),
    }

    previous_priority = signal.priority_level
    previous_confidence = signal.confidence_level

    signal.priority_level = priority_mapping[
        assessment.recommended_priority
    ]

    signal.confidence_level = confidence_mapping[
        assessment.recommended_confidence
    ]

    signal.analyst_judgement = (
        assessment.analytical_judgement
    )

    signal.implication = assessment.implications

    signal.recommended_action = (
        assessment.recommended_actions
    )

    signal.save(
        update_fields=[
            "priority_level",
            "confidence_level",
            "analyst_judgement",
            "implication",
            "recommended_action",
            "updated_at",
            "last_updated_at",
        ]
    )

    SignalHistory.objects.create(
        signal=signal,
        from_status=signal.status,
        to_status=signal.status,
        changed_by=analyst,
        reason=notes.strip(),
        metadata={
            "action": "assessment_applied",
            "assessment_id": str(assessment.id),
            "previous_priority": previous_priority,
            "new_priority": signal.priority_level,
            "previous_confidence": previous_confidence,
            "new_confidence": signal.confidence_level,
            "follow_up_suggestion": assessment.follow_up_suggestion,
            "follow_up_decision": follow_up_decision,
        },
    )

    if follow_up_decision:
        SignalAssessment.objects.filter(pk=assessment.pk).update(
            follow_up_decision=follow_up_decision,
            updated_at=timezone.now(),
        )
        assessment.follow_up_decision = follow_up_decision

    # Prioritas Tinggi/Kritis: beri tahu Reviewer/Admin bahwa draf Peringatan
    # Dini sudah siap diterbitkan (penerbitan tetap manual).
    from .auto_products import notify_early_warning_draft_ready

    notify_early_warning_draft_ready(assessment, analyst)

    return signal


