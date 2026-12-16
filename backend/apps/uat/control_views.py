"""Halaman admin UAT online (/kontrol/): daftar link salinan, reset, verify,
ekspor hasil peserta, arsip, dan unggah artikel_nyata.json.

Tidak memakai akun Django (akun ada di dalam tiap salinan). Masuk dengan
password dari variabel MEDINTEL_UAT_ADMIN_PASSWORD; tanpa variabel itu
halaman ini nonaktif.
"""
from __future__ import annotations

import hmac
import os
import re
import time

from django.core import signing
from django.http import FileResponse, Http404, HttpResponse, HttpResponseRedirect
from django.middleware.csrf import get_token
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import copies as ops
from . import jobs, multi

COOKIE = "uat_kontrol"
SALT = "apps.uat.kontrol"
MAX_AGE = 12 * 3600
ARCHIVE_RE = re.compile(r"^(P\d{1,2}|AHLI)-\d{8}-\d{6}$")
MAX_UPLOAD = 20 * 1024 * 1024


def _admin_password() -> str:
    return os.environ.get("MEDINTEL_UAT_ADMIN_PASSWORD", "")


def _signed_in(request) -> bool:
    try:
        return signing.loads(request.COOKIES.get(COOKIE, ""), salt=SALT, max_age=MAX_AGE) == "ok"
    except signing.BadSignature:
        return False


def _page(request, template, context=None, status=200):
    context = dict(context or {})
    context.setdefault("csrf_token_value", get_token(request))
    context.setdefault("now", timezone.localtime())
    response = HttpResponse(render_to_string(template, context), status=status)
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex"
    return response


def _guard(view):
    def wrapped(request, *args, **kwargs):
        if not _admin_password():
            return _page(request, "uat/kontrol_masuk.html", {"disabled": True}, status=403)
        if not _signed_in(request):
            return HttpResponseRedirect(reverse("kontrol-masuk"))
        return view(request, *args, **kwargs)

    wrapped.__name__ = view.__name__
    return wrapped


def _back(message="", error=""):
    url = reverse("kontrol")
    if message or error:
        from urllib.parse import urlencode

        url += "?" + urlencode({k: v for k, v in (("pesan", message), ("galat", error)) if v})
    return HttpResponseRedirect(url)


def landing(request):
    return _page(request, "uat/landing.html")


def uat_status(request):
    """Bukti publik bahwa service ini mode UAT multi-salinan (tanpa rahasia).

    Service produksi tidak punya alamat ini (404 / diarahkan ke login).
    """
    from django.http import JsonResponse

    return JsonResponse({
        "mode": "uat-multi-salinan",
        "salinan_peserta": len(multi.participant_copies()),
        "salinan_siap": sum(1 for c in multi.all_copies() if multi.db_path(c).exists()),
        "database": "sqlite per salinan",
        "worker_koleksi": False,
    })


def not_found(request, exception=None):
    return _page(request, "uat/landing.html", {"not_found": True}, status=404)


def server_error(request):
    return HttpResponse("Terjadi galat di server.", status=500, content_type="text/plain; charset=utf-8")


def login_view(request):
    if not _admin_password():
        return _page(request, "uat/kontrol_masuk.html", {"disabled": True}, status=403)
    error = ""
    if request.method == "POST":
        given = request.POST.get("password", "")
        if hmac.compare_digest(given.encode(), _admin_password().encode()):
            response = HttpResponseRedirect(reverse("kontrol"))
            response.set_cookie(
                COOKIE, signing.dumps("ok", salt=SALT), max_age=MAX_AGE, httponly=True,
                secure=request.is_secure(), samesite="Lax",
            )
            return response
        time.sleep(1)  # perlambat tebakan password
        error = "Password salah."
    return _page(request, "uat/kontrol_masuk.html", {"error": error})


def logout_view(request):
    response = HttpResponseRedirect(reverse("kontrol-masuk"))
    response.delete_cookie(COOKIE)
    return response


@_guard
def dashboard(request):
    rows = ops.copy_rows()
    base = request.build_absolute_uri("/").rstrip("/")
    for row in rows:
        row["url"] = base + row["prefix"]
    prints = {r["fingerprint"] for r in rows if r["fingerprint"] and r["copy"] != multi.AHLI}
    job = jobs.current_job()
    return _page(request, "uat/kontrol.html", {
        "rows": rows,
        "participants": len(multi.participant_copies()),
        "fingerprints_same": len(prints) <= 1,
        "missing": [r["copy"] for r in rows if not r["ada"] and r["copy"] != multi.AHLI],
        "real": ops.real_file_status(),
        "job": job,
        "job_log": jobs.log_text(job, 4000) if job else "",
        "archives": ops.archives()[:200],
        "message": request.GET.get("pesan", ""),
        "error": request.GET.get("galat", ""),
        "today": timezone.localdate().isoformat(),
        "account_password": os.environ.get("MEDINTEL_UAT_PASSWORD") or "Episteme-UAT-2026",
    })


