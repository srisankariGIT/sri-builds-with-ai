from django.urls import path
from .views import ChatReminderView, ParseReminderView, ReminderDetailView, ReminderListCreateView
from .push_views import PushSubscriptionView, DispatchDueNotificationsView

urlpatterns = [
    path("", ReminderListCreateView.as_view(), name="reminder-list-create"),
    path("parse/", ParseReminderView.as_view(), name="reminder-parse"),
    path("chat/", ChatReminderView.as_view(), name="reminder-chat"),
    path("notifications/subscription/", PushSubscriptionView.as_view(), name="reminder-push-subscription"),
    path("notifications/dispatch/", DispatchDueNotificationsView.as_view(), name="reminder-push-dispatch"),
    path("<int:pk>/", ReminderDetailView.as_view(), name="reminder-detail"),
]
