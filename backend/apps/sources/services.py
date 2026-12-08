import re
from dataclasses import dataclass
from urllib.parse import (
    parse_qsl,
    urlencode,
    urlsplit,
    urlunsplit,
)

from .models import (
    Source,
    SourceDiscoveryQuery,
    SourceSeedUrl,
    SourceUrlPattern,
)


TRACKING_QUERY_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "utm_id",
    "fbclid",
    "gclid",
    "dclid",
    "mc_cid",
    "mc_eid",
}


@dataclass(frozen=True)
class UrlValidationResult:
    is_valid: bool
    normalized_url: str
    reason: str = ""
    matched_pattern_id: str | None = None


@dataclass(frozen=True)
class SourceCrawlReadiness:
    is_ready: bool
    errors: tuple[str, ...]


def normalize_domain(
    domain: str,
) -> str:
    normalized = domain.strip().lower()

    if normalized.startswith(
        (
            "http://",
            "https://",
        )
    ):
        normalized = urlsplit(
            normalized
        ).netloc

    normalized = normalized.split(":")[0]
    normalized = normalized.removeprefix(
        "www."
    )

    return normalized.rstrip(".")


def normalize_url(
    url: str,
) -> str:
    raw_url = url.strip()

    if not raw_url:
        raise ValueError(
            "URL tidak boleh kosong."
        )

    parts = urlsplit(
        raw_url
    )

    if parts.scheme.lower() not in {
        "http",
        "https",
    }:
        raise ValueError(
            "URL harus menggunakan protokol "
            "http atau https."
        )

    hostname = parts.hostname

    if not hostname:
        raise ValueError(
            "URL tidak memiliki domain yang valid."
        )

    scheme = parts.scheme.lower()

    normalized_hostname = normalize_domain(
        hostname
    )

    try:
        port = parts.port
    except ValueError as exc:
        raise ValueError(
            "Port pada URL tidak valid."
        ) from exc

    if port and not (
        (
            scheme == "http"
            and port == 80
        )
        or (
            scheme == "https"
            and port == 443
        )
    ):
        netloc = (
            f"{normalized_hostname}:{port}"
        )
    else:
        netloc = normalized_hostname

    path = re.sub(
        r"/{2,}",
        "/",
        parts.path or "/",
    )

    if path != "/":
        path = path.rstrip("/")

    filtered_query = [
        (
            key,
            value,
        )
        for key, value in parse_qsl(
            parts.query,
            keep_blank_values=True,
        )
        if key.lower()
        not in TRACKING_QUERY_PARAMS
    ]

    filtered_query.sort()

    query = urlencode(
        filtered_query,
        doseq=True,
    )

    return urlunsplit(
        (
            scheme,
            netloc,
            path,
            query,
            "",
        )
    )


def is_domain_allowed(
    source: Source,
    url: str,
) -> bool:
    hostname = urlsplit(
        url
    ).hostname

    if not hostname:
        return False

    article_domain = normalize_domain(
        hostname
    )

    source_domain = normalize_domain(
        source.domain
    )

    if article_domain == source_domain:
        return True

    return (
        source.allow_subdomains
        and article_domain.endswith(
            f".{source_domain}"
        )
    )


def pattern_matches(
    pattern: SourceUrlPattern,
    normalized_url: str,
) -> bool:
    parsed = urlsplit(
        normalized_url
    )

    path = parsed.path or "/"

    path_with_query = path

    if parsed.query:
        path_with_query = (
            f"{path}?{parsed.query}"
        )

    candidates = (
        normalized_url,
        path,
        path_with_query,
    )

    pattern_value = (
        pattern.pattern.strip()
    )

    if (
        pattern.match_type
        == SourceUrlPattern.MatchType.PREFIX
    ):
        lowered_pattern = (
            pattern_value.lower()
        )

        return any(
            candidate.lower().startswith(
                lowered_pattern
            )
            for candidate in candidates
        )

    if (
        pattern.match_type
        == SourceUrlPattern.MatchType.CONTAINS
    ):
        lowered_pattern = (
            pattern_value.lower()
        )

        return any(
            lowered_pattern
            in candidate.lower()
            for candidate in candidates
        )

    if (
        pattern.match_type
        == SourceUrlPattern.MatchType.REGEX
    ):
        try:
            return any(
                re.search(
                    pattern_value,
                    candidate,
                    flags=re.IGNORECASE,
                )
                is not None
                for candidate in candidates
            )
        except re.error:
            return False

    return False


