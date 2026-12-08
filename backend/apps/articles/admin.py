from django.contrib import admin
from django.db.models import F

from .models import Article
from apps.entities.models import (
    ArticleDisease,
    ArticleFact,
    ArticleLocation,
)


class ArticleDiseaseInline(admin.TabularInline):
    model = ArticleDisease
    extra = 0


class ArticleLocationInline(admin.TabularInline):
    model = ArticleLocation
    extra = 0


class ArticleFactInline(admin.TabularInline):
    model = ArticleFact
    extra = 0


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    inlines = [
        ArticleDiseaseInline,
        ArticleLocationInline,
        ArticleFactInline,
    ]

    list_display = (
        "title",
        "source",
        "published_at",
        "processing_status",
        "crawled_at",
    )

    list_filter = (
        "source",
        "processing_status",
        "published_at",
        "crawled_at",
    )

    search_fields = (
        "title",
        "original_url",
        "normalized_url",
        "content_text",
        "content_hash",
    )

    readonly_fields = (
        "id",
        "content_hash",
        "crawled_at",
        "created_at",
        "updated_at",
    )

    date_hierarchy = "published_at"

    ordering = (
        F("published_at").desc(nulls_last=True),
        "-crawled_at",
    )

    list_select_related = (
        "source",
    )