from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.accounts.permissions import (
    Roles,
    has_role,
    require_role_by_method,
)

from apps.articles.models import Article
from apps.assessments.models import ArticleValidationAssessment

from .forms import SignalFormationForm, SignalReviewForm
from .models import Signal, SignalArticle
from .services import (
    correct_signal,
    evaluate_article_signal_candidate,
    form_signal_from_article,
    reject_signal,
    start_signal_review,
    validate_signal,
)
from .services.correlation import (
    attach_article_to_signal,
    detach_article_from_signal,
    merge_signals,
    split_signal,
    update_article_support_type,
)


def _candidate_articles():
    return (
        Article.objects.filter(
            validation_assessment__validation_status=(
                ArticleValidationAssessment.ValidationStatus.VALIDATED
            ),
            validation_assessment__evaluated_by__isnull=False,
        )
        .exclude(
            validation_assessment__source_reliability=(
                ArticleValidationAssessment.SourceReliability.F
            )
        )
        .exclude(
            validation_assessment__information_credibility=(
                ArticleValidationAssessment
                .InformationCredibility
                .UNASSESSABLE
            )
        )
        .exclude(signal_links__isnull=False)
        .select_related("source", "validation_assessment")
        .prefetch_related(
            "article_diseases__disease",
            "article_locations__location",
            "facts__disease",
            "facts__location",
        )
        .distinct()
        .order_by(F("published_at").desc(nulls_last=True), "-crawled_at")
    )


def _signals():
    return (
        Signal.objects.select_related(
            "primary_disease",
            "primary_location",
            "assigned_to",
            "validated_by",
        )
        .prefetch_related(
            "signal_articles__article__source",
            "signal_articles__article__facts__disease",
            "signal_articles__article__facts__location",
            "signal_indicators__indicator__indicator_type",
            "signal_requirements__requirement",
            "histories__changed_by",
        )
        .order_by("-last_updated_at")
    )


def _filter_signals(queryset, filters):
    """Pencarian daftar indikasi: kata kunci (kode, judul, penyakit, lokasi),
    status, dan tanggal terbit artikel pendukung."""
    from datetime import date as date_cls

    from django.db.models import Q

    text = filters.get("q")
    if text:
        for word in text.split():
            queryset = queryset.filter(
                Q(code__icontains=word)
                | Q(title__icontains=word)
                | Q(primary_disease__name__icontains=word)
                | Q(primary_location__name__icontains=word)
            )
    status = filters.get("status")
    if status:
        queryset = queryset.filter(status=status)
    raw_date = filters.get("date")
    if raw_date:
        try:
            day = date_cls.fromisoformat(raw_date)
        except ValueError:
            filters["date"] = ""
        else:
            queryset = queryset.filter(
                signal_articles__article__published_at__date=day
            ).distinct()
    return queryset


MISSING = "Belum tersedia"

LOCATION_LEVEL_LABELS = {
    "country": "tingkat negara",
    "province": "tingkat provinsi",
    "regency": "tingkat kabupaten/kota",
    "city": "tingkat kabupaten/kota",
    "district": "tingkat kecamatan",
    "village": "tingkat desa/kelurahan",
}


def _evidence_rows(signal):
    """Isi artikel sumber per indikasi, dengan unsur kosong ditandai
    'Belum tersedia' sebagai kebutuhan verifikasi."""
    rows = []
    for relation in signal.signal_articles.all():
        article = relation.article
        facts = [
            fact
            for fact in article.facts.all()
            if fact.validation_status != "rejected"
            and (
                not signal.primary_disease_id
                or fact.disease_id == signal.primary_disease_id
            )
        ]
        fact = facts[0] if facts else None
        location = (fact.location if fact and fact.location_id else None) or (
            signal.primary_location
        )
        level = LOCATION_LEVEL_LABELS.get(
            getattr(location, "administrative_level", ""), ""
        )
        missing = []

        def value(raw, label):
            if raw in (None, ""):
                missing.append(label)
                return MISSING
            return raw

        rows.append(
            {
                "relation": relation,
                "article": article,
                "published_at": article.published_at,
                "disease": value(
                    fact.disease.name if fact and fact.disease_id else (
                        signal.primary_disease.name
                        if signal.primary_disease_id
                        else None
                    ),
                    "penyakit",
                ),
                "location": value(location.name if location else None, "lokasi"),
                "location_level": level,
                "case_count": value(fact.case_count if fact else None, "jumlah kasus"),
                "death_count": value(fact.death_count if fact else None, "jumlah kematian"),
                "trend": (
                    fact.get_trend_display()
                    if fact and fact.trend and fact.trend != "unknown"
                    else value(None, "perkembangan/tren")
                ),
                "event_date": value(
                    fact.event_date.strftime("%d-%m-%Y")
                    if fact and fact.event_date
                    else None,
                    "tanggal kejadian",
                ),
                "missing": missing,
            }
        )
    return rows


