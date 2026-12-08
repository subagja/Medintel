from io import StringIO
import hashlib

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from apps.articles.models import Article
from apps.entities.eligibility import get_disease_term_index
from apps.entities.models import (
    Disease,
    DiseaseAlias,
    SurveillanceDisease,
    SurveillanceProgram,
)
from apps.entities.relevance import (
    apply_relevance_check,
    evaluate_article_relevance,
    low_relevance_q,
    normal_relevance_q,
)
from apps.sources.models import Source


class RelevanceFixtureMixin:
    def setUp(self):
        get_disease_term_index.cache_clear()
        program = SurveillanceProgram.objects.create(
            name="Program Relevansi Uji",
            code="program-relevansi-uji",
            status=SurveillanceProgram.Status.ACTIVE,
        )
        for name, code, aliases in (
            ("Demam Berdarah Dengue", "dbd-relevansi-uji", ["DBD"]),
            ("Penyakit Virus Nipah", "nipah-relevansi-uji", ["Nipah"]),
            ("Rabies", "rabies-relevansi-uji", []),
        ):
            disease, _ = Disease.objects.get_or_create(
                name=name,
                defaults={
                    "code": code,
                    "category": "Penyakit Menular",
                    "is_active": True,
                },
            )
            for alias in aliases:
                DiseaseAlias.objects.get_or_create(
                    disease=disease,
                    alias=alias,
                    defaults={"language": "id", "is_active": True},
                )
            SurveillanceDisease.objects.get_or_create(
                program=program,
                disease=disease,
                defaults={
                    "official_name": name,
                    "category": "Penyakit Menular",
                    "is_active": True,
                },
            )
        get_disease_term_index.cache_clear()

    def tearDown(self):
        get_disease_term_index.cache_clear()


class EvaluateArticleRelevanceTests(RelevanceFixtureMixin, TestCase):
    def test_disease_in_title_with_health_context_is_relevant(self):
        result = evaluate_article_relevance(
            title="Dua Sapi Digigit Anjing, Satu Positif Rabies",
            content="Dinas kesehatan hewan mencatat kasus rabies di desa itu.",
        )
        self.assertTrue(result.is_relevant)

    def test_related_news_sidebar_mention_is_low_relevance(self):
        result = evaluate_article_relevance(
            title="Masuk Musim Hujan, Petani Bersiap Tanam Padi Merah",
            content=(
                "Para petani di Jatiluwih mulai menyiapkan lahan sawah. "
                * 20
                + "Berita terkait: Cegah DBD, lapas sisir lingkungan hunian."
            ),
        )
        self.assertFalse(result.is_relevant)

    def test_ambiguous_term_without_health_context_is_low_relevance(self):
        result = evaluate_article_relevance(
            title="Mal Nipah Makassar Terbakar, Pengunjung Berhamburan",
            content="Api muncul dari lantai dua mal dan petugas pemadam datang.",
        )
        self.assertFalse(result.is_relevant)

    def test_repeated_contextual_mentions_are_relevant(self):
        filler = "Petugas melakukan penyuluhan kepada warga sekitar. " * 8
        result = evaluate_article_relevance(
            title="Dinkes Gencarkan Fogging di Kelurahan",
            content=(
                "Jumlah kasus DBD meningkat pekan ini. "
                + filler
                + "Pasien DBD dirawat di puskesmas setempat."
            ),
        )
        self.assertTrue(result.is_relevant)


