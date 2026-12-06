"""Menjelaskan kenapa Peta Sebaran / Peta Ancaman kosong.

Menghitung fakta artikel langkah demi langkah memakai syarat yang sama
dengan halaman Peta Sebaran, lalu status Peringatan Dini untuk Peta
Ancaman. Hanya membaca database.

    python manage.py diagnose_maps
"""
from collections import Counter

from django.core.management.base import BaseCommand
from django.db.models import Exists, OuterRef

from apps.articles.models import Article
from apps.dashboard.views import case_event_information_q
from apps.assessments.models import ArticleValidationAssessment, EarlyWarning
from apps.entities.models import (
    ArticleDisease,
    ArticleFact,
    ArticleLocation,
    ValidationStatus,
)

REVIEWED = (ValidationStatus.VALIDATED, ValidationStatus.CORRECTED)


class Command(BaseCommand):
    help = "Hitung syarat data Peta Sebaran dan Peta Ancaman langkah demi langkah."

    def handle(self, *args, **options):
        out = self.stdout.write
        out("== Peta Sebaran (dari Fakta Artikel) ==")
        qs = ArticleFact.objects.all()
        steps = [
            ("Semua fakta", {}),
            ("punya tanggal kejadian", {"event_date__isnull": False}),
            ("punya lokasi", {"location__isnull": False}),
            ("lokasi di Indonesia", {"location__country_code": "ID"}),
            ("jumlah kasus > 0", {"case_count__gt": 0}),
            ("fakta divalidasi/dikoreksi", {"validation_status__in": REVIEWED}),
            (
                "artikel lolos Validasi Artikel",
                {
                    "article__validation_assessment__validation_status":
                        ArticleValidationAssessment.ValidationStatus.VALIDATED
                },
            ),
        ]
        for label, flt in steps:
            qs = qs.filter(**flt)
            out(f"  {qs.count():>6}  {label}")
        qs = qs.filter(case_event_information_q())
        out(f"  {qs.count():>6}  jenis informasi = kejadian kasus atau belum diklasifikasikan")

        qs = qs.exclude(article__processing_status=Article.ProcessingStatus.REJECTED)
        out(f"  {qs.count():>6}  artikel tidak ditolak")
        qs = qs.annotate(
            reviewed_disease=Exists(ArticleDisease.objects.filter(
                article_id=OuterRef("article_id"), disease_id=OuterRef("disease_id"),
                is_primary=True, validation_status__in=REVIEWED,
            )),
            reviewed_location=Exists(ArticleLocation.objects.filter(
                article_id=OuterRef("article_id"), location_id=OuterRef("location_id"),
                is_primary=True, validation_status__in=REVIEWED,
            )),
        )
        qs = qs.filter(reviewed_disease=True)
        out(f"  {qs.count():>6}  penyakit utama artikel sudah ditinjau dan sama")
        qs = qs.filter(reviewed_location=True)
        out(f"  {qs.count():>6}  lokasi utama artikel sudah ditinjau dan sama  <- tampil di peta")

        out("\n  Jenis informasi artikel (information_type_review.category):")
        cats = Counter(
            (meta or {}).get("information_type_review", {}).get("category") or "(kosong)"
            for meta in Article.objects.values_list("raw_metadata", flat=True)
        )
        for cat, n in cats.most_common():
            out(f"  {n:>6}  {cat}")

        out("\n  Status fakta:")
        for row in Counter(ArticleFact.objects.values_list("validation_status", flat=True)).most_common():
            out(f"  {row[1]:>6}  {row[0]}")

        out("\n== Peta Ancaman (dari Peringatan Dini) ==")
        for status, n in Counter(EarlyWarning.objects.values_list("status", flat=True)).most_common():
            out(f"  {n:>6}  {status}")
        out(
            f"  Tampil sebagai aktif: status {EarlyWarning.Status.ISSUED}; "
            f"status {EarlyWarning.Status.CLOSED} tampil sebagai riwayat "
            "(otomatis bila tidak ada yang aktif)."
        )
