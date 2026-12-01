from django.core.management.base import BaseCommand
from django.db import transaction

from apps.entities.models import ArticleFact, ExtractionMethod, ValidationStatus


class Command(BaseCommand):
    help = (
        "Hapus fakta otomatis yang kosong: hasil rule-based, belum ditinjau, "
        "tanpa angka (kasus/kematian/dirawat/sembuh) dan tanpa tren. Fakta yang "
        "sudah ditinjau atau dipakai sebagai bukti indikator tidak disentuh. "
        "Default dry run; pakai --apply untuk benar-benar menghapus."
    )

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        empty = ArticleFact.objects.filter(
            extraction_method=ExtractionMethod.RULE_BASED,
            validation_status=ValidationStatus.UNREVIEWED,
            case_count__isnull=True,
            death_count__isnull=True,
            recovery_count__isnull=True,
            hospitalized_count__isnull=True,
            trend=ArticleFact.Trend.UNKNOWN,
            indicator_evidences__isnull=True,
        )
        total = empty.count()

        if not options["apply"]:
            self.stdout.write(
                self.style.WARNING(
                    f"{total} fakta kosong akan dihapus (dry run). "
                    "Jalankan lagi dengan --apply untuk menghapus."
                )
            )
            return

        with transaction.atomic():
            deleted, _ = ArticleFact.objects.filter(
                pk__in=list(empty.values_list("pk", flat=True))
            ).delete()

        self.stdout.write(self.style.SUCCESS(f"{deleted} fakta kosong dihapus."))
