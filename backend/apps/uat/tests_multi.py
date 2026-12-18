"""Tes mode UAT multi-salinan (satu service, banyak salinan SQLite)."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase

from apps.uat import multi


def multi_env(data_dir, **extra):
    env = {
        "MEDINTEL_UAT_MULTI": "1",
        "MEDINTEL_UAT_DATA_DIR": str(data_dir),
        "MEDINTEL_UAT_COPIES": "3",
    }
    env.update(extra)
    return mock.patch.dict(os.environ, env)


class in_copy:
    """Set salinan aktif tanpa menutup koneksi global (untuk unit test)."""

    def __init__(self, copy, db_file=""):
        self.copy, self.db_file = copy, db_file

    def __enter__(self):
        self.tokens = (multi._copy.set(self.copy), multi._db_file.set(self.db_file))

    def __exit__(self, *exc):
        multi._db_file.reset(self.tokens[1])
        multi._copy.reset(self.tokens[0])


class CopySelectionTests(SimpleTestCase):
    def test_split_path(self):
        with multi_env("/tmp/uat-x"):
            self.assertEqual(multi.split_path("/p1/validasi/"), ("P1", "/validasi/"))
            self.assertEqual(multi.split_path("/P3/"), ("P3", "/"))
            self.assertEqual(multi.split_path("/ahli"), ("AHLI", ""))
            self.assertIsNone(multi.split_path("/p4/"))  # hanya P1..P3
            self.assertIsNone(multi.split_path("/p1x/"))
            self.assertIsNone(multi.split_path("/kontrol/"))
            self.assertIsNone(multi.split_path("/static/app.css"))
            self.assertEqual(multi.all_copies(), ["P1", "P2", "P3", "AHLI"])
            with self.assertRaises(ValueError):
                multi.normalize_copy("P9")
        with mock.patch.dict(os.environ, {"MEDINTEL_UAT_COPIES": ""}):
            self.assertEqual(multi.participant_copies()[-1], "P50")  # bawaan 50

    def test_uat_mode_follows_multi(self):
        from apps.uat.mode import uat_copy, uat_enabled

        with multi_env("/tmp/uat-x"), mock.patch.dict(os.environ, {"MEDINTEL_UAT_COPY": "P5"}):
            self.assertTrue(uat_enabled())
            self.assertEqual(uat_copy(), "")  # env laptop diabaikan di mode multi
            with in_copy("P2"):
                self.assertEqual(uat_copy(), "P2")

    def test_cache_keys_separate_copies(self):
        with in_copy("P1"):
            first = multi.cache_key("status", "", 1)
        with in_copy("P2"):
            second = multi.cache_key("status", "", 1)
        self.assertNotEqual(first, second)


class WsgiWrapperTests(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.seen = []

    inner_status = "200 OK"

    def inner(self, environ, start_response):
        self.seen.append((environ.get("SCRIPT_NAME"), environ.get("PATH_INFO"), multi.current_copy()))
        self.inner_body = environ["wsgi.input"].read()
        start_response(self.inner_status, [("Content-Type", "text/plain")])

        def body():  # dibaca belakangan: konteks salinan harus tetap ada
            yield multi.current_copy().encode() or b"-"

        return body()

    def call(self, path, *, method="GET", body=b"", cookie=""):
        import io
        from wsgiref.util import setup_testing_defaults

        from apps.uat.wsgi import wrap

        environ = {"PATH_INFO": path, "REQUEST_METHOD": method}
        if body:
            environ.update({
                "CONTENT_TYPE": "application/x-www-form-urlencoded",
                "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body),
            })
        if cookie:
            environ["HTTP_COOKIE"] = cookie
        setup_testing_defaults(environ)
        captured = {}

        def start_response(status, headers):
            captured["status"], captured["headers"] = status, dict(headers)
            captured["cookies"] = [v for k, v in headers if k == "Set-Cookie"]

        with multi_env(self.tmp.name):
            result = wrap(self.inner)(environ, start_response)
            body = b"".join(result)
            if hasattr(result, "close"):
                result.close()
        self._last_cookies = captured.get("cookies", [])
        return captured["status"], captured["headers"], body

    def test_routes_by_prefix(self):
        Path(self.tmp.name, "uat_p2.sqlite3").touch()
        status, _, body = self.call("/p2/validasi-artikel/")
        self.assertEqual(status, "200 OK")
        self.assertEqual(self.seen[-1], ("/p2", "/validasi-artikel/", "P2"))
        self.assertEqual(body, b"P2")
        self.assertEqual(multi.current_copy(), "")  # tidak bocor ke luar request

    def test_missing_copy_and_redirect(self):
        status, _, body = self.call("/p1/")
        self.assertTrue(status.startswith("503"))
        self.assertIn(b"P1", body)
        status, headers, _ = self.call("/p1")
        self.assertTrue(status.startswith("301"))
        self.assertEqual(headers["Location"], "/p1/")

    def test_non_copy_paths_have_no_copy(self):
        for path in ("/static/x.css", "/kontrol/", "/kontrol/masuk/", "/status-uat/"):
            self.call(path)
            self.assertEqual(self.seen[-1][2], "")

    def test_plain_address_without_login_goes_to_login(self):
        status, headers, _ = self.call("/")
        self.assertTrue(status.startswith("302"))
        self.assertEqual(headers["Location"], "/login/")
        status, headers, _ = self.call("/p9/")  # bukan salinan: diminta login dulu
        self.assertEqual(headers["Location"], "/login/?next=%2Fp9%2F")
        self.assertEqual(self.seen, [])

    def test_prefixed_login_uses_plain_login(self):
        for name in ("uat_p1.sqlite3", "uat_p2.sqlite3"):
            Path(self.tmp.name, name).touch()
        # Tautan lama /p2/login/ diarahkan ke alamat login biasa.
        status, headers, _ = self.call("/p2/login/")
        self.assertTrue(status.startswith("302"))
        self.assertEqual(headers["Location"], "/login/")
        # Form lama yang masih mengirim ke /p2/login/ diproses seperti /login/:
        # akun menentukan salinan dan cookie salinan dipasang.
        self.inner_status = "302 Found"
        self.call("/p2/login/", method="POST", body=b"username=peserta_p2&password=x")
        self.assertEqual(self.seen[-1][1:], ("/login/", "P2"))
        self.assertTrue(self._last_cookies[-1].startswith("uat_salinan="))

    def test_username_picks_copy_then_cookie_keeps_it(self):
        for name in ("uat_p1.sqlite3", "uat_p2.sqlite3", "uat_ahli.sqlite3"):
            Path(self.tmp.name, name).touch()
        # Halaman login sebelum tahu akunnya.
        status, _, _ = self.call("/login/")
        self.assertEqual(status, "200 OK")
        # Login gagal (200): tidak ada cookie salinan; body diteruskan utuh ke Django.
        body = b"csrfmiddlewaretoken=t&username=peserta_p2&password=salah"
        status, headers, _ = self.call("/login/", method="POST", body=body)
        self.assertEqual(self.seen[-1][1:], ("/login/", "P2"))
        self.assertEqual(self.inner_body, body)
        self.assertFalse(any(c.startswith("uat_salinan=") and "Max-Age=0" not in c
                             for c in self._last_cookies))
        # Login berhasil (302): cookie salinan P2.
        self.inner_status = "302 Found"
        _, _, _ = self.call("/login/", method="POST", body=b"username=peserta_p2&password=x")
        captured_cookie = self._last_cookies[-1]
        self.assertTrue(captured_cookie.startswith("uat_salinan="))
        value = captured_cookie.split(";")[0]
        self.inner_status = "200 OK"
        status, _, body = self.call("/dashboard/", cookie=value)
        self.assertEqual(self.seen[-1][1:], ("/dashboard/", "P2"))
        self.assertEqual(body, b"P2")
        # Akun pakar masuk salinan AHLI.
        self.call("/login/", method="POST", body=b"username=pakar_1&password=x")
        self.assertEqual(self.seen[-1][2], "AHLI")
        # Cookie dipalsukan: diminta login lagi.
        status, headers, _ = self.call("/dashboard/", cookie="uat_salinan=P1")
        self.assertTrue(status.startswith("302"))
        # Logout menghapus cookie salinan.
        self.call("/logout/", method="POST", cookie=value)
        self.assertIn("Max-Age=0", self._last_cookies[-1])

    def test_copy_for_username(self):
        with multi_env(self.tmp.name):
            self.assertEqual(multi.copy_for_username("peserta_p3"), "P3")
            self.assertEqual(multi.copy_for_username(" PESERTA_P1 "), "P1")
            self.assertEqual(multi.copy_for_username("peserta_p4"), "AHLI")  # di luar P1..P3
            self.assertEqual(multi.copy_for_username("pakar_2"), "AHLI")
            self.assertEqual(multi.copy_for_username("uat_analis"), "AHLI")


class SqliteBackendTests(SimpleTestCase):
    def setUp(self):
        from django.db.utils import ConnectionHandler

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # Alias di luar settings.DATABASES: tidak diblok SimpleTestCase.
        handler = ConnectionHandler({
            "default": {"ENGINE": "django.db.backends.dummy"},
            "uat_salinan": {
                "ENGINE": "apps.uat.sqlite_multi", "NAME": "belum",
                "OPTIONS": {"timeout": 5, "transaction_mode": "IMMEDIATE"},
            },
        })
        self.conn = handler["uat_salinan"]
        self.addCleanup(self.conn.close)

    def run_sql(self, sql):
        with self.conn.cursor() as cursor:
            cursor.execute(sql)
            return cursor.fetchall()

    def test_each_copy_opens_its_own_file(self):
        with multi_env(self.tmp.name):
            with in_copy("P1"):
                self.run_sql("CREATE TABLE t (x int)")
                self.run_sql("INSERT INTO t VALUES (1)")
            with in_copy("P2"):
                self.assertEqual(
                    self.run_sql("SELECT name FROM sqlite_master WHERE name='t'"), []
                )
            with in_copy("P1"):
                self.assertEqual(self.run_sql("SELECT count(*) FROM t"), [(1,)])
        self.assertTrue(Path(self.tmp.name, "uat_p1.sqlite3").exists())
        self.assertTrue(Path(self.tmp.name, "uat_p2.sqlite3").exists())

    def test_refuses_without_copy_or_non_uat_file(self):
        with multi_env(self.tmp.name):
            with self.assertRaises(ImproperlyConfigured):
                self.run_sql("SELECT 1")
            with in_copy("P1", db_file=os.path.join(self.tmp.name, "riset.sqlite3")):
                with self.assertRaises(ImproperlyConfigured):
                    self.run_sql("SELECT 1")


class CookieMiddlewareTests(SimpleTestCase):
    def run_mw(self, script_name="", copy=""):
        from apps.uat.middleware import CONTROL_URLCONF, UatCopyMiddleware

        def view(request):
            response = HttpResponse("ok")
            response.set_cookie("sessionid", "abc")
            response.set_cookie("csrftoken", "def")
            return response

        request = RequestFactory().get("/", SCRIPT_NAME=script_name)
        with in_copy(copy):
            response = UatCopyMiddleware(view)(request)
        return request, response, CONTROL_URLCONF

    def test_cookie_path_per_copy(self):
        with multi_env("/tmp/uat-x"):
            _, response, _ = self.run_mw("/p3", "P3")
            self.assertEqual(response.cookies["sessionid"]["path"], "/p3/")
            self.assertEqual(response.cookies["csrftoken"]["path"], "/p3/")
            request, response, control = self.run_mw()
            self.assertEqual(response.cookies["csrftoken"]["path"], "/kontrol/")
            self.assertEqual(request.urlconf, control)

    def test_off_outside_multi_mode(self):
        request, response, _ = self.run_mw()
        self.assertEqual(response.cookies["sessionid"]["path"], "/")
        self.assertFalse(hasattr(request, "urlconf"))


class ControlPageTests(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = multi_env(self.tmp.name, MEDINTEL_UAT_ADMIN_PASSWORD="rahasia-admin")
        patcher.start()
        self.addCleanup(patcher.stop)
        sleep = mock.patch("apps.uat.control_views.time.sleep")
        sleep.start()
        self.addCleanup(sleep.stop)

    def login(self):
        response = self.client.post("/kontrol/masuk/", {"password": "rahasia-admin"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.cookies["uat_kontrol"]["path"], "/kontrol/")

    def test_requires_admin_password(self):
        self.assertRedirects(self.client.get("/kontrol/"), "/kontrol/masuk/", fetch_redirect_response=False)
        response = self.client.post("/kontrol/masuk/", {"password": "salah"})
        self.assertContains(response, "Password salah")
        self.assertEqual(self.client.get("/kontrol/ekspor/P1/").status_code, 302)
        with mock.patch.dict(os.environ, {"MEDINTEL_UAT_ADMIN_PASSWORD": ""}):
            self.assertEqual(self.client.get("/kontrol/").status_code, 403)

    def test_dashboard_lists_copy_links(self):
        self.login()
        response = self.client.get("/kontrol/")
        self.assertContains(response, "http://testserver/p1/")
        self.assertContains(response, "http://testserver/ahli/")
        self.assertContains(response, "Episteme-UAT-2026")
        self.assertContains(self.client.get("/"), "halaman login")
        status = self.client.get("/status-uat/").json()
        self.assertEqual((status["mode"], status["salinan_peserta"]), ("uat-multi-salinan", 3))

    def test_archives_sorted_newest_first_and_deletable(self):
        for name in ("P9-20261214-143536", "P10-20261214-143536", "P2-20261216-090000", "lain"):
            folder = multi.archive_dir() / name
            folder.mkdir(parents=True)
            (folder / "hasil.xlsx").write_bytes(b"x")
        from apps.uat import copies

        self.assertEqual(
            [a["name"] for a in copies.archives() if a["name"] != "lain"],
            ["P2-20261216-090000", "P9-20261214-143536", "P10-20261214-143536"],
        )
        self.login()
        response = self.client.post("/kontrol/arsip-hapus/", {"arsip": "P9-20261214-143536"})
        self.assertIn("pesan=", response["Location"])
        self.assertFalse((multi.archive_dir() / "P9-20261214-143536").exists())
        # Nama di luar pola arsip ditolak (tidak bisa menghapus folder lain).
        self.client.post("/kontrol/arsip-hapus/", {"arsip": "../uat_p1.sqlite3"})
        self.assertTrue((multi.archive_dir() / "lain").exists())
        # Hapus semua butuh konfirmasi HAPUS.
        refused = self.client.post("/kontrol/arsip-hapus/", {"semua": "1", "konfirmasi": "x"})
        self.assertIn("galat=", refused["Location"])
        self.client.post("/kontrol/arsip-hapus/", {"semua": "1", "konfirmasi": "HAPUS"})
        self.assertFalse((multi.archive_dir() / "P2-20261216-090000").exists())
        self.assertFalse((multi.archive_dir() / "P10-20261214-143536").exists())

    def test_unused_copy_is_not_archived(self):
        from apps.uat import copies

        multi.db_path("P1").parent.mkdir(parents=True, exist_ok=True)
        multi.db_path("P1").write_bytes(b"")
        with mock.patch.object(copies, "has_participant_activity", return_value=False):
            self.assertEqual(copies.archive("P1"), "")
        self.assertFalse(multi.archive_dir().exists())

    def test_upload_real_file_is_validated(self):
        from apps.uat.tests import write_placeholder_real_file

        self.login()
        bad = self.client.post("/kontrol/artikel/", {"berkas": _upload(b'{"articles": {}}')})
        self.assertIn("galat=", bad["Location"])
        self.assertFalse(multi.real_file().exists())
        with tempfile.TemporaryDirectory() as other:
            good = Path(write_placeholder_real_file(other)).read_bytes()
        response = self.client.post("/kontrol/artikel/", {"berkas": _upload(good)})
        self.assertIn("pesan=", response["Location"])
        self.assertEqual(multi.real_file().read_bytes(), good)
        self.assertEqual(oct(multi.real_file().stat().st_mode & 0o777), "0o600")

    def test_reset_actions_need_confirmation(self):
        self.login()
        multi.real_file().parent.mkdir(parents=True, exist_ok=True)
        with mock.patch("apps.uat.control_views.ops.real_file_status", return_value={"valid": True}), \
                mock.patch("apps.uat.control_views.jobs.start_job") as start:
            response = self.client.post("/kontrol/aksi/", {"aksi": "reset", "salinan": "SEMUA"})
            self.assertIn("RESET", response["Location"])
            self.client.post("/kontrol/aksi/", {"aksi": "reset", "salinan": "AHLI"})
            start.assert_not_called()
            self.client.post("/kontrol/aksi/", {
                "aksi": "reset", "salinan": "SEMUA", "konfirmasi": "reset", "anchor_date": "2026-12-14",
            })
            start.assert_called_once_with(
                "reset semua", ["reset", "--semua", "--anchor-date", "2026-12-14"]
            )

    def test_create_missing_copies_only(self):
        self.login()
        Path(self.tmp.name, "uat_p1.sqlite3").touch()
        page = self.client.get("/kontrol/")
        self.assertContains(page, "Buat 2 salinan yang belum ada (P2–P3)")
        with mock.patch("apps.uat.control_views.ops.real_file_status", return_value={"valid": True}), \
                mock.patch("apps.uat.control_views.jobs.start_job") as start:
            self.client.post("/kontrol/aksi/", {"aksi": "reset", "salinan": "BARU", "anchor_date": "2026-12-14"})
        start.assert_called_once_with("reset baru", ["reset", "--yang-belum-ada", "--anchor-date", "2026-12-14"])

    def test_command_skips_when_nothing_missing(self):
        import io

        from django.core.management import call_command

        for n in (1, 2, 3):
            Path(self.tmp.name, f"uat_p{n}.sqlite3").touch()
        out = io.StringIO()
        call_command("uat_multi", "reset", "--yang-belum-ada", stdout=out)
        self.assertIn("Tidak ada salinan yang perlu dibuat", out.getvalue())

    def test_archive_download_rejects_traversal(self):
        self.login()
        folder = multi.archive_dir() / "P1-20261211-090000"
        folder.mkdir(parents=True)
        (folder / "hasil_P1.xlsx").write_bytes(b"xlsx")
        ok = self.client.get("/kontrol/arsip/P1-20261211-090000/hasil_P1.xlsx")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(b"".join(ok.streaming_content), b"xlsx")
        self.assertEqual(self.client.get("/kontrol/arsip/P1-20261211-090000/..%2Fx").status_code, 404)
        self.assertEqual(self.client.get("/kontrol/arsip/lain/hasil_P1.xlsx").status_code, 404)


def _upload(data):
    from django.core.files.uploadedfile import SimpleUploadedFile

    return SimpleUploadedFile("artikel_nyata.json", data, content_type="application/json")


E2E_SCRIPT = r'''
import io, json, os, re, sys
from http.cookies import SimpleCookie
from urllib.parse import urlencode
from wsgiref.util import setup_testing_defaults

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()
from django.conf import settings
# Tanpa collectstatic: pakai storage statis biasa seperti test runner.
settings.STORAGES["staticfiles"]["BACKEND"] = "django.contrib.staticfiles.storage.StaticFilesStorage"
from config.wsgi import application

jar = {}
r = {}

def call(method, path, data=None):
    environ = {}
    setup_testing_defaults(environ)
    route, _, query = path.partition("?")
    body = urlencode(data or {}).encode()
    cookies = sorted(((p, n, v) for (n, p), v in jar.items() if route.startswith(p)), key=lambda c: -len(c[0]))
    seen, header = set(), []
    for p, n, v in cookies:
        if n not in seen:
            seen.add(n); header.append(f"{n}={v}")
    environ.update(REQUEST_METHOD=method, PATH_INFO=route, QUERY_STRING=query, HTTP_COOKIE="; ".join(header),
                   CONTENT_TYPE="application/x-www-form-urlencoded", CONTENT_LENGTH=str(len(body)),
                   **{"wsgi.input": io.BytesIO(body)})
    out = {}
    def start_response(status, headers):
        out["status"] = int(status.split()[0]); out["headers"] = headers
    result = application(environ, start_response)
    out["body"] = b"".join(result).decode("utf-8", "replace")
    getattr(result, "close", lambda: None)()
    for name, value in out["headers"]:
        if name.lower() == "set-cookie":
            for morsel in SimpleCookie(value).values():
                jar[(morsel.key, morsel["path"] or "/")] = morsel.value
    out["location"] = dict(out["headers"]).get("Location", "")
    return out

def token(copy):
    return jar.get(("csrftoken", f"/{copy}/")) or jar[("csrftoken", "/")]

def login(copy, username):
    # /pN/login/ diarahkan ke /login/; form lama yang mengirim ke /pN/login/ tetap diterima.
    r.setdefault("prefixed_login_redirect", call("GET", f"/{copy}/login/")["location"])
    call("GET", "/login/")
    token = jar[("csrftoken", "/")]
    return call("POST", f"/{copy}/login/", {"csrfmiddlewaretoken": token, "username": username,
                                            "password": "Episteme-UAT-2026"})

from django.urls import reverse
from apps.uat import multi
from apps.uat.scenarios import signal_of

r["p1_login"] = login("p1", "peserta_p1")["status"]
r["cookie_paths"] = sorted({p for (n, p) in jar if n == "sessionid"})
r["p2_login_with_p1_account"] = login("p2", "peserta_p1")["status"]
home = call("GET", "/p1/")
r["p1_home"] = home["status"]
r["p1_links_prefixed"] = 'href="/p1/' in home["body"] and 'href="/p2/' not in home["body"]

with multi.use_copy("P1"):
    sig = signal_of("K-03")
    url = reverse("dashboard:signal-workspace")
    data = {
        "action": "validate_signal", "signal_id": str(sig.pk), "title": sig.title, "summary": sig.summary,
        "event_start_date": sig.event_start_date or "", "event_end_date": sig.event_end_date or "",
        "priority_level": sig.priority_level, "confidence_level": sig.confidence_level,
        "event_classification": sig.event_classification, "classification_basis": sig.classification_basis,
        "analyst_judgement": "Alasan peserta P1", "implication": "-", "recommended_action": "-",
        "information_gaps": "-", "review_notes": "Alasan peserta P1",
    }
data["csrfmiddlewaretoken"] = token("p1")
r["validate_status"] = call("POST", "/p1" + url + "?mode=signals", data)["status"]
with multi.use_copy("P1"):
    r["p1_k03"] = signal_of("K-03").status
with multi.use_copy("P2"):
    r["p2_k03"] = signal_of("K-03").status

# Log kunjungan: buka halaman indikasi K-03 dengan pencarian, klik sumber K-02,
# buka bagian Riwayat Indikasi.
from apps.uat.scenarios import article, case
with multi.use_copy("P1"):
    k02_url = article(case("K-02").fixture).original_url
r["visit_page"] = call("GET", f"/p1{url}?signal={sig.pk}&q=DBD Pekanbaru&catatan=teks bebas rahasia")["status"]
beacon = {"csrfmiddlewaretoken": token("p1"), "halaman": f"/p1{url}?signal={sig.pk}"}
r["beacon_source"] = call("POST", "/p1/uat/kejadian/", {**beacon, "jenis": "klik_tautan_luar",
                                                        "label": "Buka artikel sumber", "href": k02_url})["status"]
r["beacon_history"] = call("POST", "/p1/uat/kejadian/", {**beacon, "jenis": "buka_bagian",
                                                         "label": "Riwayat Indikasi"})["status"]

from apps.uat.copies import export_bytes
import openpyxl
for copy in ("P1", "P2"):
    book = openpyxl.load_workbook(io.BytesIO(export_bytes(copy)))
    rows = [[c.value for c in row] for row in book["Tindakan"].iter_rows(min_row=2)]
    r[f"{copy}_participant_rows"] = [
        [row[1], row[2], row[3], row[4], row[8], row[9]] for row in rows if row[1] == "peserta"
    ]
    r[f"{copy}_visits"] = [[c.value for c in row][1:9] for row in book["Kunjungan"].iter_rows(min_row=2)]
    r[f"{copy}_summary"] = [[c.value for c in row] for row in book["Ringkasan per tugas"].iter_rows(min_row=2)]
print("HASIL " + json.dumps(r))
'''


class MultiCopyEndToEndTests(SimpleTestCase):
    """Dua salinan sungguhan: reset, login, validasi, ekspor, arsip, reset ulang."""

    def test_two_copies_isolated_exported_and_archived(self):
        from apps.uat.tests import write_placeholder_real_file

        with tempfile.TemporaryDirectory() as tmp:
            write_placeholder_real_file(tmp)
            env = {
                **os.environ, "MEDINTEL_UAT_MULTI": "1", "MEDINTEL_UAT_DATA_DIR": tmp,
                "MEDINTEL_UAT_COPIES": "2", "DJANGO_SECRET_KEY": "tes", "DJANGO_DEBUG": "False",
                "PYTHONPATH": str(settings.BASE_DIR),
            }
            for name in ("DATABASE_URL", "MEDINTEL_UAT_MODE", "MEDINTEL_UAT_COPY", "MEDINTEL_UAT_REAL_FILE"):
                env.pop(name, None)

            def run(*args, script=None):
                command = [sys.executable, "-c", script] if script else [
                    sys.executable, "manage.py", "uat_multi", *args]
                done = subprocess.run(command, cwd=settings.BASE_DIR, env=env, capture_output=True,
                                      text=True, timeout=600)
                self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-3000:])
                return done.stdout

            out = run("reset", "--semua", "--anchor-date", "2026-12-08")
            self.assertIn("Sidik data salinan peserta sama semua", out)

            line = next(ln for ln in run(script=E2E_SCRIPT).splitlines() if ln.startswith("HASIL "))
            result = json.loads(line[6:])
            self.assertEqual(result["p1_login"], 302)
            self.assertEqual(result["prefixed_login_redirect"], "/login/")
            self.assertEqual(result["cookie_paths"], ["/"])
            # Akun yang menentukan salinan, bukan awalan: akun P1 lewat /p2/login/ masuk P1.
            self.assertEqual(result["p2_login_with_p1_account"], 302)
            self.assertEqual(result["p1_home"], 200)
            self.assertTrue(result["p1_links_prefixed"])
            self.assertIn(result["validate_status"], (200, 302))
            self.assertEqual((result["p1_k03"], result["p2_k03"]), ("validated", "needs_review"))
            self.assertEqual(result["P2_participant_rows"], [])
            signal_rows = [r for r in result["P1_participant_rows"] if r[3] == "Status indikasi"]
            self.assertTrue(signal_rows, result["P1_participant_rows"])
            self.assertEqual(signal_rows[0][:3], ["peserta", "peserta_p1", "K-03"])
            self.assertIn("Alasan peserta P1", signal_rows[0][5])

            # Log kunjungan: hanya P1, verify tidak ikut tercatat, isi ketikan lain tidak disimpan.
            self.assertEqual(result["P2_visits"], [])
            visits = result["P1_visits"]
            self.assertTrue(all(v[0] == "peserta_p1" for v in visits), visits)
            page = next(v for v in visits if v[1] == "Buka halaman" and v[4] == "K-03")
            self.assertEqual(page[2:4], ["Indikasi", "dashboard:signal-workspace"])
            self.assertIn("q=DBD Pekanbaru", page[6])
            self.assertIn("catatan=(teks)", page[6])
            self.assertNotIn("rahasia", json.dumps(visits))
            self.assertEqual((result["beacon_source"], result["beacon_history"]), (204, 204))
            source = next(v for v in visits if v[1] == "Klik tautan ke luar")
            self.assertEqual(source[4], "K-02")
            self.assertIn("Buka artikel sumber", source[7])
            self.assertTrue(any(v[1] == "Buka bagian" and v[2] == "Riwayat" for v in visits))
            summary = {(row[1], row[2]): row for row in result["P1_summary"]}
            k03 = summary[("K-03", "peserta_p1")]
            self.assertEqual(k03[0], "UAT 03")
            self.assertGreaterEqual(k03[6], 1)  # kunjungan halaman
            self.assertGreaterEqual(k03[8], 1)  # tindakan validasi
            self.assertIn(("K-02", "peserta_p1"), summary)
            self.assertIn(("Riwayat", "peserta_p1"), summary)

            # Reset P1: hasil lama diarsipkan, salinan kembali identik dengan P2.
            run("reset", "--salinan", "P1", "--anchor-date", "2026-12-08")
            archives = list(Path(tmp, "arsip").iterdir())
            self.assertEqual(len(archives), 1)
            names = {p.name for p in archives[0].iterdir()}
            self.assertTrue(
                {"uat_p1.sqlite3", "hasil_P1.xlsx", "uat_p1.meta.json", "kunjungan_p1.jsonl"} <= names
            )
            self.assertFalse(Path(tmp, "kunjungan_p1.jsonl").exists())
            out = run("verify", "--semua")
            self.assertIn("Sidik data salinan peserta sama semua", out)
            self.assertNotIn("AHLI", out)  # salinan ahli tidak dibuat/disentuh reset peserta
            self.assertFalse(Path(tmp, "kunjungan_p1.jsonl").exists())  # verify tidak tercatat


class VisitLogTests(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def user(self):
        return mock.Mock(is_authenticated=True, get_username=lambda: "peserta_p1")

    def run_mw(self, request, response):
        from django.urls import resolve

        from apps.uat.middleware import UatVisitLogMiddleware

        request.user = self.user()
        request.resolver_match = resolve(request.path_info)
        return UatVisitLogMiddleware(lambda r: response)(request)

    def lines(self):
        path = Path(self.tmp.name, "kunjungan_p1.jsonl")
        return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []

    def test_clean_params_keeps_only_keywords_and_choices(self):
        from django.http import QueryDict

        from apps.uat.visits import clean_params

        cleaned = clean_params(QueryDict(
            "q=demam berdarah&status=validated&date_from=2026-12-01&page=2&catatan=ini teks bebas"
        ))
        self.assertEqual(cleaned, {
            "q": "demam berdarah", "status": "validated", "date_from": "2026-12-01", "catatan": "(teks)",
        })

    def test_logs_html_get_in_multi_copy_only(self):
        factory = RequestFactory()
        html = HttpResponse("<html></html>")
        with multi_env(self.tmp.name):
            with in_copy("P1"):
                self.run_mw(factory.get("/peta-sebaran/?disease=dbd"), html)
                self.run_mw(factory.post("/peta-sebaran/"), html)
                self.run_mw(factory.get("/peta-sebaran/"), HttpResponse("{}", content_type="application/json"))
                from apps.uat.visits import suppress

                with suppress():
                    self.run_mw(factory.get("/sinyal-intelijen/"), html)
            self.run_mw(factory.get("/sinyal-intelijen/"), html)  # tanpa salinan
        with in_copy("P1"):
            self.run_mw(factory.get("/sinyal-intelijen/"), html)  # bukan mode multi (produksi)
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertEqual(
            (lines[0]["akun"], lines[0]["halaman"], lines[0]["kategori"], lines[0]["param"]),
            ("peserta_p1", "dashboard:spread-map", "Peta", {"disease": "dbd"}),
        )

    def test_beacon_endpoint_off_outside_multi(self):
        self.assertEqual(self.client.post("/uat/kejadian/", {"jenis": "tab"}).status_code, 404)

    def test_client_event_trims_and_filters(self):
        from apps.uat.visits import client_event

        request = RequestFactory().post("/uat/kejadian/", {
            "jenis": "filter", "nama": "status", "nilai": "x" * 80,
            "halaman": "/p1/sinyal-intelijen/?workspace=history", "label": "",
        }, SCRIPT_NAME="/p1")
        request.user = self.user()
        event = client_event(request)
        self.assertEqual(event["halaman"], "dashboard:signal-workspace")
        self.assertEqual(event["kategori"], "Riwayat")
        self.assertEqual(event["param"]["status"], "(teks)")
        bad = RequestFactory().post("/uat/kejadian/", {"jenis": "ketik", "nilai": "rahasia"})
        bad.user = self.user()
        self.assertIsNone(client_event(bad))


class MigrateCommandTests(SimpleTestCase):
    """Start command lama Railway (`migrate && ... gunicorn`) tidak boleh
    membuat service UAT multi-salinan crash sebelum gunicorn jalan."""

    def run_migrate(self, data_dir):
        env = {
            **os.environ, "MEDINTEL_UAT_MULTI": "1", "MEDINTEL_UAT_DATA_DIR": str(data_dir),
            "MEDINTEL_UAT_COPIES": "2", "DJANGO_SECRET_KEY": "tes",
        }
        env.pop("DATABASE_URL", None)
        return subprocess.run(
            [sys.executable, "manage.py", "migrate", "--noinput"], cwd=settings.BASE_DIR, env=env,
            capture_output=True, text=True, timeout=300,
        )

    def test_migrate_without_copy_migrates_each_existing_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            done = self.run_migrate(tmp)
            self.assertEqual(done.returncode, 0, done.stderr[-2000:])
            self.assertIn("belum ada salinan", done.stdout)

            Path(tmp, "uat_p2.sqlite3").touch()
            done = self.run_migrate(tmp)
            self.assertEqual(done.returncode, 0, done.stderr[-2000:])
            self.assertIn("Migrasi salinan P2", done.stdout)
            import sqlite3

            with sqlite3.connect(Path(tmp, "uat_p2.sqlite3")) as db:
                tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertIn("signals_signal", tables)
            self.assertFalse(Path(tmp, "uat_p1.sqlite3").exists())


class WindowsImportTests(SimpleTestCase):
    """Laptop Windows tidak punya fcntl: modul UAT tetap harus bisa di-import."""

    def test_modules_import_without_fcntl(self):
        import importlib

        from apps.uat import copies, filelock, visits

        try:
            with mock.patch.dict(sys.modules, {"fcntl": None}):
                importlib.reload(filelock)
                self.assertIsNone(filelock.fcntl)
                importlib.reload(visits)
                importlib.reload(copies)
                with tempfile.TemporaryFile("w+") as handle:
                    filelock.lock(handle)
                    filelock.unlock(handle)
        finally:
            importlib.reload(filelock)
            importlib.reload(visits)
            importlib.reload(copies)
        self.assertIsNotNone(filelock.fcntl)
