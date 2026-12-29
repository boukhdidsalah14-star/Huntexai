import unittest
from unittest.mock import patch
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from fastapi.routing import iter_route_contexts
from app.crawler import _pair_token, _normalise_profile, _score_token
from app.main import Base, RiskPolicy, TradeIntent, TradeRecord, _risk_guard, _trial_due_slots, _high_priority_trial_signals, _probe_public_provider, integrations_status, app, health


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

    def test_integration_status_does_not_claim_live_checks_by_default(self):
        # Direct calls must receive the plain bool default, not FastAPI's Query metadata object.
        self.assertIs(integrations_status.__defaults__[0], False)
        result = integrations_status()
        self.assertFalse(result["probe_requested"])
        self.assertEqual(result["market_data"]["dexscreener"]["state"], "not_checked")
        self.assertEqual(result["market_data"]["geckoterminal"]["state"], "not_checked")
        self.assertIn("not prove", result["warning"])

    def test_integration_status_runs_only_the_two_public_market_probes_when_requested(self):
        with patch("app.main._probe_public_provider", side_effect=[
            {"state": "reachable", "http_status": 200},
            {"state": "unreachable", "error_type": "TimeoutError"},
        ]) as probe:
            result = integrations_status(probe=True)
        self.assertTrue(result["probe_requested"])
        self.assertEqual(probe.call_count, 2)
        self.assertEqual(result["market_data"]["dexscreener"]["state"], "reachable")
        self.assertEqual(result["market_data"]["geckoterminal"]["state"], "unreachable")

    def test_provider_probe_reports_reachability_without_response_data(self):
        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): return False
        with patch("app.main.urlopen", return_value=Response()):
            result = _probe_public_provider("https://example.invalid")
        self.assertEqual(result, {"state": "reachable", "http_status": 200})
        self.assertNotIn("url", result)
        self.assertNotIn("body", result)

    def test_provider_probe_reports_safe_error_type(self):
        with patch("app.main.urlopen", side_effect=TimeoutError("secret URL detail")):
            result = _probe_public_provider("https://example.invalid")
        self.assertEqual(result, {"state": "unreachable", "error_type": "TimeoutError"})
        self.assertNotIn("secret URL detail", str(result))


    def test_important_routes_are_registered(self):
        routes = {
            (method, route.path)
            for route in iter_route_contexts(app.routes)
            for method in (getattr(route, "methods", None) or set())
        }
        expected = {
            ("GET", "/health"),
            ("GET", "/crawler/scan"),
            ("GET", "/crawler/search"),
            ("GET", "/crawler/web"),
            ("GET", "/crawler/chart/{chain_id}/{pool_address}"),
            ("GET", "/crawler/signals/live"),
            ("GET", "/intelligence/trends"),
            ("GET", "/intelligence/memecoin-search"),
            ("GET", "/me/entitlements"),
            ("GET", "/me/trial/recommendations"),
            ("GET", "/me/risk-settings"),
            ("PUT", "/me/risk-settings"),
            ("POST", "/me/trading/order"),
            ("POST", "/me/trading/execute"),
            ("GET", "/me/signals/history"),
            ("GET", "/me/trades"),
        }
        self.assertTrue(expected.issubset(routes), f"Missing routes: {expected - routes}")

    def test_trial_signal_slots_follow_each_users_local_timezone(self):
        utc_now = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
        new_york = utc_now.astimezone(ZoneInfo("America/New_York"))
        tokyo = utc_now.astimezone(ZoneInfo("Asia/Tokyo"))
        self.assertEqual(_trial_due_slots(new_york), [])
        self.assertEqual(_trial_due_slots(tokyo), ["10:00", "19:00"])

    def test_trial_recommendations_require_real_high_liquidity_clean_long_setups(self):
        payload = {"signals": [
            {"symbol":"GOOD","tokenAddress":"mint-good","chainId":"solana","setup":"LONG_SETUP","liquidityUsd":90000,"volume24h":80000,"priceUsd":0.01,"riskFlags":[]},
            {"symbol":"GOOD-DUP","tokenAddress":"mint-good","chainId":"solana","setup":"LONG_SETUP","liquidityUsd":85000,"volume24h":75000,"priceUsd":0.01,"riskFlags":[]},
            {"symbol":"SECOND","tokenAddress":"mint-second","chainId":"solana","setup":"LONG_SETUP","liquidityUsd":70000,"volume24h":60000,"priceUsd":0.02,"riskFlags":[]},
            {"symbol":"LOWVOL","setup":"LONG_SETUP","liquidityUsd":90000,"volume24h":1000,"priceUsd":0.01,"riskFlags":[]},
            {"symbol":"FLAGGED","setup":"LONG_SETUP","liquidityUsd":90000,"volume24h":80000,"priceUsd":0.01,"riskFlags":["RISK"]},
            {"symbol":"EXIT","setup":"EXIT_SETUP","liquidityUsd":90000,"volume24h":80000,"priceUsd":0.01,"riskFlags":[]},
        ]}
        picks = _high_priority_trial_signals(payload)
        self.assertEqual([item["symbol"] for item in picks], ["GOOD", "SECOND"])

    def test_trial_recommendations_reject_low_evidence_stale_and_unlevelled_setups(self):
        base = {"setup":"LONG_SETUP","liquidityUsd":90000,"volume24h":80000,"priceUsd":1.0,"riskFlags":[]}
        payload = {"signals":[
            {**base,"symbol":"HIGH","tokenAddress":"high","confidenceScore":78,"dataState":"LIVE","entryPrice":1.0,"stopLossPrice":0.9,"takeProfitPrice":1.2},
            {**base,"symbol":"LOW","tokenAddress":"low","confidenceScore":64,"dataState":"LIVE","entryPrice":1.0,"stopLossPrice":0.9,"takeProfitPrice":1.2},
            {**base,"symbol":"STALE","tokenAddress":"stale","confidenceScore":90,"dataState":"DELAYED","entryPrice":1.0,"stopLossPrice":0.9,"takeProfitPrice":1.2},
            {**base,"symbol":"NOLEVELS","tokenAddress":"no-levels","confidenceScore":90,"dataState":"LIVE","entryPrice":1.0,"stopLossPrice":None,"takeProfitPrice":None},
        ]}
        picks = _high_priority_trial_signals(payload)
        self.assertEqual([item["symbol"] for item in picks], ["HIGH"])

    def test_prepared_buy_is_excluded_from_its_own_pending_slot_recheck(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as db:
            db.add(RiskPolicy(user_configured=True,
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


    def test_custom_trade_limit_is_user_defined_not_a_fixed_six_dollar_cap(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as db:
            db.add(RiskPolicy(user_configured=True,
                user_id="custom-limit",
                max_trade_usd=75.0,
                max_open_positions=4,
                daily_loss_limit_usd=25.0,
                daily_profit_target_usd=100.0,
            ))
            db.commit()
            _, allowed = _risk_guard(db, "custom-limit", 74.99)
            _, blocked = _risk_guard(db, "custom-limit", 75.01)
            self.assertTrue(allowed["allowed"])
            self.assertEqual(allowed["max_trade_usd"], 75.0)
            self.assertFalse(blocked["allowed"])
            self.assertIn("TRADE_AMOUNT_EXCEEDS_USER_LIMIT", blocked["reasons"])
        test_engine.dispose()

    def test_daily_loss_and_profit_stops_use_realised_closed_trade_pnl(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        today = datetime.now(timezone.utc)
        with Session(test_engine) as db:
            db.add(RiskPolicy(user_configured=True,
                user_id="daily-stops",
                max_trade_usd=100.0,
                max_open_positions=5,
                daily_loss_limit_usd=20.0,
                daily_profit_target_usd=30.0,
            ))
            db.add(TradeRecord(
                user_id="daily-stops",
                symbol="LOSS",
                side="SELL",
                status="CLOSED",
                quantity=1.0,
                pnl_usd=-20.0,
                closed_at=today,
            ))
            db.commit()
            _, loss_guard = _risk_guard(db, "daily-stops", 1.0)
            self.assertFalse(loss_guard["allowed"])
            self.assertIn("DAILY_LOSS_LIMIT_REACHED", loss_guard["reasons"])
        test_engine.dispose()

        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as db:
            db.add(RiskPolicy(user_configured=True,
                user_id="daily-target",
                max_trade_usd=100.0,
                max_open_positions=5,
                daily_loss_limit_usd=20.0,
                daily_profit_target_usd=30.0,
            ))
            db.add(TradeRecord(
                user_id="daily-target",
                symbol="WIN",
                side="SELL",
                status="CLOSED",
                quantity=1.0,
                pnl_usd=30.0,
                closed_at=today,
            ))
            db.commit()
            _, profit_guard = _risk_guard(db, "daily-target", 1.0)
            self.assertFalse(profit_guard["allowed"])
            self.assertIn("DAILY_PROFIT_TARGET_REACHED", profit_guard["reasons"])
        test_engine.dispose()


if __name__ == "__main__":
    unittest.main()
