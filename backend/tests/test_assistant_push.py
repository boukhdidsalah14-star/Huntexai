import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.main as m
import app.ext_routes as ext
import app.trading_routes as tr
import app.assistant_routes as ar
from app import assistant as ai
from app import push

MINT = "Mint" + "1" * 40
WALLET = "Wbk" + "4" * 40


class IntentTests(unittest.TestCase):
    def test_core_commands(self):
        self.assertEqual(ai.parse_intent("HUNTX, scan the market.")["intent"], "market_briefing")
        self.assertEqual(ai.parse_intent("Find promising new launches")["intent"], "new_launches")
        self.assertEqual(ai.parse_intent("trend search capybara"), {"intent": "trend_search", "query": "capybara"})
        self.assertEqual(ai.parse_intent("memecoin idea for viral frog"), {"intent": "trend_search", "query": "viral frog"})
        self.assertEqual(ai.parse_intent("Show my open positions")["intent"], "positions")
        self.assertEqual(ai.parse_intent("Give me today's market briefing")["intent"], "market_briefing")
        self.assertEqual(ai.parse_intent("Analyze this token " + MINT), {"intent": "token", "mint": MINT})
        self.assertEqual(ai.parse_intent("Check this wallet " + WALLET), {"intent": "wallet", "address": WALLET})
        self.assertEqual(ai.parse_intent("Pause automated trading")["intent"], "pause_trading")
        self.assertEqual(ai.parse_intent("blah")["intent"], "unknown")
        self.assertEqual(ai.parse_intent("  ")["intent"], "empty")
        self.assertEqual(ai.parse_intent("Analyse le marché")["intent"], "market_briefing")
        self.assertEqual(ai.parse_intent("Nouveaux tokens")["intent"], "new_launches")
        self.assertEqual(ai.parse_intent("حلل السوق")["intent"], "market_briefing")
        self.assertEqual(ai.parse_intent("أوقف التداول")["intent"], "emergency_stop")

    def test_trade_words_are_always_refused_even_with_an_address(self):
        for text in ("buy " + MINT, "sell everything", "swap SOL for BONK", "HUNTX please ape into " + MINT):
            self.assertEqual(ai.parse_intent(text)["intent"], "refuse_trade", text)

    def test_identities_default_and_original_names(self):
        self.assertEqual(ai.DEFAULT_IDENTITY, "HUNTX_NEURAL")
        self.assertEqual(set(ai.IDENTITIES), {"HUNTX_NEURAL", "JARVIS", "OVERLORD"})

    def test_briefings_state_unavailable_instead_of_inventing(self):
        empty = {"state": "UNAVAILABLE", "source": None, "fetched_at": None, "items": []}
        out = ai.brief_market(empty, empty, empty)
        self.assertEqual(out["speech"].count("No "), 3)
        self.assertNotIn("$", out["speech"])
        out = ai.brief_category("new launches", empty)
        self.assertIn("No new launches data is available", out["speech"])

    def test_wallet_briefing_uses_real_public_rpc_fields(self):
        out = ai.brief_wallet({"solBalance": 2.5, "tokenHoldings": [{"mint": "A"}, {"mint": "B"}], "tokenPortfolioValueUsd": 120.0})
        self.assertIn("2.5000 SOL", out["speech"])
        self.assertIn("2 token accounts", out["speech"])
        self.assertIn("$120.00", out["speech"])
        self.assertIn("I cannot say who owns it", out["speech"])

    def test_token_briefing_reports_unverified_and_critical(self):
        report = {"score": 12.0, "verdict": "REJECTED", "critical": ["Mint authority is still active: new supply can be created."], "warnings": [], "unverified": ["Sellability"]}
        data = {"token": {"symbol": "AAA", "liquidityUsd": 5000, "volume24h": None}, "report": report, "data_state": "LIVE", "data_source": "dexscreener", "fetched_at": 1.0}
        s = ai.brief_token(data)["speech"]
        self.assertIn("Mint authority", s)
        self.assertIn("Unverified does not mean safe", s)
        self.assertIn("unavailable", s)  # missing volume is stated, not guessed


