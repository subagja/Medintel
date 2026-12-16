"""Operasi per salinan untuk mode multi-salinan: reset, arsip, verify, ekspor."""
from __future__ import annotations

import hashlib
import io
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.utils import timezone

from . import filelock, multi


@contextmanager
def copy_lock(copy: str):
    """Cegah dua reset bersamaan pada salinan yang sama."""
    path = multi.data_dir() / f".lock_{copy.lower()}"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as handle:
        try:
            filelock.lock(handle, blocking=False)
        except BlockingIOError as exc:
            raise RuntimeError(f"Salinan {copy} sedang diproses perintah lain.") from exc
        try:
            yield
        finally:
            filelock.unlock(handle)


def stamp() -> str:
    return timezone.localtime().strftime("%Y%m%d-%H%M%S")


def export_bytes(copy: str, fmt: str = "xlsx") -> bytes:
    from .export import export_copy

    with multi.use_copy(copy):
        return export_copy(copy, fmt)


def has_participant_activity(copy: str) -> bool:
    """Ada kunjungan atau tindakan peserta sejak reset terakhir?"""
    from datetime import datetime

    from .export import PARTICIPANT, action_rows
    from .visits import log_path

    log = log_path(copy)
    if log.exists() and log.stat().st_size > 0:
        return True
    meta = multi.read_meta(copy)
    if not meta.get("reset_at"):
        return True  # tidak tahu kapan direset: anggap ada isi, tetap arsipkan
    reset_at = datetime.fromisoformat(meta["reset_at"])
    with multi.use_copy(copy):
        return any(row[1] == PARTICIPANT for row in action_rows(reset_at))


def archive(copy: str) -> str:
    """Simpan file SQLite + Excel hasil salinan ini sebelum direset.

    Salinan yang belum dipakai peserta sejak reset terakhir tidak diarsipkan:
    isinya sama dengan data awal, jadi arsipnya hanya menumpuk.
    """
    source = multi.db_path(copy)
    if not source.exists():
        return ""
    try:
        if not has_participant_activity(copy):
            return ""
    except Exception:  # noqa: BLE001 - ragu: tetap arsipkan
        pass
    target = multi.archive_dir() / f"{copy}-{stamp()}"
    target.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(source)) as src, sqlite3.connect(str(target / source.name)) as dst:
        src.backup(dst)
    from .visits import log_path

    for extra in (multi.meta_path(copy), log_path(copy)):
        if extra.exists():
            (target / extra.name).write_bytes(extra.read_bytes())
    try:
        (target / f"hasil_{copy}.xlsx").write_bytes(export_bytes(copy, "xlsx"))
    except Exception as exc:  # noqa: BLE001 - file SQLite tetap tersimpan
        (target / "ekspor_gagal.txt").write_text(f"{exc.__class__.__name__}: {exc}\n", encoding="utf-8")
    return target.name


def verify(copy: str) -> dict:
    from .scenarios import dataset_fingerprint, run_checks

    from .visits import suppress

    # Verify membuka halaman sungguhan: jangan dicatat sebagai kunjungan peserta.
    with multi.use_copy(copy), suppress():
        results = run_checks()
        fingerprint, count = dataset_fingerprint()
    failed = [f"{item.group}: {item.text} -> {observed}" for item, ok, observed in results if ok is False]
    summary = {
        "checked_at": timezone.now().isoformat(),
        "lolos": sum(1 for _, ok, _ in results if ok),
        "gagal": len(failed),
        "manual": sum(1 for _, ok, _ in results if ok is None),
        "gagal_rincian": failed,
    }
    multi.write_meta(copy, verify=summary, fingerprint=fingerprint, fingerprint_rows=count)
    return {"copy": copy, "fingerprint": fingerprint, **summary}


def reset_one(copy: str, anchor: date, password: str | None = None, stdout=None) -> dict:
    """Arsipkan, bangun ulang di file sementara, tukar, lalu verify."""
    final = multi.db_path(copy)
    temp = final.with_name(f"uat_{copy.lower()}.baru.sqlite3")
    final.parent.mkdir(parents=True, exist_ok=True)
    with copy_lock(copy):
        archived = archive(copy)
        options = {"yes": True, "anchor_date": anchor.isoformat(), "stdout": stdout or io.StringIO()}
        if password:
            options["password"] = password
        with multi.use_copy(copy, db_file=temp):
            call_command("uat_reset", **options)
        for suffix in ("-journal", "-wal", "-shm"):
            Path(f"{final}{suffix}").unlink(missing_ok=True)
        os.replace(temp, final)
        from .visits import log_path

        log_path(copy).unlink(missing_ok=True)  # sudah diarsipkan di atas
        multi.write_meta(
            copy,
            reset_at=timezone.now().isoformat(),
            anchor=anchor.isoformat(),
            archived=archived,
            verify={},
        )
    result = verify(copy)
    result["archived"] = archived
    return result


