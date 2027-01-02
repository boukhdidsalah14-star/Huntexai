import unittest
import json
from unittest.mock import patch
from urllib.error import HTTPError

from app import trend_memecoin


class TrendMemecoinCrawlerTests(unittest.TestCase):
    def test_rss_parser_keeps_only_https_evidence(self):
        xml = b"""<rss><channel><item><title>Viral fox story</title><link>https://news.example/fox</link><description>A fox story</description><pubDate>Mon, 28 Dec 2026 12:00:00 GMT</pubDate></item><item><title>Unsafe</title><link>javascript:alert(1)</link></item></channel></rss>"""
        rows = trend_memecoin._parse_google_news(xml)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source"], "Google News RSS")
        self.assertTrue(rows[0]["publishedAt"].startswith("2026-12-28"))

    def test_report_explains_story_and_suggests_concepts_only_with_evidence(self):
        rows = {
            "Google News RSS": [{"title": "Capybara meme spreads", "url": "https://news.example/a", "summary": "A story", "source": "Google News RSS", "publishedAt": "2026-12-28T12:00:00+00:00", "kind": "NEWS"}],
            "Wikipedia": [{"title": "Capybara", "url": "https://en.wikipedia.org/wiki/Capybara", "summary": "The capybara is the largest living rodent.", "source": "Wikipedia", "publishedAt": None, "kind": "BACKGROUND"}],
            "Hacker News": [],
        }
        report = trend_memecoin._build_report("capybara", rows, {})
        self.assertEqual(report["dataState"], "LIVE")
        self.assertEqual(report["storyStatus"], "BACKGROUND FOUND")
        self.assertIn("rodent", report["background"]["summary"])
        self.assertEqual(len(report["coinConcepts"]), 3)
        self.assertIn("not full social-network coverage", report["coverageNotice"])

    def test_no_evidence_means_no_coin_concepts(self):
        report = trend_memecoin._build_report("mystery animal", {}, {"Google News RSS": "Timeout"})
        self.assertEqual(report["dataState"], "UNAVAILABLE")
        self.assertEqual(report["coinConcepts"], [])
        self.assertEqual(report["storyStatus"], "BACKGROUND NOT VERIFIED")

    def test_bluesky_parser_returns_real_social_post_evidence(self):
        payload = {"posts": [{
            "uri": "at://did:plc:abc/app.bsky.feed.post/3abc",
            "record": {"text": "The tiny frog is everywhere today", "createdAt": "2026-12-28T10:00:00Z"},
            "author": {"handle": "frog.example"},
            "indexedAt": "2026-12-28T10:01:00Z", "likeCount": 14, "repostCount": 3, "replyCount": 2,
        }]}
        rows = trend_memecoin._parse_bluesky(payload)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source"], "Bluesky")
        self.assertEqual(rows[0]["kind"], "SOCIAL")
        self.assertIn("frog.example", rows[0]["url"])
        self.assertIn("14 likes", rows[0]["summary"])

    def test_bluesky_search_falls_back_when_primary_appview_returns_403(self):
        payload = {"posts": [{
            "uri": "at://did:plc:abc/app.bsky.feed.post/3abc",
            "record": {"text": "A live frog meme post", "createdAt": "2027-01-02T10:00:00Z"},
            "author": {"handle": "frog.example"},
            "indexedAt": "2027-01-02T10:01:00Z", "likeCount": 2, "repostCount": 1, "replyCount": 0,
        }]}
        denied = HTTPError("https://api.bsky.app", 403, "Forbidden", {}, None)
        with patch.object(trend_memecoin, "_read_url", side_effect=[denied, json.dumps(payload).encode()]) as read:
            rows = trend_memecoin._fetch_bluesky("frog meme")
        self.assertEqual(len(rows), 1)
        self.assertIn("api.bsky.app/xrpc/app.bsky.feed.searchPosts", read.call_args_list[0].args[0])
        self.assertIn("public.api.bsky.app/xrpc/app.bsky.feed.SEARCHPOSTS", read.call_args_list[1].args[0])

    def test_background_only_does_not_claim_a_current_memecoin_trend(self):
        rows = {"Wikipedia": [{"title": "Capybara", "url": "https://en.wikipedia.org/wiki/Capybara", "summary": "A large rodent.", "source": "Wikipedia", "publishedAt": None, "kind": "BACKGROUND"}]}
        report = trend_memecoin._build_report("capybara", rows, {})
        self.assertEqual(report["storyStatus"], "BACKGROUND FOUND")
        self.assertEqual(report["momentum"], "NO RECENT MOMENTUM VERIFIED")
        self.assertEqual(report["coinConcepts"], [])

    def test_router_path_is_distinct_from_rss_trend_radar(self):
        paths = {route.path for route in trend_memecoin.router.routes}
        self.assertIn("/intelligence/memecoin-search", paths)
        self.assertNotIn("/trends", paths)


if __name__ == "__main__":
    unittest.main()
