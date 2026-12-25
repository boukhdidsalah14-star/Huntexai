"""Delegated signing and the unattended worker. The provider and chain are replaced by test doubles."""
import base64
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import HTTPException
from sqlalchemy.orm import Session
from solders.transaction import VersionedTransaction

import app.main as m
import app.ext_routes as ext
import app.trading_routes as tr
from app import auto_worker as worker
from app import turnkey
from test_trade_fee_recording import FlowCase, ME, MINT

ORG = "11111111-2222-3333-4444-555555555555"
KEY = ec.generate_private_key(ec.SECP256R1())
ENV = {"AUTO_TRADING_ENABLED": "true", "AUTO_TRADING_ALLOWED_USER_IDS": "fee-user",
       "TURNKEY_API_PRIVATE_KEY": format(KEY.private_numbers().private_value, "064x"),
       "TURNKEY_API_PUBLIC_KEY": KEY.public_key().public_bytes(Encoding.X962, PublicFormat.CompressedPoint).hex()}
LIMITS = {"max_trade_usd": 100, "daily_spend_limit_usd": 150, "max_open_positions": 2, "max_slippage_bps": 500,
          "min_liquidity_usd": 1000, "stop_loss_pct": 10, "take_profit_pct": 20}


class SignerTests(unittest.TestCase):
    def test_stamp_verifies_against_the_exact_body(self):
        with mock.patch.dict(os.environ, ENV):
            value = turnkey.stamp(b'{"a":1}')
        data = json.loads(base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)))
        self.assertEqual(data["scheme"], "SIGNATURE_SCHEME_TK_API_P256")
        KEY.public_key().verify(bytes.fromhex(data["signature"]), b'{"a":1}', ec.ECDSA(hashes.SHA256()))

    def test_anything_but_a_completed_activity_fails(self):
        with mock.patch.dict(os.environ, ENV):
            with self.assertRaises(turnkey.SignerError):
                turnkey.sign_solana_transaction(ORG, "w", "AAAA", post=lambda *a: {"activity": {"status": "ACTIVITY_STATUS_CONSENSUS_NEEDED"}})

    def test_mismatched_keys_are_refused(self):
        with mock.patch.dict(os.environ, {**ENV, "TURNKEY_API_PUBLIC_KEY": "02" + "0" * 64}):
            with self.assertRaises(turnkey.SignerError):
                turnkey.stamp(b"x")


