"""Uji integrasi Claude tanpa panggilan jaringan (client Anthropic di-mock)."""
import hashlib
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, TestCase

from apps.articles.models import Article
from apps.assessments.services import claude_ai
from apps.assessments.services.ai_information_type import request_suggestion
from apps.assessments.services.context_indicator_extraction import extract_context_indicators
from apps.sources.models import Source


def _fake_client(parsed_builder, stop_reason="end_turn"):
    """Client palsu: parse() membangun output dari output_format yang diminta."""
    client = MagicMock()

    def parse(**kwargs):
        parse.kwargs = kwargs
        parsed = parsed_builder(kwargs["output_format"])
        return SimpleNamespace(stop_reason=stop_reason, stop_details=None, parsed_output=parsed)

    client.beta.messages.parse.side_effect = parse
    client.parse = parse
    return client


class ClaudeConfigTests(SimpleTestCase):
    def test_missing_key_reported_without_value(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIn("ANTHROPIC_API_KEY", claude_ai.missing_requirements())
            with self.assertRaises(RuntimeError):
                claude_ai.get_client()

    def test_models_default_and_override(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(claude_ai.classification_model(), "claude-opus-5-5")
        with patch.dict(os.environ, {"CLAUDE_CLASSIFICATION_MODEL": "claude-haiku-5-5"}):
            self.assertEqual(claude_ai.classification_model(), "claude-haiku-5-5")

    def test_request_shape_and_refusal(self):
        fake = _fake_client(lambda fmt: fmt(category="uncertain", reason="x" * 20))
        with patch.object(claude_ai, "get_client", return_value=fake), \
                patch.dict(os.environ, {"MEDINTEL_AI_EFFORT": ""}):
            from pydantic import BaseModel

            class Out(BaseModel):
                category: str
                reason: str

            claude_ai.parse_structured(model="claude-opus-5-5", system="s", user="u", output_format=Out)
            kw = fake.parse.kwargs
            self.assertEqual(kw["fallbacks"], "default")
            self.assertNotIn("temperature", kw)
            self.assertEqual(kw["output_config"], {"effort": "low"})

        refusing = _fake_client(lambda fmt: None, stop_reason="refusal")
        with patch.object(claude_ai, "get_client", return_value=refusing):
            with self.assertRaises(RuntimeError):
                claude_ai.parse_structured(model="m", system="s", user="u", output_format=Out)


class ClaudeServiceTests(TestCase):
    def setUp(self):
        source = Source.objects.create(
            name="Claude test", code="claude-test", domain="claude.test",
            base_url="https://claude.test", source_type=Source.SourceType.NATIONAL_MEDIA,
            is_verified=True, is_active=True)
        self.article = Article.objects.create(
            source=source, original_url="https://claude.test/1", normalized_url="https://claude.test/1",
            title="Vaksinasi campak di Bandung",
            content_text="Sebanyak 1.200 anak menerima vaksin campak di Bandung pada Mei 2026.",
            content_hash=hashlib.sha256(b"claude").hexdigest(),
            processing_status=Article.ProcessingStatus.PROCESSED)

    def test_information_type_suggestion_saved(self):
        fake = _fake_client(lambda fmt: fmt(
            category="prevention_response", reason="Artikel melaporkan kegiatan vaksinasi campak."))
        with patch.object(claude_ai, "get_client", return_value=fake):
            payload = request_suggestion(self.article.pk)
        self.assertEqual(payload["category"], "prevention_response")
        self.assertEqual(payload["model"], "claude-opus-5-5")
        self.article.refresh_from_db()
        self.assertEqual(self.article.raw_metadata["information_type_ai_suggestion"]["category"],
                         "prevention_response")

    def test_context_indicators_keep_only_quoted_numbers(self):
        def build(fmt):
            item = fmt.model_fields["indicators"].annotation.__args__[0]
            return fmt(indicators=[
                item(indicator_type="vaccinated_people", value="1.200", unit="anak", period="Mei 2026",
                     location="Bandung", evidence_quote="Sebanyak 1.200 anak menerima vaksin campak"),
                item(indicator_type="vaccinated_people", value="999", unit="", period="",
                     location="", evidence_quote="angka karangan 999"),
            ])
        with patch.object(claude_ai, "get_client", return_value=_fake_client(build)):
            payload = extract_context_indicators(self.article.pk, "prevention_response")
        self.assertEqual([i["value_as_reported"] for i in payload["indicators"]], ["1.200"])
