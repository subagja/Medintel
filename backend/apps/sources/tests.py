from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import (
    Source,
    SourceDiscoveryQuery,
    SourceSeedUrl,
    SourceUrlPattern,
)
from .forms import (
    SourceForm,
    SourceSeedUrlForm,
    SourceUrlPatternForm,
)
from .services import (
    check_source_discovery_readiness,
    check_source_crawl_readiness,
    normalize_url,
    set_source_auto_discovery,
    validate_source_url,
)


class SourceDiscoveryQueryTests(TestCase):
    def setUp(self):
        self.source = Source.objects.create(
            name="Media Discovery Uji",
            code="media-discovery-uji",
            domain="example.com",
            base_url="https://example.com",
            source_type=Source.SourceType.NATIONAL_MEDIA,
            is_verified=True,
            is_active=True,
            crawl_enabled=True,
        )
        SourceUrlPattern.objects.create(
            source=self.source,
            pattern="/read/",
            pattern_type=SourceUrlPattern.PatternType.ALLOW,
        )

    def test_query_normalizes_locale_and_whitespace(self):
        query = SourceDiscoveryQuery.objects.create(
            source=self.source,
            query="  DBD   OR   malaria  ",
            language="ID",
            country="id",
        )
        self.assertEqual(query.query, "DBD OR malaria")
        self.assertEqual(query.language, "id")
        self.assertEqual(query.country, "ID")

    def test_discovery_readiness_requires_automatic_config(self):
        readiness = check_source_discovery_readiness(self.source)
        self.assertFalse(readiness.is_ready)

        # Kueri manual lama tidak boleh menjadi sumber istilah baru.
        SourceDiscoveryQuery.objects.create(
            source=self.source,
            query="DBD OR malaria",
        )
        readiness = check_source_discovery_readiness(self.source)
        self.assertFalse(readiness.is_ready)

        set_source_auto_discovery(self.source, enabled=True)
        readiness = check_source_discovery_readiness(self.source)
        self.assertTrue(readiness.is_ready)


class NormalizeUrlTests(TestCase):
    def test_removes_www_and_tracking_parameters(self):
        result = normalize_url(
            "https://www.example.com/read/news/"
            "?utm_source=facebook&id=10"
        )

        self.assertEqual(
            result,
            "https://example.com/read/news?id=10",
        )

    def test_removes_fragment(self):
        result = normalize_url(
            "https://example.com/read/news#section"
        )

        self.assertEqual(
            result,
            "https://example.com/read/news",
        )

    def test_rejects_invalid_scheme(self):
        with self.assertRaises(ValueError):
            normalize_url(
                "ftp://example.com/read/news"
            )


