"""Log kunjungan halaman peserta UAT (hanya mode multi-salinan).

UAT berjalan tanpa observer, jadi tugas yang hanya membuka/membaca (UAT 01,
02, 05) dibuktikan dari log ini: halaman yang dibuka, klik tautan (termasuk
"Buka artikel sumber"), bagian yang dibuka (mis. Riwayat Sinyal), tab, dan
filter/pencarian.

Yang dicatat sengaja terbatas: tidak ada isi formulir atau ketikan, kecuali
kata kunci pencarian. Nilai filter hanya disimpan bila berbentuk pilihan
pendek (kode, status, tanggal), bukan teks bebas.

Log disimpan per salinan di <data>/kunjungan_<salinan>.jsonl (di Volume),
diarsipkan bersama salinannya dan dikosongkan saat salinan direset. Di luar
mode multi-salinan (produksi, laptop) tidak ada yang dicatat.
"""
from __future__ import annotations

import contextvars
import fcntl
import json
import re
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from django.utils import timezone

from . import multi

SEARCH_KEYS = {"q", "search", "cari", "keyword", "kata_kunci", "kata-kunci"}
SKIP_KEYS = {"csrfmiddlewaretoken", "page", "next"}
CHOICE_VALUE = re.compile(r"^[\w\-.:,/]{0,64}$")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
SIGNAL_CODE_RE = re.compile(r"\bSIG-\d{4}-\d{4}\b", re.I)
EVENT_KINDS = {"klik_tautan", "klik_tautan_luar", "buka_bagian", "tab", "filter", "cari"}

_suppressed: contextvars.ContextVar[bool] = contextvars.ContextVar("uat_visits_off", default=False)


@contextmanager
def suppress():
    """Jangan catat (mis. verify Instrumen F yang membuka halaman sendiri)."""
    token = _suppressed.set(True)
    try:
        yield
    finally:
        _suppressed.reset(token)


def active() -> bool:
    return multi.multi_enabled() and bool(multi.current_copy()) and not _suppressed.get()


def log_path(copy: str) -> Path:
    return multi.data_dir() / f"kunjungan_{copy.lower()}.jsonl"


def clean_params(params) -> dict:
    """Kata kunci pencarian utuh; filter hanya bila nilainya berbentuk pilihan."""
    cleaned = {}
    for key in params:
        if key in SKIP_KEYS:
            continue
        values = params.getlist(key) if hasattr(params, "getlist") else [params[key]]
        value = ",".join(str(v) for v in values if str(v) != "")
        if not value:
            continue
        if key.lower() in SEARCH_KEYS:
            cleaned[key] = value[:100]
        elif CHOICE_VALUE.match(value):
            cleaned[key] = value
        else:
            cleaned[key] = "(teks)"
    return cleaned


def find_refs(*texts) -> list[str]:
    refs = []
    for text in texts:
        for match in UUID_RE.findall(str(text or "")) + SIGNAL_CODE_RE.findall(str(text or "")):
            match = match.lower() if UUID_RE.fullmatch(match) else match.upper()
            if match not in refs:
                refs.append(match)
    return refs


PAGE_CATEGORIES = {
    "dashboard:overview": "Dashboard",
    "dashboard:executive-dashboard": "Dashboard",
    "dashboard:national-risk-dashboard": "Dashboard",
    "dashboard:recommendation-regional-dashboard": "Dashboard",
    "dashboard:spread-map": "Peta",
    "dashboard:threat-map": "Peta",
    "dashboard:signal-workspace": "Sinyal",
    "dashboard:article-validation": "Validasi artikel",
    "dashboard:article-list": "Daftar artikel",
    "dashboard:article-extraction-detail": "Artikel sumber",
    "dashboard:fact-period-review": "Artikel sumber",
    "dashboard:threat-assessment": "Assessment ancaman",
    "dashboard:early-warning": "Peringatan dini",
    "dashboard:intelligence-recommendation": "Rekomendasi",
    "dashboard:report-archive": "Laporan",
    "dashboard:report-document-list": "Laporan",
    "dashboard:periodic-summary": "Laporan",
}


def category(view_name: str, params: dict, label: str = "") -> str:
    values = " ".join(str(v) for v in params.values()).lower()
    if "history" in values or "riwayat" in label.lower():
        return "Riwayat"
    if "artikel sumber" in label.lower():
        return "Artikel sumber"
    return PAGE_CATEGORIES.get(view_name or "", "Lainnya")


def record(event: dict) -> None:
    if not active():
        return
    copy = multi.current_copy()
    entry = {"t": timezone.now().isoformat(), "salinan": copy, **event}
    path = log_path(copy)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(entry, ensure_ascii=False) + "\n"
    with open(path, "a", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            handle.write(line)
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def read(copy: str) -> list[dict]:
    path = log_path(copy)
    if not copy or not path.exists():
        return []
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
            event["t"] = datetime.fromisoformat(event["t"])
        except (ValueError, KeyError):
            continue
        events.append(event)
    return events


def page_event(request) -> dict:
    match = getattr(request, "resolver_match", None)
    view_name = match.view_name if match else ""
    params = clean_params(request.GET)
    kwargs = match.kwargs if match else {}
    return {
        "jenis": "halaman",
        "akun": request.user.get_username(),
        "halaman": view_name,
        "path": request.path_info,
        "param": params,
        "kategori": category(view_name, params),
        "ref": find_refs(*kwargs.values(), *params.values()),
    }


def client_event(request) -> dict | None:
    """Kejadian dari browser (sendBeacon). Semua isian dipotong pendek."""
    from django.http import QueryDict
    from django.urls import Resolver404, resolve

    kind = request.POST.get("jenis", "")
    if kind not in EVENT_KINDS:
        return None
    page = request.POST.get("halaman", "")[:300]
    prefix = request.META.get("SCRIPT_NAME", "").rstrip("/")
    route, _, query = page.partition("?")
    if prefix and route.startswith(prefix + "/"):
        route = route[len(prefix):]
    try:
        view_name = resolve(route).view_name
    except Resolver404:
        view_name = ""
    params = clean_params(QueryDict(query))
    label = " ".join(request.POST.get("label", "").split())[:120]
    href = request.POST.get("href", "")[:300]
    event = {
        "jenis": kind,
        "akun": request.user.get_username(),
        "halaman": view_name,
        "path": route,
        "param": params,
        "label": label,
        "href": href,
        "kategori": category(view_name, params, label),
        "ref": find_refs(route, *params.values()),
    }
    if kind.startswith("klik_tautan"):
        # Kasus diambil dari tujuan tautan; halaman asal hanya cadangan.
        event["ref_halaman"] = event["ref"]
        event["ref"] = find_refs(href, label)
    if kind in {"filter", "cari"}:
        name = request.POST.get("nama", "")[:60]
        value = request.POST.get("nilai", "")[:100]
        if kind == "cari":
            event["param"] = {**params, name or "cari": value}
        else:
            event["param"] = {**params, name or "filter": value if len(value) <= 64 else "(teks)"}
    return event
