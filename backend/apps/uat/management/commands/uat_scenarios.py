"""Ekspor tabel skenario UAT/validasi ahli (Markdown + CSV) untuk lampiran.

    python manage.py uat_scenarios                 # pakai kode dari database
    python manage.py uat_scenarios --with-results  # + kolom hasil verifikasi
"""
import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.quality.criteria import EXPERT_CRITERIA, UAT_TASKS
from apps.uat.scenarios import SCENARIOS, resolve, run_checks
from apps.uat.seed import UAT_USERS

TASK_LABELS = dict(UAT_TASKS) | {
    "dashboard": "Membaca dashboard, peta dan prioritas",
    "control": "Kontrol akses dan konsistensi uji",
}
CRITERION_LABELS = {c["code"]: c["label"] for c in EXPERT_CRITERIA}


class Command(BaseCommand):
    help = "Ekspor tabel skenario uji (Markdown dan CSV) ke folder uat/."

    def add_arguments(self, parser):
        parser.add_argument("--output-dir", default=str(Path(settings.BASE_DIR) / "uat"))
        parser.add_argument("--with-results", action="store_true",
                            help="Jalankan verifikasi dan tambahkan kolom hasil.")

    def handle(self, *args, **options):
        out = Path(options["output_dir"])
        out.mkdir(parents=True, exist_ok=True)
        results = {}
        if options["with_results"]:
            results = {s.id: (ok, observed) for s, ok, observed in run_checks()}

        rows = []
        for s in SCENARIOS:
            row = {
                "ID": s.id,
                "Tugas UAT": TASK_LABELS.get(s.task, s.task),
                "Kriteria validasi ahli": CRITERION_LABELS.get(s.criterion, s.criterion),
                "Akun": s.account,
                "Data pemicu": resolve(s.data),
                "Langkah penguji": resolve(s.steps),
                "Hasil yang diharapkan": resolve(s.expected),
            }
            if results:
                ok, observed = results[s.id]
                row["Verifikasi sistem"] = ("Sesuai" if ok else "TIDAK SESUAI") + f": {observed}"
            row["Hasil penguji (diisi)"] = ""
            rows.append(row)

        csv_path = out / "SKENARIO_UAT.csv"
        with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter=";")
            writer.writeheader()
            writer.writerows(rows)

        md = [
            "# Skenario Uji Validasi Ahli dan UAT Episteme-ID",
            "",
            f"Dibuat {timezone.localdate():%d-%m-%Y} dari data beku (D0 = tanggal reset). "
            "Semua artikel dan sumber adalah simulasi.",
            "",
            "## Akun uji",
            "",
            "| Akun | Peran | Kegunaan |",
            "|---|---|---|",
        ]
        md += [f"| {u.username} | {u.role} | {u.purpose} |" for u in UAT_USERS]
        md += ["", "## Skenario", ""]
        headers = [h for h in rows[0] if h != "Hasil penguji (diisi)"] + ["Hasil penguji (diisi)"]
        md.append("| " + " | ".join(headers) + " |")
        md.append("|" + "---|" * len(headers))
        for row in rows:
            md.append("| " + " | ".join(str(row[h]).replace("|", "/").replace("\n", " ") for h in headers) + " |")
        md_path = out / "SKENARIO_UAT.md"
        md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Tabel skenario: {md_path} dan {csv_path}"))
