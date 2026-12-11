"""Tugas latar halaman /kontrol/ (reset/verify lama), dijalankan sebagai proses
`manage.py uat_multi ...` terpisah dengan log di /data/uat/log/."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from . import multi


def _job_file() -> Path:
    return multi.data_dir() / "job.json"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (OSError, TypeError):
        return False
    try:
        status = Path(f"/proc/{pid}/status").read_text()
        return "\nState:\tZ" not in status
    except OSError:
        return True


def current_job() -> dict:
    try:
        job = json.loads(_job_file().read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    job["running"] = job.get("exit_code") is None and _alive(job.get("pid"))
    return job


def start_job(label: str, args: list[str]) -> dict:
    job = current_job()
    if job.get("running"):
        raise RuntimeError(f"Masih ada tugas berjalan: {job.get('label')}. Tunggu sampai selesai.")
    log_dir = multi.data_dir() / "log"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{timezone.localtime():%Y%m%d-%H%M%S}-{label.split()[0]}.log"
    manage = str(Path(settings.BASE_DIR) / "manage.py")
    handle = open(log_path, "w", encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, manage, "uat_multi", *args],
        stdout=handle, stderr=subprocess.STDOUT, cwd=str(settings.BASE_DIR),
        start_new_session=True,
    )
    handle.close()
    job = {
        "pid": process.pid, "label": label, "log": str(log_path),
        "started": timezone.now().isoformat(), "exit_code": None,
    }
    _write(job)

    def wait():
        code = process.wait()
        current = current_job()
        if current.get("pid") == process.pid:
            current.pop("running", None)
            current.update(exit_code=code, finished=timezone.now().isoformat())
            _write(current)

    threading.Thread(target=wait, daemon=True).start()
    return job


def _write(job: dict):
    path = _job_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps({k: v for k, v in job.items() if k != "running"}), encoding="utf-8")
    os.replace(temp, path)


def log_text(job: dict, limit: int = 20000) -> str:
    try:
        text = Path(job["log"]).read_text(encoding="utf-8", errors="replace")
    except (KeyError, OSError):
        return ""
    return text[-limit:]
