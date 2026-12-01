import hashlib
import html
import re
from dataclasses import dataclass

from django.db import IntegrityError, transaction

from apps.articles.models import Article
from apps.sources.models import Source
from apps.sources.services import validate_source_url

from .dto import ArticlePayload


MIN_TITLE_LENGTH = 10
MIN_CONTENT_LENGTH = 100


@dataclass(frozen=True)
class IngestionResult:
    article: Article | None
    created: bool
    status: str
    reason: str = ""


def clean_text(value: str) -> str:
    if not value:
        return ""

    # Beberapa feed mengirim entity HTML mentah (mis. "&nbsp;") di isi teks.
    value = html.unescape(value)
    value = value.replace("\xa0", " ")
    value = re.sub(r"\s+", " ", value)

    return value.strip()


# Teks pembuka/menu situs yang ikut terambil dan bukan isi berita.
BOILERPLATE_PATTERNS = (
    # US CDC Emerging Infectious Diseases (early release)
    re.compile(
        r"^\s*Disclaimer:\s*Early release articles are not considered as final "
        r"versions\..*?officially released\.\s*",
        flags=re.IGNORECASE | re.DOTALL,
    ),
    re.compile(r"\bCite This Article\s+Citation for Media\s*", flags=re.IGNORECASE),
    re.compile(r"\bSuggested citation for this article\s*", flags=re.IGNORECASE),
)

# Menu navigasi Liputan6 ("LAINNYA Saham ... ") sebelum "Liputan6.com, <Kota> -".
LIPUTAN6_MENU_PATTERN = re.compile(
    r"^\s*LAINNYA\b.*?(?=Liputan6\.com,\s)",
    flags=re.DOTALL,
)


def strip_article_boilerplate(content: str) -> str:
    if not content:
        return content or ""
    # Entity HTML mentah (mis. "&nbsp;") dari data lama.
    cleaned = html.unescape(content).replace("\xa0", " ")
    for pattern in BOILERPLATE_PATTERNS:
        cleaned = pattern.sub("", cleaned)
    cleaned = LIPUTAN6_MENU_PATTERN.sub("", cleaned, count=1)
    return cleaned.strip()


def normalize_title_key(title: str) -> str:
    key = re.sub(r"[^a-z0-9]+", " ", (title or "").casefold()).strip()
    # Beberapa situs (mis. e-paper) menambah angka urut di akhir judul.
    return re.sub(r"\s+\d{1,2}$", "", key)


def _content_words(content: str) -> set[str]:
    words = re.sub(r"[^a-z0-9]+", " ", (content or "").casefold()[:2000]).split()
    return {word for word in words if len(word) > 3}


def _content_similarity(left: str, right: str) -> float:
    """Kemiripan kata (Jaccard) isi awal; tahan terhadap header/menu e-paper."""
    a, b = _content_words(left), _content_words(right)
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def find_probable_duplicate(*, source, title: str, content: str, exclude_pk=None):
    """Artikel lain dari sumber sama dengan judul sama dan isi awal mirip.

    Menangkap berita yang sama di URL berbeda (versi e-paper, parameter URL,
    atau republikasi) yang lolos dari pemeriksaan URL dan hash isi.
    """
    key = normalize_title_key(title)
    if len(key) < 15:
        return None
    candidates = Article.objects.filter(source=source).only(
        "pk", "title", "content_text"
    )
    if exclude_pk is not None:
        candidates = candidates.exclude(pk=exclude_pk)
    first_word = key.split(" ", 1)[0]
    for candidate in candidates.filter(title__icontains=first_word):
        if normalize_title_key(candidate.title) != key:
            continue
        if _content_similarity(content, candidate.content_text) >= 0.7:
            return candidate
    return None


