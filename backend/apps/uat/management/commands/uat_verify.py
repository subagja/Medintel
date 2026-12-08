"""Periksa bahwa data beku menghasilkan hasil yang diharapkan tiap skenario.

Simulasi tindakan penguji dijalankan di dalam transaksi lalu di-rollback,
jadi perintah ini aman dijalankan kapan saja tanpa mengubah data uji.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.uat.scenarios import run_checks


class Command(BaseCommand):
    help = "Verifikasi otomatis skenario UAT/validasi ahli terhadap data beku."

    def handle(self, *args, **options):
        failures = 0
        for scenario, ok, observed in run_checks():
            mark = self.style.SUCCESS("LULUS") if ok else self.style.ERROR("GAGAL")
            self.stdout.write(f"{scenario.id:<7} {mark}  {observed}")
            failures += 0 if ok else 1
        if failures:
            raise CommandError(f"{failures} skenario tidak sesuai harapan.")
        self.stdout.write(self.style.SUCCESS("Semua skenario sesuai harapan."))
