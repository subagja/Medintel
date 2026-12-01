from django.core.management.base import BaseCommand

from apps.articles.models import Article
from apps.entities.relevance import RELEVANCE_METADATA_KEY
from apps.ingestion.services import find_probable_duplicate


class Command(BaseCommand):
    help = (
        "Tandai artikel duplikat (sumber sama, judul sama, isi awal mirip, URL "
        "berbeda). Artikel yang lebih baru dipindah ke tab Relevansi rendah "
        "dengan alasan duplikat; tidak ada yang dihapus dan analis bisa "
        "mengembalikannya. Artikel yang sudah divalidasi tidak disentuh. "
        "Default dry run; pakai --apply untuk menyimpan."
    )

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        flagged = 0
        seen = set()
        articles = Article.objects.select_related("source").order_by("created_at")
        for article in articles:
            if article.pk in seen:
                continue
            original = find_probable_duplicate(
                source=article.source,
                title=article.title,
                content=article.content_text,
                exclude_pk=article.pk,
            )
            if original is None or original.pk in seen:
                continue
            # Simpan yang lebih dulu tersimpan; tandai yang lebih baru.
            keep, duplicate = sorted([article, original], key=lambda a: a.created_at)
            seen.update({keep.pk, duplicate.pk})
            try:
                status = duplicate.validation_assessment.validation_status
            except Exception:  # noqa: BLE001
                status = "pending"
            if status != "pending":
                continue
            flagged += 1
            self.stdout.write(
                f"Duplikat: {duplicate.title[:70]} ({duplicate.source})".encode(
                    "ascii", "replace"
                ).decode()
            )
            if options["apply"]:
                metadata = dict(duplicate.raw_metadata or {})
                metadata[RELEVANCE_METADATA_KEY] = {
                    "is_relevant": False,
                    "reason": f"Duplikat dari artikel lain dengan judul sama: {keep.original_url}",
                    "duplicate_of": str(keep.pk),
                    "version": 1,
                }
                duplicate.raw_metadata = metadata
                duplicate.save(update_fields=["raw_metadata", "updated_at"])

        mode = "disimpan" if options["apply"] else "dry run, belum disimpan"
        self.stdout.write(self.style.SUCCESS(f"{flagged} artikel duplikat ditandai ({mode})."))