@_guard
@require_POST
def action(request):
    kind = request.POST.get("aksi", "")
    target = request.POST.get("salinan", "").strip().upper()
    anchor = request.POST.get("anchor_date", "").strip() or timezone.localdate().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", anchor):
        return _back(error="Tanggal D0 harus YYYY-MM-DD.")
    if target == "BARU":
        if kind != "reset":
            return _back(error="Aksi tidak dikenal.")
        selector = ["--yang-belum-ada"]
    elif target == "SEMUA":
        if kind == "reset" and request.POST.get("konfirmasi", "").strip().upper() != "RESET":
            return _back(error="Ketik RESET untuk menyetel ulang semua salinan peserta.")
        selector = ["--semua"]
    else:
        try:
            target = multi.normalize_copy(target)
        except ValueError as exc:
            return _back(error=str(exc))
        if kind == "reset" and target == multi.AHLI and request.POST.get("konfirmasi", "").strip().upper() != "AHLI":
            return _back(error="Ketik AHLI untuk menyetel ulang salinan validasi ahli.")
        selector = ["--salinan", target]
    if kind == "reset":
        if not ops.real_file_status().get("valid"):
            return _back(error="Unggah artikel_nyata.json yang lengkap dulu.")
        args = ["reset", *selector, "--anchor-date", anchor]
    elif kind == "verify":
        args = ["verify", *selector]
    else:
        return _back(error="Aksi tidak dikenal.")
    try:
        jobs.start_job(f"{kind} {target.lower()}", args)
    except RuntimeError as exc:
        return _back(error=str(exc))
    return _back(message=f"Tugas {kind} {target} dimulai. Muat ulang halaman untuk melihat kemajuannya.")


@_guard
@require_POST
def delete_archive(request):
    """Hapus arsip uji coba (tidak bisa dibatalkan; ada konfirmasi di halaman)."""
    names = request.POST.getlist("arsip")
    if request.POST.get("semua") == "1":
        if request.POST.get("konfirmasi", "").strip().upper() != "HAPUS":
            return _back(error="Ketik HAPUS untuk menghapus semua arsip.")
        names = [item["name"] for item in ops.archives()]
    names = [n for n in names if ARCHIVE_RE.match(n)]
    if not names:
        return _back(error="Tidak ada arsip yang dipilih.")
    deleted = sum(1 for name in names if ops.delete_archive(name))
    return _back(message=f"{deleted} arsip dihapus.")


@_guard
@require_POST
def upload_real(request):
    upload = request.FILES.get("berkas")
    if not upload:
        return _back(error="Pilih berkas artikel_nyata.json.")
    if upload.size > MAX_UPLOAD:
        return _back(error="Berkas terlalu besar.")
    try:
        status = ops.save_real_file(upload.read())
    except ValueError as exc:
        return _back(error=str(exc))
    return _back(message=f"artikel_nyata.json tersimpan ({status['artikel']} artikel, sha256 {status['sha256'][:16]}).")


@_guard
def export(request, copy):
    try:
        copy = multi.normalize_copy(copy)
    except ValueError:
        raise Http404
    if not multi.db_path(copy).exists():
        raise Http404
    fmt = "csv" if request.GET.get("format") == "csv" else "xlsx"
    data = ops.export_bytes(copy, fmt)
    name = f"hasil_{copy}_{timezone.localtime():%Y%m%d-%H%M}.{'zip' if fmt == 'csv' else 'xlsx'}"
    content_type = "application/zip" if fmt == "csv" else (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response = HttpResponse(data, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    response["Cache-Control"] = "no-store"
    return response


@_guard
def archive_file(request, folder, filename):
    if not ARCHIVE_RE.match(folder):
        raise Http404
    directory = multi.archive_dir() / folder
    if not directory.is_dir() or filename not in {p.name for p in directory.iterdir() if p.is_file()}:
        raise Http404
    return FileResponse(open(directory / filename, "rb"), as_attachment=True, filename=filename)


@_guard
def job_log(request):
    job = jobs.current_job()
    return HttpResponse(jobs.log_text(job) or "(belum ada tugas)", content_type="text/plain; charset=utf-8")
