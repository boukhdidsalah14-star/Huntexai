"""Subscriptions (renew, cancel, refund, webhook), position alerts and the web search mode."""
import os
import unittest
from datetime import datetime, timezone, timedelta
from unittest import mock

from fastapi import HTTPException
from sqlalchemy.orm import Session

import app.main as m
import app.ext_routes as ext
import app.alerts as alerts
import app.billing_routes as billing
import app.trading_routes as tr
import app.web_search as web
from app import assistant
from tests.test_billing_push_prefs import MERCHANT, MINT, DbCase

PAYER, SIG, REFUND = "Payer" + "3" * 36, "5" * 88, "7" * 88
SECRET = "w" * 24
ENV = {"PAYMENT_WALLET_ADDRESS": MERCHANT, "PLAN_PRICE_USDC": "30", "PLAN_DAYS": "30",
       "HUNTX_OWNER_USER_IDS": "owner", "PAYMENT_WEBHOOK_SECRET": SECRET}


def transfer(reference, sender, receiver, amount="30"):
    def row(owner, value):
        return {"owner": owner, "mint": MINT, "uiTokenAmount": {"uiAmountString": str(value)}}
    return {"blockTime": int(datetime.now(timezone.utc).timestamp()),
            "meta": {"err": None, "preTokenBalances": [row(sender, 100), row(receiver, 0)],
                     "postTokenBalances": [row(sender, 100 - int(amount)), row(receiver, amount)]},
            "transaction": {"message": {"accountKeys": [{"pubkey": reference}]}}}


