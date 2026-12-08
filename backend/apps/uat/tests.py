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


UAT_P1_ENV = dict(UAT_ENV, MEDINTEL_UAT_COPY="P1")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class FrozenDatasetTests(TestCase):
    """Data beku salinan kerja P1 harus lolos daftar periksa Instrumen F."""

    @classmethod
    def setUpTestData(cls):
        with mock.patch.dict(os.environ, UAT_P1_ENV):
            for command in MASTER_SEEDS:
                call_command(*command, verbosity=0, stdout=open(os.devnull, "w"))
            from apps.uat.seed import seed_dataset

            cls.report = seed_dataset(
                anchor=date(2026, 12, 8), password="Uji-Episteme-2026", copy="P1"
            )

    def test_seeded_codes_are_stable(self):
        from apps.assessments.models import EarlyWarning, IntelligenceRecommendation
        from apps.signals.models import Signal

        self.assertEqual(Signal.objects.count(), 10)
        self.assertEqual(
            list(EarlyWarning.objects.order_by("code").values_list("code", "level", "status")),
            [
                ("PD-2026-0001", "advisory", "closed"),
                ("PD-2026-0002", "high", "issued"),
                ("PD-2026-0003", "advisory", "issued"),
            ],
        )
        self.assertEqual(IntelligenceRecommendation.objects.get().status, "approved")

    def test_case_keys(self):
        codes = {key: sig.code for key, sig in self.report.signals.items()}
        self.assertEqual(
            [codes[k] for k in ("K-01", "K-02", "K-03", "K-04", "K-05")],
            ["SIG-2026-0004", "SIG-2026-0005", "SIG-2026-0003", "SIG-2026-0007", "SIG-2026-0002"],
        )
        k04 = self.report.assessments["K-04"]
        k04.refresh_from_db()
        self.assertEqual(
            (k04.threat_score, k04.threat_level, k04.threat_direct_high,
             k04.recommended_confidence, k04.follow_up_suggestion),
            (2.8, "high", True, "low", "verify"),
        )
        self.assertEqual(self.report.signals["K-05"].signal_articles.count(), 2)
        # Kasus K-01 dan K-03 ditugaskan ke peserta salinan ini.
        self.report.signals["K-03"].refresh_from_db()
        self.assertEqual(self.report.signals["K-03"].assigned_to.username, "peserta_p1")

    def test_checklist_f_passes(self):
        from apps.uat.scenarios import run_checks

        with mock.patch.dict(os.environ, UAT_P1_ENV):
            failures = [
                f"{item.group} {item.text}: {observed}"
                for item, ok, observed in run_checks()
                if ok is False
            ]
        self.assertEqual(failures, [])
