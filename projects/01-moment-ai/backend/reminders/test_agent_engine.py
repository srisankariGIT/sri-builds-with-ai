from django.test import SimpleTestCase

from .agent_engine import detect_intent


class AgentIntentTests(SimpleTestCase):
    def test_detects_reminder_list_requests(self):
        for message in (
            "Show my reminders",
            "List upcoming tasks",
            "What are my reminders?",
        ):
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

    def test_unknown_or_empty_message_is_not_guessed(self):
        for message in ("", "Hello MOMent", "How is the weather?"):
            with self.subTest(message=message):
                self.assertEqual(detect_intent(message), "unknown")
