"""Pembungkus WSGI mode multi-salinan: /p3/... -> salinan P3.

Awalan dipindah ke SCRIPT_NAME sehingga Django otomatis menambahkannya pada
reverse(), {% url %}, redirect login, dan halaman admin. Salinan aktif
disimpan di contextvar selama request diproses dan isi respons dialirkan.
"""
from __future__ import annotations

import contextvars
import html
from urllib.parse import quote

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


def wrap(application):
    def handler(environ, start_response):
        path = environ.get("PATH_INFO", "") or "/"
        found = multi.split_path(path)
        if not found:
            # /static/, halaman depan, /kontrol/: tanpa salinan.
            return application(environ, start_response)
        copy, rest = found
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

        context = contextvars.copy_context()

        def call():
            multi.set_current_copy(copy)
            return application(environ, start_response)

        result = context.run(call)
        return _ContextIterable(result, context)

    return handler
