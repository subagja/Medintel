import hashlib
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.articles.models import Article
from apps.assessments.services.process_flags import (
    STALE_RUNNING_REASON,
    UNKNOWN_FAILURE_REASON,
    mark_validation,
    validation_failure_reason,
    validation_state,
)
from apps.sources.models import Source


class ArticleTestMixin:
    def setUp(self):
        self.source = Source.objects.create(
            name="Uji urutan",
            code="uji-urutan",
            domain="uji-urutan.test",
            base_url="https://uji-urutan.test",
            source_type=Source.SourceType.NATIONAL_MEDIA,
            is_verified=True,
            is_active=True,
        )

    def make_article(self, slug, **extra):
        values = {
            "source": self.source,
            "original_url": f"https://uji-urutan.test/{slug}",
            "normalized_url": f"https://uji-urutan.test/{slug}",
            "title": slug,
            "content_text": "isi",
            "content_hash": hashlib.sha256(slug.encode()).hexdigest(),
            "processing_status": Article.ProcessingStatus.PROCESSED,
        }
        values.update(extra)
        return Article.objects.create(**values)


class ArticleOrderingTests(ArticleTestMixin, TestCase):
    def test_articles_without_published_date_are_listed_last(self):
        now = timezone.now()
        undated = self.make_article("tanpa-tanggal", published_at=None)
        older = self.make_article("lama", published_at=now - timedelta(days=3))
        newest = self.make_article("baru", published_at=now)

        self.assertEqual(
            list(Article.objects.values_list("pk", flat=True)),
            [newest.pk, older.pk, undated.pk],
        )


class ArticleTitleCleaningTests(ArticleTestMixin, TestCase):
    def test_html_tags_are_stripped_from_title(self):
        article = self.make_article(
            "judul-html",
            title="<em>Leptospira</em> Exposure &amp; Surfers",
        )
        article.refresh_from_db()
        self.assertEqual(article.title, "Leptospira Exposure & Surfers")


class ValidationFailureReasonTests(ArticleTestMixin, TestCase):
    def test_failure_error_is_stored_and_cleared_on_success(self):
        article = self.make_article("gagal")

        mark_validation(article.pk, "failed", error="TimeoutError: AI tidak merespons")
        article.refresh_from_db()
        self.assertEqual(validation_state(article), "failed")
        self.assertEqual(
            validation_failure_reason(article),
            "TimeoutError: AI tidak merespons",
        )

        mark_validation(article.pk, "done")
        article.refresh_from_db()
        self.assertNotIn("validation_process_error", article.raw_metadata)

    def test_stale_running_process_explains_interruption(self):
        started = timezone.now() - timedelta(hours=3)
        article = self.make_article(
            "macet",
            raw_metadata={
                "validation_process_state": "running",
                "validation_process_started_at": started.isoformat(),
            },
        )
        self.assertEqual(validation_state(article), "failed")
        self.assertEqual(validation_failure_reason(article), STALE_RUNNING_REASON)

    def test_legacy_failure_without_error_has_fallback_reason(self):
        article = self.make_article(
            "lama-gagal",
            raw_metadata={"validation_process_state": "failed"},
        )
        self.assertEqual(validation_failure_reason(article), UNKNOWN_FAILURE_REASON)