class SourceUrlValidationTests(TestCase):
    def setUp(self):
        self.source = Source.objects.create(
            name="Media Uji",
            code="media-uji",
            domain="example.com",
            base_url="https://example.com",
            source_type=(
                Source.SourceType.NATIONAL_MEDIA
            ),
            is_verified=True,
            is_active=True,
            crawl_enabled=True,
            allow_subdomains=False,
        )

        self.allow_pattern = (
            SourceUrlPattern.objects.create(
                source=self.source,
                pattern="/read/",
                pattern_type=(
                    SourceUrlPattern.PatternType.ALLOW
                ),
                match_type=(
                    SourceUrlPattern.MatchType.PREFIX
                ),
                priority=100,
                is_active=True,
            )
        )

        self.deny_pattern = (
            SourceUrlPattern.objects.create(
                source=self.source,
                pattern="/advertorial/",
                pattern_type=(
                    SourceUrlPattern.PatternType.DENY
                ),
                match_type=(
                    SourceUrlPattern.MatchType.CONTAINS
                ),
                priority=10,
                is_active=True,
            )
        )

    def test_accepts_valid_article_url(self):
        result = validate_source_url(
            self.source,
            (
                "https://www.example.com/read/berita-dbd"
                "?utm_source=facebook"
            ),
        )

        self.assertTrue(
            result.is_valid
        )

        self.assertEqual(
            result.normalized_url,
            "https://example.com/read/berita-dbd",
        )

    def test_accepts_subdomain_when_allowed(self):
        self.source.allow_subdomains = True
        self.source.save()

        result = validate_source_url(
            self.source,
            "https://health.example.com/read/berita-dbd",
        )

        self.assertTrue(
            result.is_valid
        )

    def test_rejects_subdomain_when_not_allowed(self):
        result = validate_source_url(
            self.source,
            "https://health.example.com/read/berita-dbd",
        )

        self.assertFalse(
            result.is_valid
        )

        self.assertIn(
            "Domain URL tidak sesuai",
            result.reason,
        )

    def test_rejects_different_domain(self):
        result = validate_source_url(
            self.source,
            "https://example-news.com/read/berita-dbd",
        )

        self.assertFalse(
            result.is_valid
        )

        self.assertIn(
            "Domain URL tidak sesuai",
            result.reason,
        )

    def test_rejects_denied_pattern(self):
        result = validate_source_url(
            self.source,
            (
                "https://example.com/"
                "read/advertorial/produk"
            ),
        )

        self.assertFalse(
            result.is_valid
        )

        self.assertIn(
            "pola penolakan",
            result.reason,
        )

        self.assertEqual(
            result.matched_pattern_id,
            str(self.deny_pattern.id),
        )

    def test_rejects_url_without_allow_pattern(self):
        result = validate_source_url(
            self.source,
            "https://example.com/video/berita-dbd",
        )

        self.assertFalse(
            result.is_valid
        )

        self.assertIn(
            "tidak cocok dengan pola",
            result.reason,
        )

    def test_rejects_unverified_source(self):
        self.source.is_verified = False
        self.source.crawl_enabled = False
        self.source.save()

        result = validate_source_url(
            self.source,
            "https://example.com/read/berita-dbd",
        )

        self.assertFalse(
            result.is_valid
        )

        self.assertEqual(
            result.reason,
            "Sumber belum tervalidasi.",
        )

    def test_rejects_inactive_source(self):
        self.source.is_active = False
        self.source.crawl_enabled = False
        self.source.save()

        result = validate_source_url(
            self.source,
            "https://example.com/read/berita-dbd",
        )

        self.assertFalse(
            result.is_valid
        )

        self.assertEqual(
            result.reason,
            "Sumber tidak aktif.",
        )

    def test_deny_pattern_overrides_allow_pattern(self):
        result = validate_source_url(
            self.source,
            (
                "https://example.com/"
                "read/advertorial/produk-dbd"
            ),
        )

        self.assertFalse(
            result.is_valid
        )

        self.assertIn(
            "pola penolakan",
            result.reason,
        )