def validate_source_url(
    source: Source,
    url: str,
    *,
    require_allow_pattern: bool = True,
    require_source_ready: bool = True,
) -> UrlValidationResult:
    try:
        normalized_url = normalize_url(
            url
        )
    except ValueError as exc:
        return UrlValidationResult(
            is_valid=False,
            normalized_url="",
            reason=str(exc),
        )

    if require_source_ready:
        if not source.is_active:
            return UrlValidationResult(
                is_valid=False,
                normalized_url=normalized_url,
                reason="Sumber tidak aktif.",
            )

        if not source.is_verified:
            return UrlValidationResult(
                is_valid=False,
                normalized_url=normalized_url,
                reason=(
                    "Sumber belum tervalidasi."
                ),
            )

    if not is_domain_allowed(
        source,
        normalized_url,
    ):
        return UrlValidationResult(
            is_valid=False,
            normalized_url=normalized_url,
            reason=(
                "Domain URL tidak sesuai "
                "dengan sumber."
            ),
        )

    patterns = (
        source.url_patterns.filter(
            is_active=True,
        )
        .order_by(
            "priority",
            "id",
        )
    )

    deny_patterns = patterns.filter(
        pattern_type=(
            SourceUrlPattern.PatternType.DENY
        ),
    )

    for pattern in deny_patterns:
        if pattern_matches(
            pattern,
            normalized_url,
        ):
            return UrlValidationResult(
                is_valid=False,
                normalized_url=normalized_url,
                reason=(
                    "URL cocok dengan pola "
                    f"penolakan: {pattern.pattern}"
                ),
                matched_pattern_id=str(
                    pattern.id
                ),
            )

    allow_patterns = patterns.filter(
        pattern_type=(
            SourceUrlPattern.PatternType.ALLOW
        ),
    )

    if not allow_patterns.exists():
        if require_allow_pattern:
            return UrlValidationResult(
                is_valid=False,
                normalized_url=normalized_url,
                reason=(
                    "Sumber belum memiliki "
                    "pola URL yang diizinkan."
                ),
            )

        return UrlValidationResult(
            is_valid=True,
            normalized_url=normalized_url,
            reason="URL valid.",
        )

    for pattern in allow_patterns:
        if pattern_matches(
            pattern,
            normalized_url,
        ):
            return UrlValidationResult(
                is_valid=True,
                normalized_url=normalized_url,
                reason="URL valid.",
                matched_pattern_id=str(
                    pattern.id
                ),
            )

    return UrlValidationResult(
        is_valid=False,
        normalized_url=normalized_url,
        reason=(
            "URL tidak cocok dengan pola "
            "yang diizinkan."
        ),
    )