class ValidationQueueRelevanceTests(RelevanceFixtureMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.source = Source.objects.create(
            name="Relevansi",
            code="relevansi-uji",
            domain="relevansi.test",
            base_url="https://relevansi.test",
            source_type=Source.SourceType.NATIONAL_MEDIA,
            is_verified=True,
            is_active=True,
        )
        self.relevant = self._article(
            "relevan",
            "Kasus DBD Naik, Dinkes Siagakan Puskesmas",
            "Sebanyak 20 kasus DBD dilaporkan dinas kesehatan.",
        )
        self.low = self._article(
            "rendah",
            "Mal Nipah Makassar Terbakar",
            "Api muncul dari lantai dua mal dan petugas pemadam datang.",
        )
        apply_relevance_check(self.relevant)
        apply_relevance_check(self.low)
        User = get_user_model()
        self.analyst = User.objects.create_user(username="relevansi-analis", password="x")
        self.analyst.groups.add(Group.objects.get_or_create(name="Analyst")[0])

    def _article(self, slug, title, content):
        return Article.objects.create(
            source=self.source,
            original_url=f"https://relevansi.test/{slug}",
            normalized_url=f"https://relevansi.test/{slug}",
            title=title,
            content_text=content,
            content_hash=hashlib.sha256(slug.encode()).hexdigest(),
            processing_status=Article.ProcessingStatus.PROCESSED,
        )

    def test_query_helpers_split_articles(self):
        self.assertEqual(
            list(Article.objects.filter(low_relevance_q())),
            [self.low],
        )
        self.assertEqual(
            list(Article.objects.filter(normal_relevance_q())),
            [self.relevant],
        )

    def test_unchecked_articles_stay_in_main_queue(self):
        unchecked = self._article("belum", "Belum dinilai", "isi")
        self.assertIn(unchecked, Article.objects.filter(normal_relevance_q()))

    def test_restore_moves_article_back_and_survives_recheck(self):
        self.client.force_login(self.analyst)
        response = self.client.post(
            reverse("dashboard:article-relevance-restore", args=[self.low.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.low.refresh_from_db()
        check = self.low.raw_metadata["relevance_check"]
        self.assertTrue(check["is_relevant"])
        self.assertTrue(check["manual_override"])

        apply_relevance_check(self.low)
        self.low.refresh_from_db()
        self.assertTrue(self.low.raw_metadata["relevance_check"]["is_relevant"])


class ExtractionGateTests(RelevanceFixtureMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.source = Source.objects.create(
            name="Gerbang",
            code="gerbang-uji",
            domain="gerbang.test",
            base_url="https://gerbang.test",
            source_type=Source.SourceType.NATIONAL_MEDIA,
            is_verified=True,
            is_active=True,
        )

    def _article(self, slug, **extra):
        values = dict(
            source=self.source,
            original_url=f"https://gerbang.test/{slug}",
            normalized_url=f"https://gerbang.test/{slug}",
            title=slug,
            content_text="isi",
            content_hash=hashlib.sha256(slug.encode()).hexdigest(),
            processing_status=Article.ProcessingStatus.PROCESSED,
        )
        values.update(extra)
        return Article.objects.create(**values)

    def test_running_failed_and_new_articles_wait_for_extraction(self):
        from apps.assessments.services.extraction_dashboard import extraction_finished_q

        ready = self._article("siap")
        failed = self._article("gagal", raw_metadata={"extraction_review_state": "failed"})
        running = self._article("jalan", raw_metadata={"extraction_review_state": "running"})
        new = self._article("baru", processing_status=Article.ProcessingStatus.NEW)

        finished = set(Article.objects.filter(extraction_finished_q()))
        self.assertIn(ready, finished)
        self.assertNotIn(failed, finished)
        self.assertNotIn(running, finished)
        self.assertNotIn(new, finished)


class DeleteEmptyFactsCommandTests(TestCase):
    def setUp(self):
        from apps.entities.models import ArticleFact, Disease

        source = Source.objects.create(
            name="Fakta kosong",
            code="fakta-kosong",
            domain="fakta.test",
            base_url="https://fakta.test",
            source_type=Source.SourceType.NATIONAL_MEDIA,
            is_verified=True,
            is_active=True,
        )
        article = Article.objects.create(
            source=source,
            original_url="https://fakta.test/a",
            normalized_url="https://fakta.test/a",
            title="a",
            content_text="isi",
            content_hash=hashlib.sha256(b"fakta-kosong").hexdigest(),
            processing_status=Article.ProcessingStatus.PROCESSED,
        )
        disease, _ = Disease.objects.get_or_create(
            name="Penyakit Uji Fakta", defaults={"code": "uji-fakta", "is_active": True}
        )
        self.empty = ArticleFact.objects.create(article=article, disease=disease, fact_text="judul", extraction_method="rule_based")
        self.empty_manual = ArticleFact.objects.create(article=article, disease=disease, fact_text="manual")
        self.with_count = ArticleFact.objects.create(
            article=article, disease=disease, case_count=5, fact_text="5 kasus"
        )
        self.with_trend = ArticleFact.objects.create(
            article=article,
            disease=disease,
            trend=ArticleFact.Trend.INCREASING,
            fact_text="meningkat",
        )

    def test_dry_run_keeps_and_apply_deletes_only_empty_facts(self):
        from django.core.management import call_command
        from apps.entities.models import ArticleFact

        call_command("delete_empty_facts", stdout=StringIO())
        self.assertTrue(ArticleFact.objects.filter(pk=self.empty.pk).exists())

        call_command("delete_empty_facts", "--apply", stdout=StringIO())
        self.assertFalse(ArticleFact.objects.filter(pk=self.empty.pk).exists())
        self.assertTrue(ArticleFact.objects.filter(pk=self.with_count.pk).exists())
        self.assertTrue(ArticleFact.objects.filter(pk=self.with_trend.pk).exists())
        self.assertTrue(ArticleFact.objects.filter(pk=self.empty_manual.pk).exists())


class AmbiguousDiseaseTermTests(TestCase):
    def test_ambiguous_acronyms_need_uppercase_and_health_context(self):
        from apps.entities.relevance import ambiguous_disease_match_ok

        def ok(text, term):
            start = text.index(term)
            return ambiguous_disease_match_ok(text, start, start + len(term))

        self.assertTrue(ok("Surveilans AFP menemukan 3 kasus lumpuh layuh pada anak.", "AFP"))
        self.assertFalse(ok("Rudal menghantam Kyiv. (Foto: AFP/Reuters)", "AFP"))
        self.assertFalse(ok("Teknologi AI membantu layanan publik digital.", "AI"))
        self.assertFalse(ok("Kebakaran Mal Nipah Makassar, pengunjung berhamburan.", "Nipah"))
        self.assertTrue(ok("Virus Nipah ditularkan kelelawar, kasus baru dilaporkan.", "Nipah"))


class ValidationPackageTests(RelevanceFixtureMixin, TestCase):
    def test_validation_confirms_primary_entities_balance_and_category(self):
        from django.contrib.auth import get_user_model

        from apps.assessments.models import ArticleValidationAssessment
        from apps.assessments.services.information_type_review import confirmed_information_type
        from apps.assessments.services.validation_package import apply_validation_package
        from apps.entities.models import ArticleDisease, ArticleLocation, Disease
        from apps.locations.models import Location

        source = Source.objects.create(
            name="Paket",
            code="paket-uji",
            domain="paket.test",
            base_url="https://paket.test",
            source_type=Source.SourceType.NATIONAL_MEDIA,
            is_verified=True,
            is_active=True,
        )
        article = Article.objects.create(
            source=source,
            original_url="https://paket.test/a",
            normalized_url="https://paket.test/a",
            title="Kasus DBD di Bandung Meningkat",
            content_text="Dinas kesehatan mencatat 20 kasus DBD di Bandung.",
            content_hash=hashlib.sha256(b"paket").hexdigest(),
            processing_status=Article.ProcessingStatus.PROCESSED,
        )
        dbd = Disease.objects.get(name="Demam Berdarah Dengue")
        rabies = Disease.objects.get(name="Rabies")
        bandung = Location.objects.create(
            name="Bandung",
            administrative_level=Location.AdministrativeLevel.CITY,
            country_code="ID",
        )
        ArticleDisease.objects.create(article=article, disease=dbd, mention_text="DBD", confidence_score=0.8)
        ArticleDisease.objects.create(article=article, disease=rabies, mention_text="rabies", confidence_score=0.4)
        ArticleLocation.objects.create(article=article, location=bandung, mention_text="Bandung", confidence_score=0.8)
        assessment = ArticleValidationAssessment.objects.create(
            article=article,
            validation_status=ArticleValidationAssessment.ValidationStatus.VALIDATED,
        )
        user = get_user_model().objects.create_user(username="paket-analis", password="x")

        applied = apply_validation_package(
            article=article,
            assessment=assessment,
            user=user,
            information_type="case_event",
        )

        self.assertTrue(
            ArticleDisease.objects.filter(article=article, disease=dbd, is_primary=True).exists()
        )
        self.assertTrue(
            ArticleLocation.objects.filter(article=article, location=bandung, is_primary=True).exists()
        )
        article.refresh_from_db()
        self.assertEqual(confirmed_information_type(article), "case_event")
        self.assertTrue(any(item.startswith("kategori") for item in applied))
