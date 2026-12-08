"""Jalankan daftar periksa Instrumen F terhadap data beku salinan kerja ini.

Simulasi tindakan peserta dijalankan lewat halaman web sungguhan di dalam
transaksi lalu di-rollback, jadi perintah ini aman dijalankan kapan saja
tanpa mengubah data uji.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.uat.scenarios import run_checks


class Command(BaseCommand):
    help = "Daftar periksa Instrumen F (uji coba skenario) terhadap data beku."

    def handle(self, *args, **options):
        failures = 0
        for item, ok, observed in run_checks():
            if ok is None:
                mark = self.style.WARNING("MANUAL")
            else:
                mark = self.style.SUCCESS("LOLOS ") if ok else self.style.ERROR("GAGAL ")
                failures += 0 if ok else 1
            self.stdout.write(f"{item.group:<7} {mark} {item.text}")
            self.stdout.write(f"                {observed}")
        if failures:
            raise CommandError(f"{failures} butir daftar periksa belum lolos.")
        self.stdout.write(self.style.SUCCESS(
            "Semua butir otomatis lolos. Butir MANUAL diperiksa peneliti dan peserta percobaan."
        ))