def check_source_crawl_readiness(
    source: Source,
) -> SourceCrawlReadiness:
    errors: list[str] = []

    active_seed_count = getattr(
        source,
        "active_seed_count",
        None,
    )
    active_allow_pattern_count = getattr(
        source,
        "active_allow_pattern_count",
        None,
    )

    has_active_seed = (
        active_seed_count > 0
        if active_seed_count is not None
        else source.seed_urls.filter(
            is_active=True,
        ).exists()
    )

    has_active_allow_pattern = (
        active_allow_pattern_count > 0
        if active_allow_pattern_count is not None
        else source.url_patterns.filter(
            is_active=True,
            pattern_type=(
                SourceUrlPattern.PatternType.ALLOW
            ),
        ).exists()
    )

    if not source.is_active:
        errors.append(
            "Sumber tidak aktif."
        )

    if not source.is_verified:
        errors.append(
            "Sumber belum diverifikasi."
        )

    if not source.crawl_enabled:
        errors.append(
            "Crawling belum diaktifkan."
        )

    if (
        source.crawl_strategy
        == Source.CrawlStrategy.MANUAL
    ):
        errors.append(
            "Strategi manual tidak dapat diproses "
            "oleh crawler otomatis."
        )

    if (
        source.crawl_strategy
        != Source.CrawlStrategy.MANUAL
        and not has_active_seed
    ):
        errors.append(
            "Sumber belum memiliki "
            "URL awal aktif."
        )

    if (
        source.crawl_strategy
        != Source.CrawlStrategy.MANUAL
        and not has_active_allow_pattern
    ):
        errors.append(
            "Sumber belum memiliki "
            "aturan URL allow."
        )

    if source.max_articles_per_run < 1:
        errors.append(
            "Jumlah artikel per proses "
            "harus lebih dari nol."
        )

    if source.request_delay_seconds < 0:
        errors.append(
            "Jeda permintaan tidak boleh negatif."
        )

    if source.request_timeout_seconds < 1:
        errors.append(
            "Timeout permintaan minimal "
            "adalah 1 detik."
        )

    return SourceCrawlReadiness(
        is_ready=not errors,
        errors=tuple(errors),
    )


def _prefetched(source: Source, relation: str):
    """Objek relasi yang sudah di-prefetch, atau None bila belum."""
    cache = getattr(source, "_prefetched_objects_cache", {}) or {}
    return cache.get(relation)


def _has_active_allow_pattern(source: Source) -> bool:
    patterns = _prefetched(source, "url_patterns")
    if patterns is not None:
        return any(
            pattern.is_active
            and pattern.pattern_type == SourceUrlPattern.PatternType.ALLOW
            for pattern in patterns
        )
    return source.url_patterns.filter(
        is_active=True,
        pattern_type=SourceUrlPattern.PatternType.ALLOW,
    ).exists()


def _has_active_seed(source: Source, seed_types) -> bool:
    seeds = _prefetched(source, "seed_urls")
    if seeds is not None:
        return any(
            seed.is_active and seed.seed_type in seed_types
            for seed in seeds
        )
    return source.seed_urls.filter(
        is_active=True,
        seed_type__in=seed_types,
    ).exists()


def check_source_seed_readiness(
    source: Source,
    *,
    seed_types: tuple[str, ...],
) -> SourceCrawlReadiness:
    """Periksa kesiapan satu kanal pengumpulan berbasis seed.

    Pemeriksaan ini sengaja tidak memakai ``Source.crawl_strategy`` sebagai
    gerbang. Kolom tersebut tetap menjadi strategi utama/legacy, sedangkan
    kanal aktif ditentukan oleh jenis ``SourceSeedUrl`` yang tersedia. Dengan
    begitu satu sumber dapat mempunyai seed HTML dan RSS sekaligus tanpa
    menambah pilihan strategi ``HYBRID`` pada model.
    """
    errors: list[str] = []
    supported_seed_types = {
        value
        for value, _label in SourceSeedUrl.SeedType.choices
    }
    requested_seed_types = {
        value
        for value in seed_types
        if value in supported_seed_types
    }

    if not requested_seed_types:
        errors.append(
            "Jenis URL awal untuk kanal pengumpulan tidak valid."
        )

    if not source.is_active:
        errors.append("Sumber tidak aktif.")

    if not source.is_verified:
        errors.append("Sumber belum diverifikasi.")

    if not source.crawl_enabled:
        errors.append("Crawling belum diaktifkan.")

    if requested_seed_types and not _has_active_seed(
        source,
        requested_seed_types,
    ):
        labels = dict(SourceSeedUrl.SeedType.choices)
        requested_labels = ", ".join(
            labels[value]
            for value in sorted(requested_seed_types)
        )
        errors.append(
            "Sumber belum memiliki URL awal aktif untuk kanal: "
            f"{requested_labels}."
        )

    if not _has_active_allow_pattern(source):
        errors.append("Sumber belum memiliki aturan URL allow.")

    if source.max_articles_per_run < 1:
        errors.append(
            "Jumlah artikel per proses harus lebih dari nol."
        )

    if source.request_delay_seconds < 0:
        errors.append("Jeda permintaan tidak boleh negatif.")

    if source.request_timeout_seconds < 1:
        errors.append("Timeout permintaan minimal adalah 1 detik.")

    return SourceCrawlReadiness(
        is_ready=not errors,
        errors=tuple(errors),
    )