def _with_relevance_check(metadata, *, title: str, content: str) -> dict:
    """Tambahkan penilaian relevansi tanpa pernah menggagalkan ingest."""
    metadata = dict(metadata or {})
    try:
        from apps.entities.relevance import (
            RELEVANCE_METADATA_KEY,
            relevance_metadata,
        )

        metadata[RELEVANCE_METADATA_KEY] = relevance_metadata(
            title=title,
            content=content,
        )
    except Exception:  # noqa: BLE001 - relevansi hanya alat bantu triase
        pass
    return metadata


def create_content_hash(
    title: str,
    content: str,
) -> str:
    normalized_text = f"{clean_text(title)}\n{clean_text(content)}".lower()

    return hashlib.sha256(
        normalized_text.encode("utf-8")
    ).hexdigest()


def validate_payload(
    payload: ArticlePayload,
) -> tuple[bool, str]:
    title = clean_text(payload.title)
    content = clean_text(payload.content)

    if not payload.source_code.strip():
        return False, "Kode sumber tidak boleh kosong."

    if not payload.url.strip():
        return False, "URL tidak boleh kosong."

    if len(title) < MIN_TITLE_LENGTH:
        return False, "Judul artikel terlalu pendek."

    if len(content) < MIN_CONTENT_LENGTH:
        return False, "Isi artikel terlalu pendek."

    return True, ""


@transaction.atomic
def ingest_article(
    payload: ArticlePayload,
) -> IngestionResult:
    is_payload_valid, payload_reason = validate_payload(payload)

    if not is_payload_valid:
        return IngestionResult(
            article=None,
            created=False,
            status="rejected",
            reason=payload_reason,
        )

    try:
        source = Source.objects.get(
            code=payload.source_code,
        )
    except Source.DoesNotExist:
        return IngestionResult(
            article=None,
            created=False,
            status="rejected",
            reason="Sumber tidak terdaftar.",
        )

    url_validation = validate_source_url(
        source,
        payload.url,
    )

    if not url_validation.is_valid:
        return IngestionResult(
            article=None,
            created=False,
            status="rejected",
            reason=url_validation.reason,
        )

    title = clean_text(payload.title)
    content = strip_article_boilerplate(clean_text(payload.content))
    excerpt = strip_article_boilerplate(clean_text(payload.excerpt))
    author = clean_text(payload.author)

    content_hash = create_content_hash(
        title=title,
        content=content,
    )

    existing_by_url = Article.objects.filter(
        normalized_url=url_validation.normalized_url,
    ).first()

    if existing_by_url:
        return IngestionResult(
            article=existing_by_url,
            created=False,
            status="duplicate",
            reason="Artikel dengan URL yang sama sudah tersimpan.",
        )

    existing_by_content = Article.objects.filter(
        source=source,
        content_hash=content_hash,
    ).first()

    if existing_by_content:
        return IngestionResult(
            article=existing_by_content,
            created=False,
            status="duplicate",
            reason="Artikel dengan isi yang sama sudah tersimpan.",
        )

    near_duplicate = find_probable_duplicate(
        source=source,
        title=title,
        content=content,
    )
    if near_duplicate:
        return IngestionResult(
            article=near_duplicate,
            created=False,
            status="duplicate",
            reason=(
                "Artikel dengan judul dan isi yang hampir sama sudah tersimpan "
                "(URL berbeda)."
            ),
        )

    try:
        article = Article.objects.create(
            source=source,
            original_url=payload.url,
            normalized_url=url_validation.normalized_url,
            title=title,
            content_text=content,
            excerpt=excerpt,
            author=author,
            published_at=payload.published_at,
            content_hash=content_hash,
            processing_status=Article.ProcessingStatus.VALIDATED,
            raw_metadata=_with_relevance_check(
                payload.metadata,
                title=title,
                content=content,
            ),
        )
    except IntegrityError:
        existing_article = Article.objects.filter(
            normalized_url=url_validation.normalized_url,
        ).first()

        return IngestionResult(
            article=existing_article,
            created=False,
            status="duplicate",
            reason="Artikel sudah tersimpan oleh proses lain.",
        )

    return IngestionResult(
        article=article,
        created=True,
        status="created",
        reason="Artikel berhasil disimpan.",
    )