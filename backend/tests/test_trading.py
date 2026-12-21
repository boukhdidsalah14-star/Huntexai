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
from app import trading_engine as te
from app.launch.scoring import evaluate
from app.market import providers as mp

MINT = "Mint" + "1" * 40
GOOD = {"mint_authority_active": False, "freeze_authority_active": False, "sellable": True, "tax_percent": 0, "top10_holder_percent": 25,
        "known_malicious_association": False, "liquidity_usd": 120000, "liquidity_drop_percent_1h": 0, "buys": 400, "sells": 150, "unique_buyers": 90, "volume_24h": 250000,
        "change_1h": 6, "smart_wallet_buyers": 2, "social_mentions": 10}
CFG = {"max_trade_usd": 25, "daily_spend_limit_usd": 60, "max_open_positions": 2, "min_liquidity_usd": 20000, "min_score": 50, "max_slippage_bps": 150,
       "stop_loss_pct": 20, "take_profit_pct": 50}


def check(**kw):
    base = dict(amount_usd=10, report=evaluate(GOOD), liquidity_usd=120000, spent_today_usd=0, open_positions=0, duplicate_open=False, mode="CONFIRMED_OPPORTUNITY")
    base.update(kw)
    return te.pre_trade_check(CFG, **base)


class EngineTests(unittest.TestCase):
    def test_clean_candidate_allowed(self):
        self.assertEqual(check(), (True, []))

    def test_each_limit_blocks(self):
        self.assertIn("EXCEEDS_MAX_TRADE", check(amount_usd=26)[1])
        self.assertIn("EXCEEDS_DAILY_SPEND_LIMIT", check(amount_usd=20, spent_today_usd=45)[1])
        self.assertIn("MAX_OPEN_POSITIONS", check(open_positions=2)[1])
        self.assertIn("BELOW_MIN_LIQUIDITY", check(liquidity_usd=1000)[1])
        self.assertIn("DUPLICATE_POSITION_OR_ORDER", check(duplicate_open=True)[1])
        self.assertIn("TRADING_PAUSED", check(paused=True)[1])
        self.assertIn("EMERGENCY_STOP_ACTIVE", check(emergency_stop=True)[1])
        self.assertIn("INVALID_AMOUNT", check(amount_usd=0)[1])

    def test_unconfigured_limits_block_rather_than_default_open(self):
        ok, reasons = te.pre_trade_check({}, amount_usd=5, report=evaluate(GOOD), liquidity_usd=1e6, spent_today_usd=0, open_positions=0, duplicate_open=False)
        self.assertFalse(ok)
        self.assertTrue({"EXCEEDS_MAX_TRADE", "EXCEEDS_DAILY_SPEND_LIMIT", "MAX_OPEN_POSITIONS"} <= set(reasons))

    def test_critical_unverified_and_missing_report_block(self):
        self.assertIn("SAFETY_CRITICAL", check(report=evaluate({**GOOD, "mint_authority_active": True}))[1])
        self.assertIn("SAFETY_UNVERIFIED", check(report=evaluate({"liquidity_usd": 120000}))[1])
        self.assertIn("SAFETY_REPORT_MISSING", check(report=None)[1])

    def test_confirmed_mode_requires_candidate(self):
        young = evaluate({**GOOD, "buys": 8, "sells": 3}, "CONFIRMED_OPPORTUNITY")
        self.assertIn("NOT_A_CONFIRMED_CANDIDATE", check(report=young)[1])

    def test_fill_math_and_labels(self):
        buy = te.simulate_fill("BUY", 1.0, usd=100, fee_bps=100, slippage_bps=100)
        self.assertEqual(buy["label"], "SIMULATED")
        self.assertAlmostEqual(buy["exec_price"], 1.01)
        self.assertAlmostEqual(buy["fee_usd"], 1.0)
        self.assertAlmostEqual(buy["quantity"], 99 / 1.01, places=6)
        sell = te.simulate_fill("SELL", 1.0, quantity=buy["quantity"], fee_bps=100, slippage_bps=100)
        self.assertLess(sell["notional_usd"], 100)  # round trip at flat price loses fees+slippage
        with self.assertRaises(ValueError):
            te.simulate_fill("BUY", 0, usd=1)

    def test_exit_reason(self):
        self.assertEqual(te.exit_reason(1.0, 0.79, 20, 50), "STOP_LOSS")
        self.assertEqual(te.exit_reason(1.0, 1.5, 20, 50), "TAKE_PROFIT")
        self.assertIsNone(te.exit_reason(1.0, 1.1, 20, 50))

    def test_summary_has_no_stats_without_trades(self):
        s = te.summarize([])
        self.assertIsNone(s["win_rate"])
        s = te.summarize([{"pnl_usd": 5}, {"pnl_usd": -2}, {"pnl_usd": -1}])
        self.assertAlmostEqual(s["win_rate"], 0.3333, places=3)
        self.assertEqual(s["realized_pnl_usd"], 2)


