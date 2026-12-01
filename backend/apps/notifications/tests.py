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
