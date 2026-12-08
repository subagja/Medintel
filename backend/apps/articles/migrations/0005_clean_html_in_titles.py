import html

from django.db import migrations
from django.utils.html import strip_tags


def clean_titles(apps, schema_editor):
    Article = apps.get_model("articles", "Article")
    for article in Article.objects.filter(title__contains="<").only("pk", "title"):
        cleaned = " ".join(html.unescape(strip_tags(article.title)).split())
        if cleaned and cleaned != article.title:
            Article.objects.filter(pk=article.pk).update(title=cleaned)


class Migration(migrations.Migration):
    """Bersihkan tag HTML (mis. <em>) dari judul artikel yang sudah tersimpan."""

    dependencies = [
        ("articles", "0004_article_ordering_nulls_last"),
    ]

    operations = [
        migrations.RunPython(clean_titles, migrations.RunPython.noop),
    ]