class DbCase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        m.Base.metadata.create_all(self.engine)
        self.patches = [mock.patch.object(x, "engine", self.engine) for x in (m, ext, tr)]
        for p in self.patches:
            p.start()
        self.uid = {"id": "u1"}
        with Session(self.engine) as db:
            db.add(m.User(id="u1", email="a@b.c", trial_started_at=datetime.now(timezone.utc) - timedelta(days=2)))
            db.commit()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.engine.dispose()

    def make_premium(self):
        with Session(self.engine) as db:
            db.get(m.User, "u1").paid_until = datetime.now(timezone.utc) + timedelta(days=10)
            db.commit()


PAIR = {"tokenAddress": MINT, "symbol": "AAA", "priceUsd": 0.01, "liquidityUsd": 120000}


class PaperTests(DbCase):
    def fixtures(self, price=0.01, facts=GOOD):
        res = mp.MarketResult(mp.LIVE, "fixture", 1.0, [{**PAIR, "priceUsd": price}])
        return [mock.patch.object(tr, "_pair", lambda mint: ({**PAIR, "priceUsd": price}, res)), mock.patch.object(ext, "_facts_for", lambda mint, pair: facts)]

    def run_with(self, patches, fn):
        for p in patches:
            p.start()
        try:
            return fn()
        finally:
            for p in patches:
                p.stop()

    def test_requires_user_defined_limits_first(self):
        with self.assertRaises(HTTPException) as ctx:
            self.run_with(self.fixtures(), lambda: tr.paper_open({"mint": MINT, "amount_usd": 5}, self.uid))
        self.assertEqual(ctx.exception.status_code, 409)

    def test_open_close_roundtrip_and_summary(self):
        tr.auto_config(CFG, self.uid)
        out = self.run_with(self.fixtures(0.01), lambda: tr.paper_open({"mint": MINT, "amount_usd": 10}, self.uid))
        self.assertEqual(out["label"], "SIMULATED")
        closed = self.run_with(self.fixtures(0.02), lambda: tr.paper_close({"position_id": out["position_id"]}, self.uid))
        self.assertGreater(closed["pnl_usd"], 0)
        listing = tr.paper_positions(self.uid)
        self.assertEqual(listing["summary"]["closed_trades"], 1)
        self.assertEqual(listing["items"][0]["label"], "SIMULATED")
        with self.assertRaises(HTTPException):
            self.run_with(self.fixtures(0.02), lambda: tr.paper_close({"position_id": out["position_id"]}, self.uid))

    def test_duplicate_and_over_limit_and_unsafe_blocked(self):
        tr.auto_config(CFG, self.uid)
        self.run_with(self.fixtures(), lambda: tr.paper_open({"mint": MINT, "amount_usd": 10}, self.uid))
        with self.assertRaises(HTTPException) as ctx:
            self.run_with(self.fixtures(), lambda: tr.paper_open({"mint": MINT, "amount_usd": 10}, self.uid))
        self.assertIn("DUPLICATE_POSITION_OR_ORDER", ctx.exception.detail["reasons"])
        other = "Pth" + "2" * 40
        with self.assertRaises(HTTPException) as ctx:
            self.run_with(self.fixtures(), lambda: tr.paper_open({"mint": other, "amount_usd": 99}, self.uid))
        self.assertIn("EXCEEDS_MAX_TRADE", ctx.exception.detail["reasons"])
        with self.assertRaises(HTTPException) as ctx:
            self.run_with(self.fixtures(facts={**GOOD, "freeze_authority_active": True}), lambda: tr.paper_open({"mint": other, "amount_usd": 5}, self.uid))
        self.assertIn("SAFETY_CRITICAL", ctx.exception.detail["reasons"])

    def test_emergency_stop_blocks_paper_open_and_stop_loss_closes(self):
        tr.auto_config(CFG, self.uid)
        out = self.run_with(self.fixtures(0.01), lambda: tr.paper_open({"mint": MINT, "amount_usd": 10}, self.uid))
        res = self.run_with(self.fixtures(0.005), lambda: tr.paper_check_exits(self.uid))
        self.assertEqual(res["closed"][0]["reason"], "STOP_LOSS")
        self.assertLess(res["closed"][0]["pnl_usd"], 0)
        m.set_emergency_stop({"active": True}, self.uid)
        with self.assertRaises(HTTPException) as ctx:
            self.run_with(self.fixtures(), lambda: tr.paper_open({"mint": "Pth" + "3" * 40, "amount_usd": 5}, self.uid))
        self.assertIn("EMERGENCY_STOP_ACTIVE", ctx.exception.detail["reasons"])

    def test_user_cannot_close_another_users_position(self):
        tr.auto_config(CFG, self.uid)
        out = self.run_with(self.fixtures(), lambda: tr.paper_open({"mint": MINT, "amount_usd": 10}, self.uid))
        with self.assertRaises(HTTPException) as ctx:
            self.run_with(self.fixtures(), lambda: tr.paper_close({"position_id": out["position_id"]}, {"id": "u1"} | {"id": "other"}))
        self.assertIn(ctx.exception.status_code, (403, 404))