class PushTests(unittest.TestCase):
    def test_preferences_filter_with_opt_out_semantics(self):
        devices = [("A", {}), ("B", {"signals": False}), ("C", {"signals": True})]
        self.assertEqual(push.select_tokens(devices, "signals"), ["A", "C"])
        self.assertEqual(push.select_tokens(devices, "system"), ["A", "B", "C"])

    def test_send_batches_counts_and_flags_dead_tokens(self):
        calls = []
        def post(url, payload):
            calls.append(len(payload))
            return {"data": [{"status": "ok"} if p["to"] != "T1" else {"status": "error", "message": "gone", "details": {"error": "DeviceNotRegistered"}} for p in payload]}
        devices = [(f"T{i}", {}) for i in range(230)]
        res = push.send(devices, "signals", "t", "b", post=post)
        self.assertEqual(calls, [100, 100, 30])
        self.assertEqual((res["attempted"], res["accepted"]), (230, 229))
        self.assertEqual(res["invalid_tokens"], ["T1"])

    def test_network_failure_is_reported_not_claimed_as_delivered(self):
        def post(url, payload): raise RuntimeError("offline")
        res = push.send([("T", {})], "system", "t", "b", post=post)
        self.assertEqual(res["accepted"], 0)
        self.assertTrue(res["errors"])


class RouteCase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        m.Base.metadata.create_all(self.engine)
        self.patches = [mock.patch.object(x, "engine", self.engine) for x in (m, ext, tr, ar)]
        for p in self.patches:
            p.start()
        self.uid = {"id": "u1"}

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.engine.dispose()

    def user(self, trial_days_ago=1, paid_days=None):
        with Session(self.engine) as db:
            db.add(m.User(id="u1", email="a@b.c", trial_started_at=datetime.now(timezone.utc) - timedelta(days=trial_days_ago),
                          paid_until=datetime.now(timezone.utc) + timedelta(days=paid_days) if paid_days else None))
            db.commit()


class PremiumSignalLimitTests(RouteCase):
    def test_premium_signal_history_is_capped_at_twenty_per_local_day(self):
        self.user(paid_days=30)
        items = [{"id": f"signal-{i}", "setup": "LONG_SETUP", "symbol": f"T{i}",
                  "chainId": "solana", "detectedAt": datetime.now(timezone.utc).isoformat()}
                 for i in range(20)]
        with mock.patch.object(ext, "notify_user", return_value={"attempted": 0, "accepted": 0, "errors": [], "invalid_tokens": []}):
            first = m.save_signal_history({"items": items}, self.uid)
            second = m.save_signal_history({"items": [{"id": "signal-20", "setup": "LONG_SETUP", "symbol": "T20"}]}, self.uid)
        self.assertEqual(first["saved"], 20)
        self.assertEqual(first["daily_limit"], 20)
        self.assertEqual(second["saved"], 0)


