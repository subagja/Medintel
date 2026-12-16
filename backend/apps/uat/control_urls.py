"""URLconf tanpa salinan (mode multi-salinan): halaman depan dan /kontrol/."""
from django.urls import path

from . import control_views as views

urlpatterns = [
    path("", views.landing, name="landing"),
    path("status-uat/", views.uat_status, name="uat-status"),
    path("kontrol/", views.dashboard, name="kontrol"),
    path("kontrol/masuk/", views.login_view, name="kontrol-masuk"),
    path("kontrol/keluar/", views.logout_view, name="kontrol-keluar"),
    path("kontrol/aksi/", views.action, name="kontrol-aksi"),
    path("kontrol/artikel/", views.upload_real, name="kontrol-artikel"),
    path("kontrol/ekspor/<str:copy>/", views.export, name="kontrol-ekspor"),
    path("kontrol/arsip/<str:folder>/<str:filename>", views.archive_file, name="kontrol-arsip"),
    path("kontrol/log/", views.job_log, name="kontrol-log"),
    path("kontrol/arsip-hapus/", views.delete_archive, name="kontrol-arsip-hapus"),
]

handler404 = "apps.uat.control_views.not_found"
handler500 = "apps.uat.control_views.server_error"
