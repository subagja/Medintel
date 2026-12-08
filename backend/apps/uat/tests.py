import os
from datetime import date
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings

from apps.uat.management.commands.uat_reset import MASTER_SEEDS
from apps.uat.mode import ai_mode, uat_enabled

UAT_ENV = {"MEDINTEL_UAT_MODE": "1", "MEDINTEL_AI_MODE": "replay"}


class UatModeTests(TestCase):
    def test_mode_defaults(self):
        with mock.patch.dict(os.environ, {"MEDINTEL_UAT_MODE": "", "MEDINTEL_AI_MODE": ""}):
            self.assertFalse(uat_enabled())
            self.assertEqual(ai_mode(), "live")
        with mock.patch.dict(os.environ, {"MEDINTEL_UAT_MODE": "1", "MEDINTEL_AI_MODE": ""}):
            self.assertTrue(uat_enabled())
            self.assertEqual(ai_mode(), "replay")

    def test_internet_crawler_blocked_in_uat_mode(self):
        from apps.crawlers.rss_crawler import OfficialRssCrawler
        from apps.crawlers.services import run_crawler

        with mock.patch.dict(os.environ, UAT_ENV):
            with self.assertRaisesMessage(RuntimeError, "Mode UAT aktif"):
                run_crawler(OfficialRssCrawler(source_code="apa-saja"))

    def test_reset_refuses_non_uat_database(self):
        from django.core.management.base import CommandError

        with mock.patch.dict(os.environ, UAT_ENV), mock.patch(
            "apps.uat.management.commands.uat_reset.database_name",
            return_value="medintel_db",
        ):
            with self.assertRaisesMessage(CommandError, "bukan database UAT"):
                call_command("uat_reset", "--yes")

    def test_ai_cache_replay_and_record(self):
        import tempfile

        from pydantic import BaseModel

        from apps.uat.ai_cache import AiDisabledError, cached_parse

        class Answer(BaseModel):
            category: str

        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"MEDINTEL_AI_CACHE_PATH": os.path.join(tmp, "c.json")}
        ):
            kwargs = dict(model="m", system="s", user="u", output_format=Answer)
            with self.assertRaises(AiDisabledError):
                cached_parse(mode="replay", call_live=lambda: None, **kwargs)
            recorded = cached_parse(mode="record", call_live=lambda: Answer(category="case_event"), **kwargs)
            self.assertEqual(recorded.category, "case_event")
            replayed = cached_parse(mode="replay", call_live=lambda: 1 / 0, **kwargs)
            self.assertEqual(replayed.category, "case_event")
            with self.assertRaises(AiDisabledError):
                cached_parse(mode="off", call_live=lambda: None, **kwargs)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class FrozenDatasetTests(TestCase):
    """Data beku harus selalu menghasilkan hasil yang diharapkan tiap skenario."""

    @classmethod
    def setUpTestData(cls):
        with mock.patch.dict(os.environ, UAT_ENV):
            for command in MASTER_SEEDS:
                call_command(*command, verbosity=0, stdout=open(os.devnull, "w"))
            from apps.uat.seed import seed_dataset

            cls.report = seed_dataset(anchor=date(2026, 12, 8), password="Uji-Episteme-2026")

    def test_seeded_codes_are_stable(self):
        from apps.assessments.models import EarlyWarning, IntelligenceRecommendation
        from apps.signals.models import Signal

        self.assertEqual(Signal.objects.count(), 9)
        self.assertEqual(
            list(EarlyWarning.objects.order_by("code").values_list("code", "level", "status")),
            [
                ("PD-2026-0001", "advisory", "closed"),
                ("PD-2026-0002", "high", "issued"),
                ("PD-2026-0003", "advisory", "issued"),
            ],
        )
        self.assertEqual(IntelligenceRecommendation.objects.get().status, "approved")

    def test_all_scenarios_match_expectations(self):
        from apps.uat.scenarios import run_checks

        with mock.patch.dict(os.environ, UAT_ENV):
            failures = [
                f"{s.id}: {observed}" for s, ok, observed in run_checks() if not ok
            ]
        self.assertEqual(failures, [])

    def test_seed_is_repeatable(self):
        """Dua kali seed di database kosong menghasilkan kode yang sama."""
        from apps.signals.models import Signal

        codes = {
            key: sig.code for key, sig in self.report.signals.items()
        }
        self.assertEqual(codes["UAT-09"], "SIG-2026-0003")
        self.assertEqual(codes["UAT-13"], "SIG-2026-0007")
        self.assertEqual(
            Signal.objects.get(code="SIG-2026-0003").status, "needs_review"
        )
