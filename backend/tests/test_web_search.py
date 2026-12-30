import os
import unittest
from unittest.mock import patch

from app import web_search


class FakeResponse:
    def __init__(self, body):
        self.body = body
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, limit):
        return self.body


class PublicWebSearchTests(unittest.TestCase):
    def test_keyless_provider_set_includes_public_news_rss(self):
        with patch.dict(os.environ, {"BRAVE_SEARCH_API_KEY": "", "SEARXNG_URL": ""}):
            providers, coverage = web_search._providers()
        self.assertEqual(coverage, "LIMITED_KEYLESS")
        self.assertEqual([fn.__name__ for fn in providers], ["google_news", "wikipedia", "hackernews"])

    def test_search_reports_timestamp_coverage_and_provider_failures(self):
        def good(q):
            return [{"title": "Live result", "url": "https://news.example/live", "text": "Real", "source": "Test", "type": "WEB"}]
        def down(q):
            raise RuntimeError("provider offline")
        with patch.object(web_search, "_providers", return_value=([good, down], "LIMITED_KEYLESS")):
            result = web_search.web_search("live query", 10)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["sourceCount"], 1)
        self.assertIn("scannedAt", result)
        self.assertIn("down", result["sourceErrors"])
        self.assertEqual(result["coverage"], "LIMITED_KEYLESS")

    def test_google_news_rss_is_normalised_with_real_source_link(self):
        xml = b"""<?xml version="1.0"?><rss><channel><item>
        <title>Memecoin market report</title><link>https://news.example/story</link>
        <description>Market coverage</description><pubDate>Mon, 28 Dec 2026 12:00:00 GMT</pubDate><source>Example News</source>
        </item></channel></rss>"""
        with patch.object(web_search, "urlopen", return_value=FakeResponse(xml)):
            rows = web_search.google_news("memecoin")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source"], "Google News RSS · Example News")
        self.assertEqual(rows[0]["url"], "https://news.example/story")
        self.assertEqual(rows[0]["type"], "WEB")
        self.assertEqual(rows[0]["publishedAt"], "2026-12-28T12:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