def check_source_discovery_readiness(
    source: Source,
    *,
    provider: str = SourceDiscoveryQuery.Provider.GOOGLE_NEWS,
) -> SourceCrawlReadiness:
    """Periksa kesiapan discovery provider tanpa menganggapnya Source."""
    errors: list[str] = []
    supported_providers = {
        value for value, _label in SourceDiscoveryQuery.Provider.choices
    }

    if provider not in supported_providers:
        errors.append("Penyedia discovery tidak valid.")

    if not source.is_active:
        errors.append("Sumber tidak aktif.")

    if not source.is_verified:
        errors.append("Sumber belum diverifikasi.")

    if not source.crawl_enabled:
        errors.append("Crawling belum diaktifkan.")

    if provider in supported_providers and not source.discovery_queries.filter(
        is_active=True,
        provider=provider,
        query=SourceDiscoveryQuery.AUTO_DISEASE_MASTER_QUERY,
    ).exists():
        labels = dict(SourceDiscoveryQuery.Provider.choices)
        errors.append(
            "Sumber belum memiliki konfigurasi discovery otomatis aktif untuk "
            f"{labels[provider]}."
        )

    if not _has_active_allow_pattern(source):
        errors.append("Sumber belum memiliki aturan URL allow.")

    if source.max_articles_per_run < 1:
        errors.append("Jumlah artikel per proses harus lebih dari nol.")

    if source.request_delay_seconds < 0:
        errors.append("Jeda permintaan tidak boleh negatif.")

    if source.request_timeout_seconds < 1:
        errors.append("Timeout permintaan minimal adalah 1 detik.")

    return SourceCrawlReadiness(
        is_ready=not errors,
        errors=tuple(errors),
    )


def set_source_auto_discovery(
    source: Source,
    *,
    enabled: bool,
) -> SourceDiscoveryQuery:
    """Aktif/nonaktifkan Google News berbasis Disease Master per Source.

    Konfigurasi manual lama dinonaktifkan agar crawler tidak memiliki dua
    sumber istilah yang dapat berbeda dengan Disease Master.
    """

    provider = SourceDiscoveryQuery.Provider.GOOGLE_NEWS
    SourceDiscoveryQuery.objects.filter(
        source=source,
        provider=provider,
    ).exclude(
        query=SourceDiscoveryQuery.AUTO_DISEASE_MASTER_QUERY,
    ).update(is_active=False)

    config, _created = SourceDiscoveryQuery.objects.get_or_create(
        source=source,
        provider=provider,
        query=SourceDiscoveryQuery.AUTO_DISEASE_MASTER_QUERY,
        language="id",
        country="ID",
        defaults={
            "max_age_days": 7,
            "priority": 10,
            "is_active": enabled,
            "notes": (
                "Konfigurasi otomatis; istilah dibentuk dari Disease Master "
                "dan program surveilans aktif."
            ),
        },
    )

    update_fields = []
    expected_values = {
        "language": "id",
        "country": "ID",
        "max_age_days": 7,
        "priority": 10,
        "is_active": enabled,
    }
    for field_name, expected_value in expected_values.items():
        if getattr(config, field_name) != expected_value:
            setattr(config, field_name, expected_value)
            update_fields.append(field_name)

    if update_fields:
        config.save(update_fields=[*update_fields, "updated_at"])

    return config


