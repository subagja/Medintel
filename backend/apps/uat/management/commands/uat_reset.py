"""Satu perintah untuk mengosongkan database UAT lalu memuat data beku.

    MEDINTEL_UAT_MODE=1 python manage.py uat_reset --yes

Pengaman: perintah hanya berjalan bila mode UAT aktif DAN nama database
mengandung "uat" (mis. uat.sqlite3 atau medintel_uat), sehingga database
kerja/produksi tidak mungkin terhapus tanpa sengaja.
"""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

from apps.uat.mode import uat_enabled

DEFAULT_PASSWORD = "Episteme-UAT-2026"

MASTER_SEEDS = (
    ("seed_surveillance_diseases",),
    ("seed_indicator_types",),
    ("seed_requirements",),
    ("sync_indonesia_core_locations", "--apply"),
    ("seed_foreign_locations",),
)


def database_name() -> str:
    return str(settings.DATABASES["default"].get("NAME") or "")


class Command(BaseCommand):
    help = (
        "Reset database UAT lalu muat data beku validasi ahli/UAT "
        "(master data, akun per peran, artikel nyata kasus K dan artikel latar "
        "simulasi, sinyal, "
        "assessment, peringatan dini, rekomendasi)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--yes", action="store_true", help="Lewati konfirmasi.")
        parser.add_argument(
            "--anchor-date",
            help=(
                "Tanggal D0 (YYYY-MM-DD). Bawaan: hari ini. Tanggal artikel "
                "simulasi dihitung mundur dari D0; artikel nyata memakai "
                "waktu terbit aslinya."
            ),
        )
        parser.add_argument(
            "--password",
            help=(
                "Password semua akun uji. Bawaan: env MEDINTEL_UAT_PASSWORD "
                f"atau {DEFAULT_PASSWORD}."
            ),
        )
        parser.add_argument(
            "--skip-flush",
            action="store_true",
            help="Jangan kosongkan database (hanya untuk database yang baru dimigrasi).",
        )

    def handle(self, *args, **options):
        if not uat_enabled():
            raise CommandError(
                "Mode UAT belum aktif. Set MEDINTEL_UAT_MODE=1 (lihat scripts/uat_reset.ps1)."
            )
        name = database_name()
        if "uat" not in Path(name).name.lower():
            raise CommandError(
                f"Database '{name}' bukan database UAT. Nama database harus "
                "mengandung 'uat' agar data kerja tidak terhapus."
            )
        anchor = (
            date.fromisoformat(options["anchor_date"])
            if options.get("anchor_date")
            else timezone.localdate()
        )
        password = (
            options.get("password")
            or os.environ.get("MEDINTEL_UAT_PASSWORD")
            or DEFAULT_PASSWORD
        )
        if not options["yes"]:
            answer = input(
                f"Semua data di database '{name}' akan DIHAPUS lalu diisi data uji "
                f"(D0 = {anchor}). Lanjutkan? [ketik ya] "
            )
            if answer.strip().lower() not in {"ya", "y", "yes"}:
                raise CommandError("Dibatalkan.")

        if not options["skip_flush"]:
            self.stdout.write("1/4 Mengosongkan database UAT...")
            self._recreate_schema()
        self.stdout.write("2/4 Migrasi...")
        call_command("migrate", interactive=False, verbosity=0)
        self.stdout.write("3/4 Master data (penyakit, indikator, kebutuhan, wilayah)...")
        for command in MASTER_SEEDS:
            call_command(*command, verbosity=0, stdout=open(os.devnull, "w"))

        self.stdout.write("4/4 Akun uji, sumber dan skenario beku...")
        from apps.uat.mode import uat_copy
        from apps.uat.seed import seed_dataset, users_for_copy

        copy = uat_copy()
        report = seed_dataset(anchor=anchor, password=password, copy=copy)
        for line in report.lines:
            self.stdout.write(f"   - {line}")
        self.stdout.write("")
        self.stdout.write("Akun uji (password sama untuk semua):")
        for user in users_for_copy(copy):
            self.stdout.write(f"   {user.username:<13} {user.role:<9} {user.purpose}")
        self.stdout.write(
            self.style.SUCCESS(
                f"Data UAT siap{(' (salinan ' + copy + ')') if copy else ''}. D0 = {anchor}. "
                "Cek dengan: python manage.py uat_verify"
            )
        )

    def _recreate_schema(self):
        vendor = connection.vendor
        if vendor == "sqlite":
            path = Path(database_name())
            connection.close()
            if path.exists():
                path.unlink()
            return
        if vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
            return
        call_command("flush", interactive=False, verbosity=0)
