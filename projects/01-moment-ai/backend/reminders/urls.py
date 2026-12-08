from django.urls import path
from .push_views import DispatchDueNotificationsView, PushSubscriptionView, TestPushNotificationView
from .views import ChatReminderView, ConfirmReminderDraftsView, ParseReminderView, ReminderDetailView, ReminderListCreateView

urlpatterns = [
    path("", ReminderListCreateView.as_view(), name="reminder-list-create"),
    path("parse/", ParseReminderView.as_view(), name="reminder-parse"),
    path("chat/", ChatReminderView.as_view(), name="reminder-chat"),
    path("confirm-batch/", ConfirmReminderDraftsView.as_view(), name="reminder-confirm-batch"),
    path("notifications/subscription/", PushSubscriptionView.as_view(), name="push-subscription"),
    path("notifications/test/", TestPushNotificationView.as_view(), name="push-test"),
    path("notifications/dispatch/", DispatchDueNotificationsView.as_view(), name="push-dispatch"),
    path("<int:pk>/", ReminderDetailView.as_view(), name="reminder-detail"),
]
