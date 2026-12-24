import unittest
from unittest.mock import patch

from app import crawler


class RankingTests(unittest.TestCase):
    def test_movers_rank_numerically_and_skip_thin_or_unknown_rows(self):
        rows = [{"symbol": "A", "change24h": "9", "liquidityUsd": 9000},
                {"symbol": "B", "change24h": "100", "liquidityUsd": "9000"},
                {"symbol": "THIN", "change24h": 500, "liquidityUsd": 10},
                {"symbol": "UNKNOWN", "change24h": None, "liquidityUsd": 9000},
                {"symbol": "DOWN", "change24h": -5, "liquidityUsd": 9000}]
        self.assertEqual([t["symbol"] for t in crawler._rank(rows, "gain")], ["B", "A"])
        self.assertEqual([t["symbol"] for t in crawler._rank(rows, "loss")], ["DOWN"])

    def test_ranking_happens_before_the_limit(self):
        tokens = [{"symbol": str(i), "change24h": i, "liquidityUsd": 9000} for i in range(1, 41)]
        payload = {"tokens": tokens}
        with patch.dict(crawler._SCAN_CACHE, {"at": crawler.time.time(), "payload": payload}):
            result = crawler.scan(limit=10, chain="all", q="", sort="gain")
        self.assertEqual(result["tokens"][0]["symbol"], "40")
        self.assertEqual(result["count"], 10)

    def test_placeholder_logos_are_dropped(self):
        self.assertIsNone(crawler._clean_logo("missing.png"))
        self.assertEqual(crawler._clean_logo("https://x.test/a.png"), "https://x.test/a.png")
