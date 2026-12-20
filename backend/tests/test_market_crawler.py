"""Regression tests for authenticated multi-source market discovery status."""
import unittest
from unittest.mock import patch

from app import crawler


class MarketCrawlerStateTests(unittest.TestCase):
    def setUp(self):
        self.original_cache = dict(crawler._SCAN_CACHE)
        crawler._SCAN_CACHE.update({"at": 0.0, "payload": None})

    def tearDown(self):
        crawler._SCAN_CACHE.clear()
        crawler._SCAN_CACHE.update(self.original_cache)

    @staticmethod
    def feeds():
        return ({
            "latest_profiles": [{
                "chainId": "solana",
                "tokenAddress": "MintForMarketTest",
                "symbol": "TEST",
                "name": "Test Token",
                "icon": "https://example.invalid/test.png",
            }],
            "_network_directory": {"sampled": [], "total": 0},
        }, {})

    @staticmethod
    def pair_rows():
        return [{
            "chainId": "solana",
            "pairAddress": "PoolForMarketTest",
            "baseToken": {
                "address": "MintForMarketTest",
                "symbol": "TEST",
                "name": "Test Token",
            },
            "priceUsd": "0.25",
            "priceChange": {"h24": 12.5},
            "volume": {"h24": 50000},
            "liquidity": {"usd": 20000},
            "txns": {"h1": {"buys": 12, "sells": 4}},
            "info": {"imageUrl": "https://example.invalid/test.png"},
        }]

    def test_successful_scan_is_live_and_has_real_pool_identity(self):
        with patch.object(crawler, "_sources", side_effect=self.feeds), patch.object(
            crawler, "_get", return_value=self.pair_rows()
        ):
            result = crawler.scan(limit=80, chain="all", q="")
        self.assertEqual(result["dataState"], "LIVE")
        self.assertGreater(result["count"], 0)
        token = result["tokens"][0]
        self.assertEqual(token["tokenAddress"], "MintForMarketTest")
        self.assertEqual(token["pairAddress"], "PoolForMarketTest")
        self.assertEqual(token["priceUsd"], "0.25")
        self.assertIn("latest_profiles", token["sources"])

    def test_recent_repeat_scan_is_marked_cached(self):
        with patch.object(crawler, "_sources", side_effect=self.feeds), patch.object(
            crawler, "_get", return_value=self.pair_rows()
        ):
            first = crawler.scan(limit=80, chain="all", q="")
            second = crawler.scan(limit=80, chain="all", q="")
        self.assertEqual(first["dataState"], "LIVE")
        self.assertTrue(second["cacheHit"])
        self.assertEqual(second["dataState"], "CACHED")

    def test_total_provider_failure_is_unavailable_not_empty_live(self):
        with patch.object(crawler, "_sources", return_value=({}, {"dexscreener": "offline"})):
            result = crawler.scan(limit=80, chain="all", q="")
        self.assertFalse(result["ok"])
        self.assertEqual(result["dataState"], "UNAVAILABLE")
        self.assertEqual(result["tokens"], [])


if __name__ == "__main__":
    unittest.main()
