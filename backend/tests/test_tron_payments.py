import os
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest import mock

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.main as m
import app.ext_routes as ext
from app import tron, tron_routes

TX = "ab" * 32
TEST_RECEIVER = "TFfadk17pMvWTJzUrNpAR8b93JPve4HGzg"


def receipt(amount, when=None, to=TEST_RECEIVER, contract=tron.USDT_CONTRACT, result="SUCCESS", txid=TX):
    when = when or datetime.now(timezone.utc) + timedelta(seconds=5)
    return {"id": txid, "blockTimeStamp": int(when.timestamp() * 1000), "receipt": {"result": result},
            "log": [{"address": tron.address_to_hex(contract),
                     "topics": [tron.TRANSFER_TOPIC, "0" * 64, "0" * 24 + tron.address_to_hex(to)],
                     "data": format(int(Decimal(amount) * 1_000_000), "064x")}]}


class TronPaymentTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        m.Base.metadata.create_all(self.engine)
        for patch in (mock.patch.object(m, "engine", self.engine), mock.patch.object(ext, "engine", self.engine),
                      mock.patch.object(ext, "notify_user"),
                      mock.patch.dict(os.environ, {"TRON_PAYMENT_ADDRESS": TEST_RECEIVER, "USDT_PLAN_PRICE": "20", "USDT_PLAN_DAYS": "30"})):
            patch.start()
            self.addCleanup(patch.stop)
        with Session(self.engine) as db:
            old = datetime.now(timezone.utc) - timedelta(days=5)
            db.add_all([m.User(id=u, email=u + "@x.test", trial_started_at=old) for u in ("a", "b")])
            db.commit()

    def submit(self, user, invoice, info):
        with mock.patch.object(tron, "fetch_transaction", return_value=info):
            return tron_routes.submit({"reference": invoice["reference"], "tx_hash": TX}, {"id": user})

    def paid(self, user):
        with Session(self.engine) as db:
            return db.get(m.User, user).paid_until is not None

    def test_exact_confirmed_transfer_activates_once(self):
        invoice = tron_routes.invoice({"id": "a"})
        self.assertEqual(self.submit("a", invoice, receipt(invoice["amount"]))["status"], "PAID")
        self.assertTrue(self.paid("a"))
        self.assertTrue(self.submit("a", invoice, receipt(invoice["amount"]))["already_processed"])

    def test_open_invoice_is_reused_and_amounts_are_unique(self):
        first, again, other = (tron_routes.invoice({"id": u}) for u in ("a", "a", "b"))
        self.assertEqual(first["reference"], again["reference"])
        self.assertNotEqual(first["amount"], other["amount"])

    def test_another_buyer_cannot_claim_the_same_transfer(self):
        mine = tron_routes.invoice({"id": "a"})
        theirs = tron_routes.invoice({"id": "b"})
        info = receipt(mine["amount"])
        self.assertEqual(self.submit("b", theirs, info)["status"], "WRONG_AMOUNT")
        self.submit("a", mine, info)
        with self.assertRaises(HTTPException) as raised:
            self.submit("b", theirs, info)
        self.assertEqual(raised.exception.status_code, 409)
        self.assertFalse(self.paid("b"))

    def test_invalid_transfers_never_activate(self):
        invoice = tron_routes.invoice({"id": "a"})
        amount = invoice["amount"]
        cases = {
            "PENDING": {},
            "FAILED": receipt(amount, result="REVERT"),
            "WRONG_AMOUNT": receipt("1"),
            "OUTSIDE_WINDOW": receipt(amount, when=datetime.now(timezone.utc) - timedelta(hours=2)),
        }
        for status, info in cases.items():
            self.assertEqual(self.submit("a", invoice, info)["status"], status)
        other = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
        for info in (receipt(amount, to=other), receipt(amount, contract=TEST_RECEIVER)):
            self.assertEqual(self.submit("a", invoice, info)["status"], "WRONG_DESTINATION")
        self.assertFalse(self.paid("a"))

    def test_closed_without_an_explicit_wallet_or_price_or_with_a_bad_address(self):
        with mock.patch.dict(os.environ, {"TRON_PAYMENT_ADDRESS": ""}):
            self.assertIsNone(tron.config())
        with mock.patch.dict(os.environ, {"USDT_PLAN_PRICE": ""}):
            self.assertIsNone(tron.config())
        with mock.patch.dict(os.environ, {"TRON_PAYMENT_ADDRESS": TEST_RECEIVER[:-1] + "h"}):
            self.assertIsNone(tron.config())

    def test_billing_history_labels_tron_invoice_currency_and_network(self):
        invoice = tron_routes.invoice({"id": "a"})
        history = ext.billing_history({"id": "a"})
        self.assertEqual(history["items"][0]["reference"], invoice["reference"])
        self.assertEqual(history["items"][0]["currency"], "USDT")
        self.assertEqual(history["items"][0]["network"], "TRON (TRC-20)")

    def test_tron_plan_stays_closed_without_owner_wallet_configuration(self):
        with mock.patch.dict(os.environ, {"TRON_PAYMENT_ADDRESS": ""}):
            self.assertFalse(tron_routes.plan({"id": "a"})["configured"])

    def test_trial_lasts_48_hours(self):
        now = datetime.now(timezone.utc)
        for hours, active in ((47, True), (49, False)):
            user = m.User(id="t", trial_started_at=now - timedelta(hours=hours), trial_disabled=False)
            self.assertEqual(m.entitlement(user)["trial_active"], active)
