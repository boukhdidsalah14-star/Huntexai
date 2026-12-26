import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.main as m
from app import alerts

USER, OTHER = "alert-user", "alert-other"


class AlertTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        m.Base.metadata.create_all(engine)
        patcher = mock.patch.object(m, "engine", engine)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.sent = []
        notify = mock.patch.object(alerts, "notify_user", side_effect=lambda *a, **k: self.sent.append(a))
        notify.start()
        self.addCleanup(notify.stop)
        self.liquidity = mock.patch.object(alerts, "_liquidity", return_value=None)
        self.pool = self.liquidity.start()
        self.addCleanup(self.liquidity.stop)
        with Session(engine) as db:
            db.add(m.User(id=USER, email="a@example.test", paid_until=datetime.now(timezone.utc) + timedelta(days=5)))
            db.add(m.User(id=OTHER, email="b@example.test", paid_until=datetime.now(timezone.utc) + timedelta(days=5)))
            db.add(m.TradeRecord(id=1, user_id=USER, symbol="AAA", chain_id="bsc", token_address="0xabc",
                                 side="BUY", status="OPEN", entry_price=1.0, quantity=1))
            db.commit()

    def run_at(self, price):
        with mock.patch.object(alerts, "_price", return_value=price):
            return [t["kind"] for t in alerts.check_user(USER)]

    def me(self, user=USER):
        return {"id": user}

    def test_no_settings_means_no_alerts(self):
        self.assertEqual(self.run_at(0.1), [])

    def test_account_levels_fire_once_and_rearm_after_change(self):
        alerts.put_alert_settings({"stop_loss_pct": 10, "take_profit_pct": 50}, self.me())
        self.assertEqual(self.run_at(0.85), ["STOP_LOSS"])
        self.assertEqual(self.run_at(0.80), [])
        alerts.put_alert_settings({"stop_loss_pct": 15}, self.me())
        self.assertEqual(self.run_at(0.80), ["STOP_LOSS"])

    def test_position_target_overrides_account_level(self):
        alerts.put_alert_settings({"take_profit_pct": 50}, self.me())
        alerts.put_position_target(1, {"take_profit_pct": 10}, self.me())
        self.assertEqual(self.run_at(1.2), ["TAKE_PROFIT"])

    def test_pnl_step_sends_once_per_level_and_direction(self):
        alerts.put_alert_settings({"pnl_step_pct": 10}, self.me())
        self.assertEqual(self.run_at(1.05), [])
        self.assertEqual(self.run_at(1.12), ["PNL_UPDATE"])
        self.assertEqual(self.run_at(1.15), [])
        self.assertEqual(self.run_at(1.25), ["PNL_UPDATE"])
        self.assertEqual(self.run_at(0.88), ["PNL_UPDATE"])
        self.assertEqual(self.sent[-1][1], "portfolio_pnl")

    def test_unverified_price_never_alerts(self):
        alerts.put_alert_settings({"stop_loss_pct": 1, "pnl_step_pct": 1}, self.me())
        self.assertEqual(self.run_at(0.0), [])
        with mock.patch.object(alerts, "_price", side_effect=OSError("down")):
            self.assertEqual(alerts.check_user(USER), [])

    def liquidity_at(self, usd):
        self.pool.return_value = usd
        return [w["drop_percent"] for w in alerts.check_liquidity(USER)]

    def test_liquidity_withdrawal_warns_once_per_fall(self):
        self.assertEqual(self.liquidity_at(100_000), [])   # first reading is only the baseline
        self.assertEqual(self.liquidity_at(70_000), [])    # 30% is under the threshold
        self.assertEqual(self.liquidity_at(55_000), [45.0])
        self.assertEqual(self.sent[-1][1], "rug_warnings")
        self.assertEqual(self.liquidity_at(55_000), [])
        self.assertEqual(self.liquidity_at(0), [100.0])
        self.assertEqual(self.liquidity_at(0), [])

    def test_unverified_liquidity_never_warns(self):
        self.liquidity_at(100_000)
        self.assertEqual(self.liquidity_at(None), [])
        self.pool.side_effect = OSError("down")
        self.assertEqual(alerts.check_liquidity(USER), [])

    def test_liquidity_reading_sums_only_pools_of_this_token(self):
        self.liquidity.stop()
        pairs = [{"baseToken": {"address": "0xABC"}, "liquidity": {"usd": 10}},
                 {"baseToken": {"address": "0xabc"}, "liquidity": {"usd": 5}},
                 {"baseToken": {"address": "0xdef"}, "liquidity": {"usd": 99}}]
        with mock.patch.object(m, "_json_request", return_value=pairs):
            self.assertEqual(alerts._liquidity("bsc", "0xabc"), 15)
        with mock.patch.object(m, "_json_request", return_value=[]):
            self.assertIsNone(alerts._liquidity("bsc", "0xabc"))
        self.liquidity.start()

    def test_followed_wallet_notifies_only_about_new_activity(self):
        address = "So11111111111111111111111111111111111111112"
        with mock.patch.object(alerts, "_signatures", return_value=["b", "a"]):
            self.assertEqual(alerts.add_wallet_alert({"address": address}, self.me())["addresses"], [address])
            self.assertEqual(alerts.check_wallets(), 0)
        with mock.patch.object(alerts, "_signatures", return_value=["d", "c", "b", "a"]):
            self.assertEqual(alerts.check_wallets(), 1)
            self.assertEqual(alerts.check_wallets(), 0)
        self.assertEqual(self.sent[-1][1], "wallet_activity")
        self.assertIn(": 2 new", self.sent[-1][3])
        with mock.patch.object(alerts, "_signatures", side_effect=OSError("down")):
            self.assertEqual(alerts.check_wallets(), 0)
        self.assertEqual(alerts.list_wallet_alerts(self.me(OTHER))["addresses"], [])
        self.assertEqual(alerts.remove_wallet_alert(address, self.me())["addresses"], [])
        with self.assertRaises(HTTPException):
            alerts.add_wallet_alert({"address": "nope"}, self.me())

    def test_validation_and_ownership(self):
        for bad in ("abc", -1, 0, float("nan"), True, 101):
            with self.assertRaises(HTTPException):
                alerts.put_alert_settings({"stop_loss_pct": bad}, self.me())
        with self.assertRaises(HTTPException) as caught:
            alerts.put_position_target(1, {"stop_loss_pct": 5}, self.me(OTHER))
        self.assertEqual(caught.exception.status_code, 404)

    def test_scheduler_requires_secret(self):
        with mock.patch.dict("os.environ", {"CRON_SECRET": ""}):
            with self.assertRaises(HTTPException) as caught:
                alerts.run_all(None)
            self.assertEqual(caught.exception.status_code, 503)
        with mock.patch.dict("os.environ", {"CRON_SECRET": "x" * 32}):
            with self.assertRaises(HTTPException) as caught:
                alerts.run_all("wrong")
            self.assertEqual(caught.exception.status_code, 401)
            self.assertEqual(alerts.run_all("x" * 32)["users"], 1)


if __name__ == "__main__":
    unittest.main()
