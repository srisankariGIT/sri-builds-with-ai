from django.conf import settings
from django.db import models

class Reminder(models.Model):
    CATEGORIES = [
        ("Family", "Family"), ("Kids", "Kids"), ("Work", "Work"),
        ("Health", "Health"), ("Personal", "Personal"), ("Other", "Other"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reminders")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=50, choices=CATEGORIES, default="Personal")
    remind_at = models.DateTimeField()
    is_completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("remind_at",)

    def __str__(self):
        return self.title


class PushSubscription(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_subscriptions")
    endpoint = models.URLField(max_length=2000, unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Push subscription for user {self.user_id}"


class ReminderNotification(models.Model):
    reminder = models.ForeignKey(Reminder, on_delete=models.CASCADE, related_name="notification_deliveries")
    lead_minutes = models.PositiveSmallIntegerField()
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("reminder", "lead_minutes"), name="unique_reminder_notification_offset")
        ]
