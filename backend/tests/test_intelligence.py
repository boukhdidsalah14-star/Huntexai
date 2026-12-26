import unittest

from fastapi.routing import iter_route_contexts
from app.intelligence import configured_smart_wallet_labels, match_smart_wallets, risk_summary
from app.main import app


class TokenDangerRouteTests(unittest.TestCase):
    def test_token_intelligence_endpoint_is_registered(self):
        route = next((r for r in iter_route_contexts(app.routes) if getattr(r, "path", None) == "/intelligence/token/{mint}"), None)
        self.assertIsNotNone(route)
        self.assertIn("GET", route.methods)


class TokenDangerSummaryTests(unittest.TestCase):
    def test_critical_findings_always_raise_critical_level(self):
        report = {"score": 91, "critical": ["Freeze authority active"], "warnings": [], "unverified": []}
        result = risk_summary(report)
        self.assertEqual(result["level"], "CRITICAL")
        self.assertEqual(result["critical_count"], 1)

    def test_missing_evidence_is_not_reported_as_safe(self):
        result = risk_summary({"score": 0, "critical": [], "warnings": [], "unverified": ["Mint authority", "Freeze authority", "Sellability", "Liquidity"]})
        self.assertEqual(result["level"], "UNKNOWN")
        self.assertEqual(result["coverage_percent"], 20)

    def test_clean_but_incomplete_is_not_lower_risk(self):
        result = risk_summary({"score": 70, "critical": [], "warnings": [], "unverified": ["Holder concentration"]})
        self.assertEqual(result["level"], "INCOMPLETE")

    def test_configured_labels_require_a_json_object(self):
        self.assertEqual(configured_smart_wallet_labels("[]"), {})
        labels = configured_smart_wallet_labels('{"11111111111111111111111111111111":"Tracked fund"}')
        self.assertEqual(labels["11111111111111111111111111111111"], "Tracked fund")
        self.assertEqual(configured_smart_wallet_labels('{"not-a-solana-address":"Unverified"}'), {})

    def test_only_explicitly_labelled_public_wallets_match(self):
        holders = [
            {"wallet_address": "tracked-wallet", "supply_percent": 4.5},
            {"wallet_address": "unknown-wallet", "supply_percent": 12.0},
            {"wallet_address": None, "supply_percent": 2.0},
        ]
        result = match_smart_wallets(holders, {"tracked-wallet": "Tracked research wallet"})
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["label"], "Tracked research wallet")
        self.assertEqual(result[0]["token_percent"], 4.5)


if __name__ == "__main__":
    unittest.main()