def _workspace_url(*, mode: str, article_id=None, signal_id=None) -> str:
    url = reverse("dashboard:signal-workspace")
    parameters = [f"mode={mode}"]
    if article_id:
        parameters.append(f"article={article_id}")
    if signal_id:
        parameters.append(f"signal={signal_id}")
    return f"{url}?{'&'.join(parameters)}"


def _error_text(exc: Exception) -> str:
    return " ".join(getattr(exc, "messages", [str(exc)]))


@require_role_by_method(
    read_roles=Roles.ALL,
    write_roles=Roles.CONTRIBUTORS,
)
def signal_workspace(request: HttpRequest) -> HttpResponse:
    mode = request.GET.get("mode", "candidates")
    if mode not in {"candidates", "signals"}:
        mode = "candidates"

    candidate_rows = []
    for article in _candidate_articles()[:100]:
        candidate = evaluate_article_signal_candidate(article)
        if candidate.is_ready:
            candidate_rows.append(candidate)

    # Artikel yang sudah Valid tetapi belum memenuhi syarat indikasi. Tanpa
    # daftar ini artikel tersebut "hilang" di antara Validasi dan Indikasi.
    blocked_rows = []
    validated_without_signal = (
        Article.objects.filter(
            validation_assessment__validation_status=(
                ArticleValidationAssessment.ValidationStatus.VALIDATED
            ),
        )
        .exclude(signal_links__isnull=False)
        .select_related("source", "validation_assessment")
        .order_by(F("published_at").desc(nulls_last=True), "-crawled_at")
    )
    for article in validated_without_signal[:100]:
        candidate = evaluate_article_signal_candidate(article)
        if not candidate.is_ready:
            blocked_rows.append(candidate)

    signal_filters = {
        "q": (request.GET.get("q") or "").strip(),
        "status": (request.GET.get("status") or "").strip(),
        "date": (request.GET.get("date") or "").strip(),
    }
    signal_rows = _filter_signals(_signals(), signal_filters)[:100]

    selected_candidate = None
    selected_signal = None
    formation_form = None
    review_form = None

    selected_article_id = (
        request.POST.get("article_id") or request.GET.get("article")
    )
    selected_signal_id = (
        request.POST.get("signal_id") or request.GET.get("signal")
    )

    if mode == "candidates" and candidate_rows:
        selected_candidate = next(
            (
                item
                for item in candidate_rows
                if str(item.article.pk) == str(selected_article_id)
            ),
            candidate_rows[0],
        )
        formation_form = SignalFormationForm(
            request.POST or None,
            article=selected_candidate.article,
            candidate=selected_candidate,
        )

    if mode == "signals" and signal_rows:
        selected_signal = next(
            (
                item
                for item in signal_rows
                if str(item.pk) == str(selected_signal_id)
            ),
            signal_rows[0],
        )
        review_form = SignalReviewForm(
            request.POST or None,
            instance=selected_signal,
        )

    if request.method == "POST":
        action = request.POST.get("action", "")

        if not request.user.is_authenticated:
            messages.error(request, "Pengguna harus login untuk memproses indikasi.")
            return redirect(_workspace_url(mode=mode))

        if action == "form_signal":
            article = get_object_or_404(
                Article.objects.select_related("source"),
                pk=request.POST.get("article_id"),
            )
            candidate = evaluate_article_signal_candidate(article)
            formation_form = SignalFormationForm(
                request.POST,
                article=article,
                candidate=candidate,
            )
            if formation_form.is_valid():
                try:
                    result = form_signal_from_article(
                        article=article,
                        analyst=request.user,
                        title=formation_form.cleaned_data["title"],
                        summary=formation_form.cleaned_data["summary"],
                        notes=formation_form.cleaned_data["formation_notes"],
                    )
                except ValidationError as exc:
                    formation_form.add_error(None, exc)
                else:
                    if result.created:
                        messages.success(
                            request,
                            f"Kandidat indikasi {result.signal.code} berhasil dibentuk.",
                        )
                    else:
                        messages.info(
                            request,
                            f"Artikel digabungkan ke indikasi {result.signal.code}.",
                        )
                    return redirect(
                        _workspace_url(
                            mode="signals",
                            signal_id=result.signal.pk,
                        )
                    )

            selected_candidate = candidate
            mode = "candidates"

        elif action in {"validate_signal", "reject_signal"}:
            signal = get_object_or_404(Signal, pk=request.POST.get("signal_id"))
            review_form = SignalReviewForm(request.POST, instance=signal)
            mode = "signals"
            selected_signal = signal

            if not has_role(request.user, *Roles.APPROVERS):
                messages.error(
                    request,
                    "Konfirmasi/penolakan indikasi memerlukan peran Reviewer atau Admin.",
                )
            elif review_form.is_valid():
                notes = review_form.cleaned_data["review_notes"]
                try:
                    if action == "reject_signal":
                        reject_signal(
                            signal=signal,
                            reviewer=request.user,
                            notes=notes,
                        )
                        messages.success(
                            request,
                            f"Indikasi {signal.code} berhasil ditolak.",
                        )
                    else:
                        _confirm_signal(
                            signal=signal,
                            reviewer=request.user,
                            form=review_form,
                            notes=notes,
                        )
                        messages.success(
                            request,
                            f"Indikasi {signal.code} berhasil dikonfirmasi analis.",
                        )
                except ValidationError as exc:
                    review_form.add_error(None, exc)
                else:
                    return redirect(
                        _workspace_url(mode="signals", signal_id=signal.pk)
                    )

        elif action == "attach_article":
            signal = get_object_or_404(Signal, pk=request.POST.get("signal_id"))
            mode = "signals"
            selected_signal = signal
            article_id = request.POST.get("attach_article_id", "").strip()
            support_type = request.POST.get(
                "attach_support_type", SignalArticle.SupportType.SUPPORTING
            )
            try:
                article = Article.objects.get(pk=article_id)
                attach_article_to_signal(
                    signal=signal,
                    article=article,
                    actor=request.user,
                    support_type=support_type,
                )
            except (Article.DoesNotExist, ValueError):
                messages.error(request, "Artikel tidak ditemukan.")
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                messages.success(
                    request,
                    f"Artikel berhasil ditambahkan ke indikasi {signal.code}.",
                )
                return redirect(
                    _workspace_url(mode="signals", signal_id=signal.pk)
                )

        elif action == "detach_article":
            signal = get_object_or_404(Signal, pk=request.POST.get("signal_id"))
            mode = "signals"
            selected_signal = signal
            link = get_object_or_404(
                SignalArticle,
                pk=request.POST.get("signal_article_id"),
                signal=signal,
            )
            try:
                detach_article_from_signal(
                    signal_article=link,
                    actor=request.user,
                    reason=request.POST.get("detach_reason", ""),
                )
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                messages.success(request, "Artikel berhasil dilepas dari indikasi.")
                return redirect(
                    _workspace_url(mode="signals", signal_id=signal.pk)
                )

        elif action == "update_support_type":
            signal = get_object_or_404(Signal, pk=request.POST.get("signal_id"))
            mode = "signals"
            selected_signal = signal
            link = get_object_or_404(
                SignalArticle,
                pk=request.POST.get("signal_article_id"),
                signal=signal,
            )
            try:
                update_article_support_type(
                    signal_article=link,
                    support_type=request.POST.get("support_type", ""),
                    actor=request.user,
                )
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                messages.success(request, "Jenis dukungan artikel berhasil diperbarui.")
                return redirect(
                    _workspace_url(mode="signals", signal_id=signal.pk)
                )

        elif action == "merge_signal":
            signal = get_object_or_404(Signal, pk=request.POST.get("signal_id"))
            mode = "signals"
            selected_signal = signal
            secondary = get_object_or_404(
                Signal, pk=request.POST.get("merge_secondary_signal_id")
            )
            try:
                merge_signals(
                    primary_signal=signal,
                    secondary_signal=secondary,
                    actor=request.user,
                    reason=request.POST.get("merge_reason", ""),
                )
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                messages.success(
                    request,
                    f"Indikasi {secondary.code} berhasil digabungkan ke {signal.code}.",
                )
                return redirect(
                    _workspace_url(mode="signals", signal_id=signal.pk)
                )

        elif action == "split_signal":
            signal = get_object_or_404(Signal, pk=request.POST.get("signal_id"))
            mode = "signals"
            selected_signal = signal
            article_ids = request.POST.getlist("split_article_ids")
            try:
                new_signal = split_signal(
                    source_signal=signal,
                    article_ids=article_ids,
                    actor=request.user,
                    new_title=request.POST.get("split_title", ""),
                    new_summary=request.POST.get("split_summary", ""),
                    reason=request.POST.get("split_reason", ""),
                )
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                messages.success(
                    request,
                    f"Indikasi baru {new_signal.code} berhasil dibentuk dari pemisahan.",
                )
                return redirect(
                    _workspace_url(mode="signals", signal_id=new_signal.pk)
                )

    summary = {
        "candidates": len(candidate_rows),
        "blocked": len(blocked_rows),
        "needs_review": Signal.objects.filter(
            status__in=[Signal.Status.NEEDS_REVIEW, Signal.Status.UNDER_REVIEW]
        ).count(),
        "validated": Signal.objects.filter(
            status__in=[Signal.Status.VALIDATED, Signal.Status.CORRECTED]
        ).count(),
        "escalated": Signal.objects.filter(status=Signal.Status.ESCALATED).count(),
    }

    attachable_articles = []
    merge_candidates = []
    if selected_signal is not None:
        linked_article_ids = selected_signal.signal_articles.values_list(
            "article_id", flat=True
        )
        attachable_articles = list(
            Article.objects.filter(
                diseases=selected_signal.primary_disease,
            )
            .exclude(id__in=linked_article_ids)
            .select_related("source")
            .order_by(F("published_at").desc(nulls_last=True))[:30]
        )
        merge_candidates = list(
            Signal.objects.filter(
                primary_disease=selected_signal.primary_disease,
            )
            .exclude(id=selected_signal.id)
            .exclude(
                status__in=[Signal.Status.REJECTED, Signal.Status.CLOSED]
            )
            .select_related("primary_location")
            .order_by("-last_updated_at")[:20]
        )

    return render(
        request,
        "signals/signal_workspace.html",
        {
            "page_title": "Indikasi Intelijen",
            "active_menu": "signals",
            "mode": mode,
            "candidate_rows": candidate_rows,
            "blocked_rows": blocked_rows,
            "signal_rows": signal_rows,
            "signal_filters": signal_filters,
            "signal_status_choices": Signal.Status.choices,
            "current_assessment": (
                selected_signal.assessments.filter(is_current=True)
                .order_by("-version")
                .first()
                if selected_signal
                else None
            ),
            "evidence_rows": (
                _evidence_rows(selected_signal) if selected_signal else []
            ),
            "selected_candidate": selected_candidate,
            "selected_signal": selected_signal,
            "formation_form": formation_form,
            "review_form": review_form,
            "summary": summary,
            "attachable_articles": attachable_articles,
            "merge_candidates": merge_candidates,
            "support_type_choices": SignalArticle.SupportType.choices,
        },
    )