# Aturan URL standar untuk sumber baru/sumber yang belum diatur. Pola tolak
# ini sama dengan yang dipakai mayoritas sumber hasil audit; pola izinkan
# "/" berarti seluruh halaman di domain sumber boleh dipertimbangkan.
DEFAULT_DENY_PATTERNS = (
    (
        r"(?:/page/[0-9]+/?$|[?&](page|paged)=[0-9]+(?:&|$))",
        "Tolak halaman paginasi listing sebagai URL artikel.",
    ),
    (
        r"/(tag|tags|search|cari|pencarian|author|penulis|profile|profil|about"
        r"|tentang-kami|contact|kontak|login|register|privacy|kebijakan-privasi"
        r"|terms|syarat-ketentuan|subscribe|newsletter)(/|$|\?)",
        "Tolak halaman pencarian, tag, profil, autentikasi, dan halaman korporat/nonartikel.",
    ),
    (
        r"/(video|videos|foto|photo|photos|galeri|gallery|podcast|live|amp)(/|$)",
        "Tolak video, foto, galeri, podcast, live, dan halaman AMP.",
    ),
    (
        r"/(wp-admin|wp-login|wp-json|graphql|ajax|feed|rss|atom|sitemap)(/|$|\?)",
        "Tolak endpoint administrasi, API, feed, dan sitemap sebagai URL artikel.",
    ),
    (
        r"\.(jpg|jpeg|png|gif|webp|svg|ico|css|js|pdf|zip|rar|mp3|mp4|avi|mov"
        r"|wmv|doc|docx|xls|xlsx|ppt|pptx)(\?|$)",
        "Tolak aset statis dan berkas unduhan yang bukan halaman artikel.",
    ),
)
DEFAULT_ALLOW_DESCRIPTION = "Izinkan seluruh halaman domain (aturan standar otomatis)."


def apply_default_crawl_rules(source: Source) -> list[str]:
    """Lengkapi URL awal & pola URL yang belum ada dengan aturan standar.

    Hanya mengisi bagian yang kosong; aturan yang sudah diatur manual tidak
    pernah diubah. Mengembalikan daftar keterangan apa saja yang dibuat.
    """
    created: list[str] = []
    if source.base_url and not source.seed_urls.exists():
        SourceSeedUrl.objects.create(
            source=source,
            url=source.base_url,
            seed_type=SourceSeedUrl.SeedType.LISTING,
            notes="URL awal otomatis dari Base URL.",
        )
        created.append("URL awal dari Base URL")
    if not source.url_patterns.filter(
        pattern_type=SourceUrlPattern.PatternType.DENY
    ).exists():
        for index, (pattern, description) in enumerate(DEFAULT_DENY_PATTERNS):
            SourceUrlPattern.objects.create(
                source=source,
                pattern_type=SourceUrlPattern.PatternType.DENY,
                match_type=SourceUrlPattern.MatchType.REGEX,
                pattern=pattern,
                priority=10 + index,
                description=description,
            )
        created.append("pola tolak standar")
    if not source.url_patterns.filter(
        pattern_type=SourceUrlPattern.PatternType.ALLOW,
        is_active=True,
    ).exists():
        SourceUrlPattern.objects.create(
            source=source,
            pattern_type=SourceUrlPattern.PatternType.ALLOW,
            match_type=SourceUrlPattern.MatchType.PREFIX,
            pattern="/",
            priority=100,
            description=DEFAULT_ALLOW_DESCRIPTION,
        )
        created.append("izinkan seluruh domain")
    return created
