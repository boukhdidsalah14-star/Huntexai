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
from app import token_risk
from app import turnkey
from test_trade_fee_recording import FlowCase, ME, MINT

ORG = "11111111-2222-3333-4444-555555555555"
KEY = ec.generate_private_key(ec.SECP256R1())
ENV = {"AUTO_TRADING_ENABLED": "true", 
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

    def test_user_signer_is_bound_to_exact_suborganization_and_wallet(self):
        records = {"user-a": {
            "organization_id": ORG, "wallet_address": "wallet-a",
            "api_public_key": ENV["TURNKEY_API_PUBLIC_KEY"],
            "api_private_key": ENV["TURNKEY_API_PRIVATE_KEY"],
        }}
        with mock.patch.dict(os.environ, {"TURNKEY_USER_SIGNERS": json.dumps(records)}):
            signer = turnkey.signer_for_user("user-a", ORG, "wallet-a")
            self.assertEqual(signer["api_public_key"], ENV["TURNKEY_API_PUBLIC_KEY"])
            with self.assertRaises(turnkey.SignerError):
                turnkey.signer_for_user("user-a", ORG, "wallet-b")
            with self.assertRaises(turnkey.SignerError):
                turnkey.signer_for_user("user-b", ORG, "wallet-a")

    def test_per_user_configuration_does_not_require_a_shared_parent_signer(self):
        records = {"user-a": {
            "organization_id": ORG, "wallet_address": "wallet-a",
            "api_public_key": ENV["TURNKEY_API_PUBLIC_KEY"],
            "api_private_key": ENV["TURNKEY_API_PRIVATE_KEY"],
        }}
        clean = {k: "" for k in ("TURNKEY_API_PUBLIC_KEY", "TURNKEY_API_PRIVATE_KEY")}
        with mock.patch.dict(os.environ, {**clean, "TURNKEY_USER_SIGNERS": json.dumps(records)}):
            self.assertTrue(turnkey.configured_for_user("user-a", ORG, "wallet-a"))
            self.assertFalse(turnkey.configured_for_user("user-a", ORG, "wallet-b"))
            self.assertFalse(turnkey.configured_for_user("user-b", ORG, "wallet-a"))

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
        self.route = {"account": {"value": {"owner": token_risk.TOKEN_PROGRAM, "data": {"parsed": {"type": "mint",
                      "info": {"mintAuthority": None, "freezeAuthority": None}}}}}, "spent": 1000, "returned": 980}
        extra = [mock.patch.object(token_risk, "gather", lambda *a, **k: self.route),mock.patch.object(tr, "engine", self.engine),
                 mock.patch.dict(os.environ, {**ENV, "AUTO_TRADING_WALLETS": f"fee-user={ORG}={self.address}",
                     "TURNKEY_USER_SIGNERS": json.dumps({"fee-user": {
                         "organization_id": ORG, "wallet_address": self.address,
                         "api_public_key": ENV["TURNKEY_API_PUBLIC_KEY"],
                         "api_private_key": ENV["TURNKEY_API_PRIVATE_KEY"],
                     }})}),
                 mock.patch.object(m, "_dex_pair", lambda mint: {"priceUsd": self.price, "liquidity": {"usd": 50000},
                                                                 "baseToken": {"address": self.base},
                                                                 "pairCreatedAt": 1}),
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

    def turnkey_sign(self, organization, wallet, unsigned_b64, **credentials):
        self.assertEqual(credentials.get("api_public_key"), ENV["TURNKEY_API_PUBLIC_KEY"])
        self.assertEqual(credentials.get("api_private_key"), ENV["TURNKEY_API_PRIVATE_KEY"])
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

    def test_missing_per_user_signer_fails_before_order_preparation(self):
        job = self.plan()[0]
        with mock.patch.dict(os.environ, {"TURNKEY_USER_SIGNERS": ""}):
            with mock.patch.object(worker.sol, "create_trading_order") as create_order:
                worker.run_job(job)
                create_order.assert_not_called()
        self.assertEqual((self.jobs(), self.signatures), ([("BUY", "FAILED")], 0))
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

    def job(self):
        with Session(self.engine) as db:
            return db.query(tr.AutoJob).order_by(tr.AutoJob.id.desc()).first()

    def edit_job(self, **values):
        with Session(self.engine) as db:
            db.query(tr.AutoJob).update(values)
            db.commit()

    def test_only_the_assigned_wallet_can_be_linked(self):
        with self.assertRaises(HTTPException) as caught:
            tr.auto_link_wallet({"organization_id": ORG, "wallet_address": MINT}, ME)
        self.assertEqual(caught.exception.status_code, 403)
        with mock.patch.dict(os.environ, {"AUTO_TRADING_WALLETS": f"fee-user={ORG}={self.address},other={ORG}={self.address}"}):
            self.assertIsNone(tr._bound_wallet("fee-user"))

    def test_a_failing_stop_loss_is_retried_after_a_wait_forever(self):
        worker.run_once()
        self.price = 0.000001
        worker.enqueue_exits("fee-user")
        self.edit_job(status="FAILED", attempts=50)
        worker.enqueue_exits("fee-user")
        self.assertEqual(self.job().status, "FAILED")
        self.edit_job(updated_at=datetime.now(timezone.utc) - timedelta(minutes=16))
        worker.enqueue_exits("fee-user")
        self.assertEqual(self.job().status, "QUEUED")

    def test_a_queued_buy_obeys_the_limits_at_signing_time(self):
        job = self.plan()[0]
        tr.auto_config({"max_trade_usd": 1}, ME)
        worker.run_job(job)
        self.assertEqual((self.jobs(), self.signatures), ([("BUY", "FAILED")], 0))

    def test_an_old_queued_buy_is_dropped(self):
        job = self.plan()[0]
        self.edit_job(created_at=datetime.now(timezone.utc) - timedelta(minutes=6))
        worker.run_job(job)
        self.assertEqual(self.signatures, 0)

    def test_expiry_is_reported_not_hidden(self):
        with Session(self.engine) as db:
            db.query(tr.TradingAuthorization).update({"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)})
            db.commit()
        self.assertEqual(tr.auto_get(ME)["status"], "EXIT_ONLY")
        worker.expire_sessions()
        self.assertEqual(tr.auto_get(ME)["status"], "EXIT_ONLY")
        tr.auto_revoke({}, ME)

    def test_take_profit_can_be_removed(self):
        tr.auto_config({"take_profit_pct": None}, ME)
        self.assertIsNone(tr.auto_get(ME)["config"]["take_profit_pct"])

    def test_a_sale_from_another_wallet_leaves_the_position_open(self):
        worker.run_once()
        with Session(self.engine) as db:
            db.query(m.TradeIntent).update({"wallet_address": "a-different-wallet"})
            db.commit()
        order = self.order("SELL")
        signed = self.sign(order)
        self.onchain = self.chain_tx(signed, "SELL")
        self.submit(order, signed)
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeRecord).filter_by(side="BUY").one().status, "OPEN")

    def test_automation_slippage_caps_the_order(self):
        urls = []
        with mock.patch.object(m, "_json_request", lambda url, *a, **k: urls.append(url) or self.jupiter(url)):
            tr.auto_config({"max_slippage_bps": 50}, ME)
            worker.run_once()
        self.assertIn("slippageBps=50", urls[0])

    def state(self):
        return tr.auto_get(ME)["status"]

    def expire(self):
        with Session(self.engine) as db:
            db.query(tr.TradingAuthorization).update({"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)})
            db.commit()
        worker.expire_sessions()

    def drop_after_buy(self):
        worker.run_once()
        self.price = 0.000001

    def assert_exit_queued(self):
        worker.enqueue_exits("fee-user")
        self.assertEqual(self.jobs()[-1], ("SELL", "QUEUED"))

    def test_stopping_entries_keeps_the_stop_loss(self):
        self.drop_after_buy()
        tr.auto_pause(ME)
        self.assertEqual(worker._active_users(), ["fee-user"])
        self.assert_exit_queued()

    def test_expiry_keeps_the_stop_loss(self):
        self.drop_after_buy()
        self.expire()
        self.assertEqual((self.state(), worker._active_users()), ("EXIT_ONLY", ["fee-user"]))
        self.assert_exit_queued()
        self.assertFalse(worker._may("fee-user", "BUY"))

    def test_halt_stops_everything_and_resume_does_not_reenable_buys(self):
        self.drop_after_buy()
        tr.auto_halt(ME)
        self.assertEqual(worker._active_users(), [])
        self.assertEqual(tr.auto_resume(ME)["status"], "PAUSED")
        self.assert_exit_queued()

    def test_revoke_with_open_positions_needs_confirmation(self):
        worker.run_once()
        with self.assertRaises(HTTPException):
            tr.auto_revoke({}, ME)
        self.assertEqual(self.state(), "ACTIVE")
        self.assertEqual(tr.auto_revoke({"confirm_unprotected": True}, ME)["status"], "REVOKED")

    def test_relinking_the_same_wallet_keeps_protection(self):
        tr.auto_link_wallet({"organization_id": ORG, "wallet_address": self.address}, ME)
        self.assertEqual(self.state(), "ACTIVE")

    def test_a_stale_queued_sale_is_skipped_when_the_price_recovers(self):
        self.drop_after_buy()
        worker.enqueue_exits("fee-user")
        self.price = 50.0
        worker.run_job(self.job().id)
        self.assertEqual((self.job().status, self.signatures), ("SKIPPED", 1))

    def test_a_stale_sale_for_a_closed_position_never_sells(self):
        self.drop_after_buy()
        worker.enqueue_exits("fee-user")
        with Session(self.engine) as db:
            db.query(m.TradeRecord).update({"status": "CLOSED", "quantity": 0})
            db.commit()
        worker.run_job(self.job().id)
        self.assertEqual((self.job().status, self.signatures), ("SKIPPED", 1))

    def test_a_buy_is_not_sold_in_the_cycle_that_confirmed_it(self):
        started = datetime.now(timezone.utc)
        self.drop_after_buy()
        worker.enqueue_exits("fee-user", started)
        self.assertEqual(self.jobs(), [("BUY", "DONE")])

    def test_a_lapsed_subscription_still_sells_but_does_not_buy(self):
        self.drop_after_buy()
        with Session(self.engine) as db:
            db.query(m.User).update({"paid_until": datetime.now(timezone.utc) - timedelta(days=1)})
            db.commit()
        worker.enqueue_exits("fee-user")

        def sign_sale(organization, wallet, unsigned_b64, **credentials):
            self.assertEqual(credentials.get("api_public_key"), ENV["TURNKEY_API_PUBLIC_KEY"])
            self.assertEqual(credentials.get("api_private_key"), ENV["TURNKEY_API_PRIVATE_KEY"])
            message = VersionedTransaction.from_bytes(base64.b64decode(unsigned_b64)).message
            signed = base64.b64encode(bytes(VersionedTransaction(message, [self.wallet]))).decode()
            self.onchain = self.chain_tx(signed, "SELL")
            return signed
        with mock.patch.object(turnkey, "sign_solana_transaction", sign_sale):
            worker.run_job(self.job().id)
        self.assertEqual((self.job().side, self.job().status), ("SELL", "DONE"), self.job().detail)
        with self.assertRaises(HTTPException):
            self.order("BUY")

    def test_nothing_is_bought_when_selling_is_not_set_up(self):
        rpc = m._solana_rpc
        with mock.patch.object(m, "_solana_rpc", lambda method, params: {"value": None}
                               if method == "getAccountInfo" else rpc(method, params)):
            self.assertEqual(self.plan(), [])

    def test_a_token_without_a_sell_route_is_not_bought(self):
        self.route["returned"] = 0
        self.assertEqual(self.plan(), [])

    def test_a_restart_cancels_an_unsigned_order(self):
        job = self.plan()[0]
        with mock.patch.object(turnkey, "sign_solana_transaction", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                worker.run_job(job)
        self.edit_job(updated_at=datetime.now(timezone.utc) - timedelta(minutes=6))
        worker.settle()
        self.assertEqual(self.job().status, "FAILED")
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeIntent).one().status, "CANCELLED")

    def test_revoke_unlinks_the_wallet(self):
        tr.auto_revoke({}, ME)
        with Session(self.engine) as db:
            self.assertEqual(db.query(tr.AutoWallet).count(), 0)
        self.assertEqual(worker._active_users(), [])


# The inherited manual-trading tests already run in their own module.
del FlowCase


if __name__ == "__main__":
    unittest.main()