class SourceCrawlReadinessTests(TestCase):
    def setUp(self):
        self.source = Source.objects.create(
            name="Media Kesiapan",
            code="media-kesiapan",
            domain="example.com",
            base_url="https://example.com",
            source_type=(
                Source.SourceType.NATIONAL_MEDIA
            ),
            is_verified=True,
            is_active=True,
            crawl_enabled=True,
        )

    def test_requires_active_seed_and_allow_pattern(self):
        readiness = check_source_crawl_readiness(
            self.source
        )

        self.assertFalse(readiness.is_ready)
        self.assertIn(
            "Sumber belum memiliki URL awal aktif.",
            readiness.errors,
        )
        self.assertIn(
            "Sumber belum memiliki aturan URL allow.",
            readiness.errors,
        )

    def test_source_is_ready_when_all_requirements_pass(self):
        SourceSeedUrl.objects.create(
            source=self.source,
            url="https://example.com/berita",
            seed_type=SourceSeedUrl.SeedType.LISTING,
            is_active=True,
        )
        SourceUrlPattern.objects.create(
            source=self.source,
            pattern="/berita/",
            pattern_type=(
                SourceUrlPattern.PatternType.ALLOW
            ),
            match_type=(
                SourceUrlPattern.MatchType.PREFIX
            ),
            is_active=True,
        )

        readiness = check_source_crawl_readiness(
            self.source
        )

        self.assertTrue(readiness.is_ready)
        self.assertEqual(readiness.errors, ())

    def test_inactive_configuration_does_not_count(self):
        SourceSeedUrl.objects.create(
            source=self.source,
            url="https://example.com/berita",
            seed_type=SourceSeedUrl.SeedType.LISTING,
            is_active=False,
        )
        SourceUrlPattern.objects.create(
            source=self.source,
            pattern="/berita/",
            pattern_type=(
                SourceUrlPattern.PatternType.ALLOW
            ),
            match_type=(
                SourceUrlPattern.MatchType.PREFIX
            ),
            is_active=False,
        )

        readiness = check_source_crawl_readiness(
            self.source
        )

        self.assertFalse(readiness.is_ready)

    def test_manual_strategy_is_not_automatic_crawl_ready(self):
        self.source.crawl_strategy = (
            Source.CrawlStrategy.MANUAL
        )
        self.source.save()

        readiness = check_source_crawl_readiness(
            self.source
        )

        self.assertFalse(readiness.is_ready)
        self.assertIn(
            (
                "Strategi manual tidak dapat diproses "
                "oleh crawler otomatis."
            ),
            readiness.errors,
        )