class LifecycleTests(DbCase):
    def setUp(self):
        super().setUp()
        self.chain = {}
        self.extra = [mock.patch.dict(os.environ, ENV), mock.patch.object(m, "_solana_rpc", lambda method, p: self.chain.get(p[0]))]
        for p in self.extra:
            p.start()
        self.make_user(trial_days_ago=20)

    def tearDown(self):
        for p in reversed(self.extra):
            p.stop()
        super().tearDown()

    def pay(self, signature=SIG):
        invoice = ext.billing_invoice(self.uid)
        self.chain[signature] = transfer(invoice["reference"], PAYER, MERCHANT)
        out = billing.payment_webhook([{"signature": signature}], SECRET)
        return invoice["reference"], out

    def days(self):
        return billing.subscription(self.uid)["days_left"]

    def test_webhook_is_authenticated_verified_and_idempotent(self):
        with self.assertRaises(HTTPException):
            billing.payment_webhook([{"signature": SIG}], "wrong")
        with self.assertRaises(HTTPException) as ctx:  # unverifiable claim: retry later, activate nothing
            billing.payment_webhook([{"signature": SIG}], SECRET)
        self.assertEqual(ctx.exception.status_code, 503)
        self.assertEqual(self.days(), 0)
        _, out = self.pay()
        self.assertEqual(out["activated"], 1)
        self.assertEqual(billing.payment_webhook([{"signature": SIG}], SECRET)["activated"], 0)
        self.assertAlmostEqual(self.days(), 30, delta=0.1)

    def test_renewal_extends_and_cancel_keeps_paid_access(self):
        self.pay()
        billing.cancel(self.uid)
        state = billing.subscription(self.uid)
        self.assertTrue(state["active"] and state["cancelled"] and not state["auto_renew"])
        self.pay("6" * 88)
        state = billing.subscription(self.uid)
        self.assertFalse(state["cancelled"])
        self.assertAlmostEqual(state["days_left"], 60, delta=0.1)

    def test_refund_needs_the_owner_and_a_real_return_transfer(self):
        reference, _ = self.pay()
        self.assertEqual(billing.refund_request({"reference": reference}, self.uid)["status"], "REQUESTED")
        body = {"reference": reference, "tx_signature": REFUND}
        with self.assertRaises(HTTPException):
            billing.complete_refund(body, self.uid)
        self.assertEqual(billing.refunds({"id": "owner"})["items"][0]["send_to"], PAYER)
        self.chain[REFUND] = transfer("x", MERCHANT, PAYER, "29")
        with self.assertRaises(HTTPException):
            billing.complete_refund(body, {"id": "owner"})
        self.chain[REFUND] = transfer("x", MERCHANT, PAYER)
        self.assertEqual(billing.complete_refund(body, {"id": "owner"})["status"], "REFUNDED")
        self.assertAlmostEqual(self.days(), 0, delta=0.1)
        self.assertEqual(ext.billing_verify({"reference": reference}, self.uid)["status"], "REFUNDED")
        with self.assertRaises(HTTPException):
            billing.complete_refund(body, {"id": "owner"})

    def test_trial_signal_push_is_sent_once_per_local_slot(self):
        with Session(self.engine) as db:
            db.get(m.User, "u1").trial_started_at = datetime.now(timezone.utc)
            db.commit()
        signal = {"id": "solana:Mint111", "chainId": "solana", "tokenAddress": "Mint111",
                  "symbol": "HUNT", "setup": "LONG_SETUP", "timeframe": "1h"}
        with mock.patch.object(m, "_trial_background_due_slots", return_value=["10:00"]), \
             mock.patch.object(m, "_trial_due_slots", return_value=["10:00"]), \
             mock.patch("app.crawler.live_technical_signals", return_value={"signals": [signal]}), \
             mock.patch.object(m, "_high_priority_trial_signals", return_value=[signal]), \
             mock.patch.object(ext, "notify_user", return_value={"attempted": 1, "accepted": 1, "errors": [], "invalid_tokens": []}) as push:
            first = m.my_trial_recommendations("UTC", self.uid)
            second = m.my_trial_recommendations("UTC", self.uid)
        self.assertEqual(first["recommendations"][0]["notification"]["accepted"], 1)
        self.assertFalse(first["recommendations"][0]["already_delivered"])
        self.assertTrue(second["recommendations"][0]["already_delivered"])
        self.assertEqual(second["recommendations"][0]["notification"]["accepted"], 1)
        self.assertEqual(push.call_count, 1)

    def test_cron_delivers_trial_signal_push_without_app_polling(self):
        with Session(self.engine) as db:
            db.get(m.User, "u1").trial_started_at = datetime.now(timezone.utc)
            db.add(m.TrialSignalPreference(user_id="u1", timezone_name="UTC"))
            db.commit()
        signal = {"id": "solana:Mint222", "chainId": "solana", "tokenAddress": "Mint222",
                  "symbol": "CRON", "setup": "LONG_SETUP", "timeframe": "1h"}
        with mock.patch.dict(os.environ, {"CRON_SECRET": SECRET}), \
             mock.patch.object(m, "_trial_background_due_slots", return_value=["10:00"]), \
             mock.patch("app.crawler.live_technical_signals", return_value={"signals": [signal]}), \
             mock.patch.object(m, "_high_priority_trial_signals", return_value=[signal]), \
             mock.patch.object(ext, "notify_user", return_value={"attempted": 1, "accepted": 1, "errors": [], "invalid_tokens": []}) as push:
            result = m.run_trial_signal_scheduler(SECRET)
        self.assertEqual(result["signals_sent"], 1)
        self.assertEqual(push.call_count, 1)

    def test_cron_sends_premium_signal_pushes_without_app_polling(self):
        with Session(self.engine) as db:
            user=db.get(m.User, "u1")
            user.trial_started_at = datetime.now(timezone.utc) - timedelta(days=20)
            user.paid_until = datetime.now(timezone.utc) + timedelta(days=5)
            db.commit()
        signal = {"id": "solana:Mint333", "chainId": "solana", "tokenAddress": "Mint333",
                  "symbol": "PREM", "setup": "LONG_SETUP", "timeframe": "1h",
                  "priceUsd": 0.001, "liquidityUsd": 100000, "volume24h": 200000}
        with mock.patch.dict(os.environ, {"CRON_SECRET": SECRET}), \
             mock.patch("app.crawler.live_technical_signals", return_value={"signals": [signal], "scannedAt": "2026-12-24T10:00:00+00:00"}), \
             mock.patch.object(ext, "notify_user", return_value={"attempted": 1, "accepted": 1, "errors": [], "invalid_tokens": []}) as push:
            result = m.run_trial_signal_scheduler(SECRET)
        self.assertEqual(result["premium_users_checked"], 1)
        self.assertEqual(result["premium_signals_saved"], 1)
        self.assertEqual(result["premium_push_accepted"], 1)
        self.assertEqual(push.call_count, 1)

    def test_stop_loss_alert_fires_once_and_never_trades(self):
        with Session(self.engine) as db:
            db.add(tr.TradingAuthorization(user_id="u1", stop_loss_pct=10.0))
            db.add(m.TradeRecord(user_id="u1", symbol="T", chain_id="solana", token_address="t", side="BUY", status="OPEN", entry_price=1.0, quantity=1))
            db.commit()
        with mock.patch.object(alerts, "_price", lambda c, t: 0.8), mock.patch.object(alerts, "notify_user") as push:
            self.assertEqual(alerts.check_user("u1")[0]["kind"], "STOP_LOSS")
            self.assertEqual(alerts.check_user("u1"), [])
        self.assertEqual(push.call_count, 1)
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeRecord).one().status, "OPEN")
        with self.assertRaises(HTTPException):
            alerts.run_all("guess")


class WebSearchTests(unittest.TestCase):
    def test_keyless_search_is_labelled_limited_and_drops_unsafe_links(self):
        def wiki(q):
            return [web._row("A <b>B</b>", "https://e.test/a", "x", "Wikipedia"), web._row("bad", "javascript:1", "x", "Wikipedia")]

        def down(q):
            raise TimeoutError()
        with mock.patch.object(web, "_providers", lambda: ([wiki, down], "LIMITED_KEYLESS")):
            out = web.web_search("sol", 20)
        self.assertEqual([r["title"] for r in out["results"]], ["A B"])
        self.assertIn("Limited", out["notice"])
        self.assertIn("down", out["sourceErrors"])

    def test_assistant_routes_web_and_evm_wallet_requests(self):
        self.assertEqual(assistant.parse_intent("search the web for should I buy SOL")["intent"], "web_search")
        self.assertEqual(assistant.parse_intent("buy SOL now")["intent"], "refuse_trade")
        self.assertEqual(assistant.parse_intent("check bsc wallet 0x" + "a" * 40)["chain"], "bsc")


if __name__ == "__main__":
    unittest.main()
