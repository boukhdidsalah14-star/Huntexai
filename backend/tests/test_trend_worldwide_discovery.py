import unittest
from unittest.mock import patch
from datetime import datetime, timezone

from app import trend_memecoin


class WorldwideTrendDiscoveryTests(unittest.TestCase):
    def test_cross_source_terms_become_evidence_ranked_opportunities(self):
        now = datetime.now(timezone.utc).isoformat()
        rows = {
            "GDELT Global News": [
                {"title": "Viral capybara meme becomes popular", "url": "https://news.example/capybara", "summary": "Animal internet trend", "source": "GDELT Global News", "publishedAt": now, "kind": "NEWS"},
                {"title": "Capybara product craze spreads online", "url": "https://news.example/product", "summary": "Capybara products", "source": "GDELT Global News", "publishedAt": now, "kind": "NEWS"},
            ],
            "Google News RSS": [
                {"title": "Capybara meme trend draws attention", "url": "https://google.example/capybara", "summary": "Viral animal", "source": "Google News RSS", "publishedAt": now, "kind": "NEWS"},
            ],
            "Bluesky": [
                {"title": "Everyone loves this capybara", "url": "https://bsky.app/profile/test/post/1", "summary": "social post", "source": "Bluesky", "publishedAt": now, "kind": "SOCIAL"},
            ],
        }
        report = trend_memecoin._build_discovery_report(rows, {})
        self.assertEqual(report["dataState"], "LIVE")
        self.assertEqual(report["mode"], "worldwide_discovery")
        self.assertGreaterEqual(report["sourceCount"], 2)
        self.assertTrue(report["opportunities"])
        candidate = next(item for item in report["opportunities"] if item["topic"] == "capybara")
        self.assertGreaterEqual(candidate["sourceCount"], 2)
        self.assertTrue(candidate["evidence"])
        self.assertTrue(candidate["coinConcepts"])
        self.assertIn("do not predict", report["coverageNotice"])

    def test_single_source_does_not_create_cross_source_opportunity(self):
        rows = {
            "GDELT Global News": [
                {"title": "Unusual quokka story", "url": "https://news.example/quokka", "summary": "", "source": "GDELT Global News", "publishedAt": datetime.now(timezone.utc).isoformat(), "kind": "NEWS"},
                {"title": "Quokka story update", "url": "https://news.example/quokka2", "summary": "", "source": "GDELT Global News", "publishedAt": datetime.now(timezone.utc).isoformat(), "kind": "NEWS"},
            ]
        }
        report = trend_memecoin._build_discovery_report(rows, {})
        self.assertEqual(report["dataState"], "PARTIAL")
        self.assertEqual(report["opportunities"], [])

    def test_global_discovery_endpoint_is_supported_without_query(self):
        with patch.object(trend_memecoin, "discover_worldwide_trends", return_value={"mode": "worldwide_discovery", "dataState": "LIVE"}) as discover:
            response = trend_memecoin.memecoin_trend_search(q="", mode="discover", refresh=False)
        discover.assert_called_once_with(force_refresh=False)
        self.assertEqual(response["mode"], "worldwide_discovery")


if __name__ == "__main__":
    unittest.main()
