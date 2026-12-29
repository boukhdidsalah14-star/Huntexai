import unittest

from app.crawler import _signal_confidence, _signal_levels


def candles(count=30):
    rows = []
    for index in range(count):
        close = 1.0 + index * 0.01
        rows.append({
            "time": 1_700_000_000 + index * 60,
            "open": close - 0.004,
            "high": close + 0.01,
            "low": close - 0.012,
            "close": close,
            "volume": 1000,
        })
    return rows


class SignalLevelTests(unittest.TestCase):
    def test_long_levels_are_derived_from_real_ohlc_and_have_two_to_one_reward(self):
        result = _signal_levels(candles(), "LONG_SETUP")
        self.assertIsNotNone(result)
        self.assertLess(result["stopLossPrice"], result["entryPrice"])
        self.assertGreater(result["takeProfitPrice"], result["entryPrice"])
        self.assertEqual(result["riskRewardRatio"], 2.0)
        self.assertGreater(result["atr14"], 0)

    def test_exit_setup_does_not_invent_a_long_stop_or_target(self):
        result = _signal_levels(candles(), "EXIT_SETUP")
        self.assertIsNotNone(result)
        self.assertIsNone(result["stopLossPrice"])
        self.assertIsNone(result["takeProfitPrice"])
        self.assertIsNone(result["riskRewardRatio"])

    def test_incomplete_or_invalid_candles_produce_no_levels(self):
        self.assertIsNone(_signal_levels(candles(10), "LONG_SETUP"))
        broken = candles()
        for row in broken:
            row["high"] = 0.01
        self.assertIsNone(_signal_levels(broken, "LONG_SETUP"))

    def test_evidence_score_is_bounded_and_risk_flags_reduce_it(self):
        token = {"liquidityUsd": 250000, "volume24h": 300000, "riskFlags": []}
        clean, label = _signal_confidence(token, [1.0] * 60, 1.01, 1.0)
        flagged, flagged_label = _signal_confidence({**token, "riskFlags": ["new pool", "thin liquidity", "low activity"]}, [1.0] * 60, 1.01, 1.0)
        self.assertGreaterEqual(clean, 0)
        self.assertLessEqual(clean, 100)
        self.assertGreater(clean, flagged)
        self.assertIn(label, ("LOW", "MEDIUM", "HIGH"))
        self.assertIn(flagged_label, ("LOW", "MEDIUM", "HIGH"))


if __name__ == "__main__":
    unittest.main()
