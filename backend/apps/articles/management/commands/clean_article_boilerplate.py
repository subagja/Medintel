from django.core.management.base import BaseCommand

from apps.articles.models import Article
from apps.entities.relevance import apply_relevance_check
from apps.ingestion.services import strip_article_boilerplate


class Command(BaseCommand):
    help = (
        "Buang teks pembuka/menu situs (disclaimer CDC EID, menu Liputan6) "
        "dari isi artikel yang sudah tersimpan, lalu nilai ulang relevansinya. "
        "Default hanya menampilkan ringkasan; pakai --apply untuk menyimpan."
    )

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        changed = 0
        removed_chars = 0
        for article in Article.objects.only(
            "pk", "title", "content_text", "excerpt", "raw_metadata", "updated_at"
        ).iterator(chunk_size=200):
            content = strip_article_boilerplate(article.content_text)
            excerpt = strip_article_boilerplate(article.excerpt)
            if content == article.content_text and excerpt == article.excerpt:
                continue
            changed += 1
            removed_chars += len(article.content_text) - len(content)
            if options["apply"]:
                article.content_text = content
                article.excerpt = excerpt
                apply_relevance_check(article, save=False)
                article.save(
                    update_fields=["content_text", "excerpt", "raw_metadata", "updated_at"]
                )

        mode = "disimpan" if options["apply"] else "dry run, belum disimpan"
        self.stdout.write(
            self.style.SUCCESS(
                f"{changed} artikel dibersihkan ({removed_chars} karakter boilerplate; {mode})."
            )
        )
