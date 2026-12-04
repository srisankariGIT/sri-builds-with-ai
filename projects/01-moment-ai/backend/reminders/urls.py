from django.urls import path
from .views import ChatReminderView, ConfirmReminderDraftsView, ParseReminderView, ReminderDetailView, ReminderListCreateView

urlpatterns = [
    path("", ReminderListCreateView.as_view(), name="reminder-list-create"),
    path("parse/", ParseReminderView.as_view(), name="reminder-parse"),
    path("chat/", ChatReminderView.as_view(), name="reminder-chat"),
    path("confirm-batch/", ConfirmReminderDraftsView.as_view(), name="reminder-confirm-batch"),
    path("<int:pk>/", ReminderDetailView.as_view(), name="reminder-detail"),
]
