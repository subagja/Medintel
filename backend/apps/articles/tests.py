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


class BoilerplateAndParserTests(TestCase):
    def test_cdc_disclaimer_and_liputan6_menu_are_removed(self):
        from apps.ingestion.services import strip_article_boilerplate

        cdc = (
            "Disclaimer: Early release articles are not considered as final "
            "versions. Any changes will be reflected in the online version in "
            "the month the article is officially released. Oropouche Virus "
            "Disease Cite This Article Citation for Media In response to the outbreak"
        )
        self.assertEqual(
            strip_article_boilerplate(cdc),
            "Oropouche Virus Disease In response to the outbreak",
        )
        liputan6 = "LAINNYA Saham Berita Saham Crypto TV Liputan6.com, Jakarta - BNPB meminta"
        self.assertEqual(
            strip_article_boilerplate(liputan6),
            "Liputan6.com, Jakarta - BNPB meminta",
        )

    def test_parser_prefers_article_body_over_menu_heavy_main(self):
        from apps.crawlers.html_parser import parse_article_html

        menu = "".join(
            f"<li>Menu kategori berita nomor {i} yang panjang</li>" for i in range(40)
        )
        body = "".join(
            f"<p>Paragraf isi berita ke-{i} tentang kasus penyakit di daerah.</p>"
            for i in range(10)
        )
        html = (
            f"<html><head><title>Judul</title></head><body><main>"
            f"<header><ul class='navbar--list'>{menu}</ul></header>"
            f"<div class='article-content-body'>{body}</div>"
            f"<ul class='related'>{menu}</ul></main></body></html>"
        )
        parsed = parse_article_html(html=html, page_url="https://contoh.test/a")
        self.assertIn("Paragraf isi berita ke-0", parsed.content)
        self.assertNotIn("Menu kategori", parsed.content)


class LeadDateTests(TestCase):
    def test_lead_dates_are_parsed_and_late_dates_ignored(self):
        from apps.crawlers.html_parser import extract_published_at_from_lead

        value = extract_published_at_from_lead(
            "Oleh MC KOTA PADANG , Jumat, 31 Juli 2026 | 14:03 WIB - Redaktur"
        )
        self.assertEqual((value.year, value.month, value.day, value.hour), (2026, 7, 31, 14))

        value = extract_published_at_from_lead("Addis Ababa, Ethiopia, 17 October 2026 The Africa CDC")
        self.assertEqual((value.month, value.day), (10, 17))

        value = extract_published_at_from_lead("09-08-2026 Kerjasama dan Humas")
        self.assertEqual((value.month, value.day), (8, 9))

        late = "x" * 300 + " 5 Januari 2026"
        self.assertIsNone(extract_published_at_from_lead(late))


class ProbableDuplicateTests(ArticleTestMixin, TestCase):
    def test_same_title_and_similar_content_from_same_source_is_duplicate(self):
        from apps.ingestion.services import find_probable_duplicate

        body = "Pemerintah Kota Padang memperkuat layanan kesehatan hewan dan vaksin rabies gratis bagi warga. " * 5
        original = self.make_article(
            "padang-1",
            title="Pemko Padang Perkuat Layanan Kesehatan Hewan",
            content_text=body,
        )
        self.assertEqual(
            find_probable_duplicate(
                source=self.source,
                title="Pemko Padang Perkuat Layanan Kesehatan Hewan",
                content=body.replace("Padang", "Padang,"),
            ),
            original,
        )
        self.assertIsNone(
            find_probable_duplicate(
                source=self.source,
                title="Pemko Padang Perkuat Layanan Kesehatan Hewan",
                content="Isi yang sama sekali berbeda tentang anggaran daerah dan jalan raya. " * 5,
            )
        )
