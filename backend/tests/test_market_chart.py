import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app import crawler


class HistoricalChartTests(unittest.TestCase):
    def setUp(self):
        crawler._CHART_CACHE.clear()

    @staticmethod
    def payload(rows):
        return {"data": {"attributes": {"ohlcv_list": rows}}}

    def test_returns_real_ohlcv_in_chronological_order_for_one_minute(self):
        rows = [
            [1700000060, 2.0, 2.5, 1.8, 2.2, 100],
            [1700000000, 1.0, 2.1, 0.9, 2.0, 80],
        ]
        with patch.object(crawler, "_get_url", return_value=self.payload(rows)) as get_url:
            result = crawler.historical_chart("solana", "pool123", "1m", 50)
        self.assertEqual(result["dataState"], "LIVE")
        self.assertEqual(result["timeframe"], "1m")
        self.assertEqual(result["count"], 2)
        self.assertEqual([row["time"] for row in result["candles"]], [1700000000, 1700000060])
        self.assertIn("/networks/solana/pools/pool123/ohlcv/minute?aggregate=1&limit=50", get_url.call_args.args[0])

    def test_empty_provider_response_does_not_create_synthetic_candles(self):
        with patch.object(crawler, "_get_url", return_value=self.payload([])):
            result = crawler.historical_chart("solana", "empty-pool", "1h", 100)
        self.assertEqual(result["candles"], [])
        self.assertEqual(result["count"], 0)
        self.assertEqual(result["dataState"], "LIVE")
        self.assertNotIn("solana:empty-pool:1h:100", crawler._CHART_CACHE)

    def test_provider_failure_without_verified_cache_returns_http_502(self):
        with patch.object(crawler, "_get_url", side_effect=RuntimeError("provider offline")), patch.object(crawler.time, "sleep"):
            with self.assertRaises(HTTPException) as raised:
                crawler.historical_chart("solana", "missing-pool", "5m", 60)
        self.assertEqual(raised.exception.status_code, 502)

    def test_provider_failure_returns_last_verified_candles_as_delayed(self):
        rows = [[1700000000, 1.0, 2.0, 0.8, 1.5, 12]]
        with patch.object(crawler, "_get_url", return_value=self.payload(rows)):
            first = crawler.historical_chart("solana", "cached-pool", "15m", 80)
        cache_key = "solana:cached-pool:15m:80"
        expired_at = crawler._CHART_CACHE[cache_key]["at"] + 91
        with patch.object(crawler.time, "time", return_value=expired_at), patch.object(crawler, "_get_url", side_effect=RuntimeError("temporary failure")), patch.object(crawler.time, "sleep"):
            second = crawler.historical_chart("solana", "cached-pool", "15m", 80)
        self.assertEqual(first["dataState"], "LIVE")
        self.assertEqual(second["dataState"], "DELAYED")
        self.assertTrue(second["stale"])
        self.assertEqual(second["candles"], first["candles"])

    def test_unsupported_chain_is_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            crawler.historical_chart("unknown-chain", "pool123", "1h", 100)
        self.assertEqual(raised.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
