"""Skor ancaman dan matriks ancaman x keyakinan (rancangan instrumen penelitian).

Model ini mengikuti Instrumen A, Bagian A1 butir 4-9:

* Empat komponen skor ancaman, masing-masing bernilai 1, 2, atau 3:
  karakter penyakit (35%), besaran kejadian (25%), perkembangan kejadian
  (20%), dan konteks wilayah (20%).
* Skor ancaman = jumlah nilai x bobot, sehingga selalu berada di 1,00-3,00.
* Tingkat ancaman: rendah 1,00-1,69; sedang 1,70-2,29; tinggi 2,30-3,00.
* Aturan langsung-tinggi: kasus pertama penyakit yang belum pernah
  dilaporkan di Indonesia, atau penyakit perhatian kedaruratan internasional,
  langsung tinggi berapa pun skornya.
* Skor ancaman dipisahkan dari tingkat keyakinan sumber. Kombinasi keduanya
  (matriks, Tabel 6) menghasilkan SARAN tindak lanjut untuk analis.

Rubrik, aturan, dan matriks mengikuti naskah proposal Bab III (subbab 3.2.3,
3.2.4; Tabel 5 dan 6). Bobot dan batas masih dapat disesuaikan bersama ahli. Skor hanya alat bantu
prioritas, bukan penetapan kejadian atau dasar penetapan KLB.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# --------------------------------------------------------------------------
# Bobot dan ambang
# --------------------------------------------------------------------------
THREAT_WEIGHTS = {
    "disease_character": 0.35,
    "magnitude": 0.25,
    "development": 0.20,
    "regional_context": 0.20,
}

THREAT_COMPONENT_LABELS = {
    "disease_character": "Karakter penyakit",
    "magnitude": "Besaran kejadian",
    "development": "Perkembangan kejadian",
    "regional_context": "Konteks wilayah",
}

# Batas bawah tiap tingkat (inklusif).
THREAT_MEDIUM_MIN = 1.70
THREAT_HIGH_MIN = 2.30

THREAT_LEVEL_LABELS = {
    "low": "Rendah",
    "medium": "Sedang",
    "high": "Tinggi",
}

# Rubrik nilai 1-3 per komponen (naskah Bab III, Tabel 5). Teks ini tampil
# di formulir assessment.
THREAT_RUBRIC = {
    "disease_character": {
        1: "Penyakit endemis dengan fatalitas rendah.",
        2: "Penyakit potensial KLB yang dipantau SKDR.",
        3: "Penyakit emerging, berfatalitas tinggi, berpotensi kedaruratan, "
           "atau berpotensi disalahgunakan sebagai agen biologis.",
    },
    "magnitude": {
        1: "Kasus tunggal atau sporadis tanpa kematian.",
        2: "Beberapa kasus atau klaster kecil.",
        3: "Klaster besar atau terdapat kematian.",
    },
    "development": {
        1: "Kejadian lama atau stabil.",
        2: "Kasus bertambah di satu wilayah.",
        3: "Menyebar lintas wilayah, meningkat cepat, atau penyebab belum diketahui.",
    },
    "regional_context": {
        1: "Wilayah dengan kapasitas respons memadai.",
        2: "Wilayah padat penduduk atau mobilitas tinggi.",
        3: "Wilayah perbatasan, pintu masuk negara, atau wilayah strategis.",
    },
}

DIRECT_HIGH_RULE_TEXT = (
    "Kasus pertama penyakit yang belum pernah dilaporkan di Indonesia, atau "
    "penyakit yang menjadi perhatian kedaruratan internasional, langsung "
    "ditempatkan pada tingkat tinggi tanpa memperhatikan skor."
)

# Penyakit berkarakter 3 (kode Disease): emerging, fatalitas tinggi,
# berpotensi kedaruratan, atau berpotensi agen biologis.
HIGH_CHARACTER_DISEASES = {
    "polio",
    "acute-flaccid-paralysis",
    "flu-burung",
    "influenza-a-baru",
    "covid-19",
    "mpox",
    "mers-cov",
    "ebola",
    "virus-nipah",
    "kolera",
    "difteri",
    "rabies",
    "antraks",
}

# Penyakit yang menjadi perhatian kedaruratan internasional (aturan
# langsung-tinggi otomatis). "Kasus pertama di Indonesia" ditandai analis.
PHEIC_DISEASES = {
    "polio",
    "flu-burung",
    "influenza-a-baru",
    "mpox",
    "mers-cov",
    "ebola",
    "virus-nipah",
}

LOW_CHARACTER_CATEGORIES = (
    "Penyakit Menular Langsung dan Menahun",
)

# --------------------------------------------------------------------------
# Tingkat keyakinan (naskah Bab III 3.2.3) dan matriks tindak lanjut (Tabel 6)
# --------------------------------------------------------------------------
CONFIDENCE_RULE_TEXT = (
    "Tinggi: sumber resmi atau sekurang-kurangnya dua sumber independen yang "
    "kredibel. Sedang: satu media arus utama. Rendah: sumber tunggal yang "
    "kurang dikenal atau informasinya tidak lengkap."
)

OFFICIAL_SOURCE_TYPES = {"government", "health_organization"}
MAINSTREAM_SOURCE_TYPES = {"national_media", "local_media", "international_media", "research_institution"}

# Status tindak lanjut (naskah Bab III 3.2.4).
FOLLOW_UP_LABELS = {
    "close": "Ditutup",
    "monitor": "Dipantau",
    "verify": "Perlu verifikasi",
    "report": "Dilaporkan",
}

FOLLOW_UP_EXPLANATIONS = {
    "close": "Noise, duplikasi, tidak relevan, atau cukup disimpan sebagai riwayat.",
    "monitor": "Relevan tetapi ancaman belum tinggi; kejadian diperbarui bila ada artikel baru.",
    "verify": "Telusuri sumber tambahan atau sumber resmi; bila perlu teruskan "
              "permintaan verifikasi ke otoritas kesehatan.",
    "report": "Tuangkan dalam laporan singkat intelijen medik untuk pengguna.",
}

# (tingkat ancaman, tingkat keyakinan) -> (saran Tabel 6, status tindak lanjut)
THREAT_CONFIDENCE_MATRIX = {
    ("high", "high"): ("Segera ditelaah dan dilaporkan", "report"),
    ("high", "medium"): ("Segera ditelaah dan diverifikasi", "verify"),
    ("high", "low"): ("Prioritas verifikasi", "verify"),
    ("medium", "high"): ("Ditelaah dan dipantau", "monitor"),
    ("medium", "medium"): ("Dipantau", "monitor"),
    ("medium", "low"): ("Diverifikasi bila berulang", "monitor"),
    ("low", "high"): ("Dipantau", "monitor"),
    ("low", "medium"): ("Disimpan sebagai riwayat", "close"),
    ("low", "low"): ("Disimpan sebagai riwayat", "close"),
}

THREAT_AID_NOTICE = (
    "Skor ancaman adalah alat bantu prioritas berdasarkan isi artikel, bukan "
    "penetapan kejadian, bukan data kasus resmi, dan bukan dasar penetapan KLB."
)


@dataclass(frozen=True)
class ThreatResult:
    components: dict
    score: float
    level: str
    direct_high: bool
    direct_high_reason: str = ""

    @property
    def level_label(self) -> str:
        return THREAT_LEVEL_LABELS[self.level]


@dataclass
class ThreatSuggestion:
    components: dict
    reasons: dict = field(default_factory=dict)
    direct_high: bool = False
    direct_high_reason: str = ""


def _check_value(name, value) -> int:
    value = int(value)
    if value not in (1, 2, 3):
        raise ValueError(f"Nilai {THREAT_COMPONENT_LABELS[name]} harus 1, 2, atau 3.")
    return value


def threat_level_for_score(score: float) -> str:
    if score >= THREAT_HIGH_MIN:
        return "high"
    if score >= THREAT_MEDIUM_MIN:
        return "medium"
    return "low"


def calculate_threat(
    *,
    disease_character: int,
    magnitude: int,
    development: int,
    regional_context: int,
    direct_high: bool = False,
    direct_high_reason: str = "",
) -> ThreatResult:
    components = {
        "disease_character": _check_value("disease_character", disease_character),
        "magnitude": _check_value("magnitude", magnitude),
        "development": _check_value("development", development),
        "regional_context": _check_value("regional_context", regional_context),
    }
    score = round(
        sum(components[key] * weight for key, weight in THREAT_WEIGHTS.items()),
        2,
    )
    level = "high" if direct_high else threat_level_for_score(score)
    return ThreatResult(
        components=components,
        score=score,
        level=level,
        direct_high=bool(direct_high),
        direct_high_reason=direct_high_reason if direct_high else "",
    )


def follow_up_for(threat_level: str, confidence_level: str) -> str:
    return matrix_cell(threat_level, confidence_level)[1]


def matrix_cell(threat_level: str, confidence_level: str) -> tuple[str, str]:
    return THREAT_CONFIDENCE_MATRIX.get(
        (threat_level, confidence_level), ("Prioritas verifikasi", "verify")
    )


@dataclass(frozen=True)
class ConfidenceResult:
    level: str
    basis: str


def source_confidence(signal) -> ConfidenceResult:
    """Tingkat keyakinan menurut naskah: jenis dan jumlah sumber independen,
    turun ke rendah bila informasinya tidak lengkap."""
    from apps.signals.models import SignalArticle

    relations = (
        signal.signal_articles.select_related("article__source")
        .exclude(support_type=SignalArticle.SupportType.CONTRADICTING)
    )
    sources = {}
    for relation in relations:
        source = relation.article.source
        if source is not None:
            sources[source.pk] = source
    official = [s for s in sources.values() if s.source_type in OFFICIAL_SOURCE_TYPES]
    credible = [
        s for s in sources.values()
        if s.source_type in OFFICIAL_SOURCE_TYPES | MAINSTREAM_SOURCE_TYPES
    ]
    facts = _signal_facts(signal)
    incomplete = not any(
        (f.case_count is not None or f.death_count is not None) for f in facts
    )

    if official:
        level = "high"
        basis = f"Sumber resmi: {', '.join(sorted(s.name for s in official))}."
    elif len(credible) >= 2:
        level = "high"
        basis = f"{len(credible)} sumber independen yang kredibel."
    elif credible:
        level = "medium"
        basis = f"Satu media arus utama: {credible[0].name}."
    else:
        level = "low"
        names = ", ".join(sorted(s.name for s in sources.values())) or "tidak ada"
        basis = f"Sumber tunggal yang kurang dikenal: {names}."
    if incomplete and level != "low":
        level = "low"
        basis += " Informasi tidak lengkap (jumlah kasus/kematian belum diberitakan)."
    return ConfidenceResult(level=level, basis=basis)


def threat_score_to_priority_score(score: float) -> float:
    """Skala 1-3 ke 0-1 (skor/3) agar tampilan lama tetap konsisten."""
    return round(min(max(score / 3.0, 0.0), 1.0), 4)


# --------------------------------------------------------------------------
# Saran nilai komponen dari data indikasi (analis tetap dapat mengubahnya)
# --------------------------------------------------------------------------
def _disease_character(disease, category) -> tuple[int, str]:
    if disease is None:
        return 2, "Penyakit utama belum ditetapkan."
    code = disease.code
    if (
        code in HIGH_CHARACTER_DISEASES
        or (category or "").startswith("Penyakit Infeksi Emerging")
        or getattr(disease, "category", "") == "emerging_reemerging"
    ):
        return 3, f"{disease.name} termasuk penyakit berkarakter tinggi."
    if category in LOW_CHARACTER_CATEGORIES:
        return 1, f"{disease.name} termasuk penyakit endemis/menahun."
    return 2, f"{disease.name} termasuk penyakit potensial KLB yang dipantau SKDR."


def _signal_facts(signal):
    from apps.entities.models import ArticleFact

    article_ids = signal.signal_articles.values_list("article_id", flat=True)
    facts = ArticleFact.objects.filter(article_id__in=article_ids).exclude(
        validation_status="rejected"
    )
    if signal.primary_disease_id:
        facts = facts.filter(disease_id=signal.primary_disease_id)
    return list(facts)


def suggest_threat_components(signal) -> ThreatSuggestion:
    from apps.entities.models import ArticleFact, SurveillanceDisease

    disease = signal.primary_disease
    category = None
    if disease is not None:
        category = (
            SurveillanceDisease.objects.filter(disease=disease)
            .values_list("category", flat=True)
            .first()
        )
    character, character_reason = _disease_character(disease, category)

    facts = _signal_facts(signal)
    cases = max((f.case_count or 0 for f in facts), default=0)
    deaths = max((f.death_count or 0 for f in facts), default=0)
    if deaths > 0 or cases >= 50:
        magnitude = 3  # klaster besar atau ada kematian
    elif cases >= 2:
        magnitude = 2  # beberapa kasus atau klaster kecil
    else:
        magnitude = 1  # kasus tunggal/sporadis tanpa kematian
    magnitude_reason = (
        f"Diberitakan {cases or 'belum ada angka'} kasus"
        f"{f' dan {deaths} kematian' if deaths else ''}."
    )

    trends = {f.trend for f in facts}
    Trend = ArticleFact.Trend
    location_ids = {f.location_id for f in facts if f.location_id}
    unknown_cause = signal.event_classification == "unknown_cluster"
    if Trend.SPREADING in trends or len(location_ids) > 1 or unknown_cause:
        development = 3
    elif trends & {Trend.INCREASING, Trend.NEW_OCCURRENCE}:
        development = 2
    else:
        development = 1
    development_reason = "Tren pada fakta artikel: " + (
        ", ".join(sorted(Trend(t).label for t in trends)) if trends else "belum ada"
    ) + "."

    location = signal.primary_location
    level = getattr(location, "administrative_level", "")
    if level == "city":
        regional, regional_reason = 2, (
            "Kota (padat penduduk/mobilitas tinggi). Naikkan ke 3 bila wilayah "
            "perbatasan, pintu masuk negara, atau strategis."
        )
    else:
        regional, regional_reason = 1, (
            "Nilai awal 1 (kapasitas respons dianggap memadai). Analis menaikkan "
            "ke 2 bila padat/mobilitas tinggi, atau 3 bila perbatasan, pintu "
            "masuk negara, atau strategis."
        )

    direct_high = False
    direct_reason = ""
    if disease is not None and disease.code in PHEIC_DISEASES:
        direct_high = True
        direct_reason = (
            f"{disease.name} menjadi perhatian kedaruratan kesehatan internasional."
        )

    return ThreatSuggestion(
        components={
            "disease_character": character,
            "magnitude": magnitude,
            "development": development,
            "regional_context": regional,
        },
        reasons={
            "disease_character": character_reason,
            "magnitude": magnitude_reason,
            "development": development_reason,
            "regional_context": regional_reason,
        },
        direct_high=direct_high,
        direct_high_reason=direct_reason,
    )
