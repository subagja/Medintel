"""Saklar mode UAT/validasi ahli.

MEDINTEL_UAT_MODE=1 membuat aplikasi memakai data beku:
- koleksi (crawler) tidak menghubungi internet, melainkan memutar ulang
  korpus artikel simulasi (apps/uat/corpus.py, INCOMING_ARTICLES);
- panggilan AI memakai cache jawaban (MEDINTEL_AI_MODE, bawaan "replay"
  saat mode UAT aktif) sehingga jawaban selalu sama.
"""
import os

TRUE_VALUES = {"1", "true", "yes", "on"}
AI_MODES = {"live", "replay", "record", "off"}


def uat_enabled() -> bool:
    from .multi import multi_enabled

    return (
        os.environ.get("MEDINTEL_UAT_MODE", "").strip().lower() in TRUE_VALUES
        or multi_enabled()
    )


def ai_mode() -> str:
    """live | replay | record | off.

    Tanpa MEDINTEL_AI_MODE: "replay" di mode UAT, "live" di luar mode UAT.
    """
    value = os.environ.get("MEDINTEL_AI_MODE", "").strip().lower()
    if value in AI_MODES:
        return value
    return "replay" if uat_enabled() else "live"


def uat_copy() -> str:
    """Label salinan kerja, mis. P1..P30 atau AHLI.

    Mode multi-salinan: salinan aktif request/perintah ini. Laptop:
    MEDINTEL_UAT_COPY dari uat.ps1.
    """
    from .multi import current_copy, multi_enabled

    if multi_enabled():
        return current_copy()
    return os.environ.get("MEDINTEL_UAT_COPY", "").strip().upper()


def active_database_name() -> str:
    """Nama/path database yang sedang dipakai (salinan aktif di mode multi)."""
    from django.conf import settings

    from .multi import current_db_path, multi_enabled

    if multi_enabled():
        return current_db_path()
    return str(settings.DATABASES["default"].get("NAME") or "")
