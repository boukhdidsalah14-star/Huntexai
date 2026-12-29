import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app import evm_security


ADDRESS = "0x1234567890abcdef1234567890abcdef12345678"


def clean_report():
    return {
        "token_name": "Example", "token_symbol": "EX",
        "is_open_source": "1", "is_honeypot": "0", "is_mintable": "0",
        "owner_change_balance": "0", "hidden_owner": "0", "selfdestruct": "0",
        "transfer_pausable": "0", "is_blacklisted": "0", "slippage_modifiable": "0",
        "cannot_buy": "0", "cannot_sell_all": "0", "is_proxy": "0", "can_take_back_ownership": "0",
        "external_call": "0", "gas_abuse": "0", "is_whitelisted": "0", "is_anti_whale": "0",
        "anti_whale_modifiable": "0", "trading_cooldown": "0", "personal_slippage_modifiable": "0",
        "buy_tax": "0.01", "sell_tax": "0.01", "transfer_tax": "0.01",
        "is_in_dex": "1", "dex": [{"name": "Example DEX", "liquidity": "100000"}],
        "holders": [{"address": "0x" + "1" * 40, "percent": "0.10", "is_locked": "0"}],
        "lp_holders": [{"address": "0x" + "2" * 40, "percent": "0.80", "is_locked": "1",
                        "locked_detail": [{"amount": "1000", "end_time": "1800000000"}]}],
        "owner_percent": "0", "creator_percent": "0", "holder_count": "1000",
    }


class EvmSecurityRouteTests(unittest.TestCase):
    def test_multichain_rug_shield_route_is_registered(self):
        from fastapi.routing import iter_route_contexts
        from app.main import app
        paths = {getattr(route, "path", None) for route in iter_route_contexts(app.routes)}
        self.assertIn("/intelligence/token/{chain}/{address}", paths)


class EvmSecurityReportTests(unittest.TestCase):
    def test_complete_clean_provider_evidence_is_not_called_audit_or_guarantee(self):
        report, holders, lp_holders = evm_security.build_report(clean_report())
        self.assertEqual(report["critical"], [])
        self.assertEqual(report["warnings"], [])
        self.assertEqual(report["unverified"], [])
        self.assertEqual(report["score"], 100)
        self.assertEqual(holders[0]["token_percent"], 10.0)
        self.assertTrue(lp_holders[0]["is_locked"])
        self.assertEqual(report["checks"]["lp_lock_evidence"]["locked_share_of_reported_top10"], 100.0)
        self.assertIn("not a probability", report["score_basis"])

    def test_honeypot_and_balance_mutation_are_critical(self):
        row = clean_report()
        row["is_honeypot"] = "1"
        row["owner_change_balance"] = "1"
        report, _, _ = evm_security.build_report(row)
        self.assertIn("CRITICAL", evm_security.risk_summary(report)["level"])
        self.assertGreaterEqual(len(report["critical"]), 2)

    def test_missing_fields_remain_unknown_not_safe(self):
        report, _, _ = evm_security.build_report({})
        summary = evm_security.risk_summary(report)
        self.assertEqual(summary["level"], "UNKNOWN")
        self.assertIn("Sellability", report["unverified"])
        self.assertIn("Holder concentration", report["unverified"])
        self.assertLess(summary["coverage_percent"], 100)

    def test_high_sell_tax_is_flagged(self):
        row = clean_report()
        row["sell_tax"] = "0.95"
        report, _, _ = evm_security.build_report(row)
        self.assertTrue(any("sell tax" in item.lower() for item in report["critical"]))

    def test_unlocked_or_unrecognised_lp_holders_are_not_called_locked(self):
        row = clean_report()
        row["lp_holders"] = [{"address": "0x" + "3" * 40, "percent": "0.8", "is_locked": "0"}]
        report, _, lp_holders = evm_security.build_report(row)
        self.assertEqual(report["checks"]["lp_lock_evidence"]["state"], "NO_RECOGNISED_LOCKED_TOP_HOLDERS")
        self.assertTrue(any("No recognised locked" in item for item in report["warnings"]))
        self.assertFalse(lp_holders[0]["is_locked"])

    def test_missing_lp_lock_data_is_unverified(self):
        row = clean_report()
        row.pop("lp_holders")
        report, _, _ = evm_security.build_report(row)
        self.assertIn("Liquidity lock evidence", report["unverified"])

    def test_supported_chain_aliases_and_address_validation(self):
        self.assertEqual(evm_security.CHAIN_IDS["ethereum"], "1")
        self.assertEqual(evm_security.CHAIN_IDS["bnb"], "56")
        with self.assertRaises(HTTPException) as raised:
            evm_security.token_security("ethereum", "not-an-address")
        self.assertEqual(raised.exception.status_code, 400)
        with self.assertRaises(HTTPException) as raised:
            evm_security.token_security("polygon", ADDRESS)
        self.assertEqual(raised.exception.status_code, 400)

    def test_provider_result_is_cached_for_one_minute(self):
        evm_security._CACHE.clear()
        with patch.object(evm_security, "_fetch_json", return_value=clean_report()) as fetch:
            first = evm_security.token_security("ethereum", ADDRESS)
            second = evm_security.token_security("eth", ADDRESS)
        self.assertEqual(first["data_state"], "LIVE")
        self.assertEqual(second["data_state"], "CACHED")
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(second["token"]["chainId"], "ethereum")

    def test_unindexed_token_is_not_returned_as_clean(self):
        evm_security._CACHE.clear()
        with patch.object(evm_security, "_fetch_json", side_effect=LookupError("No indexed report")):
            with self.assertRaises(HTTPException) as raised:
                evm_security.token_security("bsc", ADDRESS)
        self.assertEqual(raised.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
