import unittest

from app.main import _high_priority_trial_signals


class TrialSignalQualityTests(unittest.TestCase):
    def signal(self, **overrides):
        row = {
            "id": "solana:mint",
            "chainId": "solana",
            "tokenAddress": "mint",
            "setup": "LONG_SETUP",
            "liquidityUsd": 150000,
            "volume24h": 250000,
            "priceUsd": 1.0,
            "confidenceScore": 78,
            "dataState": "LIVE",
            "riskFlags": [],
            "entryPrice": 1.0,
            "stopLossPrice": 0.95,
            "takeProfitPrice": 1.1,
            "riskRewardRatio": 2.0,
        }
        row.update(overrides)
        return row

    def test_only_fresh_high_confidence_long_setups_are_trial_eligible(self):
        good = self.signal()
        weak_score = self.signal(id="weak", confidenceScore=69)
        cached = self.signal(id="cached", dataState="CACHED")
        flagged = self.signal(id="flagged", riskFlags=["Low liquidity"])
        poor_reward = self.signal(id="poor-rr", riskRewardRatio=1.2)
        missing_levels = self.signal(id="no-levels", stopLossPrice=None)
        result = _high_priority_trial_signals({
            "signals": [good, weak_score, cached, flagged, poor_reward, missing_levels]
        })
        self.assertEqual([item["id"] for item in result], ["solana:mint"])

    def test_exit_setups_are_not_trial_recommendations(self):
        result = _high_priority_trial_signals({
            "signals": [self.signal(setup="EXIT_SETUP")]
        })
        self.assertEqual(result, [])

    def test_duplicate_tokens_are_returned_once(self):
        first = self.signal(id="first")
        second = self.signal(id="second")
        result = _high_priority_trial_signals({"signals": [first, second]})
        self.assertEqual(len(result), 1)


if __name__ == "__main__":
    unittest.main()
