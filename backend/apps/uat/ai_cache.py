"""Cache jawaban AI agar hasil UAT/validasi ahli konsisten.

Kunci cache = SHA-256 dari nama skema + prompt system + prompt user, jadi
model yang dipakai saat merekam tidak memengaruhi kunci. Isi prompt
dibentuk dari teks artikel, sehingga artikel yang sama selalu mendapat
jawaban yang sama.

Mode (MEDINTEL_AI_MODE):
- replay : pakai cache; bila tidak ada, gagal dengan pesan jelas (tanpa
           memanggil API).
- record : panggil Claude lalu simpan jawabannya ke cache.
- off    : AI dimatikan sepenuhnya.
- live   : perilaku normal (tidak menyentuh cache).
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path

from django.conf import settings
from django.utils import timezone

_LOCK = threading.Lock()


class AiDisabledError(RuntimeError):
    """AI tidak dipanggil karena mode UAT (off/replay tanpa cache)."""


def cache_path() -> Path:
    custom = os.environ.get("MEDINTEL_AI_CACHE_PATH", "").strip()
    if custom:
        return Path(custom)
    return Path(settings.BASE_DIR) / "uat" / "ai_cache.json"


def cache_key(*, schema_name: str, system: str, user: str) -> str:
    payload = json.dumps(
        {"schema": schema_name, "system": system, "user": user},
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _load() -> dict:
    path = cache_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "{}")
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def lookup(key: str):
    entry = _load().get(key)
    if isinstance(entry, dict) and isinstance(entry.get("output"), dict):
        return entry
    return None


def store(*, key: str, schema_name: str, model: str, output: dict) -> None:
    with _LOCK:
        data = _load()
        data[key] = {
            "schema": schema_name,
            "model": model,
            "recorded_at": timezone.now().isoformat(),
            "output": output,
        }
        path = cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        tmp.replace(path)


def cached_parse(*, mode, model, system, user, output_format, call_live):
    """Bungkus parse_structured sesuai mode AI."""
    schema_name = getattr(output_format, "__name__", "output")
    key = cache_key(schema_name=schema_name, system=system, user=user)
    if mode == "off":
        raise AiDisabledError(
            "AI dimatikan pada mode UAT (MEDINTEL_AI_MODE=off); "
            "lakukan langkah ini secara manual."
        )
    if mode == "replay":
        entry = lookup(key)
        if entry is None:
            raise AiDisabledError(
                "Mode UAT: jawaban AI untuk permintaan ini belum ada di "
                "cache, jadi AI tidak dipanggil. Lakukan langkah ini "
                "secara manual, atau rekam sekali dengan "
                "MEDINTEL_AI_MODE=record."
            )
        return output_format.model_validate(entry["output"])
    parsed = call_live()
    if mode == "record":
        store(
            key=key,
            schema_name=schema_name,
            model=model,
            output=parsed.model_dump(mode="json"),
        )
    return parsed
