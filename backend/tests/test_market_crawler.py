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
            "_network_directory": {"sampled": ["solana", "eth"], "total": 2},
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

    def test_market_scope_is_exactly_ethereum_solana_and_bsc(self):
        self.assertEqual(crawler._discover_networks(), (["solana", "eth", "bsc"], 3))
        self.assertTrue(crawler._is_supported_chain("solana"))
        self.assertTrue(crawler._is_supported_chain("ethereum"))
        self.assertTrue(crawler._is_supported_chain("eth"))
        self.assertTrue(crawler._is_supported_chain("bsc"))
        for unsupported in ("base", "arbitrum", "polygon", "optimism", "avalanche", "ton", "sui"):
            self.assertFalse(crawler._is_supported_chain(unsupported))

    def test_scan_filters_profiles_and_search_pairs_to_supported_chains(self):
        feeds, errors = self.feeds()
        feeds["latest_profiles"].append({
            "chainId": "base", "tokenAddress": "BaseOnlyMint",
            "name": "Unsupported Base Token", "symbol": "BASE",
        })
        feeds["latest_profiles"].append({
            "chainId": "ethereum", "tokenAddress": "EthMint",
            "name": "Ethereum Token", "symbol": "ETHX",
        })
        feeds["latest_profiles"].append({"chainId": "bsc", "tokenAddress": "BscMint", "name": "BNB Token", "symbol": "BNBX"})
        feeds["meme_search"] = {"pairs": [{
            "chainId": "arbitrum", "pairAddress": "ArbPool",
            "baseToken": {"address": "ArbMint", "name": "Arbitrum Token", "symbol": "ARB"},
        }]}
        with patch.object(crawler, "_sources", return_value=(feeds, errors)), patch.object(
            crawler, "_get", return_value=[]
        ):
            result = crawler.scan(limit=80, chain="all", q="")
        chains = {item["chainId"] for item in result["tokens"]}
        addresses = {item["tokenAddress"] for item in result["tokens"]}
        self.assertEqual(chains, {"solana", "ethereum", "bsc"})
        self.assertIn("EthMint", addresses)
        self.assertNotIn("BaseOnlyMint", addresses)
        self.assertNotIn("ArbMint", addresses)
        self.assertEqual(result["networkCoverage"]["supportedChains"], ["ethereum", "solana", "bsc"])

    def test_unsupported_chain_filter_and_chart_are_rejected(self):
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as scan_error:
            crawler.scan(limit=20, chain="base", q="")
        self.assertEqual(scan_error.exception.status_code, 400)
        with self.assertRaises(HTTPException) as chart_error:
            crawler.historical_chart("base", "PoolAddress", "1h", 100)
        self.assertEqual(chart_error.exception.status_code, 400)

    def test_real_chart_provider_network_aliases_for_every_supported_chain(self):
        urls = []
        def fake_get(url):
            urls.append(url)
            return {"data": {"attributes": {"ohlcv_list": [[1734652800, 1, 2, 0.5, 1.5, 100]]}}}
        with patch.object(crawler, "_get_url", side_effect=fake_get):
            eth = crawler.historical_chart("ethereum", "EthPool", "1m", 20)
            sol = crawler.historical_chart("solana", "SolPool", "1d", 20)
            bnb = crawler.historical_chart("bsc", "BscPool", "4h", 20)
        self.assertEqual(bnb["count"], 1)
        self.assertIn("/networks/bsc/pools/BscPool/ohlcv/hour?aggregate=4", urls[2])
        self.assertEqual(eth["count"], 1)
        self.assertEqual(sol["count"], 1)
        self.assertIn("/networks/eth/pools/EthPool/ohlcv/minute?aggregate=1", urls[0])
        self.assertIn("/networks/solana/pools/SolPool/ohlcv/day?aggregate=1", urls[1])

    def test_total_provider_failure_is_unavailable_not_empty_live(self):
        with patch.object(crawler, "_sources", return_value=({}, {"dexscreener": "offline"})):
            result = crawler.scan(limit=80, chain="all", q="")
        self.assertFalse(result["ok"])
        self.assertEqual(result["dataState"], "UNAVAILABLE")
        self.assertEqual(result["tokens"], [])


if __name__ == "__main__":
    unittest.main()
