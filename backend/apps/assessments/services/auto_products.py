"""Siapkan produk intelijen berikutnya secara otomatis, tanpa menerbitkannya.

- Setelah rekomendasi assessment prioritas Tinggi/Kritis diterapkan, Reviewer
  dan Admin diberi tahu bahwa draf Peringatan Dini sudah siap (form penerbitan
  sudah terisi otomatis dari assessment). Penerbitan tetap keputusan manusia.
- Setelah rekomendasi intelijen diselesaikan, draf Laporan Intelijen dibuat
  untuk indikasi tersebut bila belum ada draf yang memuatnya. Finalisasi dan
  distribusi tetap manual.

Keduanya bisa dimatikan dengan AUTO_DRAFT_PRODUCTS=false.
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.permissions import Roles

logger = logging.getLogger(__name__)

HIGH_PRIORITIES = {"high", "critical", "very_high"}


def _enabled() -> bool:
    return bool(getattr(settings, "AUTO_DRAFT_PRODUCTS", True))


def notify_early_warning_draft_ready(assessment, analyst=None) -> int:
    if not _enabled():
        return 0
    if str(getattr(assessment, "recommended_priority", "")) not in HIGH_PRIORITIES:
        return 0
    from apps.notifications.models import Notification
    from apps.notifications.services import notify_users

    try:
        return notify_users(
            notification_type=Notification.NotificationType.EARLY_WARNING_ISSUED,
            title=(
                f"Draf Peringatan Dini siap untuk {assessment.signal.code} "
                f"(prioritas {assessment.get_recommended_priority_display()})"
            ),
            body="Form penerbitan sudah terisi dari assessment; tinjau lalu terbitkan.",
            link_url=reverse("dashboard:early-warning") + f"?assessment={assessment.pk}",
            roles=(Roles.ADMIN, Roles.REVIEWER),
            exclude_user=analyst,
        )
    except Exception:  # noqa: BLE001
        logger.exception("Gagal memberi tahu draf peringatan dini")
        return 0


def create_report_draft_for_signal(signal, actor):
    """Draf laporan untuk satu indikasi; None bila tidak memenuhi syarat/sudah ada."""
    if not _enabled() or actor is None:
        return None
    from apps.assessments.models import IntelligenceReport
    from apps.assessments.services.intelligence_report import (
        create_intelligence_report,
        evaluate_report_signal,
    )

    if not evaluate_report_signal(signal).is_eligible:
        return None
    if IntelligenceReport.objects.filter(
        status=IntelligenceReport.Status.DRAFT,
        sections__signal=signal,
    ).exists():
        return None
    try:
        report = create_intelligence_report(
            signals=[signal],
            created_by=actor,
            kepada="Yth. Pimpinan",
            dari="",
            tembusan="",
            hal="",
            nilai="",
            report_date=timezone.localdate(),
            signature_block="",
        )
    except Exception:  # noqa: BLE001
        logger.exception("Gagal membuat draf laporan otomatis untuk %s", signal.pk)
        return None

    from apps.notifications.models import Notification
    from apps.notifications.services import notify_user

    notify_user(
        actor,
        notification_type=Notification.NotificationType.BATCH_FINISHED,
        title=f"Draf laporan {report.code} dibuat untuk {signal.code}",
        body="Lengkapi kop (Dari, Nilai, tanda tangan) lalu finalisasi.",
        link_url=reverse("dashboard:report-document-list"),
    )
    return report