@transaction.atomic
def _confirm_signal(*, signal: Signal, reviewer, form, notes: str) -> Signal:
    if signal.status == Signal.Status.NEEDS_REVIEW:
        start_signal_review(signal=signal, reviewer=reviewer, notes=notes)
        signal.refresh_from_db()

    correction_fields = [
        "title",
        "summary",
        "event_start_date",
        "event_end_date",
        "priority_level",
        "confidence_level",
        "event_classification",
        "classification_basis",
        "analyst_judgement",
        "implication",
        "recommended_action",
        "information_gaps",
    ]
    corrections = {
        field_name: form.cleaned_data[field_name]
        for field_name in correction_fields
        if getattr(signal, field_name) != form.cleaned_data[field_name]
    }

    if corrections:
        correct_signal(
            signal=signal,
            reviewer=reviewer,
            corrections=corrections,
            notes=notes,
        )
        signal.refresh_from_db()

    if signal.status == Signal.Status.VALIDATED:
        raise ValidationError("Indikasi sudah tervalidasi dan tidak berubah.")

    return validate_signal(
        signal=signal,
        reviewer=reviewer,
        judgement=form.cleaned_data["analyst_judgement"],
        implication=form.cleaned_data["implication"],
        recommended_action=form.cleaned_data["recommended_action"],
        information_gaps=form.cleaned_data["information_gaps"],
        notes=notes,
    )
