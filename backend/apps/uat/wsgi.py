"""Pembungkus WSGI mode multi-salinan.

Dua cara memilih salinan:

* Alamat biasa (utama): peserta membuka /login/ seperti aplikasi biasa. Nama
  akun menentukan salinannya (peserta_p7 -> P7, akun lain -> AHLI), lalu
  pilihan itu disimpan di cookie bertanda tangan ``uat_salinan``. Logout
  menghapus cookie itu.
* Awalan URL (cadangan): /p3/... -> salinan P3. Halaman login /p3/login/
  diarahkan ke /login/, jadi akun tetap yang menentukan salinan.

Pada cara kedua, awalan dipindah ke SCRIPT_NAME sehingga Django otomatis menambahkannya pada
reverse(), {% url %}, redirect login, dan halaman admin. Salinan aktif
disimpan di contextvar selama request diproses dan isi respons dialirkan.
"""
from __future__ import annotations

import contextvars
import html
import io
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, quote

from . import multi


class _ContextIterable:
    """Iterasi dan close() respons tetap di konteks salinannya."""

    def __init__(self, result, context):
        self._result = result
        self._context = context
        self._iterator = None

    def __iter__(self):
        self._iterator = self._context.run(iter, self._result)
        return self

    def __next__(self):
        return self._context.run(next, self._iterator)

    def close(self):
        close = getattr(self._result, "close", None)
        if close is not None:
            self._context.run(close)


