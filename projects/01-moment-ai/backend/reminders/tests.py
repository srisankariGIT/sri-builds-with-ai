from datetime import timedelta
import json
import os
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Reminder

User = get_user_model()


def gemini_response(payload):
    """Build the response envelope returned by Gemini's generateContent API."""
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps({
        "candidates": [{
            "content": {
                "parts": [{"text": json.dumps(payload)}]
            }
        }]
    }).encode("utf-8")
    return response


class ReminderApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="owner", password="StrongPass!234")
        self.other = User.objects.create_user(username="other", password="StrongPass!234")
        self.client.force_authenticate(self.user)
        self.payload = {
            "title": "School pickup",
            "description": "Pick up at the main gate",
            "category": "Kids",
            "remind_at": (timezone.now() + timedelta(days=1)).isoformat(),
        }

    def test_create_and_list_reminder(self):
        created = self.client.post("/api/reminders/", self.payload, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["title"], "School pickup")
        listed = self.client.get("/api/reminders/")
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.data[0]["title"], "School pickup")

    def test_user_only_sees_own_reminders(self):
        Reminder.objects.create(
            user=self.other, title="Private", category="Personal",
            remind_at=timezone.now() + timedelta(days=1),
        )
        response = self.client.get("/api/reminders/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_user_cannot_retrieve_another_users_reminder(self):
        private = Reminder.objects.create(
            user=self.other, title="Private", category="Personal",
            remind_at=timezone.now() + timedelta(days=1),
        )
        self.assertEqual(
            self.client.get(f"/api/reminders/{private.id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_update_and_delete_own_reminder(self):
        item = Reminder.objects.create(
            user=self.user, title="Old", category="Personal",
            remind_at=timezone.now() + timedelta(days=1),
        )
        update = self.client.patch(
            f"/api/reminders/{item.id}/", {"title": "Updated"}, format="json"
        )
        self.assertEqual(update.status_code, status.HTTP_200_OK)
        self.assertEqual(update.data["title"], "Updated")
        self.assertEqual(
            self.client.delete(f"/api/reminders/{item.id}/").status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_rejects_past_date(self):
        payload = {
            **self.payload,
            "remind_at": (timezone.now() - timedelta(days=1)).isoformat(),
        }
        self.assertEqual(
            self.client.post("/api/reminders/", payload, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_requires_authentication(self):
        self.client.force_authenticate(user=None)
        response = self.client.get("/api/reminders/")
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_ai_parse_requires_gemini_configuration_and_does_not_save(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            response = self.client.post(
                "/api/reminders/parse/",
                {"text": "Remind me tomorrow"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(Reminder.objects.count(), 0)

    def test_ai_parse_requires_authentication(self):
        self.client.force_authenticate(user=None)
        response = self.client.post(
            "/api/reminders/parse/",
            {"text": "Remind me tomorrow at 9 AM"},
            format="json",
        )
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    @patch("reminders.views.urlopen")
    def test_ai_parse_returns_reviewable_gemini_draft_without_saving(self, mocked_urlopen):
        mocked_urlopen.return_value = gemini_response({
            "title": "School pickup",
            "description": "Pick up from the main gate",
            "category": "Kids",
            "remind_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "needs_clarification": False,
            "clarification_question": "",
        })
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            response = self.client.post(
                "/api/reminders/parse/",
                {"text": "Pick up kids tomorrow at 3 PM"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["requires_confirmation"])
        self.assertEqual(response.data["draft"]["title"], "School pickup")
        self.assertEqual(Reminder.objects.count(), 0)

    @patch("reminders.views.urlopen")
    def test_ai_parse_asks_for_missing_time(self, mocked_urlopen):
        mocked_urlopen.return_value = gemini_response({
            "title": "Buy groceries",
            "description": "",
            "category": "Family",
            "remind_at": None,
            "needs_clarification": True,
            "clarification_question": "What time should I remind you?",
        })
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            response = self.client.post(
                "/api/reminders/parse/",
                {"text": "Buy groceries"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["needs_clarification"])
        self.assertIn("time", response.data["question"])
        self.assertEqual(Reminder.objects.count(), 0)


    @patch("reminders.views.urlopen")
    def test_ai_parse_does_not_accept_model_default_time_for_vague_morning_request(self, mocked_urlopen):
        mocked_urlopen.return_value = gemini_response({
            "title": "Call the school",
            "description": "",
            "category": "Kids",
            "remind_at": (timezone.now() + timedelta(days=1)).replace(hour=9, minute=0).isoformat(),
            "needs_clarification": False,
            "clarification_question": "",
        })
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            response = self.client.post(
                "/api/reminders/parse/",
                {"text": "Remind me to call the school tomorrow morning"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["needs_clarification"])
        self.assertIsNone(response.data.get("draft"))
        self.assertIn("time", response.data["question"].lower())
        self.assertEqual(Reminder.objects.count(), 0)

    def test_chat_requires_gemini_configuration_and_does_not_save(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            response = self.client.post(
                "/api/reminders/chat/",
                {"message": "Remind me to buy groceries tomorrow at 6 PM"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(Reminder.objects.count(), 0)

    def test_chat_requires_authentication(self):
        self.client.force_authenticate(user=None)
        response = self.client.post(
            "/api/reminders/chat/",
            {"message": "Remind me to buy groceries tomorrow at 6 PM"},
            format="json",
        )
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    @patch("reminders.views.urlopen")
    def test_chat_returns_confirmable_draft_without_saving(self, mocked_urlopen):
        mocked_urlopen.return_value = gemini_response({
            "reply": "I have prepared your grocery reminder. Please review it.",
            "draft": {
                "title": "Buy groceries",
                "description": "",
                "category": "Family",
                "remind_at": (timezone.now() + timedelta(days=1)).isoformat(),
            },
        })
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            response = self.client.post(
                "/api/reminders/chat/",
                {"message": "Remind me to buy groceries tomorrow at 6 PM"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["requires_confirmation"])
        self.assertEqual(response.data["draft"]["title"], "Buy groceries")
        self.assertEqual(response.data["action"], "create")
        self.assertEqual(Reminder.objects.count(), 0)

    @patch("reminders.views.urlopen")
    def test_chat_asks_for_clarification_when_datetime_is_missing(self, mocked_urlopen):
        mocked_urlopen.return_value = gemini_response({
            "reply": "What time should I remind you?",
            "draft": None,
        })
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            response = self.client.post(
                "/api/reminders/chat/",
                {"message": "Remind me to buy groceries"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["draft"])
        self.assertFalse(response.data["requires_confirmation"])
        self.assertEqual(Reminder.objects.count(), 0)


    @patch("reminders.views.urlopen")
    def test_chat_does_not_show_model_default_time_for_vague_morning_request(self, mocked_urlopen):
        mocked_urlopen.return_value = gemini_response({
            "reply": "What time tomorrow morning would you like me to remind you?",
            "draft": {
                "title": "Call the school",
                "description": "",
                "category": "Kids",
                "remind_at": (timezone.now() + timedelta(days=1)).replace(hour=9, minute=0).isoformat(),
            },
        })
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            response = self.client.post(
                "/api/reminders/chat/",
                {"message": "Remind me to call the school tomorrow morning"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["draft"])
        self.assertFalse(response.data["requires_confirmation"])
        self.assertIn("what time", response.data["message"].lower())
        self.assertEqual(Reminder.objects.count(), 0)

    def test_chat_rejects_invalid_history(self):
        response = self.client.post(
            "/api/reminders/chat/",
            {
                "message": "Continue",
                "history": [{"role": "assistant", "content": "Invalid role"}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Reminder.objects.count(), 0)


    def test_chat_lists_only_the_signed_in_users_upcoming_reminders_without_gemini(self):
        own = Reminder.objects.create(
            user=self.user, title="School pickup", category="Kids",
            remind_at=timezone.now() + timedelta(days=1),
        )
        Reminder.objects.create(
            user=self.other, title="Private reminder", category="Personal",
            remind_at=timezone.now() + timedelta(days=1),
        )
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            response = self.client.post(
                "/api/reminders/chat/", {"message": "Show my reminders"}, format="json"
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn(own.title, response.data["message"])
        self.assertNotIn("Private reminder", response.data["message"])
        self.assertEqual(response.data["action"], "list")
        self.assertEqual(Reminder.objects.count(), 2)

    def test_chat_explicit_confirmation_returns_pending_draft_but_does_not_save(self):
        pending = {
            "title": "Buy groceries",
            "description": "",
            "category": "Family",
            "remind_at": (timezone.now() + timedelta(days=1)).isoformat(),
        }
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            response = self.client.post(
                "/api/reminders/chat/",
                {"message": "Yes", "pending_draft": pending},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["action"], "confirm_pending")
        self.assertEqual(response.data["draft"]["title"], pending["title"])
        self.assertTrue(response.data["requires_confirmation"])
        self.assertEqual(Reminder.objects.count(), 0)

    def test_chat_explicit_cancellation_discards_pending_draft_without_gemini(self):
        pending = {
            "title": "Buy groceries",
            "description": "",
            "category": "Family",
            "remind_at": (timezone.now() + timedelta(days=1)).isoformat(),
        }
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            response = self.client.post(
                "/api/reminders/chat/",
                {"message": "Cancel", "pending_draft": pending},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["action"], "cancel")
        self.assertIsNone(response.data["draft"])
        self.assertFalse(response.data["requires_confirmation"])
        self.assertEqual(Reminder.objects.count(), 0)


    def test_chat_does_not_overwrite_pending_draft_when_user_requests_another_reminder(self):
        pending = {
            "title": "Buy groceries",
            "description": "",
            "category": "Family",
            "remind_at": (timezone.now() + timedelta(days=1)).isoformat(),
        }
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with patch("reminders.views.urlopen") as mocked_urlopen:
                response = self.client.post(
                    "/api/reminders/chat/",
                    {
                        "message": "Also remind me to pay the electricity bill tomorrow at 7 PM",
                        "pending_draft": pending,
                    },
                    format="json",
                )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["action"], "finish_pending_first")
        self.assertEqual(response.data["draft"]["title"], pending["title"])
        self.assertTrue(response.data["requires_confirmation"])
        mocked_urlopen.assert_not_called()
        self.assertEqual(Reminder.objects.count(), 0)


    def test_confirm_batch_saves_all_valid_drafts_for_authenticated_user(self):
        drafts = [
            {
                "title": "Prepare breakfast",
                "description": "",
                "category": "Family",
                "remind_at": (timezone.now() + timedelta(days=1)).replace(hour=7, minute=0).isoformat(),
            },
            {
                "title": "Pack lunch",
                "description": "",
                "category": "Kids",
                "remind_at": (timezone.now() + timedelta(days=1)).replace(hour=8, minute=0).isoformat(),
            },
        ]
        response = self.client.post(
            "/api/reminders/confirm-batch/", {"drafts": drafts}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(
            list(Reminder.objects.filter(user=self.user).values_list("title", flat=True)),
            ["Prepare breakfast", "Pack lunch"],
        )
        self.assertEqual(Reminder.objects.filter(user=self.other).count(), 0)

    def test_confirm_batch_is_atomic_when_one_draft_is_invalid(self):
        drafts = [
            {
                "title": "Prepare breakfast",
                "description": "",
                "category": "Family",
                "remind_at": (timezone.now() + timedelta(days=1)).isoformat(),
            },
            {
                "title": "Invalid past reminder",
                "description": "",
                "category": "Kids",
                "remind_at": (timezone.now() - timedelta(days=1)).isoformat(),
            },
        ]
        response = self.client.post(
            "/api/reminders/confirm-batch/", {"drafts": drafts}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Reminder.objects.filter(user=self.user).count(), 0)

    def test_confirm_batch_rejects_empty_or_oversized_batch(self):
        empty = self.client.post(
            "/api/reminders/confirm-batch/", {"drafts": []}, format="json"
        )
        oversized = self.client.post(
            "/api/reminders/confirm-batch/",
            {"drafts": [{"title": f"Task {i}", "remind_at": (timezone.now() + timedelta(days=1)).isoformat()} for i in range(11)]},
            format="json",
        )
        self.assertEqual(empty.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(oversized.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Reminder.objects.count(), 0)

    def test_confirm_batch_requires_authentication(self):
        self.client.force_authenticate(user=None)
        response = self.client.post(
            "/api/reminders/confirm-batch/",
            {"drafts": [{
                "title": "Prepare breakfast",
                "category": "Family",
                "remind_at": (timezone.now() + timedelta(days=1)).isoformat(),
            }]},
            format="json",
        )
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )
        self.assertEqual(Reminder.objects.count(), 0)


    @patch("reminders.views.urlopen")
    def test_chat_prepares_multiple_reviewable_drafts_without_saving(self, mocked_urlopen):
        tomorrow = timezone.now() + timedelta(days=1)
        mocked_urlopen.return_value = gemini_response({
            "reply": "I prepared all three reminders. Please review them.",
            "drafts": [
                {"title": "Prepare breakfast", "description": "", "category": "Family", "remind_at": tomorrow.replace(hour=7, minute=0).isoformat()},
                {"title": "Pack lunch", "description": "", "category": "Kids", "remind_at": tomorrow.replace(hour=8, minute=0).isoformat()},
                {"title": "Parent meeting", "description": "", "category": "Kids", "remind_at": tomorrow.replace(hour=16, minute=0).isoformat()},
            ],
        })
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            response = self.client.post(
                "/api/reminders/chat/",
                {"message": "Tomorrow remind me breakfast at 7 AM, pack lunch at 8 AM, parent meeting at 4 PM"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["drafts"]), 3)
        self.assertTrue(response.data["requires_confirmation"])
        self.assertEqual(Reminder.objects.filter(user=self.user).count(), 0)
