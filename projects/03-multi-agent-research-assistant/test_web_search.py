import unittest
from unittest.mock import MagicMock, patch

from web_search import WebSearchError, format_research_context, search_web


class SearchWebTests(unittest.TestCase):
    @patch("web_search.DDGS")
    def test_normalizes_results_and_removes_duplicate_urls(self, ddgs_class):
        client = MagicMock()
        ddgs_class.return_value.__enter__.return_value = client
        client.text.return_value = [
            {"title": " AI Agents ", "body": " Latest updates\n today ", "href": "https://example.com/ai"},
            {"title": "Duplicate", "body": "Same URL", "href": "https://example.com/ai"},
            {"title": "Invalid URL", "body": "Not a source", "href": "javascript:alert(1)"},
        ]

        results = search_web("AI agents", max_results=5)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "AI Agents")
        self.assertEqual(results[0]["snippet"], "Latest updates today")
        self.assertEqual(results[0]["url"], "https://example.com/ai")

    def test_rejects_empty_query(self):
        with self.assertRaises(ValueError):
            search_web("   ")

    def test_rejects_out_of_range_limit(self):
        with self.assertRaises(ValueError):
            search_web("AI", max_results=20)

    def test_context_preserves_source_and_warns_about_untrusted_content(self):
        context = format_research_context([
            {"title": "Example", "snippet": "A summary.", "url": "https://example.com"}
        ])
        self.assertIn("https://example.com", context)
        self.assertIn("untrusted", context.lower())
        self.assertIn("cite", context.lower())

    def test_empty_results_do_not_claim_search_succeeded(self):
        context = format_research_context([])
        self.assertIn("No web search results", context)
        self.assertIn("Do not invent sources", context)


if __name__ == "__main__":
    unittest.main()