def reset_many(copies, anchor: date, parallel: int = 3, write=print) -> list[dict]:
    """Reset beberapa salinan, masing-masing di proses terpisah (paralel)."""
    manage = str(Path(settings.BASE_DIR) / "manage.py")
    pending = list(copies)
    running: list[tuple[str, subprocess.Popen]] = []
    results = []
    while pending or running:
        while pending and len(running) < max(1, parallel):
            copy = pending.pop(0)
            write(f"... mulai reset {copy}")
            process = subprocess.Popen(
                [sys.executable, manage, "uat_multi", "reset-satu", "--salinan", copy,
                 "--anchor-date", anchor.isoformat()],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            running.append((copy, process))
        copy, process = running.pop(0)
        output, _ = process.communicate()
        line = next((ln for ln in reversed(output.splitlines()) if ln.startswith("{")), "")
        if process.returncode == 0 and line:
            result = json.loads(line)
        else:
            tail = " | ".join(output.strip().splitlines()[-3:])
            result = {"copy": copy, "error": tail or f"kode keluar {process.returncode}"}
        results.append(result)
        write(summary_line(result))
    order = {copy: index for index, copy in enumerate(copies)}
    return sorted(results, key=lambda r: order.get(r["copy"], 999))


def summary_line(result: dict) -> str:
    if result.get("error"):
        return f"{result['copy']:<5} GAGAL RESET  {result['error']}"
    status = "LOLOS" if not result.get("gagal") else f"GAGAL {result['gagal']} butir"
    return (
        f"{result['copy']:<5} {status:<14} lolos {result.get('lolos', 0)}, manual "
        f"{result.get('manual', 0)}, sidik {result.get('fingerprint', '-')}"
    )


def fingerprint_report(results) -> str:
    prints = {r.get("fingerprint") for r in results if r.get("fingerprint") and r["copy"] != multi.AHLI}
    if not prints:
        return "Sidik data: tidak ada salinan peserta yang diperiksa."
    if len(prints) == 1:
        return f"Sidik data salinan peserta sama semua: {prints.pop()}"
    return (
        "Sidik data salinan peserta BERBEDA: " + ", ".join(sorted(prints))
        + " (wajar bila peserta sudah bekerja; setelah reset harus sama)."
    )


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def real_file_status() -> dict:
    from .corpus import real_file_path, real_specs

    path = real_file_path()
    if not path.exists():
        return {"ada": False, "path": str(path)}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        articles = data.get("articles", {})
        missing = [s["key"] for s in real_specs() if not (articles.get(s["db_id"]) or {}).get("content")]
    except ValueError:
        return {"ada": True, "path": str(path), "valid": False, "error": "bukan JSON"}
    return {
        "ada": True, "path": str(path), "valid": not missing, "kurang": missing,
        "artikel": len(articles), "sha256": file_sha256(path),
        "sementara": list(data.get("sementara") or []),
    }


def validate_real_payload(raw: bytes) -> dict:
    """Periksa isi artikel_nyata.json yang diunggah sebelum disimpan."""
    from .corpus import real_specs

    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError("Berkas bukan JSON UTF-8 yang sah.") from exc
    articles = data.get("articles") if isinstance(data, dict) else None
    if not isinstance(articles, dict):
        raise ValueError("Berkas tidak memuat bagian 'articles' (hasil uat_export_real).")
    missing = [s["key"] for s in real_specs() if not (articles.get(s["db_id"]) or {}).get("content")]
    if missing:
        raise ValueError("Artikel kasus berikut tidak ada atau kosong: " + ", ".join(missing))
    return data


def save_real_file(raw: bytes) -> dict:
    validate_real_payload(raw)
    target = multi.real_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".tmp")
    temp.write_bytes(raw)
    os.chmod(temp, 0o600)
    os.replace(temp, target)
    return real_file_status()


def copy_rows() -> list[dict]:
    rows = []
    for copy in multi.all_copies():
        path = multi.db_path(copy)
        meta = multi.read_meta(copy)
        rows.append({
            "copy": copy,
            "prefix": multi.url_prefix(copy) + "/",
            "ada": path.exists(),
            "ukuran_mb": round(path.stat().st_size / 1_048_576, 1) if path.exists() else 0,
            "reset_at": meta.get("reset_at", ""),
            "anchor": meta.get("anchor", ""),
            "verify": meta.get("verify") or {},
            "fingerprint": meta.get("fingerprint", ""),
            "akun": f"peserta_{copy.lower()}" if copy != multi.AHLI else "pakar_1, pakar_2, pakar_3",
        })
    return rows


def archives() -> list[dict]:
    root = multi.archive_dir()
    if not root.exists():
        return []
    items = []
    for folder in (p for p in root.iterdir() if p.is_dir()):
        copy, _, stamp_text = folder.name.partition("-")
        items.append({
            "name": folder.name, "copy": copy, "stamp": stamp_text,
            "files": sorted(f.name for f in folder.iterdir() if f.is_file()),
        })
    # Terbaru dulu; dalam waktu yang sama urut P1, P2, ..., P50, AHLI.
    def order(item):
        copy = item["copy"]
        number = int(copy[1:]) if copy[1:].isdigit() else 999
        return (item["stamp"], -number)

    return sorted(items, key=order, reverse=True)


def delete_archive(name: str) -> bool:
    import shutil

    folder = multi.archive_dir() / name
    if folder.parent != multi.archive_dir() or not folder.is_dir():
        return False
    shutil.rmtree(folder)
    return True
