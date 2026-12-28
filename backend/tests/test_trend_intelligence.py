import unittest
from unittest.mock import patch

from app import trend_intelligence as trends


class TrendIntelligenceTests(unittest.TestCase):
    def test_build_payload_requires_repeated_evidence(self):
        rows = {
            "Feed A": [
                {"title": "A new frog meme narrative appears", "description": "frog meme discussion", "url": "https://a.example/1", "publishedAt": "2026-12-28T10:00:00+00:00", "source": "Feed A"},
                {"title": "Frog meme community grows", "description": "frog meme culture", "url": "https://a.example/2", "publishedAt": "2026-12-28T11:00:00+00:00", "source": "Feed A"},
            ],
            "Feed B": [
                {"title": "Frog meme narrative discussed", "description": "frog meme trend", "url": "https://b.example/3", "publishedAt": "2026-12-28T12:00:00+00:00", "source": "Feed B"},
            ],
        }
        payload = trends._build_payload(rows, {})
        self.assertEqual(payload["dataState"], "LIVE")
        frog = next(item for item in payload["trends"] if item["name"] == "frog")
        self.assertEqual(frog["mentionCount"], 3)
        self.assertEqual(frog["sourceCount"], 2)
        self.assertEqual(frog["confidence"], "medium")
        self.assertEqual(len(frog["evidence"]), 3)
        self.assertIn("not proof of virality", payload["coverageNotice"])

    def test_feed_parser_reads_rss_and_uses_http_links(self):
        xml = b"""<?xml version="1.0"?><rss version="2.0"><channel>
        <item><title>New community narrative</title><description>More details</description>
        <link>https://example.com/story</link><pubDate>Mon, 28 Dec 2026 12:00:00 GMT</pubDate></item>
        <item><title>Bad link</title><link>javascript:alert(1)</link></item>
        </channel></rss>"""
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, size=-1): return xml
        with patch.object(trends, "urlopen", return_value=Response()):
            result = trends._fetch_feed("Example", "https://example.com/rss")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["url"], "https://example.com/story")
        self.assertEqual(result[0]["source"], "Example")
        self.assertIsNotNone(result[0]["publishedAt"])

    def test_router_is_registered(self):
        paths = {route.path for route in trends.router.routes}
        self.assertIn("/intelligence/trends", paths)

    def test_all_provider_failures_are_reported_without_fake_trends(self):
        with patch.object(trends, "_fetch_feed", side_effect=RuntimeError("offline")):
            result = trends._build_payload({}, {"Feed A": "offline"})
        self.assertEqual(result["dataState"], "UNAVAILABLE")
        self.assertEqual(result["trendCount"], 0)
        self.assertEqual(result["trends"], [])


if __name__ == "__main__":
    unittest.main()
