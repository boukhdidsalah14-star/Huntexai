import unittest
from fastapi import HTTPException
from app import solana_security

MINT = "So11111111111111111111111111111111111111112"


def sample():
    return {
        "mint": MINT,
        "token": {"mintAuthority": None, "freezeAuthority": None},
        "tokenMeta": {"name": "Example", "symbol": "EX", "mutable": False},
        "topHolders": [{"pct": 12.5}, {"pct": 8.0}],
        "risks": [{"name": "Low Liquidity", "description": "Thin pool", "level": "warn"}],
        "score": 1500, "score_normalised": 28,
        "markets": [{"lp": {"lpLockedPct": 75.5}}],
        "totalMarketLiquidity": 25000, "graphInsidersDetected": 0,
    }


class SolanaSecurityTests(unittest.TestCase):
    def test_report_maps_authorities_holders_liquidity_and_risk(self):
        report = solana_security.build_report(sample())
        self.assertEqual(report["checks"]["mint_authority"]["state"], "CLEAR")
        self.assertEqual(report["checks"]["freeze_authority"]["state"], "CLEAR")
        self.assertEqual(report["holder_concentration"]["top10_percent"], 20.5)
        self.assertEqual(report["liquidity"]["reported_lp_locked_percent"], 75.5)
        self.assertEqual(report["risk_score"], 28)
        self.assertEqual(report["score"], 72)
        self.assertTrue(any("Low Liquidity" in item for item in report["warnings"]))

    def test_active_authority_and_danger_risk_are_critical(self):
        data = sample()
        data["token"]["mintAuthority"] = "Authority11111111111111111111111111111"
        data["risks"].append({"name": "Dangerous", "level": "danger"})
        report = solana_security.build_report(data)
        self.assertTrue(any("Mint authority" in item for item in report["critical"]))
        self.assertTrue(any("Dangerous" in item for item in report["critical"]))

    def test_missing_fields_remain_unverified(self):
        report = solana_security.build_report({"mint": MINT, "risks": []})
        summary = solana_security.risk_summary(report)
        self.assertEqual(summary["level"], "UNKNOWN")
        self.assertIn("Mint Authority", report["unverified"])
        self.assertIn("Holder Concentration", report["unverified"])

    def test_invalid_mint_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            solana_security.token_security("not-a-mint")
        self.assertEqual(raised.exception.status_code, 400)

    def test_report_mint_mismatch_rejected(self):
        from unittest.mock import patch
        with patch.object(solana_security, "_fetch_report", return_value={"mint": "WrongMint"}):
            with self.assertRaises(HTTPException) as raised:
                solana_security.token_security(MINT)
        self.assertEqual(raised.exception.status_code, 502)
