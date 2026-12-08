"""Skor ancaman dan matriks ancaman x keyakinan (rancangan instrumen penelitian).

Model ini mengikuti Instrumen A, Bagian A1 butir 4-9:

* Empat komponen skor ancaman, masing-masing bernilai 1, 2, atau 3:
  karakter penyakit (35%), besaran kejadian (25%), perkembangan kejadian
  (20%), dan konteks wilayah (20%).
* Skor ancaman = jumlah nilai x bobot, sehingga selalu berada di 1,00-3,00.
* Tingkat ancaman: rendah 1,00-1,69; sedang 1,70-2,29; tinggi 2,30-3,00.
* Aturan langsung-tinggi: kondisi tertentu membuat tingkat ancaman langsung
  tinggi, berapa pun skornya.
* Skor ancaman dipisahkan dari tingkat keyakinan sumber. Kombinasi keduanya
  (matriks) menghasilkan SARAN tindak lanjut untuk analis.

Semua batas nilai, daftar penyakit, dan isi matriks dikumpulkan di modul ini
agar mudah disamakan dengan tabel di Bab III. Skor hanya alat bantu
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

# Rubrik nilai 1-3 per komponen. Teks ini tampil di formulir assessment.
THREAT_RUBRIC = {
    "disease_character": {
        3: "Penyakit emerging/re-emerging, berpotensi kedaruratan kesehatan "
           "internasional, atau fatalitas tinggi (mis. difteri, rabies, antraks).",
        2: "Penyakit menular potensial wabah/KLB lainnya.",
        1: "Penyakit menular endemis/menahun dengan potensi KLB rendah.",
    },
    "magnitude": {
        3: "Ada kematian yang diberitakan, atau 50 kasus atau lebih.",
        2: "10-49 kasus diberitakan, tanpa kematian.",
        1: "Kurang dari 10 kasus, atau jumlah belum diberitakan.",
    },
    "development": {
        3: "Kejadian baru di wilayah itu, atau meluas ke wilayah lain.",
        2: "Jumlah kasus meningkat dibanding laporan sebelumnya.",
        1: "Stabil, menurun, atau perkembangan belum diketahui.",
    },
    "regional_context": {
        3: "Lebih dari satu kabupaten/kota, atau wilayah rentan (cakupan "
           "imunisasi rendah, pascabencana, padat, perbatasan/pintu masuk).",
        2: "Satu kabupaten/kota tanpa faktor kerentanan khusus.",
        1: "Terbatas pada satu kelompok/fasilitas, atau di luar negeri tanpa "
           "jalur langsung ke Indonesia.",
    },
}

DIRECT_HIGH_RULE_TEXT = (
    "Langsung tinggi bila penyakit berkarakter 3 dan ada kematian yang "
    "diberitakan, atau bila penyakit berpotensi kedaruratan kesehatan "
    "internasional dilaporkan di Indonesia."
)

# Penyakit berkarakter 3 (kode Disease).
HIGH_CHARACTER_DISEASES = {
    "polio",
    "acute-flaccid-paralysis",
    "flu-burung",
    "influenza-a-baru",
    "covid-19",
    "mpox",
    "mers-cov",
    "ebola",
    "kolera",
    "difteri",
    "rabies",
    "antraks",
}

# Penyakit berpotensi kedaruratan kesehatan internasional (aturan langsung-tinggi).
PHEIC_DISEASES = {
    "polio",
    "flu-burung",
    "influenza-a-baru",
    "mers-cov",
    "ebola",
}

LOW_CHARACTER_CATEGORIES = (
    "Penyakit Menular Langsung dan Menahun",
)

# --------------------------------------------------------------------------
# Tingkat keyakinan dan matriks tindak lanjut
# --------------------------------------------------------------------------
FOLLOW_UP_LABELS = {
    "report": "Laporkan",
    "verify": "Perlu verifikasi",
    "trace": "Telusuri sumber lain",
    "monitor": "Pantau",
    "close": "Tutup",
}

FOLLOW_UP_EXPLANATIONS = {
    "report": "Susun peringatan/laporan singkat intelijen medik untuk pimpinan.",
    "verify": "Ancaman tinggi tetapi keyakinan belum cukup: konfirmasi ke "
              "dinas kesehatan atau sumber resmi sebelum dilaporkan.",
    "trace": "Informasi masih lemah: cari pemberitaan atau sumber lain yang "
             "menguatkan atau membantah.",
    "monitor": "Catat dan pantau perkembangan pada pemberitaan berikutnya.",
    "close": "Ancaman rendah dan sudah cukup jelas: tutup tanpa tindak lanjut.",
}

# (tingkat ancaman, tingkat keyakinan) -> saran tindak lanjut
THREAT_CONFIDENCE_MATRIX = {
    ("high", "high"): "report",
    ("high", "medium"): "verify",
    ("high", "low"): "verify",
    ("medium", "high"): "monitor",
    ("medium", "medium"): "monitor",
    ("medium", "low"): "trace",
    ("low", "high"): "close",
    ("low", "medium"): "close",
    ("low", "low"): "monitor",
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
    return THREAT_CONFIDENCE_MATRIX.get((threat_level, confidence_level), "verify")


def threat_score_to_priority_score(score: float) -> float:
    """Skala 1-3 ke 0-1 (skor/3) agar tampilan lama tetap konsisten."""
    return round(min(max(score / 3.0, 0.0), 1.0), 4)


# --------------------------------------------------------------------------
# Saran nilai komponen dari data sinyal (analis tetap dapat mengubahnya)
# --------------------------------------------------------------------------
def _disease_character(disease, category) -> tuple[int, str]:
    if disease is None:
        return 2, "Penyakit utama belum ditetapkan."
    code = disease.code
    if code in HIGH_CHARACTER_DISEASES or (category or "").startswith("Penyakit Infeksi Emerging"):
        return 3, f"{disease.name} termasuk penyakit berkarakter tinggi."
    if category in LOW_CHARACTER_CATEGORIES:
        return 1, f"{disease.name} termasuk penyakit menular menahun."
    return 2, f"{disease.name} termasuk penyakit potensial wabah/KLB."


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
        magnitude = 3
    elif cases >= 10:
        magnitude = 2
    else:
        magnitude = 1
    magnitude_reason = (
        f"Diberitakan {cases or 'belum ada angka'} kasus"
        f"{f' dan {deaths} kematian' if deaths else ''}."
    )

    trends = {f.trend for f in facts}
    Trend = ArticleFact.Trend
    if trends & {Trend.SPREADING, Trend.NEW_OCCURRENCE}:
        development = 3
    elif Trend.INCREASING in trends:
        development = 2
    else:
        development = 1
    development_reason = "Tren pada fakta artikel: " + (
        ", ".join(sorted(Trend(t).label for t in trends)) if trends else "belum ada"
    ) + "."

    location_ids = {f.location_id for f in facts if f.location_id}
    if len(location_ids) > 1:
        regional, regional_reason = 3, "Diberitakan di lebih dari satu wilayah."
    else:
        regional, regional_reason = 2, (
            "Satu wilayah. Naikkan ke 3 bila wilayah rentan "
            "(imunisasi rendah, pascabencana, padat, perbatasan)."
        )

    direct_high = False
    direct_reason = ""
    if disease is not None and disease.code in PHEIC_DISEASES:
        direct_high = True
        direct_reason = f"{disease.name} berpotensi kedaruratan kesehatan internasional."
    elif character == 3 and deaths > 0:
        direct_high = True
        direct_reason = f"{disease.name} berkarakter tinggi dan ada kematian yang diberitakan."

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
