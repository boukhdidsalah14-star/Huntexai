import unittest

from app.launch.scoring import evaluate, safety_gate, WEIGHTS


class StepSixScoringTests(unittest.TestCase):
    def test_weights_total_one_hundred(self):
        self.assertEqual(sum(WEIGHTS.values()), 100)

    def test_critical_contract_finding_rejects_even_high_score(self):
        facts = {
            "mint_authority_active": True, "freeze_authority_active": False, "sellable": True,
            "liquidity_usd": 500000, "volume_24h": 900000, "buys": 90, "sells": 10,
            "unique_buyers": 50, "top10_holder_percent": 10, "tax_percent": 0, "known_malicious_association": False,
            "liquidity_drop_percent_1h": 0, "smart_wallet_buyers": 3, "social_mentions": 20,
        }
        result = evaluate(facts)
        self.assertEqual(result["verdict"], "REJECTED")
        self.assertTrue(result["critical"])

    def test_missing_sellability_is_unverified_not_safe(self):
        facts = {
            "mint_authority_active": False, "freeze_authority_active": False,
            "liquidity_usd": 100000, "volume_24h": 300000, "buys": 40, "sells": 20,
            "unique_buyers": 50, "top10_holder_percent": 20, "liquidity_drop_percent_1h": 5, "tax_percent": 0, "known_malicious_association": False,
        }
        result = evaluate(facts, "CONFIRMED_OPPORTUNITY")
        self.assertIn("Sellability", result["unverified"])
        self.assertNotEqual(result["verdict"], "CANDIDATE")

    def test_complete_strong_evidence_can_be_candidate(self):
        facts = {
            "mint_authority_active": False, "freeze_authority_active": False, "sellable": True,
            "liquidity_usd": 100000, "volume_24h": 300000, "change_1h": 10,
            "buys": 40, "sells": 20, "unique_buyers": 50,
            "top10_holder_percent": 20, "liquidity_drop_percent_1h": 5, "tax_percent": 0,
            "known_malicious_association": False, "smart_wallet_buyers": 3, "social_mentions": 20,
        }
        result = evaluate(facts, "CONFIRMED_OPPORTUNITY")
        self.assertEqual(result["verdict"], "CANDIDATE")
        self.assertGreaterEqual(result["score"], 65)
        self.assertEqual(result["unverified"], [])

    def test_extreme_holder_concentration_is_critical(self):
        critical, warnings, _ = safety_gate({
            "mint_authority_active": False, "freeze_authority_active": False, "sellable": True,
            "top10_holder_percent": 85, "liquidity_usd": 100000,
        })
        self.assertTrue(any("Top 10 largest token accounts" in item for item in critical))
        self.assertEqual(warnings, [])

    def test_invalid_numeric_values_do_not_crash_or_earn_credit(self):
        result = evaluate({
            "mint_authority_active": False, "freeze_authority_active": False, "sellable": True,
            "liquidity_usd": float("nan"), "volume_24h": float("inf"),
            "buys": "not-a-number", "sells": 40, "top10_holder_percent": 140,
            "liquidity_drop_percent_1h": -10, "smart_wallet_buyers": -3,
        })
        self.assertIn("Liquidity", result["unverified"])
        self.assertIn("Holder concentration", result["unverified"])
        self.assertIn("Liquidity history", result["unverified"])
        self.assertNotEqual(result["verdict"], "CANDIDATE")
        self.assertTrue(0 <= result["score"] <= 100)

    def test_unknown_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate({}, "MADE_UP_MODE")

    def test_non_dict_input_is_treated_as_unknown(self):
        result = evaluate(None)
        self.assertEqual(result["verdict"], "IGNORE")
        self.assertIn("Sellability", result["unverified"])


if __name__ == "__main__":
    unittest.main()