class SourceConfigurationFormTests(TestCase):
    def setUp(self):
        self.source = Source.objects.create(
            name="Media Form",
            code="media-form",
            domain="example.com",
            base_url="https://example.com",
            source_type=(
                Source.SourceType.NATIONAL_MEDIA
            ),
            is_verified=True,
            is_active=True,
            crawl_enabled=True,
        )

    def test_seed_form_rejects_different_domain(self):
        form = SourceSeedUrlForm(
            data={
                "url": "https://other.example/berita",
                "seed_type": (
                    SourceSeedUrl.SeedType.LISTING
                ),
                "priority": 100,
                "is_active": True,
                "notes": "",
            },
            source=self.source,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("url", form.errors)

    def test_seed_form_rejects_duplicate_url(self):
        SourceSeedUrl.objects.create(
            source=self.source,
            url="https://example.com/berita",
            seed_type=SourceSeedUrl.SeedType.LISTING,
        )
        form = SourceSeedUrlForm(
            data={
                "url": "https://example.com/berita",
                "seed_type": (
                    SourceSeedUrl.SeedType.LISTING
                ),
                "priority": 100,
                "is_active": True,
                "notes": "",
            },
            source=self.source,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("url", form.errors)

    def test_pattern_form_rejects_duplicate_rule(self):
        SourceUrlPattern.objects.create(
            source=self.source,
            pattern="/berita/",
            pattern_type=(
                SourceUrlPattern.PatternType.ALLOW
            ),
            match_type=(
                SourceUrlPattern.MatchType.PREFIX
            ),
        )
        form = SourceUrlPatternForm(
            data={
                "pattern_type": (
                    SourceUrlPattern.PatternType.ALLOW
                ),
                "match_type": (
                    SourceUrlPattern.MatchType.PREFIX
                ),
                "pattern": "/berita/",
                "priority": 100,
                "description": "",
                "is_active": True,
            },
            source=self.source,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("pattern", form.errors)


class SourceFormTests(TestCase):
    def valid_data(self, **overrides):
        data = {
            "name": "Media Baru",
            "code": "media-baru",
            "domain": "media-baru.example",
            "base_url": "https://media-baru.example",
            "source_type": Source.SourceType.LOCAL_MEDIA,
            "is_active": True,
            "is_verified": False,
            "verification_notes": "",
            "crawl_enabled": False,
            "crawl_strategy": Source.CrawlStrategy.HTML,
            "allow_subdomains": False,
            "max_articles_per_run": 50,
            "request_delay_seconds": 1.0,
            "request_timeout_seconds": 20,
            "user_agent": "",
            "crawler_notes": "",
        }
        data.update(overrides)
        return data

    def test_new_unverified_source_can_be_saved_without_crawler(self):
        form = SourceForm(self.valid_data())

        self.assertTrue(form.is_valid(), form.errors)
        source = form.save()

        self.assertEqual(source.code, "media-baru")
        self.assertFalse(source.is_verified)
        self.assertFalse(source.crawl_enabled)

    def test_crawler_requires_verified_source_with_visible_field_error(self):
        form = SourceForm(
            self.valid_data(
                crawl_enabled=True,
                is_verified=False,
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn("crawl_enabled", form.errors)
        self.assertIn(
            "Verifikasi sumber terlebih dahulu",
            form.errors["crawl_enabled"][0],
        )

    def test_crawler_requires_active_source_with_visible_field_error(self):
        form = SourceForm(
            self.valid_data(
                crawl_enabled=True,
                is_verified=True,
                is_active=False,
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn("crawl_enabled", form.errors)
        self.assertIn(
            "Aktifkan sumber terlebih dahulu",
            form.errors["crawl_enabled"][0],
        )


class SourceCreateViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            username="admin-source-test",
            email="admin-source@example.com",
            password="test-password",
        )
        self.client.force_login(self.user)
        self.url = reverse("dashboard:source-create")

    def valid_data(self, **overrides):
        data = {
            "name": "Media View Baru",
            "code": "media-view-baru",
            "domain": "media-view.example",
            "base_url": "https://media-view.example",
            "source_type": Source.SourceType.LOCAL_MEDIA,
            "is_active": "on",
            "verification_notes": "",
            "crawl_strategy": Source.CrawlStrategy.HTML,
            "max_articles_per_run": "50",
            "request_delay_seconds": "1.0",
            "request_timeout_seconds": "20",
            "user_agent": "",
            "crawler_notes": "",
        }
        data.update(overrides)
        return data

    def test_invalid_crawler_configuration_renders_visible_summary(self):
        response = self.client.post(
            self.url,
            self.valid_data(crawl_enabled="on"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "source-form-error-summary")
        self.assertContains(
            response,
            "Verifikasi sumber terlebih dahulu",
        )
        self.assertFalse(
            Source.objects.filter(code="media-view-baru").exists()
        )

    def test_valid_source_is_saved_and_redirected_to_detail(self):
        response = self.client.post(
            self.url,
            self.valid_data(),
        )

        source = Source.objects.get(code="media-view-baru")
        self.assertRedirects(
            response,
            reverse(
                "dashboard:source-detail",
                kwargs={"source_id": source.id},
            ),
            fetch_redirect_response=False,
        )

    def test_new_verified_source_gets_default_rules_and_is_ready(self):
        self.client.post(
            self.url,
            self.valid_data(is_verified="on", crawl_enabled="on"),
        )

        source = Source.objects.get(code="media-view-baru")
        self.assertTrue(
            source.seed_urls.filter(url__startswith="https://media-view.example").exists()
        )
        self.assertTrue(
            source.url_patterns.filter(
                pattern_type=SourceUrlPattern.PatternType.ALLOW, pattern="/"
            ).exists()
        )
        self.assertEqual(
            source.url_patterns.filter(
                pattern_type=SourceUrlPattern.PatternType.DENY
            ).count(),
            5,
        )
        self.assertTrue(check_source_crawl_readiness(source).is_ready)
        self.assertTrue(
            validate_source_url(source, "https://media-view.example/berita/kasus-dbd-naik").is_valid
        )
        self.assertFalse(
            validate_source_url(source, "https://media-view.example/tag/dbd").is_valid
        )

    def test_default_rules_do_not_override_manual_rules(self):
        from .services import apply_default_crawl_rules

        source = Source.objects.create(
            name="Media Manual",
            code="media-manual",
            domain="manual.example",
            base_url="https://manual.example",
            source_type=Source.SourceType.LOCAL_MEDIA,
        )
        SourceUrlPattern.objects.create(
            source=source,
            pattern_type=SourceUrlPattern.PatternType.ALLOW,
            match_type=SourceUrlPattern.MatchType.PREFIX,
            pattern="/berita/",
        )

        created = apply_default_crawl_rules(source)

        self.assertNotIn("izinkan seluruh domain", created)
        self.assertEqual(
            source.url_patterns.filter(
                pattern_type=SourceUrlPattern.PatternType.ALLOW
            ).count(),
            1,
        )


class SourceCrawlSwitchTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            username="admin-switch-test",
            email="admin-switch@example.com",
            password="test-password",
        )
        self.client.force_login(self.user)

    def form_data(self, **overrides):
        data = {
            "name": "Media Saklar",
            "code": "media-saklar",
            "domain": "saklar.example",
            "base_url": "https://saklar.example",
            "source_type": Source.SourceType.LOCAL_MEDIA,
            "verification_notes": "",
            "crawl_strategy": Source.CrawlStrategy.HTML,
            "max_articles_per_run": "50",
            "request_delay_seconds": "1.0",
            "request_timeout_seconds": "20",
            "user_agent": "",
            "crawler_notes": "",
            "crawl_switch": "1",
        }
        data.update(overrides)
        return data

    def test_switch_on_sets_all_three_flags(self):
        form = SourceForm(data=self.form_data(use_for_crawling="on"))
        self.assertTrue(form.is_valid(), form.errors)
        source = form.save()
        self.assertTrue(source.is_active)
        self.assertTrue(source.is_verified)
        self.assertTrue(source.crawl_enabled)

    def test_switch_off_only_stops_crawling(self):
        form = SourceForm(
            data=self.form_data(is_active="on", is_verified="on")
        )
        self.assertTrue(form.is_valid(), form.errors)
        source = form.save()
        self.assertTrue(source.is_active)
        self.assertTrue(source.is_verified)
        self.assertFalse(source.crawl_enabled)

    def test_switch_initial_reflects_existing_source(self):
        form = SourceForm(data=self.form_data(use_for_crawling="on"))
        self.assertTrue(form.is_valid(), form.errors)
        source = form.save()
        self.assertTrue(SourceForm(instance=source)["use_for_crawling"].initial)

    def test_list_toggle_enables_and_disables(self):
        source = Source.objects.create(
            name="Media Toggle",
            code="media-toggle",
            domain="toggle.example",
            base_url="https://toggle.example",
            source_type=Source.SourceType.LOCAL_MEDIA,
        )
        url = reverse(
            "dashboard:source-toggle-crawling",
            kwargs={"source_id": source.id},
        )
        response = self.client.post(url, {"enable": "1"})
        self.assertRedirects(
            response,
            reverse("dashboard:source-list"),
            fetch_redirect_response=False,
        )
        source.refresh_from_db()
        self.assertTrue(source.is_active)
        self.assertTrue(source.is_verified)
        self.assertTrue(source.crawl_enabled)
        self.assertTrue(check_source_crawl_readiness(source).is_ready)

        self.client.post(url, {"enable": "0"})
        source.refresh_from_db()
        self.assertTrue(source.is_active)
        self.assertFalse(source.crawl_enabled)

    def test_list_toggle_requires_post(self):
        source = Source.objects.create(
            name="Media Toggle Get",
            code="media-toggle-get",
            domain="toggle-get.example",
            base_url="https://toggle-get.example",
            source_type=Source.SourceType.LOCAL_MEDIA,
        )
        url = reverse(
            "dashboard:source-toggle-crawling",
            kwargs={"source_id": source.id},
        )
        self.assertEqual(self.client.get(url).status_code, 405)
