from django.contrib import admin
from .models import PushSubscription, Reminder, ReminderNotification


@admin.register(Reminder)
class ReminderAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user", "category", "remind_at", "is_completed")
    list_filter = ("category", "is_completed")
    search_fields = ("title", "description", "user__username")


@admin.register(PushSubscription)
class PushSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "created_at", "updated_at")
    search_fields = ("user__username", "endpoint")


@admin.register(ReminderNotification)
class ReminderNotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "reminder", "lead_minutes", "sent_at")
    list_filter = ("lead_minutes",)
