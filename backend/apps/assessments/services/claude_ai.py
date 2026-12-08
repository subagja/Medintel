"""Satu pintu untuk semua panggilan AI MEDINTEL ke Claude (Anthropic API).

Kunci dibaca dari ANTHROPIC_API_KEY (lewat .env lokal atau variabel hosting).
Model bisa diganti per tugas lewat CLAUDE_CLASSIFICATION_MODEL dan
CLAUDE_ASSESSMENT_MODEL tanpa mengubah kode.
"""
import importlib.util
import os

DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_EFFORT = "low"  # klasifikasi/ekstraksi pendek; naikkan via MEDINTEL_AI_EFFORT bila perlu
REQUEST_TIMEOUT_SECONDS = 120.0
# Artikel wabah kadang memicu safeguard; fallback server mengalihkan ke model lain.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def api_key_configured():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def sdk_installed():
    return importlib.util.find_spec("anthropic") is not None


def classification_model():
    return os.environ.get("CLAUDE_CLASSIFICATION_MODEL") or DEFAULT_MODEL


def assessment_model():
    return os.environ.get("CLAUDE_ASSESSMENT_MODEL") or DEFAULT_MODEL


def missing_requirements():
    """Daftar prasyarat AI yang belum terpenuhi, untuk pesan error di UI/worker."""
    from apps.uat.mode import ai_mode

    mode = ai_mode()
    if mode == "off":
        return ["AI dimatikan (mode UAT, MEDINTEL_AI_MODE=off)"]
    if mode == "replay":
        # Jawaban diambil dari cache; kunci API dan SDK tidak diperlukan.
        return []
    missing = []
    if not api_key_configured():
        missing.append("ANTHROPIC_API_KEY")
    if not sdk_installed():
        missing.append("paket anthropic")
    return missing


def get_client():
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY tidak tersedia di proses server")
    import anthropic

    return anthropic.Anthropic(
        api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS, max_retries=2,
    )


def parse_structured(*, model, system, user, output_format, max_tokens=16000):
    """Panggil Claude dan kembalikan instance Pydantic `output_format` yang tervalidasi.

    Pada mode UAT (lihat apps.uat.mode) jawaban diambil dari / direkam ke
    cache supaya hasil validasi ahli dan UAT selalu sama.
    """
    from apps.uat.ai_cache import cached_parse
    from apps.uat.mode import ai_mode

    mode = ai_mode()
    if mode == "live":
        return _parse_structured_live(
            model=model, system=system, user=user,
            output_format=output_format, max_tokens=max_tokens,
        )
    return cached_parse(
        mode=mode, model=model, system=system, user=user,
        output_format=output_format,
        call_live=lambda: _parse_structured_live(
            model=model, system=system, user=user,
            output_format=output_format, max_tokens=max_tokens,
        ),
    )


def _parse_structured_live(*, model, system, user, output_format, max_tokens):
    client = get_client()
    response = client.beta.messages.parse(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_format=output_format,
        output_config={"effort": os.environ.get("MEDINTEL_AI_EFFORT") or DEFAULT_EFFORT},
        betas=[FALLBACK_BETA],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        category = getattr(response.stop_details, "category", None)
        raise RuntimeError(f"Claude menolak permintaan (kategori: {category})")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Jawaban Claude terpotong (max_tokens)")
    parsed = response.parsed_output
    if parsed is None:
        raise RuntimeError("Claude tidak mengembalikan hasil terstruktur")
    return parsed
