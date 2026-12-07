import os
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .models import PushSubscription, Reminder, ReminderNotification


User = get_user_model()


class PushSubscriptionAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="push-user", password="safe-password-123")
        self.other = User.objects.create_user(username="other-user", password="safe-password-123")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_subscription_requires_authentication(self):
        self.client.force_authenticate(None)
        response = self.client.get("/api/reminders/notifications/subscription/")
        self.assertEqual(response.status_code, 401)

    def test_user_can_register_and_remove_own_subscription(self):
        subscription = {
            "endpoint": "https://push.example.test/subscription/unique-user",
            "keys": {"p256dh": "public-key", "auth": "auth-secret"},
        }
        response = self.client.post(
            "/api/reminders/notifications/subscription/",
            {"subscription": subscription},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(PushSubscription.objects.filter(user=self.user).exists())
        self.client.delete(
            "/api/reminders/notifications/subscription/",
            {"endpoint": subscription["endpoint"]},
            format="json",
        )
        self.assertFalse(PushSubscription.objects.filter(user=self.user).exists())

    def test_subscription_endpoint_is_not_visible_to_another_user(self):
        PushSubscription.objects.create(
            user=self.other,
            endpoint="https://push.example.test/subscription/other",
            p256dh="key",
            auth="auth",
        )
        response = self.client.get("/api/reminders/notifications/subscription/")
        self.assertFalse(response.data["enabled"])


class PushDispatchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="dispatch-user", password="safe-password-123")
        self.subscription = PushSubscription.objects.create(
            user=self.user,
            endpoint="https://push.example.test/subscription/dispatch",
            p256dh="public-key",
            auth="auth-secret",
        )
        self.reminder = Reminder.objects.create(
            user=self.user,
            title="School bag",
            category="Kids",
            remind_at=timezone.now() + timedelta(minutes=10),
        )

    @override_settings(ROOT_URLCONF="config.urls")
    @patch.dict(os.environ, {
        "PUSH_CRON_SECRET": "test-cron-secret",
        "VAPID_PUBLIC_KEY": "test-public",
        "VAPID_PRIVATE_KEY": "test-private",
        "VAPID_SUBJECT": "mailto:test@example.com",
    })
    @patch("pywebpush.webpush")
    def test_dispatch_sends_one_ten_minute_alert_once(self, send_push):
        client = APIClient()
        check_time = self.reminder.remind_at - timedelta(minutes=10)
        with patch("reminders.push_views.timezone.now", return_value=check_time):
            response = client.post(
                "/api/reminders/notifications/dispatch/",
                HTTP_X_CRON_SECRET="test-cron-secret",
                format="json",
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(send_push.call_count, 1)
        self.assertTrue(ReminderNotification.objects.filter(reminder=self.reminder, lead_minutes=10).exists())
        self.assertEqual(
            ReminderNotification.objects.filter(reminder=self.reminder).values_list("lead_minutes", flat=True).get(),
            10,
        )
        with patch("reminders.push_views.timezone.now", return_value=check_time):
            client.post(
                "/api/reminders/notifications/dispatch/",
                HTTP_X_CRON_SECRET="test-cron-secret",
                format="json",
            )
        self.assertEqual(send_push.call_count, 1)
        self.assertEqual(ReminderNotification.objects.filter(reminder=self.reminder).count(), 1)

    @override_settings(ROOT_URLCONF="config.urls")
    @patch.dict(os.environ, {
        "PUSH_CRON_SECRET": "test-cron-secret",
        "VAPID_PUBLIC_KEY": "test-public",
        "VAPID_PRIVATE_KEY": "test-private",
    })
    @patch("pywebpush.webpush")
    def test_dispatch_does_not_send_if_ten_minute_mark_was_missed(self, send_push):
        client = APIClient()
        late_check = self.reminder.remind_at - timedelta(minutes=2)
        with patch("reminders.push_views.timezone.now", return_value=late_check):
            response = client.post(
                "/api/reminders/notifications/dispatch/",
                HTTP_X_CRON_SECRET="test-cron-secret",
                format="json",
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(send_push.call_count, 0)
        self.assertFalse(ReminderNotification.objects.filter(reminder=self.reminder).exists())

    @patch.dict(os.environ, {"PUSH_CRON_SECRET": "test-cron-secret"})
    def test_dispatch_rejects_invalid_secret(self):
        response = APIClient().post(
            "/api/reminders/notifications/dispatch/",
            HTTP_X_CRON_SECRET="wrong",
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    @patch.dict(os.environ, {"PUSH_CRON_SECRET": "test-cron-secret"})
    def test_completed_reminder_is_not_sent(self):
        self.reminder.is_completed = True
        self.reminder.save(update_fields=["is_completed"])
        response = APIClient().post(
            "/api/reminders/notifications/dispatch/",
            HTTP_X_CRON_SECRET="test-cron-secret",
            format="json",
        )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(ReminderNotification.objects.count(), 0)
