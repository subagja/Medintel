from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Notification


class NotificationMarkReadRedirectTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="notif-user",
            password="x",
        )
        self.client.force_login(self.user)
        self.notification = Notification.objects.create(
            recipient=self.user,
            title="Uji",
            body="Isi",
            link_url="/validasi-artikel/",
        )
        self.url = reverse("notifications:mark-read", args=[self.notification.pk])

    def test_internal_next_is_followed(self):
        response = self.client.post(self.url, {"next": "/sinyal-intelijen/"})
        self.assertRedirects(response, "/sinyal-intelijen/", fetch_redirect_response=False)

    def test_external_next_is_ignored(self):
        response = self.client.post(self.url, {"next": "https://evil.example/phish"})
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("evil.example", response["Location"])


class NotifyUserTests(TestCase):
    def test_notify_user_creates_single_unread_notification(self):
        from .services import notify_user

        user = get_user_model().objects.create_user(username="pemicu", password="x")
        self.assertTrue(
            notify_user(
                user,
                notification_type=Notification.NotificationType.BATCH_FINISHED,
                title="Koleksi selesai",
                link_url="/crawler-artikel/",
            )
        )
        self.assertEqual(Notification.objects.filter(recipient=user, is_read=False).count(), 1)
        self.assertFalse(
            notify_user(None, notification_type="batch_finished", title="x")
        )


class AutoIntegratedProcessingTests(TestCase):
    def test_auto_enqueue_is_skipped_safely_when_ai_not_ready(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from apps.assessments.services import integrated_processing

        admin = get_user_model().objects.create_user(
            username="master", password="x", is_superuser=True
        )
        session = SimpleNamespace(triggered_by=admin)
        with patch.object(integrated_processing, "ready_for_ai", return_value=["OPENAI_API_KEY"]):
            self.assertIsNone(integrated_processing.auto_enqueue_after_collection(session))

    def test_auto_enqueue_can_be_disabled(self):
        from types import SimpleNamespace

        from django.test import override_settings

        from apps.assessments.services import integrated_processing

        with override_settings(AUTO_INTEGRATED_PROCESSING=False):
            self.assertIsNone(
                integrated_processing.auto_enqueue_after_collection(SimpleNamespace(triggered_by=None))
            )
