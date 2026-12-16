"""Membangun dataset beku UAT/validasi ahli memakai service aplikasi sendiri.

Setiap artikel di corpus.ARTICLES dimasukkan lewat ingestion sungguhan,
diekstraksi oleh extractor rule-based sistem, lalu dimajukan ke tahapnya
(validasi -> indikasi -> assessment -> peringatan dini -> rekomendasi) dengan
memanggil service yang sama dengan yang dipakai halaman web. Karena semua
langkah deterministik dan urutannya tetap, kode indikasi/peringatan/
rekomendasi yang dihasilkan selalu sama pada database yang baru di-reset.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.permissions import Roles

from .corpus import (
    ARTICLES,
    REAL_SOURCES,
    SOURCES,
    STAGES,
    article_content,
    published_at_for,
    published_date,
)

User = get_user_model()

UAT_MARKER = "uat_fixture"


# --------------------------------------------------------------------------
# Akun uji
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class UatUser:
    username: str
    first_name: str
    last_name: str
    role: str
    purpose: str
    is_superuser: bool = False


UAT_USERS = (
    UatUser("uat_master", "Master", "Admin UAT", Roles.ADMIN,
            "Master Admin (superuser): menyetujui saran AI langsung, kelola semua", True),
    UatUser("uat_admin", "Admin", "UAT", Roles.ADMIN, "Admin: kelola pengguna, sumber, koleksi"),
    UatUser("uat_analis", "Analis", "UAT", Roles.ANALYST,
            "Analis: koleksi, validasi artikel, bentuk indikasi, assessment"),
    UatUser("uat_reviewer", "Reviewer", "UAT", Roles.REVIEWER,
            "Reviewer: konfirmasi indikasi, terbitkan peringatan, setujui rekomendasi"),
    UatUser("uat_pimpinan", "Pimpinan", "UAT", Roles.VIEWER,
            "Pimpinan/eksekutif (hanya baca): dashboard eksekutif, peta, laporan"),
    UatUser("pakar_1", "Pakar", "Satu", Roles.REVIEWER, "Validator ahli 1"),
    UatUser("pakar_2", "Pakar", "Dua", Roles.REVIEWER, "Validator ahli 2"),
    UatUser("pakar_3", "Pakar", "Tiga", Roles.REVIEWER, "Validator ahli 3"),
)


def participant_user(copy: str) -> UatUser | None:
    """Akun peserta UAT untuk salinan kerja P1..P5 (hanya ada di salinan itu)."""
    label = (copy or "").strip().upper()
    if not label.startswith("P"):
        return None
    return UatUser(
        f"peserta_{label.lower()}", "Peserta", label, Roles.REVIEWER,
        f"Peserta UAT {label}: menelusuri, memvalidasi indikasi, menerapkan assessment",
    )


def users_for_copy(copy: str = ""):
    participant = participant_user(copy)
    return UAT_USERS + ((participant,) if participant else ())


def seed_users(password: str, copy: str = "") -> dict[str, object]:
    users = {}
    for spec in users_for_copy(copy):
        group, _ = Group.objects.get_or_create(name=spec.role)
        user, _ = User.objects.update_or_create(
            username=spec.username,
            defaults={
                "first_name": spec.first_name,
                "last_name": spec.last_name,
                "email": f"{spec.username}@uat.example",
                "is_active": True,
                "is_staff": spec.role == Roles.ADMIN,
                "is_superuser": spec.is_superuser,
            },
        )
        user.set_password(password)
        user.save()
        user.groups.set([group])
        users[spec.username] = user
    return users


# --------------------------------------------------------------------------
# Sumber
# --------------------------------------------------------------------------
def seed_sources():
    from apps.sources.models import Source, SourceSeedUrl, SourceUrlPattern

    # Sumber nyata bawaan migrasi tidak ikut koleksi pada database UAT,
    # supaya Koleksi Terpadu hanya memutar ulang korpus simulasi.
    Source.objects.exclude(code__startswith="uat-").update(crawl_enabled=False)

    sources = {}
    for spec in SOURCES:
        verified = True  # ingestion hanya menerima sumber terverifikasi
        source, _ = Source.objects.update_or_create(
            code=spec["code"],
            defaults={
                "name": spec["name"],
                "domain": spec["domain"],
                "base_url": f"https://{spec['domain']}/",
                "source_type": spec["source_type"],
                "is_verified": verified,
                "is_active": True,
                "crawl_enabled": verified and spec["rss"],
                "crawl_strategy": "rss" if spec["rss"] else "manual",
                "crawler_notes": "Sumber simulasi untuk UAT; tidak ada di internet.",
            },
        )
        SourceUrlPattern.objects.get_or_create(
            source=source,
            pattern_type=SourceUrlPattern.PatternType.ALLOW,
            match_type=SourceUrlPattern.MatchType.PREFIX,
            pattern="/berita/",
            defaults={"description": "Artikel berita simulasi"},
        )
        if spec["rss"]:
            SourceSeedUrl.objects.get_or_create(
                source=source,
                url=f"https://{spec['domain']}/rss.xml",
                defaults={
                    "seed_type": SourceSeedUrl.SeedType.RSS,
                    "notes": "Feed simulasi; diputar ulang dari korpus beku.",
                },
            )
        sources[spec["code"]] = source

    # Sumber nyata kasus K: terdaftar dan terverifikasi, tanpa koleksi.
    for spec in REAL_SOURCES:
        source, _ = Source.objects.update_or_create(
            code=spec["code"],
            defaults={
                "name": spec["name"],
                "domain": spec["domain"],
                "base_url": f"https://{spec['domain']}/",
                "source_type": spec["source_type"],
                "is_verified": True,
                "is_active": True,
                "crawl_enabled": False,
                "crawl_strategy": "manual",
                "crawler_notes": "Sumber nyata kasus uji K; koleksi dimatikan pada database UAT.",
            },
        )
        SourceUrlPattern.objects.get_or_create(
            source=source,
            pattern_type=SourceUrlPattern.PatternType.ALLOW,
            match_type=SourceUrlPattern.MatchType.PREFIX,
            pattern=spec["allow"],
            defaults={"description": "Artikel berita"},
        )
        sources[spec["code"]] = source
    return sources


# --------------------------------------------------------------------------
# Artikel dan pipeline
# --------------------------------------------------------------------------
@dataclass
class SeedReport:
    anchor: object
    articles: dict = field(default_factory=dict)
    signals: dict = field(default_factory=dict)
    assessments: dict = field(default_factory=dict)
    warnings: dict = field(default_factory=dict)
    recommendations: dict = field(default_factory=dict)
    lines: list = field(default_factory=list)

    def log(self, message):
        self.lines.append(message)


def _stage_index(stage):
    return STAGES.index(stage)


def _ingest(spec, anchor):
    from apps.ingestion.dto import ArticlePayload
    from apps.ingestion.services import ingest_article

    payload = ArticlePayload(
        source_code=spec["source"],
        url=spec["url"],
        title=spec["title"],
        content=article_content(spec),
        published_at=published_at_for(spec, anchor=anchor),
        metadata={UAT_MARKER: spec["key"]},
    )
    result = ingest_article(payload)
    if result.article is None or not result.created:
        raise ValidationError(
            f"Artikel {spec['key']} gagal dimasukkan: {result.status} {result.reason}"
        )
    article = result.article
    # crawled_at otomatis = waktu seed; samakan dengan waktu terbit + 1 jam
    # agar urutan dan durasi proses realistis.
    type(article).objects.filter(pk=article.pk).update(
        crawled_at=payload.published_at + timedelta(hours=1),
        created_at=payload.published_at + timedelta(hours=1),
    )
    article.refresh_from_db()
    return article


def _store_ai_suggestion(article, category, reason):
    """Simpan saran kategori seolah dari AI (jawaban beku, bukan panggilan API)."""
    from apps.assessments.services.ai_information_type import (
        PROPOSAL_KEY,
        article_fingerprint,
    )

    metadata = dict(article.raw_metadata or {})
    metadata[PROPOSAL_KEY] = {
        "category": category,
        "reason": reason,
        "model": "uat-fixture",
        "created_at": article.crawled_at.isoformat(),
        "fingerprint": article_fingerprint(article),
        "source": "ai_suggestion",
        "approval_status": "pending",
    }
    article.raw_metadata = metadata
    article.save(update_fields=["raw_metadata", "updated_at"])


AI_REASONS = {
    "case_event": "Artikel melaporkan kejadian penyakit yang sudah terjadi beserta jumlah kasus.",
    "prevention_response": "Artikel membahas kegiatan pencegahan/imunisasi, bukan kejadian kasus.",
    "risk_indicator": "Artikel membahas faktor risiko tanpa kejadian kasus.",
    "uncertain": "Informasi tidak cukup atau tidak melaporkan kejadian penyakit yang jelas.",
}


def _validate_article(article, spec, analyst, anchor):
    from apps.assessments.models import (
        ArticleValidationAssessment,
        ArticleValidationHistory,
    )
    from apps.assessments.services.information_type_review import (
        confirm_information_type,
    )
    from apps.entities.models import ArticleFact, Disease, ValidationStatus
    from apps.entities.services.review import (
        correct_article_fact,
        reject_article_fact,
        set_primary_article_disease,
        set_primary_article_location,
    )
    from apps.locations.models import Location

    decision = spec["analyst"]
    from apps.assessments.models import cap_admiralty

    # Artikel media terbuka paling tinggi C3 (sama dengan formulir analis).
    reliability, credibility = cap_admiralty(*decision["admiralty"])
    note = f"Keputusan analis skenario {spec['key']} (data uji beku)."

    assessment, _ = ArticleValidationAssessment.objects.update_or_create(
        article=article,
        defaults={
            "validation_status": ArticleValidationAssessment.ValidationStatus.VALIDATED,
            "source_reliability": reliability,
            "information_credibility": credibility,
            "relevance_notes": "Relevan: melaporkan kejadian penyakit prioritas.",
            "assessment_notes": note,
            "evaluated_by": analyst,
        },
    )
    ArticleValidationHistory.objects.create(
        assessment=assessment,
        previous_status=ArticleValidationAssessment.ValidationStatus.PENDING,
        new_status=assessment.validation_status,
        previous_source_reliability="F",
        new_source_reliability=reliability,
        previous_information_credibility=6,
        new_information_credibility=credibility,
        change_notes=note,
        changed_by=analyst,
    )

    disease = Disease.objects.get(code=decision["disease"])
    location = Location.objects.get(code=decision["location"])
    set_primary_article_disease(article=article, disease=disease, reviewer=analyst, notes=note)
    set_primary_article_location(article=article, location=location, reviewer=analyst, notes=note)

    wanted = decision["fact"]
    facts = list(article.facts.order_by("created_at"))
    target = next((f for f in facts if f.disease_id == disease.pk), None)
    corrections = {
        "disease": disease,
        "location": location,
        "case_count": wanted.get("case_count"),
        "death_count": wanted.get("death_count"),
        "trend": wanted.get("trend", "unknown"),
        # Tanggal kejadian = tanggal yang disebut artikel bila ada, selain
        # itu tanggal terbit; wajib ada agar fakta tampil di Peta Sebaran.
        "event_date": (
            date.fromisoformat(wanted["event_date"]) if wanted.get("event_date")
            else published_date(spec, anchor)
        ),
    }
    if wanted.get("fact_text"):
        corrections["fact_text"] = wanted["fact_text"]
    if target is None:
        target = ArticleFact.objects.create(
            article=article,
            disease=disease,
            location=location,
            case_count=wanted.get("case_count"),
            death_count=wanted.get("death_count"),
            trend=wanted.get("trend", "unknown"),
            event_date=corrections["event_date"],
            fact_text=wanted.get("fact_text") or article.content_text[:400],
            confidence_score=0.9,
            extraction_method="manual",
            validation_status=ValidationStatus.VALIDATED,
            validation_notes=note,
            validated_by=analyst,
            validated_at=timezone.now(),
        )
    else:
        changed = {
            name: value for name, value in corrections.items()
            if getattr(target, name) != value
        }
        if changed:
            correct_article_fact(fact=target, reviewer=analyst, corrections=changed, notes=note)
        else:
            from apps.entities.services.review import validate_article_fact

            validate_article_fact(fact=target, reviewer=analyst, notes=note)
    for other in facts:
        if other.pk != target.pk and other.validation_status == ValidationStatus.UNREVIEWED:
            reject_article_fact(fact=other, reviewer=analyst, notes="Bukan fakta utama skenario.")

    confirm_information_type(article.pk, decision["category"], note, analyst)
    article.refresh_from_db()
    return target


def _scores_input(spec, signal):
    """Assessment model instrumen: komponen ancaman dari saran sistem,
    ditimpa nilai analis bila skenario menentukannya."""
    from apps.assessments.services.assessment import SignalAssessmentInput
    from apps.assessments.services.threat import suggest_threat_components

    s = spec["scores"]
    suggestion = suggest_threat_components(signal)
    components = dict(suggestion.components)
    override = dict(s.get("override") or {})
    direct_high = override.pop("direct_high", suggestion.direct_high)
    direct_reason = override.pop("direct_high_reason", suggestion.direct_high_reason)
    components.update(override)
    return SignalAssessmentInput(
        threat_disease_character=components["disease_character"],
        threat_magnitude=components["magnitude"],
        threat_development=components["development"],
        threat_regional_context=components["regional_context"],
        threat_direct_high=direct_high,
        threat_direct_high_reason=direct_reason,
        information_completeness_score=s["completeness"],
        evidence_consistency_score=s["consistency"],
        analytical_judgement=(
            f"Berdasarkan bukti yang tersedia, situasi {spec['title'].lower()} "
            "dinilai sesuai skor ancaman; skor hanya alat bantu prioritas."
        ),
        implications="Berpotensi menambah beban layanan kesehatan setempat.",
        recommended_actions=(
            "Konfirmasi data kepada dinas kesehatan setempat dan pantau "
            "perkembangan pemberitaan."
        ),
        assumptions="Angka kasus merujuk angka yang diberitakan artikel.",
        limitations="Belum tersedia data pembanding dari sumber resmi lain.",
    )


def _backdate(model, pk, **fields):
    model.objects.filter(pk=pk).update(**fields)


@transaction.atomic
def seed_articles(*, anchor, users, report: SeedReport):
    from apps.assessments.models import EarlyWarning, IntelligenceRecommendation, SignalAssessment
    from apps.assessments.services.assessment import (
        apply_assessment_recommendation,
        create_signal_assessment,
    )
    from apps.assessments.services.early_warning import (
        EarlyWarningInput,
        close_early_warning,
        default_early_warning_initial,
        issue_early_warning,
    )
    from apps.assessments.services.intelligence_recommendation import (
        IntelligenceRecommendationInput,
        approve_intelligence_recommendation,
        create_intelligence_recommendation_draft,
        default_intelligence_recommendation_initial,
    )
    from apps.assessments.services.workspace import (
        sync_signal_evaluations_from_information_balance,
    )
    from apps.entities.services import process_article_full
    from apps.signals.models import Signal
    from apps.signals.services import form_signal_from_article
    from apps.signals.services.lifecycle import (
        assign_signal,
        start_signal_review,
        validate_signal,
    )

    analyst = users["uat_analis"]
    reviewer = users["uat_reviewer"]
    participant = next(
        (u for name, u in users.items() if name.startswith("peserta_")), None
    )
    tz = timezone.get_current_timezone()

    def at(days_ago, hour=10):
        return at_date(anchor - timedelta(days=days_ago), hour)

    def at_date(day, hour=10):
        return timezone.make_aware(
            timezone.datetime.combine(day, timezone.datetime.min.time()).replace(hour=hour), tz
        )

    for spec in ARTICLES:
        key = spec["key"]
        stage = _stage_index(spec["stage"])
        article = _ingest(spec, anchor)
        process_article_full(article)
        article.refresh_from_db()
        _store_ai_suggestion(article, spec["ai_category"], AI_REASONS[spec["ai_category"]])
        report.articles[key] = article
        if stage < _stage_index("validated"):
            report.log(f"{key}: artikel di kotak masuk validasi")
            continue

        _validate_article(article, spec, analyst, anchor)
        if stage < _stage_index("merged"):
            report.log(f"{key}: artikel tervalidasi")
            continue
        if spec["stage"] == "merged":
            formation = form_signal_from_article(
                article=article,
                analyst=analyst,
                title=f"Indikasi {spec['title']}",
                summary=article.content_text[:600],
                notes=f"Artikel lanjutan skenario {key}.",
            )
            if formation.created:
                raise ValidationError(f"{key}: artikel lanjutan seharusnya digabung, bukan indikasi baru.")
            report.signals[key] = formation.signal
            report.log(f"{key}: artikel lanjutan digabung ke {formation.signal.code}")
            continue
        if spec["stage"] == "attached":
            from apps.signals.services.correlation import attach_article_to_signal

            target_signal = report.signals[spec["attach_to"]]
            attach_article_to_signal(
                signal=target_signal,
                article=article,
                actor=analyst,
                notes=f"Artikel lanjutan skenario {key}: kejadian yang sama, laporan terbaru.",
            )
            report.signals[key] = target_signal
            report.log(f"{key}: artikel lanjutan dikaitkan ke {target_signal.code}")
            continue

        formation = form_signal_from_article(
            article=article,
            analyst=analyst,
            title=f"Indikasi {spec['title']}",
            summary=article.content_text[:600],
            notes=f"Dibentuk untuk skenario {key}.",
        )
        signal = formation.signal
        _backdate(Signal, signal.pk, created_at=at_date(published_date(spec, anchor), 11))
        report.signals[key] = signal
        signal.refresh_from_db()
        # Indikasi yang berhenti di "Perlu Ditinjau" ditugaskan ke peserta pada
        # salinan kerja P1..P5 (agar peserta dapat memvalidasinya), selain
        # itu ke uat_reviewer.
        stops_at_review = stage < _stage_index("signal_validated")
        assignee = participant if (stops_at_review and participant) else reviewer
        assign_signal(signal=signal, analyst=assignee, assigned_by=analyst,
                      notes="Ditugaskan untuk konfirmasi.")
        if stops_at_review:
            report.log(f"{key}: indikasi {signal.code} perlu ditinjau (ditugaskan ke {assignee.username})")
            continue

        signal.refresh_from_db()
        start_signal_review(signal=signal, reviewer=reviewer)
        signal.refresh_from_db()
        validate_signal(
            signal=signal,
            reviewer=reviewer,
            judgement="Bukti dari sumber terverifikasi konsisten; indikasi layak dinilai.",
            implication="Perlu pemantauan perkembangan kasus.",
            recommended_action="Lanjutkan ke assessment ancaman.",
            notes=f"Validasi indikasi skenario {key}.",
        )
        if stage < _stage_index("assessed"):
            report.log(f"{key}: indikasi {signal.code} tervalidasi")
            continue

        signal.refresh_from_db()
        sync_signal_evaluations_from_information_balance(signal=signal, evaluator=analyst)
        assessment = create_signal_assessment(
            signal=signal, assessor=analyst, assessment_input=_scores_input(spec, signal),
        )
        report.assessments[key] = assessment
        if not spec.get("apply_recommendation", True):
            report.log(
                f"{key}: assessment {signal.code} ancaman {assessment.threat_score:.2f} "
                f"({assessment.threat_level}), keyakinan {assessment.recommended_confidence}, "
                f"belum diterapkan"
            )
            continue
        apply_assessment_recommendation(
            assessment=assessment, analyst=analyst,
            notes=f"Rekomendasi assessment diterapkan untuk skenario {key}.",
            follow_up_decision=assessment.follow_up_suggestion,
        )
        if stage < _stage_index("warned"):
            report.log(f"{key}: assessment {assessment.recommended_priority} diterapkan pada {signal.code}")
            continue

        assessment.refresh_from_db()
        initial = default_early_warning_initial(assessment)
        warning = issue_early_warning(
            assessment=assessment,
            analyst=reviewer,
            warning_input=EarlyWarningInput(
                title=initial["title"],
                summary=initial["summary"],
                recommended_actions=initial["recommended_actions"],
                decision_notes=f"Diterbitkan untuk skenario {key}.",
            ),
        )
        issued_days = spec.get("issued_days_ago", spec.get("days_ago", 0))
        _backdate(EarlyWarning, warning.pk, issued_at=at(issued_days, 14), created_at=at(issued_days, 14))
        _backdate(SignalAssessment, assessment.pk, completed_at=at(issued_days, 12))
        report.warnings[key] = warning

        if spec["stage"] == "closed_warning":
            warning.refresh_from_db()
            close_early_warning(
                warning=warning, analyst=reviewer,
                notes="Situasi terkendali; kasus menurun pada laporan lanjutan.",
            )
            _backdate(EarlyWarning, warning.pk, closed_at=at(max(issued_days - 7, 0), 9))
            report.log(f"{key}: peringatan {warning.code} diterbitkan lalu ditutup")
            continue
        if stage < _stage_index("recommended"):
            report.log(f"{key}: peringatan {warning.code} ({warning.level}) diterbitkan")
            continue

        assessment.refresh_from_db()
        initial = default_intelligence_recommendation_initial(assessment)
        recommendation = create_intelligence_recommendation_draft(
            assessment=assessment,
            analyst=analyst,
            recommendation_input=IntelligenceRecommendationInput(
                title=initial["title"],
                situation_summary=initial["situation_summary"],
                objective=initial["objective"],
                recommended_action=initial["recommended_action"],
                action_category=initial["action_category"],
                urgency=initial["urgency"],
                target_unit="Dinas Kesehatan setempat",
                due_date=None,
                success_indicators=initial["success_indicators"],
                assumptions=initial["assumptions"],
                information_gaps=initial["information_gaps"],
            ),
        )
        approve_intelligence_recommendation(
            recommendation=recommendation, analyst=reviewer,
            notes=f"Disetujui untuk skenario {key}.",
        )
        recommendation.refresh_from_db()
        report.recommendations[key] = recommendation
        report.log(
            f"{key}: peringatan {warning.code} + rekomendasi {recommendation.code} "
            f"({recommendation.status})"
        )
    _ = IntelligenceRecommendation  # dipakai pemanggil lewat report
    return report


def seed_dataset(*, anchor, password, copy: str = "") -> SeedReport:
    from django.test.utils import override_settings

    # Notifikasi seed tidak boleh mengirim email sungguhan.
    with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
        return _seed_dataset(anchor=anchor, password=password, copy=copy)


def _seed_dataset(*, anchor, password, copy="") -> SeedReport:
    report = SeedReport(anchor=anchor)
    users = seed_users(password, copy)
    seed_sources()
    seed_articles(anchor=anchor, users=users, report=report)
    return report
