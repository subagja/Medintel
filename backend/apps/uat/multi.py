"""Banyak salinan kerja UAT dalam satu service web (mis. Railway).

MEDINTEL_UAT_MULTI=1 menyalakan mode ini. Setiap salinan adalah satu file
SQLite di MEDINTEL_UAT_DATA_DIR (bawaan /data/uat, taruh di Railway Volume):

    /p1/ .. /pN/  -> uat_p1.sqlite3 .. uat_pN.sqlite3 (N = MEDINTEL_UAT_COPIES, bawaan 50)
    /ahli/        -> uat_ahli.sqlite3 (validasi ahli, tidak ikut reset massal)

Salinan dipilih dari awalan URL oleh pembungkus WSGI (apps/uat/wsgi.py), yang
menyimpan salinan aktif di contextvar. Database ``default`` memakai backend
apps.uat.sqlite_multi yang membuka file salinan itu, sehingga semua kode lama
(termasuk transaction.atomic() tanpa ``using``) otomatis bekerja di salinan
yang benar. Tanpa salinan aktif, backend menolak membuka database apa pun.
"""
from __future__ import annotations

import contextvars
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path

TRUE_VALUES = {"1", "true", "yes", "on"}
AHLI = "AHLI"
DEFAULT_COPIES = 50
MAX_COPIES = 99

_copy: contextvars.ContextVar[str] = contextvars.ContextVar("uat_copy", default="")
_db_file: contextvars.ContextVar[str] = contextvars.ContextVar("uat_db_file", default="")

_PREFIX_RE = re.compile(r"^/(p\d{1,2}|ahli)(/.*)?$", re.IGNORECASE)


def multi_enabled() -> bool:
    return os.environ.get("MEDINTEL_UAT_MULTI", "").strip().lower() in TRUE_VALUES


def data_dir() -> Path:
    return Path(os.environ.get("MEDINTEL_UAT_DATA_DIR") or "/data/uat")


def participant_count() -> int:
    try:
        value = int(os.environ.get("MEDINTEL_UAT_COPIES") or DEFAULT_COPIES)
    except ValueError:
        value = DEFAULT_COPIES
    return max(1, min(value, MAX_COPIES))


def participant_copies() -> list[str]:
    return [f"P{n}" for n in range(1, participant_count() + 1)]


def all_copies() -> list[str]:
    return participant_copies() + [AHLI]


def normalize_copy(value: str) -> str:
    copy = (value or "").strip().upper()
    if copy not in all_copies():
        raise ValueError(
            f"Salinan '{value}' tidak dikenal. Pilihan: P1..P{participant_count()} atau AHLI."
        )
    return copy


def url_prefix(copy: str) -> str:
    return "/" + copy.lower()


def split_path(path_info: str):
    """'/p3/validasi/' -> ('P3', '/validasi/'); bukan salinan -> None."""
    match = _PREFIX_RE.match(path_info or "")
    if not match:
        return None
    copy = match.group(1).upper()
    if copy not in all_copies():
        return None
    return copy, match.group(2) or ""


_PESERTA_RE = re.compile(r"^peserta_p(\d{1,2})$", re.IGNORECASE)


def copy_for_username(username: str) -> str:
    """Login di alamat biasa: peserta_p7 -> P7; akun lain (pakar_*, uat_*) -> AHLI."""
    match = _PESERTA_RE.match((username or "").strip())
    if match:
        copy = f"P{int(match.group(1))}"
        if copy in participant_copies():
            return copy
    return AHLI


def db_path(copy: str) -> Path:
    return data_dir() / f"uat_{copy.lower()}.sqlite3"


def meta_path(copy: str) -> Path:
    return data_dir() / f"uat_{copy.lower()}.meta.json"


def archive_dir() -> Path:
    return data_dir() / "arsip"


def real_file() -> Path:
    return data_dir() / "artikel_nyata.json"


def current_copy() -> str:
    return _copy.get()


def current_db_path() -> str:
    override = _db_file.get()
    if override:
        return override
    copy = _copy.get()
    return str(db_path(copy)) if copy else ""


def set_current_copy(copy: str):
    """Untuk pembungkus WSGI (di dalam contextvars.Context sendiri)."""
    return _copy.set(copy)


def _close_default():
    from django.db import connections

    connections["default"].close()


@contextmanager
def use_copy(copy: str, db_file: str | os.PathLike | None = None):
    """Jalankan kode (perintah manajemen, ekspor, verify) di satu salinan.

    ``db_file`` dipakai saat reset: salinan baru dibangun di file sementara
    lalu ditukar sekaligus, supaya peserta tidak melihat database setengah jadi.
    """
    _close_default()
    token_copy = _copy.set(copy)
    token_file = _db_file.set(str(db_file) if db_file else "")
    try:
        yield
    finally:
        _close_default()
        _db_file.reset(token_file)
        _copy.reset(token_copy)


def cache_key(key, key_prefix, version):
    """KEY_FUNCTION cache: pisahkan isi cache antarsalinan."""
    return f"{current_copy() or '-'}:{key_prefix}:{version}:{key}"


def read_meta(copy: str) -> dict:
    try:
        return json.loads(meta_path(copy).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def write_meta(copy: str, **values) -> dict:
    meta = read_meta(copy)
    meta.update(values)
    path = meta_path(copy)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    return meta
