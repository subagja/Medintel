from __future__ import annotations

import logging
from datetime import timedelta

from django.db import OperationalError, close_old_connections
from django.utils import timezone

from apps.crawlers.google_news_crawler import GoogleNewsRssCrawler
from apps.crawlers.http_client import CrawlerHttpError, RobotsDeniedError
from apps.crawlers.real_crawler import GenericHtmlCrawler
from apps.crawlers.rss_crawler import OfficialRssCrawler
from apps.crawlers.services import run_crawler

from ..models import CollectionJob, CollectionJobLog
from .queue import (
    claim_next_collection_job,
    log_collection_job,
    schedule_collection_job_retry,
)


logger = logging.getLogger(__name__)


def build_crawler_for_collection_job(job: CollectionJob):
    from apps.uat.mode import uat_enabled

    if uat_enabled():
        # Mode UAT: putar ulang korpus beku, tanpa akses internet.
        from apps.uat.replay_crawler import build_frozen_crawler

        return build_frozen_crawler(job)
    session = job.session
    article_limit = (
        session.article_limit
        if session
        else job.metadata.get("article_limit")
    )
    candidate_limit = (
        session.candidate_limit
        if session
        else job.metadata.get("candidate_limit")
    )
    common = {
        "limit": article_limit,
        "candidate_limit": candidate_limit,
    }
    if job.job_type == CollectionJob.JobType.RSS:
        if not job.source_id:
            raise ValueError("Job RSS resmi harus memiliki sumber.")
        return OfficialRssCrawler(source_code=job.source.code, **common)
    if job.job_type == CollectionJob.JobType.GOOGLE_NEWS:
        allowed_source_codes = None
        if session:
            allowed_source_codes = tuple(
                session.metadata.get("google_news_source_codes", ())
            )
        elif job.metadata.get("allowed_source_codes"):
            allowed_source_codes = tuple(job.metadata["allowed_source_codes"])
        return GoogleNewsRssCrawler(
            allowed_source_codes=allowed_source_codes,
            max_age_days=job.metadata.get("max_age_days"),
            **common,
        )
    if not job.source_id:
        raise ValueError("Job HTML harus memiliki sumber.")
    return GenericHtmlCrawler(source_code=job.source.code, **common)


def is_transient_collection_error(exc: Exception) -> bool:
    if isinstance(exc, RobotsDeniedError):
        return False
    if isinstance(
        exc,
        (TimeoutError, ConnectionError, OperationalError, CrawlerHttpError),
    ):
        return True
    message = str(exc).casefold()
    markers = (
        "timeout",
        "timed out",
        "connection",
        "temporarily",
        "sementara",
        "429",
        "500",
        "502",
        "503",
        "504",
        "521",
        "522",
        "database is locked",
    )
    return any(marker in message for marker in markers)


FINISHED_SESSION_STATUSES = {
    CollectionJob.Status.COMPLETED,
    CollectionJob.Status.COMPLETED_WITH_ERRORS,
    CollectionJob.Status.FAILED,
}


def notify_session_if_finished(job: CollectionJob) -> bool:
    """Beri tahu pemicu sesi koleksi sekali saat seluruh job sesinya selesai."""
    from django.db import transaction
    from django.urls import reverse

    from apps.collection.models import CollectionSession
    from apps.notifications.models import Notification
    from apps.notifications.services import notify_user

    session_id = getattr(job, "session_id", None)
    if not session_id:
        return False
    try:
        with transaction.atomic():
            session = CollectionSession.objects.select_for_update().get(pk=session_id)
            status = session.status
            metadata = dict(session.metadata or {})
            if status not in FINISHED_SESSION_STATUSES or metadata.get("finish_notified"):
                return False
            metadata["finish_notified"] = True
            session.metadata = metadata
            session.save(update_fields=["metadata"])
        totals = session.totals
        failed = status == CollectionJob.Status.FAILED
        if not failed and totals.get("total_created"):
            from apps.assessments.services.integrated_processing import (
                auto_enqueue_after_collection,
            )

            auto_enqueue_after_collection(session)
        return notify_user(
            session.triggered_by,
            notification_type=(
                Notification.NotificationType.BATCH_FAILED
                if failed
                else Notification.NotificationType.BATCH_FINISHED
            ),
            title=(
                f"Koleksi {session.reference} gagal"
                if failed
                else f"Koleksi {session.reference} selesai: {totals['total_created']} artikel baru"
            ),
            body=(
                f"{totals['total_duplicate']} duplikat, {totals['total_rejected']} ditolak, "
                f"{totals['total_failed']} gagal diambil."
            ),
            link_url=reverse("dashboard:crawler-session-detail", args=[session.pk]),
        )
    except Exception:  # noqa: BLE001 - notifikasi tidak boleh menggagalkan worker
        logger.exception("Gagal mengirim notifikasi sesi koleksi %s", session_id)
        return False


def execute_collection_job(job: CollectionJob) -> CollectionJob:
    close_old_connections()
    try:
        job = CollectionJob.objects.select_related(
            "source", "session", "triggered_by"
        ).get(pk=job.pk)
        crawler = build_crawler_for_collection_job(job)
        log_collection_job(
            job,
            event="started",
            message=f"Eksekusi dimulai melalui {crawler.__class__.__name__}.",
        )
        try:
            result = run_crawler(
                crawler,
                triggered_by=job.triggered_by,
                trigger_type=job.trigger_type,
                session=job.session,
                existing_job_id=job.id,
            )
        except Exception as exc:
            job.refresh_from_db()
            if (
                job.status == CollectionJob.Status.FAILED
                and is_transient_collection_error(exc)
                and schedule_collection_job_retry(
                    job=job,
                    error_message=str(exc),
                )
            ):
                logger.warning("Job %s dijadwalkan retry: %s", job.id, exc)
            else:
                log_collection_job(
                    job,
                    event="failed",
                    message=str(exc) or "Eksekusi crawler gagal.",
                    level=CollectionJobLog.Level.ERROR,
                )
            notify_session_if_finished(job)
            return CollectionJob.objects.get(pk=job.pk)

        job.refresh_from_db()
        notify_session_if_finished(job)
        if job.status in {
            CollectionJob.Status.COMPLETED,
            CollectionJob.Status.COMPLETED_WITH_ERRORS,
        }:
            log_collection_job(
                job,
                event="completed",
                message=(
                    "Eksekusi selesai: "
                    f"{result.total_created} baru, "
                    f"{result.total_duplicate} duplikat, "
                    f"{result.total_rejected} ditolak, "
                    f"{result.total_failed} gagal."
                ),
            )
        return job
    finally:
        close_old_connections()


def claim_and_execute_one(*, worker_id: str, lease_seconds: int = 180):
    job = claim_next_collection_job(
        worker_id=worker_id,
        lease_seconds=lease_seconds,
    )
    if job is None:
        return None
    return execute_collection_job(job)


def active_worker_cutoff(*, seconds: int = 30):
    return timezone.now() - timedelta(seconds=max(seconds, 5))
