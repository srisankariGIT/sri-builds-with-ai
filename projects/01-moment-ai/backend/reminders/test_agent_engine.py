from django.test import SimpleTestCase

from .agent_engine import (
    conversation_decision,
    detect_confirmation,
    detect_intent,
    explicit_time_count,
    has_explicit_time,
    is_new_reminder_request,
    merge_draft,
    missing_draft_fields,
)


class AgentIntentTests(SimpleTestCase):
    def test_detects_reminder_list_requests(self):
        for message in ("Show my reminders", "List upcoming tasks", "What are my reminders?"):
            with self.subTest(message=message):
                self.assertEqual(detect_intent(message), "list")

    def test_detects_reminder_creation_requests(self):
        for message in (
            "Remind me to buy groceries tomorrow",
            "Remember to call the school",
            "Schedule a parent meeting",
        ):
            with self.subTest(message=message):
                self.assertEqual(detect_intent(message), "create")

    def test_explicit_time_detection_rejects_vague_morning_and_accepts_clear_times(self):
        self.assertFalse(has_explicit_time("Remind me to call the school tomorrow morning"))
        self.assertTrue(has_explicit_time("Remind me tomorrow at 8:00 AM"))
        self.assertTrue(has_explicit_time("Remind me in 2 hours"))
        self.assertTrue(has_explicit_time("Remind me at noon"))
        self.assertEqual(explicit_time_count("Breakfast at 7 AM, lunch at 12 PM, pickup at 4 PM"), 3)

    def test_unknown_or_empty_message_is_not_guessed(self):
        for message in ("", "Hello MOMent", "How is the weather?"):
            with self.subTest(message=message):
                self.assertEqual(detect_intent(message), "unknown")

    def test_detects_explicit_additional_reminder_requests(self):
        for message in (
            "Also remind me to pay the electricity bill",
            "Add another reminder for school pickup",
            "I need one more reminder",
        ):
            with self.subTest(message=message):
                self.assertTrue(is_new_reminder_request(message))

    def test_does_not_mistake_an_ordinary_draft_edit_for_a_new_reminder(self):
        self.assertFalse(is_new_reminder_request("Change the grocery reminder to 7 PM"))


class AgentClarificationAndConfirmationTests(SimpleTestCase):
    def setUp(self):
        self.draft = {
            "title": "Buy groceries",
            "description": "",
            "category": "Family",
            "remind_at": "2026-12-02T18:00:00+05:30",
        }

    def test_missing_date_time_requires_clarification(self):
        self.assertEqual(missing_draft_fields({"title": "Buy groceries"}), ["date_time"])

    def test_merge_preserves_original_details_when_adding_missing_time(self):
        merged = merge_draft(
            {"title": "Buy groceries", "category": "Family"},
            {"remind_at": "2026-12-02T18:00:00+05:30"},
        )
        self.assertEqual(merged["title"], "Buy groceries")
        self.assertEqual(merged["category"], "Family")
        self.assertEqual(merged["remind_at"], "2026-12-02T18:00:00+05:30")

    def test_explicit_edit_overwrites_only_named_field(self):
        merged = merge_draft(self.draft, {"remind_at": "2026-12-02T19:00:00+05:30"})
        self.assertEqual(merged["title"], "Buy groceries")
        self.assertEqual(merged["remind_at"], "2026-12-02T19:00:00+05:30")

    def test_confirmation_requires_explicit_short_reply(self):
        self.assertEqual(detect_confirmation("Yes"), "confirm")
        self.assertEqual(detect_confirmation("Cancel"), "cancel")
        self.assertEqual(detect_confirmation("maybe later"), "unclear")

    def test_pending_draft_is_not_saved_by_decision_engine(self):
        result = conversation_decision("Yes", self.draft)
        self.assertEqual(result["decision"], "confirm_pending")
        self.assertEqual(result["drafts"], [self.draft])

    def test_pending_draft_can_be_cancelled(self):
        result = conversation_decision("Cancel", self.draft)
        self.assertEqual(result, {"decision": "cancel_pending", "drafts": []})

    def test_no_pending_draft_routes_create_request(self):
        self.assertEqual(
            conversation_decision("Remind me to call school")["decision"],
            "prepare_draft",
        )


    def test_confirmation_and_cancellation_work_for_multiple_pending_drafts(self):
        drafts = [
            self.draft,
            {
                "title": "Pack lunch",
                "description": "",
                "category": "Kids",
                "remind_at": "2026-12-02T08:00:00+05:30",
            },
        ]
        confirmed = conversation_decision("Yes", pending_drafts=drafts)
        self.assertEqual(confirmed["decision"], "confirm_pending")
        self.assertEqual(confirmed["drafts"], drafts)
        cancelled = conversation_decision("Cancel", pending_drafts=drafts)
        self.assertEqual(cancelled["decision"], "cancel_pending")
        self.assertEqual(cancelled["drafts"], [])
