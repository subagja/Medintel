"""Konfirmasi paket saran saat artikel disimpan sebagai Tervalidasi.

Sebelumnya analis harus menyimpan 4-5 hal secara terpisah (status, penyakit
utama, lokasi utama, neraca informasi, kategori di halaman Ekstraksi) sebelum
artikel bisa dibentuk menjadi indikasi; yang terlewat membuat artikel Valid
"tersangkut". Sekarang, saat analis menyimpan status Tervalidasi, saran yang
sudah ditampilkan di form ikut dikonfirmasi bila bagian itu masih kosong.
Bagian yang sudah diisi analis tidak pernah ditimpa, dan setiap penetapan
tetap tercatat atas nama analis yang menyimpan.
"""
from __future__ import annotations

from apps.assessments.models import ArticleValidationAssessment, cap_admiralty

SUGGESTION_NOTE = "Dikonfirmasi saat validasi artikel (saran sistem)."


def pending_validation_package(article, assessment) -> list[str]:
    """Daftar yang akan ikut dikonfirmasi bila artikel disimpan Tervalidasi."""
    items = []
    disease, location = _suggested_primary(article)
    if disease is not None:
        items.append(f"Penyakit utama: {disease}")
    if location is not None:
        items.append(f"Lokasi utama: {location}")
    recommendation = _balance_recommendation(article, assessment)
    if recommendation is not None:
        items.append(f"Neraca informasi: {recommendation.admiralty_code}")
    category = _suggested_category(article)
    if category is not None:
        items.append(f"Kategori informasi: {category[1]}")
    return items


def apply_validation_package(*, article, assessment, user, information_type="") -> list[str]:
    from apps.entities.services.review import (
        set_primary_article_disease,
        set_primary_article_location,
    )

    applied = []
    disease, location = _suggested_primary(article)
    if disease is not None:
        set_primary_article_disease(
            article=article, disease=disease, reviewer=user, notes=SUGGESTION_NOTE
        )
        applied.append(f"penyakit utama {disease}")
    if location is not None:
        set_primary_article_location(
            article=article, location=location, reviewer=user, notes=SUGGESTION_NOTE
        )
        applied.append(f"lokasi utama {location}")

    recommendation = _balance_recommendation(article, assessment)
    if recommendation is not None:
        reliability, credibility = cap_admiralty(
            recommendation.source_reliability,
            recommendation.information_credibility,
        )
        assessment.source_reliability = reliability
        assessment.information_credibility = credibility
        if not assessment.assessment_notes:
            assessment.assessment_notes = recommendation.suggested_notes
        assessment.save(
            update_fields=[
                "source_reliability",
                "information_credibility",
                "assessment_notes",
                "updated_at",
            ]
        )
        applied.append(f"neraca {reliability}{credibility}")

    from apps.assessments.services.information_type_review import (
        confirm_information_type,
        confirmed_information_type,
    )

    if information_type in CATEGORY_LABELS and not confirmed_information_type(article):
        # Pilihan analis di tab Validasi.
        confirm_information_type(
            article.pk,
            information_type,
            "Dikonfirmasi analis saat validasi artikel.",
            user,
        )
        applied.append(f"kategori {CATEGORY_LABELS[information_type]}")
    else:
        category = _suggested_category(article)
        if category is not None:
            confirm_information_type(article.pk, category[0], SUGGESTION_NOTE, user)
            applied.append(f"kategori {category[1]}")

    return applied


def _suggested_primary(article):
    from apps.assessments.forms import (
        PrimaryArticleDiseaseForm,
        PrimaryArticleLocationForm,
    )
    from apps.entities.models import ArticleDisease, ArticleLocation
    from apps.entities.models import Disease
    from apps.locations.models import Location

    disease = location = None
    if not ArticleDisease.objects.filter(article=article, is_primary=True).exists():
        disease_id = PrimaryArticleDiseaseForm(article=article).initial.get(
            "primary_disease"
        )
        if disease_id:
            disease = Disease.objects.filter(pk=disease_id).first()
    if not ArticleLocation.objects.filter(article=article, is_primary=True).exists():
        location_id = PrimaryArticleLocationForm(article=article).initial.get(
            "primary_location"
        )
        if location_id:
            location = Location.objects.filter(pk=location_id).first()
    return disease, location


def _balance_recommendation(article, assessment):
    unassessed = (
        assessment is None
        or assessment.source_reliability
        == ArticleValidationAssessment.SourceReliability.F
        or assessment.information_credibility
        == ArticleValidationAssessment.InformationCredibility.UNASSESSABLE
    )
    if not unassessed:
        return None
    from apps.assessments.services.information_balance import (
        recommend_information_balance,
    )

    recommendation = recommend_information_balance(article)
    if (
        recommendation.source_reliability
        == ArticleValidationAssessment.SourceReliability.F
        and recommendation.information_credibility
        == ArticleValidationAssessment.InformationCredibility.UNASSESSABLE
    ):
        return None
    return recommendation


CATEGORY_LABELS = {
    "case_event": "Kejadian penyakit",
    "risk_indicator": "Faktor risiko",
    "prevention_response": "Pencegahan / respons",
}


def _suggested_category(article):
    from apps.assessments.services.ai_information_type import suggestion_for
    from apps.assessments.services.information_type_review import (
        confirmed_information_type,
    )

    if confirmed_information_type(article):
        return None
    suggestion = suggestion_for(article)
    if not suggestion or suggestion.get("category") not in CATEGORY_LABELS:
        return None
    category = suggestion["category"]
    return category, CATEGORY_LABELS[category]