class CommandRouteTests(RouteCase):
    def test_assistant_identity_is_validated_and_returned(self):
        self.user()
        with self.assertRaises(HTTPException) as ctx:
            ar.command({"text": "scan the market", "identity": "UNKNOWN"}, self.uid)
        self.assertEqual(ctx.exception.status_code, 400)
        with mock.patch.object(ar.crawlermod, "scan", return_value={"dataState": "UNAVAILABLE", "tokens": [], "scannedAt": None}):
            out = ar.command({"text": "scan the market", "identity": "JARVIS", "language": "fr"}, self.uid)
        self.assertEqual(out["identity"], "JARVIS")
        self.assertEqual(out["language"], "fr")

    def test_market_snapshot_uses_supported_chain_scan(self):
        self.user()
        data = {"dataState": "LIVE", "scannedAt": "2026-12-20T00:00:00Z", "tokens": [
            {"chainId": "ethereum", "symbol": "ETHMEME", "change24h": 18, "liquidityUsd": 12000, "volume24h": 40000, "sources": ["dexscreener"]},
            {"chainId": "solana", "symbol": "SOLMEME", "change24h": 12, "liquidityUsd": 9000, "volume24h": 20000, "sources": ["geckoterminal"]},
            {"chainId": "solana", "symbol": "LOWLIQ", "change24h": 90, "liquidityUsd": 300, "volume24h": 100}
        ]}
        with mock.patch.object(ar.crawlermod, "scan", return_value=data) as scan:
            result = ar._market_snapshot("gainers", "u1")
        scan.assert_called_once_with(limit=120, chain="all", q="")
        self.assertEqual([x["symbol"] for x in result["items"]], ["ETHMEME", "SOLMEME"])
        self.assertEqual(result["source"], "dexscreener, geckoterminal")

    def test_signal_history_intent_and_trial_signal_lookup(self):
        self.user()
        self.assertEqual(ai.parse_intent("show my HUNTX signals")["intent"], "signals")
        with Session(self.engine) as db:
            db.add(m.TrialSignalDelivery(
                user_id="u1", local_date="2026-12-29", slot="10:00",
                timezone_name="Africa/Algiers",
                signal_json=json.dumps({"symbol": "PEPE", "chainId": "ethereum", "setup": "LONG_SETUP"})
            ))
            db.commit()
        out = ar.command({"text": "show my HUNTX signals"}, self.uid)
        self.assertEqual(out["intent"], "signals")
        self.assertIn("PEPE (ethereum)", out["speech"])
        self.assertEqual(out["findings"]["plan"], "trial")

    def test_market_snapshot_supports_losers(self):
        self.user()
        data = {"dataState": "LIVE", "scannedAt": "2026-12-29T00:00:00Z", "tokens": [
            {"chainId": "ethereum", "symbol": "DOWN1", "change24h": -18, "liquidityUsd": 12000, "volume24h": 40000, "sources": ["dexscreener"]},
            {"chainId": "solana", "symbol": "UP1", "change24h": 12, "liquidityUsd": 9000, "volume24h": 20000, "sources": ["geckoterminal"]},
            {"chainId": "bsc", "symbol": "DOWN2", "change24h": -8, "liquidityUsd": 9000, "volume24h": 20000, "sources": ["geckoterminal"]}
        ]}
        with mock.patch.object(ar.crawlermod, "scan", return_value=data):
            result = ar._market_snapshot("losers", "u1")
        self.assertEqual([x["symbol"] for x in result["items"]], ["DOWN1", "DOWN2"])

    def test_trend_search_command_uses_public_evidence_and_returns_concepts(self):
        self.user()
        report = {"ok": True, "query": "capybara", "dataState": "LIVE", "momentum": "RECENT ACTIVITY DETECTED",
                  "resultCount": 5, "sources": ["Google News RSS", "Bluesky"], "scannedAt": "2026-12-28T10:00:00Z",
                  "background": {"title": "Capybara", "summary": "A large rodent.", "url": "https://en.wikipedia.org/wiki/Capybara"},
                  "coinConcepts": [{"name": "Capybara Club", "ticker": "CCLUB"}],
                  "coverageNotice": "Limited public-source coverage."}
        with mock.patch.object(ar.trend_memecoin, "search_trend_subject", return_value=report) as search:
            out = ar.command({"text": "trend search capybara"}, self.uid)
        search.assert_called_once_with("capybara")
        self.assertEqual(out["intent"], "trend_search")
        self.assertIn("A large rodent", out["speech"])
        self.assertIn("Capybara Club", out["speech"])
        self.assertEqual(out["sources"][0]["state"], "LIVE")

    def test_command_center_rejects_wallet_secrets(self):
        self.user()
        for secret in ("my seed phrase is twelve words", "private key: abc", "my password is secret"):
            with self.assertRaises(HTTPException) as ctx:
                ar.command({"text": secret}, self.uid)
            self.assertEqual(ctx.exception.status_code, 400)

    def test_trade_request_never_reaches_trading_code(self):
        self.user()
        with mock.patch.object(tr, "paper_open", side_effect=AssertionError("must not trade")):
            out = ar.command({"text": "buy " + MINT}, self.uid)
        self.assertEqual(out["intent"], "refuse_trade")
        self.assertTrue(out["requires_confirmation"])

    def test_market_briefing_uses_real_route_results_and_reports_unavailable(self):
        self.user()
        ext._cache._store.clear()
        unavailable = {"ok": False, "dataState": "UNAVAILABLE", "tokens": [], "scannedAt": None}
        with mock.patch.object(ar.crawlermod, "scan", return_value=unavailable):
            out = ar.command({"text": "scan the market"}, self.uid)
        self.assertEqual(out["intent"], "market_briefing")
        self.assertIn("No gainers data", out["speech"])
        self.assertTrue(all(s["state"] == "UNAVAILABLE" for s in out["sources"]))

    def test_token_command_calls_launch_evaluation(self):
        self.user()
        fake = {"token": {"symbol": "AAA", "liquidityUsd": 9000, "volume24h": 1000}, "data_state": "LIVE", "data_source": "fixture", "fetched_at": 1.0,
                "report": {"score": 40.0, "verdict": "IGNORE", "critical": [], "warnings": [], "unverified": []}}
        with mock.patch.object(ext, "launch_evaluate", return_value=fake) as le:
            out = ar.command({"text": "analyze " + MINT}, self.uid)
        le.assert_called_once()
        self.assertIn("40 out of 100", out["speech"])

    def test_error_from_backend_is_spoken_honestly(self):
        self.user()
        with mock.patch.object(ext, "launch_evaluate", side_effect=HTTPException(404, "No market data available for this token from any provider.")):
            out = ar.command({"text": "analyze " + MINT}, self.uid)
        self.assertIn("No market data available", out["speech"])
        self.assertEqual(out["error"]["status"], 404)

    def test_pause_command_turns_on_emergency_stop(self):
        self.user()
        ar.command({"text": "pause automated trading"}, self.uid)
        self.assertTrue(m.get_emergency_stop(self.uid)["active"])

    def test_expired_trial_blocked_and_trial_cap_enforced_but_premium_unlimited(self):
        self.user(trial_days_ago=11)
        with self.assertRaises(HTTPException) as ctx:
            ar.command({"text": "hello"}, self.uid)
        self.assertEqual(ctx.exception.status_code, 403)

    def test_trial_daily_cap(self):
        self.user()
        with mock.patch.dict(os.environ, {"ASSISTANT_TRIAL_DAILY_LIMIT": "2"}):
            ar.command({"text": "hi"}, self.uid)
            ar.command({"text": "hi"}, self.uid)
            with self.assertRaises(HTTPException) as ctx:
                ar.command({"text": "hi"}, self.uid)
        self.assertEqual(ctx.exception.status_code, 429)

    def test_premium_not_capped(self):
        self.user(trial_days_ago=30, paid_days=5)
        with mock.patch.dict(os.environ, {"ASSISTANT_TRIAL_DAILY_LIMIT": "1"}):
            for _ in range(3):
                ar.command({"text": "hi"}, self.uid)

    def test_push_test_without_device_is_404_and_removes_dead_tokens(self):
        self.user()
        with self.assertRaises(HTTPException) as ctx:
            ar.push_test(self.uid)
        self.assertEqual(ctx.exception.status_code, 404)
        tok = "ExponentPushToken[abcdefghijklmnop123456]"
        ext.push_register({"token": tok, "platform": "android"}, self.uid)
        dead = {"attempted": 1, "accepted": 0, "errors": ["gone"], "invalid_tokens": [tok]}
        with mock.patch.object(ar.pushmod, "send", return_value=dead):
            ar.push_test(self.uid)
        with Session(self.engine) as db:
            self.assertEqual(db.query(ext.PushToken).count(), 0)


if __name__ == "__main__":
    unittest.main()
