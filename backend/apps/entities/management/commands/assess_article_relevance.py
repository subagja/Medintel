from django.core.management.base import BaseCommand

from apps.articles.models import Article
from apps.entities.relevance import RELEVANCE_METADATA_KEY, apply_relevance_check


class Command(BaseCommand):
    help = (
        "Nilai relevansi artikel terhadap surveilans penyakit dan simpan "
        "hasilnya di raw_metadata.relevance_check. Artikel tidak dihapus; "
        "yang relevansinya rendah dipisah dari antrean validasi utama."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--all",
            action="store_true",
            help="Nilai ulang semua artikel (default: hanya yang belum dinilai).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Hanya tampilkan ringkasan, tidak menyimpan.",
        )

    def handle(self, *args, **options):
        articles = Article.objects.only(
            "pk", "title", "content_text", "raw_metadata", "updated_at"
        ).order_by("pk")
        if not options["all"]:
            articles = articles.filter(
                **{f"raw_metadata__{RELEVANCE_METADATA_KEY}__isnull": True}
            )

        checked = low = 0
        for article in articles.iterator(chunk_size=200):
            result = apply_relevance_check(article, save=not options["dry_run"])
            checked += 1
            if not result.get("is_relevant", True):
                low += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"{checked} artikel dinilai; {low} relevansi rendah"
                + (" (dry run, tidak disimpan)." if options["dry_run"] else ".")
            )
        )
