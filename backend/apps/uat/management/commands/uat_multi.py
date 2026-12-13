"""Kelola salinan UAT pada mode multi-salinan (MEDINTEL_UAT_MULTI=1).

    python manage.py uat_multi status
    python manage.py uat_multi reset --semua             # P1..PN, bukan AHLI
    python manage.py uat_multi reset --yang-belum-ada    # buat salinan peserta baru saja
    python manage.py uat_multi reset --salinan P3        # satu salinan
    python manage.py uat_multi reset --salinan AHLI      # salinan ahli (eksplisit)
    python manage.py uat_multi verify --semua            # Instrumen F per salinan
    python manage.py uat_multi ekspor --salinan P3       # Excel ke /data/uat/ekspor/
    python manage.py uat_multi siapkan                   # saat start: migrasi salinan yang ada

Di Railway: `railway ssh -- python manage.py uat_multi ...`. Setiap reset
mengarsipkan dulu file SQLite dan Excel hasil salinan itu ke /data/uat/arsip/.
"""
from __future__ import annotations

import json
from datetime import date

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.uat import copies as ops
from apps.uat import multi

ACTIONS = ("status", "siapkan", "reset", "reset-satu", "verify", "ekspor")


class Command(BaseCommand):
    help = "Kelola salinan UAT multi-salinan: status, reset, verify, ekspor."

    def add_arguments(self, parser):
        parser.add_argument("aksi", choices=ACTIONS)
        parser.add_argument("--salinan", action="append", default=[],
                            help="P1..PN atau AHLI; boleh diulang.")
        parser.add_argument("--semua", action="store_true",
                            help="reset: semua salinan peserta (AHLI tidak ikut); "
                                 "verify/ekspor: semua salinan yang ada.")
        parser.add_argument("--yang-belum-ada", action="store_true",
                            help="reset: hanya salinan peserta yang belum dibuat (mis. setelah "
                                 "MEDINTEL_UAT_COPIES dinaikkan); salinan lama tidak disentuh.")
        parser.add_argument("--anchor-date", help="D0 (YYYY-MM-DD). Bawaan: hari ini.")
        parser.add_argument("--paralel", type=int, default=3,
                            help="Jumlah salinan yang direset bersamaan (bawaan 3).")
        parser.add_argument("--format", choices=("xlsx", "csv"), default="xlsx")
        parser.add_argument("--keluar", help="Folder hasil ekspor.")

    def handle(self, *args, **options):
        if not multi.multi_enabled():
            raise CommandError("Mode multi-salinan belum aktif (MEDINTEL_UAT_MULTI=1).")
        action = options["aksi"]
        try:
            targets = [multi.normalize_copy(c) for c in options["salinan"]]
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        anchor = (
            date.fromisoformat(options["anchor_date"]) if options.get("anchor_date")
            else timezone.localdate()
        )
        handler = getattr(self, "do_" + action.replace("-", "_"))
        return handler(targets, anchor, options)

    # ------------------------------------------------------------------
    def _existing(self, targets, options, *, participants_only=False):
        if options.get("yang_belum_ada"):
            return [c for c in multi.participant_copies() if not multi.db_path(c).exists()]
        if options["semua"]:
            pool = multi.participant_copies() if participants_only else multi.all_copies()
            return [c for c in pool if participants_only or multi.db_path(c).exists()]
        if not targets:
            raise CommandError("Sebutkan --salinan P1 (boleh diulang) atau --semua.")
        return targets

    def do_status(self, targets, anchor, options):
        real = ops.real_file_status()
        self.stdout.write(f"Folder data : {multi.data_dir()}")
        self.stdout.write(
            "artikel_nyata.json: "
            + (f"ada, {real.get('artikel', 0)} artikel, sha256 {real.get('sha256', '')[:16]}"
               if real.get("ada") else "BELUM ADA (unggah lewat /kontrol/ atau scp)")
        )
        if real.get("sementara"):
            self.stdout.write(self.style.WARNING(
                "PERINGATAN: teks pengganti sementara untuk " + ", ".join(real["sementara"])
            ))
        for row in ops.copy_rows():
            verify = row["verify"]
            check = ("-" if not verify else
                     "LOLOS" if not verify.get("gagal") else f"GAGAL {verify['gagal']}")
            self.stdout.write(
                f"{row['copy']:<5} {row['prefix']:<7} {'ada' if row['ada'] else 'BELUM':<6} "
                f"reset {row['reset_at'][:19] or '-':<19} D0 {row['anchor'] or '-':<10} "
                f"verify {check:<9} sidik {row['fingerprint'] or '-'}"
            )

    def do_siapkan(self, targets, anchor, options):
        multi.data_dir().mkdir(parents=True, exist_ok=True)
        multi.archive_dir().mkdir(parents=True, exist_ok=True)
        missing = []
        for copy in multi.all_copies():
            if not multi.db_path(copy).exists():
                missing.append(copy)
                continue
            with multi.use_copy(copy):
                call_command("migrate", interactive=False, verbosity=0)
        ready = len(multi.all_copies()) - len(missing)
        self.stdout.write(f"Salinan siap: {ready}; belum dibuat: {', '.join(missing) or '-'}")
        if not ops.real_file_status().get("ada"):
            self.stdout.write("artikel_nyata.json belum ada: unggah lewat /kontrol/ sebelum reset.")

    def do_reset(self, targets, anchor, options):
        copies = self._existing(targets, options, participants_only=True)
        if not copies:
            self.stdout.write("Tidak ada salinan yang perlu dibuat.")
            return
        real = ops.real_file_status()
        if not real.get("valid"):
            raise CommandError(
                "artikel_nyata.json belum ada atau tidak lengkap di "
                f"{real.get('path')}. Unggah dulu lewat /kontrol/."
            )
        self.stdout.write(f"Reset {len(copies)} salinan, D0 = {anchor} (paralel {options['paralel']}).")
        results = ops.reset_many(copies, anchor, options["paralel"], write=self.stdout.write)
        self._summary(results)

    def do_reset_satu(self, targets, anchor, options):
        if len(targets) != 1:
            raise CommandError("reset-satu butuh tepat satu --salinan.")
        result = ops.reset_one(targets[0], anchor)
        self.stdout.write(json.dumps(result, ensure_ascii=False))

    def do_verify(self, targets, anchor, options):
        copies = self._existing(targets, options)
        results = []
        for copy in copies:
            if not multi.db_path(copy).exists():
                result = {"copy": copy, "error": "salinan belum dibuat"}
            else:
                result = ops.verify(copy)
            results.append(result)
            self.stdout.write(ops.summary_line(result))
        self._summary(results, header=False)

    def do_ekspor(self, targets, anchor, options):
        from pathlib import Path

        copies = self._existing(targets, options)
        folder = Path(options["keluar"]) if options.get("keluar") else (
            multi.data_dir() / "ekspor" / ops.stamp()
        )
        folder.mkdir(parents=True, exist_ok=True)
        extension = "zip" if options["format"] == "csv" else "xlsx"
        for copy in copies:
            if not multi.db_path(copy).exists():
                self.stdout.write(f"{copy}: belum dibuat, dilewati")
                continue
            target = folder / f"hasil_{copy}.{extension}"
            target.write_bytes(ops.export_bytes(copy, options["format"]))
            self.stdout.write(f"{copy}: {target}")

    def _summary(self, results, header=True):
        failed = [r for r in results if r.get("error") or r.get("gagal")]
        if header:
            self.stdout.write("")
            self.stdout.write("Ringkasan:")
            for result in results:
                self.stdout.write("  " + ops.summary_line(result))
        self.stdout.write(ops.fingerprint_report(results))
        if failed:
            for result in failed:
                for line in result.get("gagal_rincian", [])[:5]:
                    self.stdout.write(f"  {result['copy']}: {line}")
            raise CommandError(f"{len(failed)} salinan belum lolos: " + ", ".join(r["copy"] for r in failed))
        self.stdout.write(self.style.SUCCESS(f"{len(results)} salinan lolos."))
