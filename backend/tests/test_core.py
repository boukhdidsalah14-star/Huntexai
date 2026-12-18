import unittest
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.crawler import _pair_token, _normalise_profile, _score_token
from app.main import Base, RiskPolicy, TradeIntent, _risk_guard, app, health


class CrawlerCoreTests(unittest.TestCase):
    def test_score_is_bounded_and_has_disclaimer(self):
        result = _score_token({
            "liquidityUsd": 150000,
            "volume24h": 300000,
            "change24h": 12,
            "buys1h": 120,
            "sells1h": 60,
            "ageMinutes": 2000,
        })
        self.assertGreaterEqual(result["opportunityScore"], 0)
        self.assertLessEqual(result["opportunityScore"], 100)
        self.assertGreaterEqual(result["riskScore"], 0)
        self.assertLessEqual(result["riskScore"], 100)
        self.assertIn("not a forecast", result["scoreDisclaimer"])

    def test_missing_market_evidence_lowers_confidence(self):
        result = _score_token({})
        self.assertEqual(result["analysisConfidence"], "low")
        self.assertIn("scoreDisclaimer", result)

    def test_pair_normalisation_preserves_market_identity(self):
        token = _pair_token({
            "chainId": "solana",
            "pairAddress": "pool123",
            "baseToken": {"address": "mint123", "name": "Example", "symbol": "EX"},
            "quoteToken": {"address": "sol", "symbol": "SOL"},
            "priceUsd": "0.25",
            "liquidity": {"usd": 50000},
        })
        self.assertEqual(token["chainId"], "solana")
        self.assertEqual(token["tokenAddress"], "mint123")
        self.assertEqual(token["pairAddress"], "pool123")
        self.assertEqual(token["priceUsd"], "0.25")

    def test_profile_normalisation_uses_public_profile_fields(self):
        token = _normalise_profile({
            "chainId": "solana",
            "tokenAddress": "mint123",
            "name": "Example",
            "symbol": "EX",
            "icon": "https://example.invalid/logo.png",
        }, "test")
        self.assertEqual(token["tokenAddress"], "mint123")
        self.assertEqual(token["symbol"], "EX")
        self.assertEqual(token["source"], "test")


class ApiSmokeTests(unittest.TestCase):
    def test_health_payload(self):
        self.assertEqual(health(), {"ok": True, "service": "huntx-ai-api"})

    def test_important_routes_are_registered(self):
        routes = {
            (method, route.path)
            for route in app.routes
            for method in (getattr(route, "methods", None) or set())
        }
        expected = {
            ("GET", "/health"),
            ("GET", "/crawler/scan"),
            ("GET", "/crawler/search"),
            ("GET", "/crawler/chart/{chain_id}/{pool_address}"),
            ("GET", "/crawler/signals/live"),
            ("GET", "/me/entitlements"),
            ("GET", "/me/risk-settings"),
            ("PUT", "/me/risk-settings"),
            ("POST", "/me/trading/order"),
            ("POST", "/me/trading/execute"),
            ("GET", "/me/signals/history"),
            ("GET", "/me/trades"),
        }
        self.assertTrue(expected.issubset(routes), f"Missing routes: {expected - routes}")

    def test_prepared_buy_is_excluded_from_its_own_pending_slot_recheck(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as db:
            db.add(RiskPolicy(
                user_id="risk-test",
                max_trade_usd=2.0,
                max_open_positions=1,
                daily_loss_limit_usd=5.0,
                daily_profit_target_usd=10.0,
            ))
            db.add(TradeIntent(
                user_id="risk-test",
                request_id="pending-buy-1",
                wallet_address="wallet",
                token_mint="mint",
                side="BUY",
                amount_usd=1.0,
                amount_atomic="10000000",
                token_decimals=6,
                sol_price_usd=100.0,
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),
            ))
            db.commit()

            _, rechecked = _risk_guard(
                db, "risk-test", 1.0, exclude_request_id="pending-buy-1"
            )
            _, ordinary = _risk_guard(db, "risk-test", 1.0)

            self.assertTrue(rechecked["allowed"])
            self.assertEqual(rechecked["pending_orders"], 0)
            self.assertFalse(ordinary["allowed"])
            self.assertIn("MAX_OPEN_POSITIONS_REACHED", ordinary["reasons"])
        test_engine.dispose()


if __name__ == "__main__":
    unittest.main()
