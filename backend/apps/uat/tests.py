import os
from datetime import date
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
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


def write_placeholder_real_file(directory):
    """Berkas pengganti artikel_nyata.json untuk tes otomatis. Isi berita
    nyata tidak ada di repositori; tes cukup memakai teks pengganti."""
    import json

    from apps.uat.corpus import content_digest, real_specs

    articles = {}
    for spec in real_specs():
        content = (
            f"{spec['title']}. Teks pengganti untuk tes otomatis Episteme-ID; "
            "isi berita nyata hanya tersimpan di komputer peneliti."
        )
        articles[spec["db_id"]] = {
            "key": spec["key"], "title": spec["title"], "url": spec["url"],
            "content": content, "sha256": content_digest(content), "masked": 0,
        }
    path = os.path.join(directory, "artikel_nyata.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"articles": articles}, handle)
    return path


class RealArticleFileTests(TestCase):
    def test_missing_file_explains_export(self):
        import tempfile

        from django.core.exceptions import ImproperlyConfigured

        from apps.uat.corpus import article_content, real_specs

        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"MEDINTEL_UAT_REAL_FILE": os.path.join(tmp, "tidak-ada.json")}
        ):
            with self.assertRaisesMessage(ImproperlyConfigured, "uat_export_real"):
                article_content(real_specs()[0])

    def test_masks_replace_longest_first(self):
        from apps.uat.management.commands.uat_export_real import apply_masks

        text, count = apply_masks(
            "Budi Santoso (7) digigit. Budi dirawat.",
            [{"cari": "Budi", "ganti": "[korban]"}, {"cari": "Budi Santoso", "ganti": "[korban]"}],
        )
        self.assertEqual((text, count), ("[korban] (7) digigit. [korban] dirawat.", 2))

    def test_export_reads_article_and_masks_names(self):
        import json
        import tempfile

        from apps.articles.models import Article
        from apps.uat.corpus import real_specs

        spec = real_specs()[0]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {
            "MEDINTEL_UAT_REAL_FILE": os.path.join(tmp, "out.json"),
            "MEDINTEL_UAT_MASK_FILE": os.path.join(tmp, "mask.json"),
        }), mock.patch("apps.uat.management.commands.uat_export_real._find") as found:
            found.return_value = mock.Mock(
                spec=Article, pk=spec["db_id"], title=spec["title"], original_url=spec["url"],
                content_text="Warga Fulan digigit.", published_at=None,
            )
            with open(os.path.join(tmp, "mask.json"), "w", encoding="utf-8") as handle:
                json.dump({spec["db_id"]: [{"cari": "Fulan", "ganti": "[warga 1]"}]}, handle)
            call_command("uat_export_real", stdout=open(os.devnull, "w"))
            with open(os.path.join(tmp, "out.json"), encoding="utf-8") as handle:
                data = json.load(handle)["articles"]
        item = next(iter(data.values()))
        self.assertIn("[warga 1]", item["content"])
        self.assertNotIn("Fulan", json.dumps(data))
        self.assertEqual(item["url"], spec["url"])

    def test_export_falls_back_to_url_when_id_differs(self):
        from apps.uat.management.commands import uat_export_real as cmd

        spec = {"db_id": "ab307533-791a-40d1-92c9-1b1aa9e7f878", "url": "https://x/a", "title": "Judul"}
        other = mock.Mock(pk="11111111-2222-3333-4444-555555555555")
        Article = mock.Mock()
        Article.objects.filter.side_effect = lambda **kw: (
            [other] if kw.get("original_url") == "https://x/a" else []
        )
        with mock.patch.object(cmd, "_find", return_value=None):
            article, note = cmd._find_spec(Article, spec)
            self.assertIs(article, other)
            self.assertIn("URL", note)
            Article.objects.filter.side_effect = lambda **kw: []
            self.assertEqual(cmd._find_spec(Article, spec), (None, ""))

    def test_export_temporary_placeholder_for_missing_article(self):
        import json
        import tempfile

        from apps.uat.corpus import real_specs

        specs = real_specs()
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {
            "MEDINTEL_UAT_REAL_FILE": os.path.join(tmp, "out.json"),
            "MEDINTEL_UAT_MASK_FILE": os.path.join(tmp, "mask.json"),
        }), mock.patch("apps.uat.management.commands.uat_export_real._find_spec",
                       return_value=(None, "")):
            with self.assertRaises(CommandError):
                call_command("uat_export_real", stdout=open(os.devnull, "w"))
            call_command("uat_export_real", "--sementara", stdout=open(os.devnull, "w"))
            with open(os.path.join(tmp, "out.json"), encoding="utf-8") as handle:
                data = json.load(handle)
        self.assertEqual(data["sementara"], [s["key"] for s in specs])
        item = data["articles"][specs[0]["db_id"]]
        self.assertTrue(item["sementara"])
        self.assertIn("TEKS SEMENTARA", item["content"])

    def test_real_cases_have_no_text_in_repository(self):
        from apps.uat.corpus import real_specs

        self.assertTrue(real_specs())
        for spec in real_specs():
            self.assertNotIn("content", spec)
            self.assertTrue(spec["db_id"] and spec["published"])


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class FrozenDatasetTests(TestCase):
    """Data beku salinan kerja P1 harus lolos daftar periksa Instrumen F."""

    @classmethod
    def setUpClass(cls):
        import tempfile

        cls._real_dir = tempfile.TemporaryDirectory()
        cls._real_env = mock.patch.dict(
            os.environ, {"MEDINTEL_UAT_REAL_FILE": write_placeholder_real_file(cls._real_dir.name)}
        )
        cls._real_env.start()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._real_env.stop()
        cls._real_dir.cleanup()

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
            (2.4, "high", False, "medium", "verify"),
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

    def test_export_marks_participant_actions(self):
        from django.utils import timezone

        from apps.signals.models import SignalHistory
        from apps.uat.export import build_sheets, to_csv_zip, to_xlsx
        from apps.uat.scenarios import signal_of, user

        reset_at = timezone.now()
        sig = signal_of("K-03")
        SignalHistory.objects.create(
            signal=sig, from_status=sig.status, to_status="validated",
            changed_by=user("peserta_p1"), reason="=alasan peserta",
        )
        with mock.patch.dict(os.environ, UAT_P1_ENV):
            sheets = {s.name: s for s in build_sheets(copy="P1", reset_at=reset_at)}
        participant = [r for r in sheets["Tindakan"].rows if r[1] == "peserta"]
        self.assertEqual(len(participant), 1)
        self.assertEqual(participant[0][2:5], ["peserta_p1", "K-03", "Status indikasi"])
        self.assertTrue(any(r[1] == "data awal" for r in sheets["Tindakan"].rows))
        self.assertEqual([r[0] for r in sheets["Status akhir"].rows], ["K-01", "K-02", "K-03", "K-04", "K-05"])
        self.assertTrue(to_xlsx(list(sheets.values())).startswith(b"PK"))
        # Teks diawali "=" tidak boleh menjadi formula di Excel/CSV.
        self.assertIn("'=alasan peserta", _csv_text(to_csv_zip(list(sheets.values())), "Tindakan.csv"))


def _csv_text(data, name):
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return archive.read(name).decode("utf-8-sig")