class WorkerTests(FlowCase):
    def setUp(self):
        super().setUp()
        self.price = 50.0  # matches the fake fill: $100 buys 2 tokens
        self.base = MINT
        self.facts = {"mint_authority_active": False, "freeze_authority_active": False, "top10_holder_percent": 20.0,
                      "liquidity_usd": 50000}
        self.signatures = 0
        extra = [mock.patch.object(tr, "engine", self.engine), mock.patch.dict(os.environ, ENV),
                 mock.patch.object(m, "_dex_pair", lambda mint: {"priceUsd": self.price, "liquidity": {"usd": 50000},
                                                                 "baseToken": {"address": self.base}}),
                 mock.patch.object(ext, "_facts_for", lambda mint, pair: self.facts),
                 mock.patch.object(turnkey, "sign_solana_transaction", self.turnkey_sign)]
        for patch in extra:
            patch.start()
            self.patches.append(patch)
        worker.beat()
        tr.auto_config(LIMITS, ME)
        tr.auto_link_wallet({"organization_id": ORG, "wallet_address": self.address}, ME)
        tr.auto_activate({"session_wallet": self.address, "acknowledge_risk": True}, ME)
        with Session(self.engine) as db:
            db.add(m.SignalHistory(user_id="fee-user", signal_id="sig-1", symbol="T", chain_id="solana", token_address=MINT,
                                   setup="LONG_SETUP", timeframe="1h"))
            db.commit()

    def turnkey_sign(self, organization, wallet, unsigned_b64):
        self.signatures += 1
        message = VersionedTransaction.from_bytes(base64.b64decode(unsigned_b64)).message
        signed = base64.b64encode(bytes(VersionedTransaction(message, [self.wallet]))).decode()
        self.onchain = self.chain_tx(signed, "BUY")
        return signed

    def jobs(self):
        with Session(self.engine) as db:
            return [(j.side, j.status) for j in db.query(tr.AutoJob).order_by(tr.AutoJob.id).all()]

    def plan(self):
        worker.enqueue_entries("fee-user")
        with Session(self.engine) as db:
            return [j.id for j in db.query(tr.AutoJob).filter_by(status="QUEUED").all()]

    def test_full_cycle_records_one_confirmed_buy_with_its_fee(self):
        worker.run_once()
        worker.run_once()
        self.assertEqual((self.jobs(), self.signatures, self.counts()), ([("BUY", "DONE")], 1, (1, 1)))

    def test_stop_loss_queues_one_exit_for_the_linked_wallet(self):
        worker.run_once()
        self.price = 0.000001
        worker.enqueue_exits("fee-user")
        worker.enqueue_exits("fee-user")
        self.assertEqual(self.jobs(), [("BUY", "DONE"), ("SELL", "QUEUED")])

    def test_one_signal_makes_one_job(self):
        self.assertEqual(len(self.plan()), 1)
        self.plan()
        self.assertEqual(self.jobs(), [("BUY", "QUEUED")])

    def test_unsafe_or_unverified_tokens_are_never_bought(self):
        for bad in ({"mint_authority_active": True}, {"freeze_authority_active": None}, {"top10_holder_percent": 95.0}):
            with mock.patch.dict(self.facts, bad):
                self.assertEqual(self.plan(), [], bad)

    def test_the_users_minimum_score_applies(self):
        tr.auto_config({"min_score": 99}, ME)
        self.assertEqual(self.plan(), [])

    def test_a_price_for_the_other_side_of_the_pool_is_ignored(self):
        self.base = "another-token"
        self.assertEqual(self.plan(), [])

    def test_emergency_stop_blocks_new_entries(self):
        m.set_emergency_stop({"active": True}, ME)
        self.assertEqual(self.plan(), [])

    def test_pause_after_queueing_prevents_signing(self):
        job = self.plan()[0]
        tr.auto_pause(ME)
        worker.run_job(job)
        self.assertEqual((self.jobs(), self.signatures), ([("BUY", "FAILED")], 0))

    def test_switching_the_server_off_prevents_signing(self):
        job = self.plan()[0]
        with mock.patch.dict(os.environ, {"AUTO_TRADING_ENABLED": "false"}):
            worker.run_job(job)
        self.assertEqual(self.signatures, 0)

    def test_signer_failure_releases_the_order(self):
        job = self.plan()[0]
        with mock.patch.object(turnkey, "sign_solana_transaction", side_effect=turnkey.SignerError("denied by policy")):
            worker.run_job(job)
        self.assertEqual(self.jobs(), [("BUY", "FAILED")])
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeIntent).one().status, "CANCELLED")

    def test_daily_spend_limit_is_the_users(self):
        with Session(self.engine) as db:
            db.add(tr.AutoJob(job_key="old", user_id="fee-user", side="BUY", mint="x", amount_usd=100, status="DONE"))
            db.commit()
        self.assertEqual(self.plan(), [])

    def test_job_is_claimed_once(self):
        job = self.plan()[0]
        with mock.patch.object(turnkey, "sign_solana_transaction", side_effect=turnkey.SignerError("no")) as signer:
            worker.run_job(job)
            worker.run_job(job)
        self.assertEqual(signer.call_count, 1)

    def test_another_account_cannot_link_or_activate(self):
        with Session(self.engine) as db:
            db.add(m.User(id="intruder", email="i@example.test", paid_until=datetime.now(timezone.utc) + timedelta(days=5)))
            db.commit()
        with self.assertRaises(HTTPException) as caught:
            tr.auto_link_wallet({"organization_id": ORG, "wallet_address": self.address}, {"id": "intruder"})
        self.assertEqual(caught.exception.status_code, 503)

    def test_revoke_unlinks_the_wallet(self):
        tr.auto_revoke(ME)
        with Session(self.engine) as db:
            self.assertEqual(db.query(tr.AutoWallet).count(), 0)
        self.assertEqual(worker._active_users(), [])


# The inherited manual-trading tests already run in their own module.
del FlowCase


if __name__ == "__main__":
    unittest.main()