class AuthorizationTests(DbCase):
    WALLET = "Wbk" + "4" * 40

    def test_config_has_no_defaults_and_rejects_bad_values(self):
        self.assertIsNone(tr.auto_get(self.uid)["config"])
        for bad in ({"max_trade_usd": -1}, {"max_open_positions": "x"}, {"mode": "YOLO"}):
            with self.assertRaises(HTTPException):
                tr.auto_config(bad, self.uid)

    def test_activation_disabled_by_default_even_for_premium(self):
        self.make_premium()
        tr.auto_config(CFG, self.uid)
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as ctx:
                tr.auto_activate({"session_wallet": self.WALLET, "acknowledge_risk": True}, self.uid)
        self.assertEqual(ctx.exception.status_code, 503)

    def test_activation_requires_premium(self):
        with mock.patch.dict(os.environ, {"AUTO_TRADING_ENABLED": "true"}):
            with self.assertRaises(HTTPException) as ctx:
                tr.auto_activate({"session_wallet": self.WALLET, "acknowledge_risk": True}, self.uid)
        self.assertEqual(ctx.exception.status_code, 403)

    def test_lifecycle_with_flag_on(self):
        self.make_premium()
        env = {"AUTO_TRADING_ENABLED": "true"}
        with mock.patch.dict(os.environ, env):
            with self.assertRaises(HTTPException):  # limits not set
                tr.auto_activate({"session_wallet": self.WALLET, "acknowledge_risk": True}, self.uid)
            tr.auto_config(CFG, self.uid)
            with self.assertRaises(HTTPException):  # no acknowledgement
                tr.auto_activate({"session_wallet": self.WALLET}, self.uid)
            with self.assertRaises(HTTPException):  # looks like a secret, not a public key
                tr.auto_activate({"session_wallet": "not a key", "acknowledge_risk": True}, self.uid)
            self.assertEqual(tr.auto_activate({"session_wallet": self.WALLET, "acknowledge_risk": True}, self.uid)["status"], "ACTIVE")
            self.assertEqual(tr.auto_pause(self.uid)["status"], "PAUSED")
            with self.assertRaises(HTTPException):
                tr.auto_pause(self.uid)
            self.assertEqual(tr.auto_resume(self.uid)["status"], "ACTIVE")
            self.assertEqual(tr.auto_revoke(self.uid)["status"], "REVOKED")
        got = tr.auto_get(self.uid)
        self.assertEqual(got["status"], "REVOKED")
        self.assertIsNone(got["session_wallet"])

    def test_no_secret_columns_exist(self):
        cols = {c.name for c in tr.TradingAuthorization.__table__.columns}
        self.assertFalse({c for c in cols if any(w in c for w in ("private", "secret", "seed", "mnemonic"))})


if __name__ == "__main__":
    unittest.main()
