"""Tautkan otomatis artikel tervalidasi ke Kebutuhan Intelijen.

Artikel yang berasal dari sesi koleksi terarah sebelumnya baru tertaut bila
analis menekan "Sinkronkan Artikel Tervalidasi". Akibatnya kebutuhan aktif
tidak pernah memperoleh bukti. Sekarang penautan terjadi saat artikel
berstatus Tervalidasi; tombol sinkron tetap ada untuk data lama.
"""
import logging

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.assessments.models import ArticleValidationAssessment

logger = logging.getLogger(__name__)


def link_validated_article_to_requirements(article, actor=None) -> int:
    from apps.requirements.models import (
        IntelligenceRequirement,
        RequirementArticle,
    )

    from apps.articles.models import Article

    requirement_ids = (
        Article.objects.filter(pk=article.pk)
        .values_list(
            "collection_items__collection_job__session__requirement_links__requirement",
            flat=True,
        )
        .distinct()
    )
    requirements = IntelligenceRequirement.objects.filter(
        pk__in=[pk for pk in requirement_ids if pk]
    )
    created_count = 0
    for requirement in requirements:
        if not requirement.is_editable:
            continue
        _, created = RequirementArticle.objects.get_or_create(
            requirement=requirement,
            article=article,
            defaults={
                "linked_by": actor,
                "relevance_reason": "Dihasilkan dari sesi koleksi terarah.",
                "link_source": RequirementArticle.LinkSource.COLLECTION,
            },
        )
        created_count += int(created)
    return created_count


@receiver(post_save, sender=ArticleValidationAssessment)
def _link_on_validation(sender, instance, **kwargs):
    if instance.validation_status != (
        ArticleValidationAssessment.ValidationStatus.VALIDATED
    ):
        return

    def _link():
        try:
            link_validated_article_to_requirements(
                instance.article,
                actor=instance.evaluated_by,
            )
        except Exception:  # noqa: BLE001 - jangan gagalkan penyimpanan validasi
            logger.exception(
                "Gagal menautkan artikel %s ke kebutuhan intelijen",
                instance.article_id,
            )

    transaction.on_commit(_link)