def _simple(start_response, status, body, headers=()):
    data = body.encode("utf-8")
    start_response(
        status,
        [("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(data))),
         ("Cache-Control", "no-store"), *headers],
    )
    return [data]


NOT_READY = """<!doctype html><html lang="id"><meta charset="utf-8">
<title>Salinan belum siap</title><body style="font-family:sans-serif;max-width:40rem;margin:4rem auto">
<h1>Salinan {copy} belum disiapkan</h1>
<p>Peneliti belum menyiapkan atau sedang menyetel ulang salinan ini.
Coba lagi beberapa menit lagi, atau hubungi peneliti.</p></body></html>"""


COPY_COOKIE = "uat_salinan"
COPY_SALT = "apps.uat.salinan"
LOGIN_PATH = "/login/"
LOGOUT_PATH = "/logout/"
# Tidak pernah masuk salinan: halaman kontrol, bukti mode, file statis.
NO_COPY_PREFIXES = ("/kontrol/", "/status-uat/", "/static/", "/favicon.ico", "/robots.txt")
MAX_LOGIN_BODY = 64 * 1024


def _sign(copy: str) -> str:
    from django.core import signing

    return signing.dumps(copy, salt=COPY_SALT)


def _cookie_copy(environ) -> str:
    from django.core import signing

    raw = environ.get("HTTP_COOKIE", "")
    if not raw:
        return ""
    try:
        morsel = SimpleCookie(raw).get(COPY_COOKIE)
    except Exception:  # noqa: BLE001 - cookie rusak = tidak ada
        return ""
    if morsel is None:
        return ""
    try:
        copy = signing.loads(morsel.value, salt=COPY_SALT)
    except signing.BadSignature:
        return ""
    return copy if copy in multi.all_copies() else ""


def _copy_cookie_header(environ, copy: str) -> tuple[str, str]:
    secure = "; Secure" if environ.get("wsgi.url_scheme") == "https" else ""
    if copy:
        value = f"{COPY_COOKIE}={_sign(copy)}; Path=/; HttpOnly; SameSite=Lax{secure}"
    else:
        value = (f"{COPY_COOKIE}=; Path=/; Max-Age=0; "
                 f"Expires=Thu, 01 Jan 1970 00:00:00 GMT; HttpOnly; SameSite=Lax{secure}")
    return ("Set-Cookie", value)


def _login_username(environ) -> tuple[str, dict]:
    """Baca nama akun dari POST /login/ lalu kembalikan body untuk Django."""
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        length = 0
    if length <= 0 or length > MAX_LOGIN_BODY:
        return "", environ
    body = environ["wsgi.input"].read(length)
    environ = dict(environ)
    environ["wsgi.input"] = io.BytesIO(body)
    environ["CONTENT_LENGTH"] = str(len(body))
    if "application/x-www-form-urlencoded" not in environ.get("CONTENT_TYPE", ""):
        return "", environ
    values = parse_qs(body.decode("utf-8", "replace")).get("username") or [""]
    return values[0], environ


def _run_in_copy(application, environ, start_response, copy):
    context = contextvars.copy_context()

    def call():
        multi.set_current_copy(copy)
        return application(environ, start_response)

    result = context.run(call)
    return _ContextIterable(result, context)


def _first_ready_copy() -> str:
    for copy in multi.all_copies():
        if multi.db_path(copy).exists():
            return copy
    return ""


def _by_login(application, environ, start_response, path):
    """Alamat biasa: salinan dari nama akun saat login, sesudahnya dari cookie."""
    method = environ.get("REQUEST_METHOD", "GET").upper()
    cookie_header = None
    if path == LOGIN_PATH and method == "POST":
        username, environ = _login_username(environ)
        copy = multi.copy_for_username(username)
        login_post = True
    else:
        copy = _cookie_copy(environ)
        login_post = False
        if not copy and path == LOGIN_PATH:
            # Halaman login belum tahu akunnya; tampilkan dari salinan mana pun.
            copy = _first_ready_copy()
            if not copy:
                return _simple(start_response, "503 Service Unavailable",
                               NOT_READY.format(copy="UAT"))
            cookie_header = _copy_cookie_header(environ, "")
        elif not copy:
            if path == "/" or method != "GET":
                location = LOGIN_PATH
            else:
                query = environ.get("QUERY_STRING", "")
                location = LOGIN_PATH + "?next=" + quote(path + (f"?{query}" if query else ""), safe="")
            prefix = environ.get("SCRIPT_NAME", "").rstrip("/")
            return _simple(start_response, "302 Found", "",
                           [("Location", prefix + location)])
    if not multi.db_path(copy).exists():
        return _simple(start_response, "503 Service Unavailable",
                       NOT_READY.format(copy=html.escape(copy)))
    if path == LOGOUT_PATH:
        cookie_header = _copy_cookie_header(environ, "")

    def respond(status, headers, exc_info=None):
        headers = list(headers)
        if login_post and status.startswith("302"):
            headers.append(_copy_cookie_header(environ, copy))
        elif cookie_header:
            headers.append(cookie_header)
        if exc_info is not None:
            return start_response(status, headers, exc_info)
        return start_response(status, headers)

    return _run_in_copy(application, environ, respond, copy)


def wrap(application):
    def handler(environ, start_response):
        path = environ.get("PATH_INFO", "") or "/"
        found = multi.split_path(path)
        if not found:
            if path.startswith(NO_COPY_PREFIXES) or path.rstrip("/") in ("/kontrol", "/status-uat"):
                return application(environ, start_response)
            return _by_login(application, environ, start_response, path)
        copy, rest = found
        if rest in (LOGIN_PATH, LOGIN_PATH.rstrip("/")):
            # Login selalu lewat alamat biasa: akun yang menentukan salinan,
            # bukan awalan /pN/ (tautan lama di paket peserta tetap berfungsi).
            environ = dict(environ)
            environ["PATH_INFO"] = LOGIN_PATH
            if environ.get("REQUEST_METHOD", "GET").upper() == "POST":
                return _by_login(application, environ, start_response, LOGIN_PATH)
            query = environ.get("QUERY_STRING", "")
            location = environ.get("SCRIPT_NAME", "").rstrip("/") + LOGIN_PATH
            return _simple(start_response, "302 Found", "",
                           [("Location", location + (f"?{query}" if query else ""))])
        prefix = environ.get("SCRIPT_NAME", "").rstrip("/") + multi.url_prefix(copy)
        if not rest:
            query = environ.get("QUERY_STRING", "")
            location = quote(prefix) + "/" + (f"?{query}" if query else "")
            return _simple(start_response, "301 Moved Permanently", "", [("Location", location)])
        if not multi.db_path(copy).exists():
            return _simple(
                start_response, "503 Service Unavailable", NOT_READY.format(copy=html.escape(copy))
            )
        environ = dict(environ)
        environ["SCRIPT_NAME"] = prefix
        environ["PATH_INFO"] = rest
        return _run_in_copy(application, environ, start_response, copy)

    return handler
