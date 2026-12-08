from django.core.management.base import BaseCommand

from apps.articles.models import Article
from apps.crawlers.html_parser import (
    extract_published_at_from_lead,
    parse_article_html,
)


class Command(BaseCommand):
    help = (
        "Isi tanggal terbit artikel yang masih kosong. Pertama dari baris "
        "pembuka isi artikel; dengan --fetch juga mengambil ulang halaman "
        "(menghormati robots.txt) untuk membaca metadata tanggalnya. "
        "Default dry run; pakai --apply untuk menyimpan."
    )

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--fetch", action="store_true")

    def handle(self, *args, **options):
        from apps.crawlers.http_client import CrawlerHttpClient

        found = missing = 0
        articles = (
            Article.objects.filter(published_at__isnull=True)
            .select_related("source")
            .order_by("source__name")
        )
        for article in articles:
            published_at = extract_published_at_from_lead(article.content_text)
            source_label = "lead_text"

            if published_at is None and options["fetch"]:
                try:
                    with CrawlerHttpClient(article.source) as client:
                        page = client.get_html(article.original_url)
                    parsed = parse_article_html(
                        html=page.text,
                        page_url=page.final_url,
                    )
                    published_at = parsed.published_at
                    source_label = parsed.metadata.get(
                        "published_at_source"
                    ) or "html_metadata"
                except Exception as exc:  # noqa: BLE001
                    self.stderr.write(f"Lewati {article.original_url}: {exc}")

            if published_at is None:
                missing += 1
                continue

            found += 1
            self.stdout.write(
                f"{article.source} | {published_at:%Y-%m-%d %H:%M} | {article.title[:70]}"
            )
            if options["apply"]:
                metadata = dict(article.raw_metadata or {})
                metadata["published_at_source"] = f"backfill:{source_label}"
                article.published_at = published_at
                article.raw_metadata = metadata
                article.save(update_fields=["published_at", "raw_metadata", "updated_at"])

        mode = "disimpan" if options["apply"] else "dry run, belum disimpan"
        self.stdout.write(
            self.style.SUCCESS(
                f"{found} tanggal terbit ditemukan, {missing} masih kosong ({mode})."
            )
        )
