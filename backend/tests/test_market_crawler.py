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
            "broad_solana_search": {"pairs": MarketCrawlerStateTests.pair_rows()},
            "gecko_trending_pools:solana": {
                "included": [{
                    "id": "solana_MintTrending",
                    "type": "token",
                    "attributes": {"address": "MintTrending", "name": "Trending Token", "symbol": "TRND", "image_url": "https://example.invalid/trending.png"},
                }],
                "data": [{
                    "id": "solana_PoolTrending",
                    "attributes": {
                        "address": "PoolTrending",
                        "pool_created_at": "2026-12-19T00:00:00Z",
                        "base_token_price_usd": "0.5",
                        "price_change_percentage": {"h24": "9"},
                        "volume_usd": {"h24": "70000"},
                        "reserve_in_usd": "25000",
                        "transactions": {"h1": {"buys": 4, "sells": 2}, "h24": {"buys": 20, "sells": 10}},
                    },
                    "relationships": {"base_token": {"data": {"id": "solana_MintTrending"}}},
                }],
            },
            "_network_directory": {"sampled": ["solana"], "total": 10},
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
        token = next(item for item in result["tokens"] if item["tokenAddress"] == "MintForMarketTest")
        self.assertEqual(token["tokenAddress"], "MintForMarketTest")
        self.assertEqual(token["pairAddress"], "PoolForMarketTest")
        self.assertEqual(token["priceUsd"], "0.25")
        self.assertIn("latest_profiles", token["sources"])

    def test_scan_includes_broad_search_and_gecko_trending_pool_results(self):
        with patch.object(crawler, "_sources", side_effect=self.feeds), patch.object(
            crawler, "_get", return_value=self.pair_rows()
        ):
            result = crawler.scan(limit=80, chain="all", q="")
        by_address = {token["tokenAddress"]: token for token in result["tokens"]}
        self.assertIn("MintForMarketTest", by_address)
        self.assertIn("broad_solana_search", by_address["MintForMarketTest"]["sources"])
        self.assertIn("MintTrending", by_address)
        self.assertIn("gecko_trending_pools:solana", by_address["MintTrending"]["sources"])
        self.assertEqual(by_address["MintTrending"]["pairAddress"], "PoolTrending")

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
