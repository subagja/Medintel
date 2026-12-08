"""Penilaian relevansi artikel terhadap surveilans penyakit.

Filter awal crawler (``evaluate_cheap_filter``) meloloskan artikel begitu
ada satu nama penyakit di 5000 karakter pertama. Dalam praktik itu terlalu
longgar: nama penyakit sering hanya muncul di daftar "berita terkait",
tag halaman, kredit foto (AFP), atau kata umum ("lidi nipah"), sehingga
antrean validasi penuh artikel non-kesehatan.

Modul ini TIDAK menolak/menghapus artikel. Hasilnya dipakai untuk
memisahkan artikel "relevansi rendah" dari antrean utama; analis tetap
bisa membuka dan memulihkannya.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from apps.entities.eligibility import (
    _phrase_pattern,
    extract_count_mentions,
    get_disease_term_index,
    normalize_text,
)

# Kata yang menandakan konteks kesehatan/epidemiologi di sekitar nama
# penyakit. Sengaja tidak memuat kata yang terlalu umum seperti "warga".
HEALTH_CONTEXT_PATTERN = re.compile(
    r"(?<!\w)(?:"
    r"kasus|pasien|penderita|penyakit|virus|bakteri|parasit|infeksi|"
    r"terinfeksi|wabah|klb|kejadian luar biasa|outbreak|epidemi\w*|"
    r"pandemi\w*|endemi\w*|terjangkit|tertular|penularan|menular|gejala|"
    r"vaksin\w*|imunisasi|dinkes|dinas kesehatan|kemenkes|"
    r"kementerian kesehatan|puskesmas|rumah sakit|rsud|dirawat|"
    r"meninggal|kematian|suspek|positif|surveilans|demam|diare|"
    r"diagnos\w*|zoonosis|zoonotik|hewan penular|gigitan|"
    r"cases?|patients?|disease|infect\w*|transmission|deaths?|died|"
    r"vaccin\w*|health|hospitali[sz]\w*|epidemic|pandemic|fever|"
    r"symptoms?|confirmed|suspected|\w*virus\w*|pathogen\w*|surveillance|"
    r"varian|variants?|influenza|unggas|avian|lumpuh\w*|paralysis|flaccid|"
    r"polio\w*|ensefalitis|encephalitis|tuberkulosis|tbc|"
    r"cas|maladie|épidémie|santé|décès"
    r")(?!\w)",
    flags=re.IGNORECASE,
)

# Topik kesehatan di judul yang bukan nama penyakit (mis. "Wabah ISPA",
# "Kasus Keracunan", "Percepatan Imunisasi").
TITLE_HEALTH_TOPIC_PATTERN = re.compile(
    r"(?<!\w)(?:keracunan|ispa|kesehatan|sehat|threats? report|"
    r"vaccine update|immuni[sz]ation|\w*virus\w*|zoonotic|"
    r"varian|variants?|emergence)(?!\w)",
    flags=re.IGNORECASE,
)

# Alias penyakit yang juga kata/singkatan umum: "AI" (kecerdasan buatan),
# "AFP" (kantor berita), "nipah" (pohon/lidi nipah, Mal Nipah), "TB", dll.
AMBIGUOUS_DISEASE_TERMS = frozenset({
    "ai", "afp", "tb", "je", "ims", "sti", "nipah", "mr", "hfmd", "ili",
})


AMBIGUOUS_ACRONYMS = AMBIGUOUS_DISEASE_TERMS - {"nipah"}


def is_ambiguous_disease_term(term: str) -> bool:
    return (term or "").strip().casefold() in AMBIGUOUS_DISEASE_TERMS


def ambiguous_disease_match_ok(text: str, start: int, end: int) -> bool:
    """Alias ambigu hanya diterima bila ada konteks kesehatan di dekatnya.

    Singkatan juga harus ditulis kapital (mis. "AFP", bukan "Afp"/"ai").
    """
    matched = text[start:end].strip()
    if matched.casefold() in AMBIGUOUS_ACRONYMS and not matched.isupper():
        return False
    window = text[max(0, start - CONTEXT_RADIUS):start] + " " + text[end:end + CONTEXT_RADIUS]
    return bool(HEALTH_CONTEXT_PATTERN.search(window))


PREVIEW_CHARS = 5000
CONTEXT_RADIUS = 160
CLUSTER_GAP = 250
LEAD_CHARS = 1200
COUNT_RADIUS = 300


@dataclass(frozen=True)
class RelevanceResult:
    is_relevant: bool
    reason: str
    disease_in_title: bool = False
    contextual_clusters: int = 0
    raw_mentions: int = 0

    def as_metadata(self) -> dict:
        return {
            "is_relevant": self.is_relevant,
            "reason": self.reason,
            "disease_in_title": self.disease_in_title,
            "contextual_clusters": self.contextual_clusters,
            "raw_mentions": self.raw_mentions,
            "version": 1,
        }


RELEVANCE_METADATA_KEY = "relevance_check"


def low_relevance_q():
    """Q untuk artikel yang dinilai relevansi rendah (raw_metadata)."""
    from django.db.models import Q

    return Q(raw_metadata__relevance_check__is_relevant=False)


def normal_relevance_q():
    """Q kebalikan low_relevance_q; artikel yang belum dinilai ikut di sini."""
    from django.db.models import Q

    return Q(raw_metadata__relevance_check__is_relevant=True) | Q(
        raw_metadata__relevance_check__isnull=True
    )


def relevance_metadata(*, title: str, content: str) -> dict:
    return evaluate_article_relevance(title=title, content=content).as_metadata()


def apply_relevance_check(article, *, save: bool = True) -> dict:
    """Hitung dan simpan hasil relevansi ke raw_metadata artikel.

    Keputusan manual analis (``manual_override``) tidak ditimpa.
    """
    metadata = dict(article.raw_metadata or {})
    current = metadata.get(RELEVANCE_METADATA_KEY) or {}
    if current.get("manual_override"):
        return current
    result = relevance_metadata(title=article.title, content=article.content_text)
    metadata[RELEVANCE_METADATA_KEY] = result
    article.raw_metadata = metadata
    if save:
        article.save(update_fields=["raw_metadata", "updated_at"])
    return result


def _all_disease_spans(text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for term, _disease_id, _name in get_disease_term_index():
        for match in _phrase_pattern(term).finditer(text):
            start, end = match.span()
            if any(start < e and end > s for s, e in spans):
                continue
            spans.append((start, end))
    return sorted(spans)


def _has_health_context(text: str, start: int, end: int) -> bool:
    window = text[max(0, start - CONTEXT_RADIUS):start] + " " + text[end:end + CONTEXT_RADIUS]
    return bool(HEALTH_CONTEXT_PATTERN.search(window))


def evaluate_article_relevance(*, title: str, content: str) -> RelevanceResult:
    normalized_title = normalize_text(title or "")
    text = normalize_text(f"{title or ''}\n{(content or '')[:PREVIEW_CHARS]}")
    title_length = len(normalized_title)

    spans = _all_disease_spans(text)
    if not spans:
        return RelevanceResult(
            is_relevant=False,
            reason="Tidak ada nama penyakit surveilans di judul maupun isi awal artikel.",
        )

    contextual = [
        (start, end)
        for start, end in spans
        if _has_health_context(text, start, end)
    ]

    # Nama penyakit di judul hanya dihitung bila ada konteks kesehatan
    # (mencegah "Mal Nipah Makassar Terbakar" lolos karena kata "nipah").
    if any(start <= title_length for start, _end in contextual):
        return RelevanceResult(
            is_relevant=True,
            reason="Nama penyakit disebut di judul.",
            disease_in_title=True,
            contextual_clusters=0,
            raw_mentions=len(spans),
        )

    title_is_health_topic = bool(
        HEALTH_CONTEXT_PATTERN.search(normalized_title)
        or TITLE_HEALTH_TOPIC_PATTERN.search(normalized_title)
    )
    if title_is_health_topic and contextual:
        return RelevanceResult(
            is_relevant=True,
            reason="Judul bertopik kesehatan dan penyakit dibahas di isi artikel.",
            contextual_clusters=1,
            raw_mentions=len(spans),
        )

    clusters: list[list[tuple[int, int]]] = []
    for span in contextual:
        if clusters and span[0] - clusters[-1][-1][1] <= CLUSTER_GAP:
            clusters[-1].append(span)
        else:
            clusters.append([span])

    if len(clusters) >= 2:
        return RelevanceResult(
            is_relevant=True,
            reason="Penyakit dibahas berulang dalam konteks kesehatan.",
            contextual_clusters=len(clusters),
            raw_mentions=len(spans),
        )

    if len(clusters) == 1:
        first_start = clusters[0][0][0]
        last_end = clusters[0][-1][1]
        counts = extract_count_mentions(text)
        near_count = any(
            count.start <= last_end + COUNT_RADIUS
            and count.end >= first_start - COUNT_RADIUS
            for count in counts
        )
        if first_start <= title_length + LEAD_CHARS and near_count:
            return RelevanceResult(
                is_relevant=True,
                reason="Penyakit disebut di paragraf awal bersama angka kejadian.",
                contextual_clusters=1,
                raw_mentions=len(spans),
            )
        return RelevanceResult(
            is_relevant=False,
            reason=(
                "Penyakit hanya disebut sekali sambil lalu (bukan topik utama "
                "artikel)."
            ),
            contextual_clusters=1,
            raw_mentions=len(spans),
        )

    return RelevanceResult(
        is_relevant=False,
        reason=(
            "Nama penyakit muncul tanpa konteks kesehatan (mis. daftar berita "
            "terkait, tag, kredit foto, atau kata umum)."
        ),
        contextual_clusters=0,
        raw_mentions=len(spans),
    )
