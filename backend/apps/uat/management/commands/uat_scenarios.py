"""Ekspor bahan instrumen dari data beku ke folder uat/.

    python manage.py uat_scenarios                 # skenario, kunci, panduan ahli
    python manage.py uat_scenarios --with-results  # + hasil daftar periksa Instrumen F

Berkas:
- SKENARIO_UAT.md / .csv      Instrumen B: UAT 01-05 dengan kasus dan instruksi
                              terisi (boleh dibawa observer; tanpa kunci).
- KUNCI_JAWABAN_UAT.md        Kunci kasus K-01..K-05 (hanya untuk peneliti).
- PANDUAN_VALIDASI_AHLI.md    Instrumen A: letak tiap butir di aplikasi.
- DAFTAR_PERIKSA_F[_Px].md    Instrumen F: hasil pemeriksaan otomatis.
"""
import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.uat.mode import uat_copy
from apps.uat.scenarios import (
    CASES,
    EXPERT_GUIDE,
    UAT_SCENARIOS,
    anchor_date,
    dataset_fingerprint,
    resolve,
    run_checks,
    signal_of,
)
from apps.uat.seed import users_for_copy


def _cell(value):
    return str(value).replace("|", "/").replace("\n", " ")


def _table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(_cell(v) for v in row) + " |" for row in rows]
    return lines


class Command(BaseCommand):
    help = "Ekspor skenario UAT, kunci jawaban, panduan ahli, dan daftar periksa ke uat/."

    def add_arguments(self, parser):
        parser.add_argument("--output-dir", default=str(Path(settings.BASE_DIR) / "uat"))
        parser.add_argument("--with-results", action="store_true",
                            help="Jalankan daftar periksa Instrumen F dan simpan hasilnya.")

    def handle(self, *args, **options):
        out = Path(options["output_dir"])
        out.mkdir(parents=True, exist_ok=True)
        anchor = anchor_date()
        header = (
            f"Data beku D0 = {anchor:%d-%m-%Y} (tanggal reset). Kasus uji "
            + ", ".join(c.code for c in CASES if c.real)
            + " memakai artikel nyata dari database penelitian (nama warga disamarkan); "
            "kasus lain dan artikel latar (LT/BG/IN) adalah simulasi (*.uat.example), "
            "bukan berita nyata."
        )

        # ---------------- Instrumen B
        rows = []
        for s in UAT_SCENARIOS:
            sig = signal_of(s.case)
            rows.append({
                "Skenario": f"{s.id}. {s.title}",
                "Tujuan": s.goal,
                "Kasus uji": f"{s.case} ({sig.code if sig else '-'})",
                "Instruksi kepada peserta": "“" + resolve(s.instruction, anchor) + "”",
                "Kriteria berhasil": " • ".join(resolve(c, anchor) for c in s.criteria),
            })
        csv_path = out / "SKENARIO_UAT.csv"
        with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter=";")
            writer.writeheader()
            writer.writerows(rows)
        md = [
            "# Instrumen B. Skenario UAT Episteme-ID (data beku)",
            "",
            header,
            "",
            "Isi instruksi sudah disesuaikan dengan kasus uji pada salinan kerja. "
            "Kunci jawaban ada di KUNCI_JAWABAN_UAT.md (jangan diberikan kepada peserta).",
            "",
            "## Akun",
            "",
        ]
        md += _table(
            ["Akun", "Peran", "Kegunaan"],
            [(u.username, u.role, u.purpose) for u in users_for_copy("P1")],
        )
        md += [
            "",
            "Akun peserta_p1 .. peserta_p5 hanya ada di salinan kerjanya sendiri "
            "(P1..P5 memakai database terpisah).",
            "",
            "## Skenario",
            "",
        ]
        md += _table(list(rows[0]), [list(r.values()) for r in rows])
        (out / "SKENARIO_UAT.md").write_text("\n".join(md) + "\n", encoding="utf-8")

        # ---------------- Kunci jawaban
        keys = [
            "# Kunci Jawaban Kasus Uji K-01 sampai K-05",
            "",
            "**Hanya untuk peneliti/observer. Jangan diperlihatkan kepada peserta.**",
            "",
            header,
            "",
        ]
        for item in CASES:
            sig = signal_of(item.fixture)
            keys += [
                f"## {item.code} ({item.scenario}) – {item.disease}, {item.region}",
                "",
                f"- Indikasi: **{sig.code if sig else '-'}**, artikel terbit {resolve('{pub:' + item.fixture + '}', anchor)}",
                f"- Ringkasan bukti: {resolve(item.summary, anchor)}",
                f"- Status awal: **{item.key_status}**",
                f"- Status validasi yang tepat: {item.key_validation}",
                f"- Tindak lanjut yang tepat: {item.key_follow_up}",
                f"- Tingkat lokasi: {item.key_location_level}",
                f"- Catatan kunci: {resolve(item.key_notes, anchor)}",
                "",
            ]
        (out / "KUNCI_JAWABAN_UAT.md").write_text("\n".join(keys) + "\n", encoding="utf-8")

        # ---------------- Instrumen A
        guide = [
            "# Panduan Butir Validasi Ahli (Instrumen A) di Episteme-ID",
            "",
            header,
            "",
            "Ahli masuk dengan akun pakar_1 / pakar_2 / pakar_3 (peran Reviewer) atau "
            "uat_pimpinan untuk melihat tampilan hanya-baca.",
            "",
        ]
        guide += _table(
            ["Bagian", "Butir", "Yang dinilai", "Letak di aplikasi", "Kasus uji / contoh data"],
            [(b, n, what, where, resolve(example, anchor)) for b, n, what, where, example in EXPERT_GUIDE],
        )
        (out / "PANDUAN_VALIDASI_AHLI.md").write_text("\n".join(guide) + "\n", encoding="utf-8")

        written = ["SKENARIO_UAT.md", "SKENARIO_UAT.csv", "KUNCI_JAWABAN_UAT.md", "PANDUAN_VALIDASI_AHLI.md"]

        # ---------------- Instrumen F
        if options["with_results"]:
            copy = uat_copy()
            fingerprint, _ = dataset_fingerprint()
            lines = [
                f"# Instrumen F. Daftar Periksa Uji Coba Skenario{(' – salinan ' + copy) if copy else ''}",
                "",
                header,
                f"Sidik data: `{fingerprint}` (harus sama di semua salinan yang direset dengan D0 yang sama).",
                "",
            ]
            table_rows = []
            for item, ok, observed in run_checks():
                status = "Manual" if ok is None else ("Lolos" if ok else "BELUM LOLOS")
                table_rows.append((item.group, item.text, status, observed, "[  ]", "[  ]"))
            lines += _table(
                ["Skenario", "Butir pemeriksaan", "Cek otomatis", "Hasil sistem", "Peneliti", "Percobaan"],
                table_rows,
            )
            name = f"DAFTAR_PERIKSA_F{('_' + copy) if copy else ''}.md"
            (out / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
            written.append(name)

        self.stdout.write(self.style.SUCCESS(f"Ditulis ke {out}: " + ", ".join(written)))
