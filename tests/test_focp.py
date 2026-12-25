"""Focused regression tests for FOCP discovery, tracking, and safety gates."""

import asyncio
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import MemoryDatabase
from learning import classify_free_claims, discover_course_pages, provider_for_url
from tools.browser_agent import BrowserAgent


class FakeBrowser:
    headless = False

    async def search_official_pages(self, query, domains=None, max_results=5):
        self.domains = domains
        return {"success": True, "results": [{"title": "AI course", "url": "https://learn.example.edu/ai"}]}

    async def navigate(self, url):
        return {"success": True, "url": url, "title": "AI course", "is_blocked": False}

    async def read_current_page(self, max_chars=25000):
        return {
            "success": True,
            "url": "https://learn.example.edu/ai",
            "title": "AI course",
            "content": "Free lessons. Certificate costs $50. Beginner course, 4 hours.",
            "is_blocked": False,
        }


class FakeLocator:
    async def inner_text(self, timeout=0):
        return "Final exam · graded assessment · submit your answer"


class FakePage:
    url = "https://skillsbuild.org/assessment"

    def is_closed(self):
        return False

    def locator(self, _selector):
        return FakeLocator()


class FocpTests(unittest.TestCase):
    def test_free_keywords_never_verify_all_cost_categories(self):
        result = classify_free_claims("Free course, certificate costs $50")
        self.assertEqual(result["page_signal"], "conflicting_evidence")
        for field in ("learning", "enrollment", "assessment", "certificate"):
            self.assertEqual(result[field], "not_verified")

    def test_general_discovery_searches_unknown_issuers(self):
        browser = FakeBrowser()
        result = asyncio.run(discover_course_pages("AI certificates", "All websites (issuer to verify)", browser))
        self.assertIsNone(browser.domains)
        self.assertEqual(result["pages_read"], 1)
        course = result["results"][0]
        self.assertEqual(course["issuer_status"], "unverified_issuer")
        self.assertEqual(course["certificate_cost"], "not_verified")

    def test_provider_domain_matching_rejects_suffix_spoof(self):
        self.assertIsNotNone(provider_for_url("https://learn.microsoft.com/training/"))
        self.assertIsNone(provider_for_url("https://learn.microsoft.com.attacker.example/"))

    def test_course_tracker_round_trip_uses_local_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = MemoryDatabase(Path(tmp) / "learning.sqlite3")
            created = db.create_learning_course({
                "course_name": "AI course", "provider": "learn.example.edu",
                "official_url": "https://learn.example.edu/ai", "category": "Artificial Intelligence",
                "progress_percent": 0, "status": "planned",
            })
            updated = db.update_learning_course(created["id"], {"progress_percent": 40, "status": "in_progress"})
            self.assertEqual(updated["progress_percent"], 40)
            self.assertEqual(db.get_learning_course(created["id"])["status"], "in_progress")

    def test_browser_blocks_click_and_fill_on_graded_assessment(self):
        agent = BrowserAgent()
        agent.page = FakePage()
        with patch("tools.browser_agent.provider_for_url", return_value={"name": "Known provider"}):
            click = asyncio.run(agent.click_exact_text("Submit"))
            fill = asyncio.run(agent.fill("answer", "A"))
        self.assertTrue(click.get("blocked"))
        self.assertTrue(fill.get("blocked"))
        self.assertIn("assessment", click["error"].lower())
        self.assertIn("assessment", fill["error"].lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
