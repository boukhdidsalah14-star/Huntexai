import os
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest import mock

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.main as m  # must be imported before app.ext_routes (ext_routes depends on main)
import app.ext_routes as ext
from app import payments

MERCHANT, MINT, REF = "Merch" + "1" * 38, payments.USDC_MINT_MAINNET, "Ref" + "2" * 40


def tx(amount_pre="0", amount_post="30", err=None, keys=(REF,), owner=MERCHANT, mint=MINT):
    def bal(v):
        return [{"owner": owner, "mint": mint, "uiTokenAmount": {"uiAmountString": v}}]
    return {"meta": {"err": err, "preTokenBalances": bal(amount_pre), "postTokenBalances": bal(amount_post)},
            "transaction": {"message": {"accountKeys": [{"pubkey": k} for k in keys]}}}


class VerifyPaymentTests(unittest.TestCase):
    def test_accepts_exact_and_overpayment(self):
        self.assertTrue(payments.verify_payment(tx(), MERCHANT, MINT, "30", REF)[0])
        self.assertTrue(payments.verify_payment(tx(amount_post="45"), MERCHANT, MINT, "30", REF)[0])

    def test_rejects_underpayment_failed_tx_missing_reference_wrong_mint_and_missing_tx(self):
        self.assertFalse(payments.verify_payment(tx(amount_post="29.99"), MERCHANT, MINT, "30", REF)[0])
        self.assertFalse(payments.verify_payment(tx(err={"InstructionError": 1}), MERCHANT, MINT, "30", REF)[0])
        self.assertFalse(payments.verify_payment(tx(keys=("other",)), MERCHANT, MINT, "30", REF)[0])
        self.assertFalse(payments.verify_payment(tx(mint="OtherMint"), MERCHANT, MINT, "30", REF)[0])
        self.assertFalse(payments.verify_payment(None, MERCHANT, MINT, "30", REF)[0])

    def test_only_the_balance_increase_counts(self):
        self.assertFalse(payments.verify_payment(tx(amount_pre="100", amount_post="110"), MERCHANT, MINT, "30", REF)[0])

    def test_references_are_unique_base58(self):
        refs = {payments.new_reference() for _ in range(50)}
        self.assertEqual(len(refs), 50)
        self.assertTrue(all(set(r) <= set(payments.B58) and 32 <= len(r) <= 44 for r in refs))

    def test_unconfigured_payments_fail_closed(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(payments.config())
        with mock.patch.dict(os.environ, {"PAYMENT_WALLET_ADDRESS": MERCHANT, "PLAN_PRICE_USDC": "-1"}, clear=True):
            self.assertIsNone(payments.config())


class DbCase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        m.Base.metadata.create_all(self.engine)
        self._patches = [mock.patch.object(m, "engine", self.engine), mock.patch.object(ext, "engine", self.engine)]
        for p in self._patches:
            p.start()
        self.uid = {"id": "u1"}

    def tearDown(self):
        for p in self._patches:
            p.stop()
        self.engine.dispose()

    def make_user(self, trial_days_ago=0, paid_days=None):
        with Session(self.engine) as db:
            db.add(m.User(id="u1", email="a@b.c", trial_started_at=datetime.now(timezone.utc) - timedelta(days=trial_days_ago),
                          paid_until=datetime.now(timezone.utc) + timedelta(days=paid_days) if paid_days else None))
            db.commit()


class BillingFlowTests(DbCase):
    ENV = {"PAYMENT_WALLET_ADDRESS": MERCHANT, "PLAN_PRICE_USDC": "30", "PLAN_DAYS": "30"}

    def test_full_verified_payment_activates_premium_once(self):
        self.make_user(trial_days_ago=20)
        with mock.patch.dict(os.environ, self.ENV):
            inv = ext.billing_invoice(self.uid)
            def rpc(method, params):
                if method == "getSignaturesForAddress":
                    return [{"signature": "SigA", "err": None}]
                return tx(keys=(inv["reference"],))
            with mock.patch.object(ext, "_solana_rpc", rpc):
                first = ext.billing_verify({"reference": inv["reference"]}, self.uid)
                second = ext.billing_verify({"reference": inv["reference"]}, self.uid)
        self.assertEqual(first["status"], "PAID")
        self.assertTrue(second["already_processed"])
        with Session(self.engine) as db:
            user = db.get(m.User, "u1")
            self.assertTrue(m.entitlement(user)["premium_access"])
            paid_until = user.paid_until if user.paid_until.tzinfo else user.paid_until.replace(tzinfo=timezone.utc)
            self.assertLess(abs((paid_until - (datetime.now(timezone.utc) + timedelta(days=30))).total_seconds()), 60)

    def test_same_transaction_cannot_pay_two_invoices(self):
        self.make_user()
        with mock.patch.dict(os.environ, self.ENV):
            a, b = ext.billing_invoice(self.uid), ext.billing_invoice(self.uid)
            def rpc(method, params):
                if method == "getSignaturesForAddress":
                    return [{"signature": "SigShared", "err": None}]
                return tx(keys=(a["reference"], b["reference"]))
            with mock.patch.object(ext, "_solana_rpc", rpc):
                self.assertEqual(ext.billing_verify({"reference": a["reference"]}, self.uid)["status"], "PAID")
                self.assertEqual(ext.billing_verify({"reference": b["reference"]}, self.uid)["status"], "PENDING")

    def test_unpaid_or_underpaid_stays_pending_and_never_grants_premium(self):
        self.make_user(trial_days_ago=20)
        with mock.patch.dict(os.environ, self.ENV):
            inv = ext.billing_invoice(self.uid)
            rpc = lambda method, params: [{"signature": "S", "err": None}] if method == "getSignaturesForAddress" else tx(amount_post="5", keys=(inv["reference"],))
            with mock.patch.object(ext, "_solana_rpc", rpc):
                self.assertEqual(ext.billing_verify({"reference": inv["reference"]}, self.uid)["status"], "PENDING")
        with Session(self.engine) as db:
            self.assertFalse(m.entitlement(db.get(m.User, "u1"))["premium_access"])

    def test_cannot_verify_another_users_invoice(self):
        self.make_user()
        with mock.patch.dict(os.environ, self.ENV):
            inv = ext.billing_invoice(self.uid)
            with self.assertRaises(HTTPException) as ctx:
                ext.billing_verify({"reference": inv["reference"]}, {"id": "attacker"})
        self.assertEqual(ctx.exception.status_code, 404)

    def test_invoice_requires_configuration(self):
        self.make_user()
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as ctx:
                ext.billing_invoice(self.uid)
        self.assertEqual(ctx.exception.status_code, 503)


class EntitlementGateTests(DbCase):
    def test_expired_trial_is_blocked_active_trial_allowed_premium_gate_strict(self):
        self.make_user(trial_days_ago=11)
        with self.assertRaises(HTTPException) as ctx:
            ext._require_standard("u1")
        self.assertEqual(ctx.exception.status_code, 403)

    def test_trial_user_has_standard_but_not_premium(self):
        self.make_user(trial_days_ago=1)
        ext._require_standard("u1")
        with self.assertRaises(HTTPException):
            ext._require_premium("u1")

    def test_paid_user_has_premium(self):
        self.make_user(trial_days_ago=30, paid_days=5)
        ext._require_premium("u1")

    def test_market_and_launch_routes_enforce_trial(self):
        self.make_user(trial_days_ago=11)
        with self.assertRaises(HTTPException) as ctx:
            ext.market_category("gainers", 10, self.uid)
        self.assertEqual(ctx.exception.status_code, 403)
        with self.assertRaises(HTTPException) as ctx:
            ext.launch_evaluate("A" * 40, "CONFIRMED_OPPORTUNITY", self.uid)
        self.assertEqual(ctx.exception.status_code, 403)


class MarketRouteTests(DbCase):
    def test_unavailable_when_multichain_market_providers_fail_and_no_cache(self):
        self.make_user()
        unavailable = {"dataState": "UNAVAILABLE", "tokens": [], "scannedAt": None,
                       "sourceErrors": {"dexscreener": "down", "geckoterminal": "down"}}
        with mock.patch("app.crawler.scan", return_value=unavailable):
            out = ext.market_category("gainers", 10, self.uid)
        self.assertEqual(out["state"], "UNAVAILABLE")
        self.assertEqual(out["items"], [])
        self.assertEqual(out["supportedChains"], ["ethereum", "solana", "bsc"])

    def test_unknown_category_404(self):
        self.make_user()
        with self.assertRaises(HTTPException) as ctx:
            ext.market_category("moonshots", 10, self.uid)
        self.assertEqual(ctx.exception.status_code, 404)


class PushAndPrefsTests(DbCase):
    TOKEN = "ExponentPushToken[abcdefghijklmnop123456]"

    def test_push_register_validates_token_and_filters_categories(self):
        with self.assertRaises(HTTPException):
            ext.push_register({"token": "not-a-token"}, self.uid)
        ext.push_register({"token": self.TOKEN, "platform": "android", "prefs": {"signals": True, "bogus": True, "stop_loss": False}}, self.uid)
        with Session(self.engine) as db:
            row = db.query(ext.PushToken).one()
            self.assertEqual(row.prefs_json, '{"signals": true, "stop_loss": false}')
        ext.push_register({"token": self.TOKEN, "platform": "android"}, {"id": "u2"})  # token moves to latest account
        with Session(self.engine) as db:
            self.assertEqual(db.query(ext.PushToken).one().user_id, "u2")

    def test_remote_push_dispatch_uses_account_tokens_and_category_preferences(self):
        with Session(self.engine) as db:
            db.add(ext.PushToken(user_id="u1", token=self.TOKEN, platform="android", prefs_json='{"signals": false, "trade_execution": true}'))
            db.commit()
        with mock.patch("app.push.send", return_value={"attempted": 1, "accepted": 1, "errors": [], "invalid_tokens": []}) as sender:
            result = ext.notify_user("u1", "trade_execution", "Trade confirmed", "BUY TOKEN")
        self.assertEqual(result["accepted"], 1)
        sender.assert_called_once_with([(self.TOKEN, {"signals": False, "trade_execution": True})],
                                        "trade_execution", "Trade confirmed", "BUY TOKEN", {})
        with mock.patch("app.push.send") as sender:
            rejected = ext.notify_user("u1", "unknown", "Title", "Body")
        self.assertEqual(rejected["attempted"], 0)
        sender.assert_not_called()

    def test_prefs_roundtrip_and_delete(self):
        ext.put_prefs({"preferences": {"identity": "HUNTX_NEURAL", "language": "fr", "watchlist": ["BONK"]}}, self.uid)
        self.assertEqual(ext.get_prefs(self.uid)["preferences"]["language"], "fr")
        ext.delete_prefs(self.uid)
        self.assertEqual(ext.get_prefs(self.uid)["preferences"], {})

    def test_prefs_reject_secrets_and_invalid_values(self):
        for bad in ({"note": "my seed phrase is ..."}, {"privateKey": "abc"}, {"identity": "SKYNET"}, {"language": "xx"}):
            with self.assertRaises(HTTPException):
                ext.put_prefs({"preferences": bad}, self.uid)


if __name__ == "__main__":
    unittest.main()
