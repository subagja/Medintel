from django.core.management.base import BaseCommand

from apps.entities.models import ArticleDisease, ExtractionMethod, ValidationStatus
from apps.entities.relevance import (
    ambiguous_disease_match_ok,
    is_ambiguous_disease_term,
)
from apps.entities.services.rule_based import (
    collect_phrase_matches,
    get_disease_phrases,
    normalize_for_matching,
)


class Command(BaseCommand):
    help = (
        "Hapus tag penyakit otomatis (rule-based, belum ditinjau, bukan "
        "penyakit utama) yang hanya berasal dari alias ambigu tanpa konteks "
        "kesehatan, mis. 'AFP' kredit foto atau 'AI' kecerdasan buatan. "
        "Default dry run; pakai --apply untuk menghapus."
    )

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        candidates = (
            ArticleDisease.objects.filter(
                extraction_method=ExtractionMethod.RULE_BASED,
                validation_status=ValidationStatus.UNREVIEWED,
                is_primary=False,
            )
            .select_related("article", "disease")
            .prefetch_related("disease__aliases")
        )

        to_delete = []
        for relation in candidates.iterator(chunk_size=200):
            if not is_ambiguous_disease_term(relation.mention_text):
                continue
            article = relation.article
            text = normalize_for_matching(f"{article.title}\n{article.content_text}")
            matches = collect_phrase_matches(
                text=text,
                phrases=get_disease_phrases(relation.disease),
            )
            if any(
                not is_ambiguous_disease_term(match[0])
                or ambiguous_disease_match_ok(text, match[1], match[2])
                for match in matches
            ):
                continue
            to_delete.append(relation.pk)
            self.stdout.write(
                f"{relation.disease.name} <- '{relation.mention_text}' | {article.title[:70]}".encode("ascii", "replace").decode()
            )

        if options["apply"] and to_delete:
            ArticleDisease.objects.filter(pk__in=to_delete).delete()

        mode = "dihapus" if options["apply"] else "dry run, belum dihapus"
        self.stdout.write(
            self.style.SUCCESS(f"{len(to_delete)} tag penyakit ambigu ({mode}).")
        )
