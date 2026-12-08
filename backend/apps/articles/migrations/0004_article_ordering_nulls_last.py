import django.db.models.expressions
from django.db import migrations


class Migration(migrations.Migration):
    """Hanya ubah Meta.ordering (tanpa perubahan skema database)."""

    dependencies = [
        ("articles", "0003_alter_article_locations_app"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="article",
            options={
                "ordering": [
                    django.db.models.expressions.OrderBy(
                        django.db.models.expressions.F("published_at"),
                        descending=True,
                        nulls_last=True,
                    ),
                    "-crawled_at",
                ],
            },
        ),
    ]
