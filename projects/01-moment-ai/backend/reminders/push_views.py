import hmac
import json
import logging
import os
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from .models import PushSubscription, Reminder, ReminderNotification

logger = logging.getLogger(__name__)


class PushSubscriptionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "enabled": request.user.push_subscriptions.exists(),
            "public_key": os.getenv("VAPID_PUBLIC_KEY", ""),
        })

    def post(self, request):
        subscription = request.data.get("subscription")
        if not isinstance(subscription, dict):
            return Response({"error": "A valid browser subscription is required."}, status=status.HTTP_400_BAD_REQUEST)
        keys = subscription.get("keys") or {}
        endpoint = subscription.get("endpoint")
        p256dh, auth = keys.get("p256dh"), keys.get("auth")
        if not all(isinstance(value, str) and value for value in (endpoint, p256dh, auth)):
            return Response({"error": "The push subscription is incomplete."}, status=status.HTTP_400_BAD_REQUEST)
        PushSubscription.objects.update_or_create(
            endpoint=endpoint,
            defaults={"user": request.user, "p256dh": p256dh, "auth": auth},
        )
        return Response({"enabled": True}, status=status.HTTP_201_CREATED)

    def delete(self, request):
        endpoint = request.data.get("endpoint")
        queryset = request.user.push_subscriptions.all()
        if endpoint:
            queryset = queryset.filter(endpoint=endpoint)
        queryset.delete()
        return Response({"enabled": request.user.push_subscriptions.exists()})


class TestPushNotificationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        public_key = os.getenv("VAPID_PUBLIC_KEY", "")
        private_key = os.getenv("VAPID_PRIVATE_KEY", "")
        subject = os.getenv("VAPID_SUBJECT", "mailto:support@moment-ai.app")
        if not public_key or not private_key:
            return Response({"error": "Push delivery is not configured on the server."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        subscriptions = PushSubscription.objects.filter(user=request.user)
        if not subscriptions.exists():
            return Response({"error": "This account has no saved push subscription. Enable notifications on this device first."}, status=status.HTTP_400_BAD_REQUEST)

        from pywebpush import WebPushException, webpush

        payload = json.dumps({
            "title": "MOMent AI test notification",
            "body": "Great! Push notifications are reaching this device.",
            "url": "/",
            "tag": "moment-ai-push-test",
        })
        sent = 0
        failed = 0
        for subscription in subscriptions.iterator():
            try:
                webpush(
                    subscription_info={
                        "endpoint": subscription.endpoint,
                        "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
                    },
                    data=payload,
                    vapid_private_key=private_key,
                    vapid_claims={"sub": subject},
                )
                sent += 1
            except WebPushException as exc:
                status_code = getattr(getattr(exc, "response", None), "status_code", None)
                if status_code in (404, 410):
                    subscription.delete()
                failed += 1
                logger.warning("Push test delivery failed: subscription_id=%s status=%s", subscription.pk, status_code)
            except Exception:
                failed += 1
                logger.exception("Unexpected push test delivery failure for subscription %s", subscription.pk)

        if sent:
            return Response({"sent": sent, "failed": failed, "message": "Test push accepted by the push service."})
        return Response({"sent": 0, "failed": failed, "error": "The push service could not deliver the test notification. Check the server logs."}, status=status.HTTP_502_BAD_GATEWAY)


@method_decorator(csrf_exempt, name="dispatch")
class DispatchDueNotificationsView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        expected = os.getenv("PUSH_CRON_SECRET", "")
        supplied = request.headers.get("X-Cron-Secret", "")
        if not expected or not supplied or not hmac.compare_digest(expected, supplied):
            return Response({"error": "Unauthorized."}, status=status.HTTP_401_UNAUTHORIZED)

        public_key = os.getenv("VAPID_PUBLIC_KEY", "")
        private_key = os.getenv("VAPID_PRIVATE_KEY", "")
        subject = os.getenv("VAPID_SUBJECT", "mailto:support@moment-ai.app")
        if not public_key or not private_key:
            return Response({"error": "Push delivery is not configured."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        from pywebpush import WebPushException, webpush

        now = timezone.now()
        sent = 0
        failed = 0
        due_reminders = 0
        subscriptions_checked = 0
        reminders_without_subscriptions = 0
        expired_subscriptions = 0
        # The background check runs every five minutes; this grace window
        # tolerates scheduler delay while keeping delivery before reminder time.
        candidates = Reminder.objects.filter(
            is_completed=False,
            remind_at__gte=now - timedelta(minutes=20),
            remind_at__lte=now + timedelta(minutes=20),
        ).select_related("user")
        candidate_count = candidates.count()
        logger.warning(
            "PUSH_DIAGNOSTIC dispatch_started now=%s candidate_reminders=%s",
            now.isoformat(), candidate_count,
        )
        for reminder in candidates.iterator():
            # MOMent AI sends exactly one alert, 10 minutes before the reminder.
            lead_minutes = 10
            due_at = reminder.remind_at - timedelta(minutes=lead_minutes)
            if due_at > now or due_at < now - timedelta(minutes=7):
                continue
            due_reminders += 1
            registered_subscriptions = PushSubscription.objects.filter(user=reminder.user).count()
            logger.warning(
                "PUSH_DIAGNOSTIC reminder_due reminder_id=%s registered_subscriptions=%s lead_minutes=%s",
                reminder.pk, registered_subscriptions, lead_minutes,
            )
            try:
                with transaction.atomic():
                    ReminderNotification.objects.create(reminder=reminder, lead_minutes=lead_minutes)
            except IntegrityError:
                logger.warning(
                    "PUSH_DIAGNOSTIC duplicate_notification_marker reminder_id=%s lead_minutes=%s registered_subscriptions=%s",
                    reminder.pk, lead_minutes, registered_subscriptions,
                )
                continue

            payload = json.dumps({
                "title": "MOMent AI reminder",
                "body": reminder.title,
                "url": "/",
                "tag": f"moment-reminder-{reminder.id}-{lead_minutes}",
            })
            subscriptions = PushSubscription.objects.filter(user=reminder.user)
            subscription_count = subscriptions.count()
            if subscription_count == 0:
                reminders_without_subscriptions += 1
                logger.warning(
                    "Push reminder is due but has no registered subscriptions: reminder_id=%s",
                    reminder.pk,
                )
            else:
                logger.info(
                    "Push reminder is due: reminder_id=%s subscriptions=%s",
                    reminder.pk, subscription_count,
                )
            successful_deliveries = 0
            for subscription in subscriptions.iterator():
                subscriptions_checked += 1
                try:
                    webpush(
                        subscription_info={
                            "endpoint": subscription.endpoint,
                            "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
                        },
                        data=payload,
                        vapid_private_key=private_key,
                        vapid_claims={"sub": subject},
                    )
                    sent += 1
                    successful_deliveries += 1
                except WebPushException as exc:
                    status_code = getattr(getattr(exc, "response", None), "status_code", None)
                    if status_code in (404, 410):
                        expired_subscriptions += 1
                        logger.warning(
                            "Push subscription expired: subscription_id=%s status=%s",
                            subscription.pk, status_code,
                        )
                        subscription.delete()
                    else:
                        failed += 1
                        logger.warning(
                            "Push delivery failed: subscription_id=%s status=%s",
                            subscription.pk, status_code,
                        )
                except Exception:
                    failed += 1
                    logger.exception("Unexpected push delivery failure for subscription %s", subscription.pk)
            # Keep the idempotency marker only after at least one device
            # accepted the notification. Otherwise a later background check retries.
            if successful_deliveries == 0:
                ReminderNotification.objects.filter(
                    reminder=reminder, lead_minutes=lead_minutes
                ).delete()
        result = {
            "sent": sent,
            "failed": failed,
            "candidate_reminders": candidate_count,
            "due_reminders": due_reminders,
            "subscriptions_checked": subscriptions_checked,
            "reminders_without_subscriptions": reminders_without_subscriptions,
            "expired_subscriptions": expired_subscriptions,
        }
        logger.warning("PUSH_DIAGNOSTIC dispatch_completed: %s", result)
        return Response(result)
