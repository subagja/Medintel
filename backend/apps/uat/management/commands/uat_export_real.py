"""Ekspor isi artikel nyata kasus K-01..K-05 dari database penelitian.

Dijalankan di komputer peneliti (database penelitian, BUKAN database UAT).
Hanya MEMBACA database. Hasilnya berkas lokal uat/data/artikel_nyata.json
(tidak ikut git) yang dibaca `uat_reset` untuk mengisi salinan kerja UAT.

Nama warga (korban, pasien, kontak) disamarkan dengan daftar lokal
uat/data/samaran.json (juga tidak ikut git), sesuai subbab 3.7 naskah:
    {"<id artikel>": [{"cari": "<teks persis>", "ganti": "[korban]"}]}
"""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.uat.corpus import (
    content_digest,
    mask_file_path,
    real_file_path,
    real_specs,
)


def apply_masks(text: str, masks) -> tuple[str, int]:
    count = 0
    # Teks terpanjang dulu agar "Nama Lengkap" diganti sebelum "Nama".
    for item in sorted(masks, key=lambda m: len(m["cari"]), reverse=True):
        found = text.count(item["cari"])
        if found:
            text = text.replace(item["cari"], item["ganti"])
            count += found
    return text, count


def _find(Article, db_id):
    """db_id boleh UUID lengkap atau awalannya (minimal 8 karakter)."""
    if len(db_id) >= 32:
        return Article.objects.filter(pk=db_id).first()
    matches = [pk for pk in Article.objects.values_list("pk", flat=True) if str(pk).startswith(db_id)]
    if len(matches) > 1:
        raise CommandError(f"Awalan id {db_id} tidak unik.")
    return Article.objects.filter(pk=matches[0]).first() if matches else None


def _find_spec(Article, spec):
    """Cari menurut id; bila id berbeda (database lain), cari menurut URL lalu judul."""
    article = _find(Article, spec["db_id"])
    if article is not None:
        return article, ""
    for field in ("original_url", "title"):
        value = spec.get("url" if field == "original_url" else "title")
        if not value:
            continue
        matches = list(Article.objects.filter(**{field: value})[:2])
        if len(matches) == 1:
            return matches[0], f" (ditemukan menurut {'URL' if field == 'original_url' else 'judul'}, id {matches[0].pk})"
    return None, ""


PLACEHOLDER = (
    "[TEKS SEMENTARA - isi artikel asli belum tersedia di komputer ini.]\n\n"
    "Judul: {title}\nSumber: {url}\n\n"
    "Baca artikel lengkap lewat tombol \"Buka artikel sumber\". Teks ini diganti "
    "dengan isi asli setelah ekspor ulang dari database penelitian yang lengkap."
)


class Command(BaseCommand):
    help = (
        "Ekspor isi artikel nyata kasus uji K dari database penelitian ke "
        "uat/data/artikel_nyata.json (hanya membaca database)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--sementara", action="store_true",
            help="Artikel yang tidak ada di database ini diberi teks pengganti berlabel "
                 "(untuk uji coba). Ekspor ulang dari komputer yang lengkap sebelum UAT sungguhan.",
        )

    def handle(self, *args, **options):
        from apps.articles.models import Article

        mask_path = mask_file_path()
        masks = {}
        if mask_path.exists():
            masks = json.loads(mask_path.read_text(encoding="utf-8"))
        else:
            self.stdout.write(self.style.WARNING(
                f"Daftar samaran {mask_path} tidak ada; tidak ada nama yang disamarkan."
            ))

        out = {"exported_at": timezone.now().isoformat(), "articles": {}}
        for spec in real_specs():
            article, found_by = _find_spec(Article, spec)
            if article is None and options.get("sementara"):
                content = PLACEHOLDER.format(title=spec["title"], url=spec["url"])
                out["articles"][spec["db_id"]] = {
                    "key": spec["key"], "title": spec["title"], "url": spec["url"],
                    "published_at": spec.get("published", ""), "content": content,
                    "sha256": content_digest(content), "masked": 0, "sementara": True,
                }
                out.setdefault("sementara", []).append(spec["key"])
                self.stdout.write(self.style.WARNING(
                    f"{spec['key']}: tidak ada di database ini -> TEKS PENGGANTI SEMENTARA"
                ))
                continue
            if article is None:
                raise CommandError(
                    f"{spec['key']}: artikel {spec['db_id']} ({spec['title']}) tidak ada di database ini, "
                    "juga tidak ketemu menurut URL atau judul. Jalankan ekspor-nyata di komputer yang "
                    "database-nya memuat artikel ini, lalu salin uat/data/artikel_nyata.json ke sini."
                )
            own_masks = masks.get(str(article.pk), masks.get(spec["db_id"], []))
            content, masked = apply_masks(article.content_text or "", own_masks)
            missing = [m["cari"] for m in own_masks if m["cari"] not in (article.content_text or "")]
            out["articles"][spec["db_id"]] = {
                "key": spec["key"],
                "title": article.title,
                "url": article.original_url,
                "published_at": article.published_at.isoformat() if article.published_at else "",
                "content": content,
                "sha256": content_digest(content),
                "masked": masked,
            }
            note = f"{spec['key']}: {len(content)} karakter, {masked} nama disamarkan{found_by}"
            if missing:
                note += f", {len(missing)} entri samaran tidak ditemukan"
            if article.title != spec["title"] or article.original_url != spec["url"]:
                note += " (PERINGATAN: judul/URL berbeda dari korpus)"
            self.stdout.write(note)

        path = real_file_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Tersimpan: {path}"))
        if out.get("sementara"):
            self.stdout.write(self.style.WARNING(
                "Teks pengganti sementara untuk: " + ", ".join(out["sementara"])
                + ". Ekspor ulang dari komputer yang lengkap, lalu reset salinan, sebelum UAT sungguhan."
            ))
