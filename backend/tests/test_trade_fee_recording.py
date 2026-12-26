"""End-to-end order -> wallet signature -> broadcast -> finalized verification, with a fake RPC and router.
Signatures and transaction bytes are real (solders); no network is used."""
import base64
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from fastapi import HTTPException
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import MessageV0, to_bytes_versioned
from solders.pubkey import Pubkey
from solders.system_program import TransferParams, transfer
from solders.transaction import VersionedTransaction
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.main as m
import app.ext_routes as ext
import app.solana_routes as sol
from app import solana_tx as stx
from app.chain_config import SOLANA_FEE_RECIPIENT as FEE_WALLET

MINT = str(Keypair().pubkey())
ROUTER = str(Keypair().pubkey())
ME = {"id": "fee-user"}


class FlowCase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        m.Base.metadata.create_all(self.engine)
        self.wallet = Keypair()
        self.address = str(self.wallet.pubkey())
        self.onchain = None
        self.sent = []
        self.height = 100
        self.send_error = None
        self.sim_error = None
        self.fee_account_exists = True
        self.simulated_fee = 10_101_010
        self.patches = [mock.patch.object(m, "engine", self.engine), mock.patch.object(ext, "engine", self.engine),
                        mock.patch.object(m, "_solana_rpc", self.rpc), mock.patch.object(m, "_sol_usd_price", lambda: 100.0),
                        mock.patch.object(m, "_dex_pair", lambda mint: None), mock.patch.object(m, "_json_request", self.jupiter),
                        mock.patch.object(sol.time, "sleep", lambda s: None),
                        mock.patch.dict(os.environ, {"JUPITER_API_KEY": "test", "HUNTX_OWNER_USER_IDS": "fee-user"})]
        for p in self.patches:
            p.start()
        with Session(self.engine) as db:
            db.add(m.User(id="fee-user", email="f@example.test", paid_until=datetime.now(timezone.utc) + timedelta(days=5)))
            db.add(m.RiskPolicy(user_id="fee-user", max_trade_usd=500.0, max_open_positions=3, daily_loss_limit_usd=50.0, daily_profit_target_usd=500.0, user_configured=True))
            db.commit()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.engine.dispose()

    def rpc(self, method, params):
        if method == "getAccountInfo":
            return {"value": self.token_account(7) if self.fee_account_exists else None}
        if method == "getTokenSupply":
            return {"value": {"decimals": 6}}
        if method == "getTokenAccountsByOwner":
            return {"value": [{"account": {"data": {"parsed": {"info": {"tokenAmount": {"amount": "5000000"}}}}}}]}
        if method == "simulateTransaction":
            value = {"err": self.sim_error, "unitsConsumed": 100000}
            if "accounts" in params[1]:
                value["accounts"] = [self.token_account(7 + self.simulated_fee)]
            return {"value": value}
        if method == "sendTransaction":
            if self.send_error:
                raise self.send_error
            self.sent.append(params[0])
            return "sig"
        if method == "getTransaction":
            return self.onchain
        if method == "getBlockHeight":
            return self.height
        raise AssertionError(method)

    @staticmethod
    def token_account(amount):
        data = bytes(64) + amount.to_bytes(8, "little") + bytes(93)
        return {"data": [base64.b64encode(data).decode(), "base64"]}

    def jupiter(self, url, *args, **kwargs):
        query = dict(x.split("=") for x in url.split("?")[1].split("&"))
        buying = query["inputMint"] == m.SOL_MINT
        fee_account = [{"pubkey": query["feeAccount"], "isSigner": False, "isWritable": True}] if "feeAccount" in query else []
        return {"inputMint": query["inputMint"], "outputMint": query["outputMint"], "inAmount": query["amount"],
                "outAmount": "2000000" if buying else "1000000000", "otherAmountThreshold": "1980000" if buying else "990000000",
                "swapMode": "ExactIn", "computeBudgetInstructions": [], "setupInstructions": [], "cleanupInstruction": None,
                "otherInstructions": [], "addressesByLookupTableAddress": {},
                "swapInstruction": {"programId": ROUTER, "data": base64.b64encode(b"swap").decode(),
                                    "accounts": [{"pubkey": query["taker"], "isSigner": True, "isWritable": True}] + fee_account},
                "blockhashWithMetadata": {"blockhash": self.next_blockhash(), "lastValidBlockHeight": 200}}

    def next_blockhash(self):
        self.built = getattr(self, "built", 0) + 1
        return [self.built % 256] * 32

    def order(self, side="BUY"):
        body = {"wallet_address": self.address, "token_mint": MINT, "side": side}
        body.update({"amount_usd": 100} if side == "BUY" else {"token_amount": 1})
        return sol.create_trading_order(body, ME)

    def sign(self, order, extra=None, key=None):
        tx = VersionedTransaction.from_bytes(base64.b64decode(order["transaction"]))
        message = tx.message
        if extra is not None:
            payer = self.wallet.pubkey()
            accounts = []
            keys = list(message.account_keys)
            instructions = [Instruction(keys[i.program_id_index], bytes(i.data),
                                        [AccountMeta(keys[a], keys[a] == payer, True) for a in i.accounts])
                            for i in message.instructions]
            message = MessageV0.try_compile(payer, instructions + [extra], [], message.recent_blockhash)
        return base64.b64encode(bytes(VersionedTransaction(message, [key or self.wallet]))).decode()

    def submit(self, order, signed=None):
        return sol.execute_trading_order({"request_id": order["request_id"], "signed_transaction": signed or self.sign(order)}, ME)

    def chain_tx(self, signed, side="BUY", failed=False, fee_paid=None, extra_spend=0):
        signature = str(VersionedTransaction.from_bytes(base64.b64decode(signed)).signatures[0])
        fee = fee_paid if fee_paid is not None else (10_000_000 if side == "BUY" else 10_100_000)
        rent = 2_000_000
        account = str(Keypair().pubkey())
        if side == "BUY":
            recipient, fee_lamports_in = FEE_WALLET, fee
            wallet_post = 5_000_000_000 - 1_000_000_000 - fee - 5000 - rent - extra_spend
            ata_pre, ata_post = 0, rent
            tokens_pre, tokens_post = "0", "2000000"
        else:
            # gross output 1.01 SOL: the swap program keeps 1% as wSOL, the wallet gets the rest.
            recipient, fee_lamports_in = sol.fee_token_account(), 0
            wallet_post = 5_000_000_000 + 1_010_000_000 - fee - 5000
            ata_pre, ata_post = rent, rent
            tokens_pre, tokens_post = "5000000", "4000000"
        row = lambda amount: {"accountIndex": 2, "owner": self.address, "mint": MINT, "uiTokenAmount": {"amount": amount}}
        wsol = lambda amount: {"accountIndex": 1, "owner": FEE_WALLET, "mint": m.SOL_MINT, "uiTokenAmount": {"amount": str(amount)}}
        pre_tokens, post_tokens = [row(tokens_pre)], [row(tokens_post)]
        if side == "SELL":
            pre_tokens.append(wsol(7))
            post_tokens.append(wsol(7 + fee))
        return {"meta": {"err": {"InstructionError": [0, "Custom"]} if failed else None, "fee": 5000,
                         "preBalances": [5_000_000_000, 1_000_000, ata_pre], "postBalances": [wallet_post, 1_000_000 + fee_lamports_in, ata_post],
                         "preTokenBalances": pre_tokens, "postTokenBalances": post_tokens},
                "transaction": {"signatures": [signature], "message": {"accountKeys": [
                    {"pubkey": self.address, "signer": True}, {"pubkey": recipient, "signer": False},
                    {"pubkey": account, "signer": False}]}}}

    def counts(self):
        with Session(self.engine) as db:
            return db.query(m.TradeRecord).count(), db.query(m.TradeFeeLedger).count()

    def run_trade(self, side="BUY", **tx):
        order = self.order(side)
        signed = self.sign(order)
        self.onchain = self.chain_tx(signed, side, **tx)
        return order, signed, self.submit(order, signed)


class ComposeTests(FlowCase):
    def test_transaction_contains_exactly_one_percent_sol_transfer(self):
        order = self.order("BUY")
        self.assertEqual(order["huntx_fee_lamports"], "10000000")  # 1% of 1 SOL
        message = VersionedTransaction.from_bytes(base64.b64decode(order["transaction"])).message
        keys = [str(k) for k in message.account_keys]
        last = message.instructions[-1]
        self.assertEqual(keys[last.accounts[1]], FEE_WALLET)
        self.assertEqual(bytes(last.data), (2).to_bytes(4, "little") + (10_000_000).to_bytes(8, "little"))

    def test_sell_fee_is_taken_by_the_swap_from_actual_output(self):
        order = self.order("SELL")
        self.assertEqual(order["fee_basis"], "ACTUAL_SOL_OUTPUT")
        self.assertEqual(order["huntx_fee_recipient"], sol.fee_token_account())
        message = VersionedTransaction.from_bytes(base64.b64decode(order["transaction"])).message
        self.assertIn(sol.fee_token_account(), [str(k) for k in message.account_keys])
        self.assertNotIn(FEE_WALLET, [str(k) for k in message.account_keys])

    def test_sell_is_not_offered_for_signing_if_the_simulated_fee_is_wrong(self):
        for paid in (0, 5_000_000, 20_000_000):
            with self.subTest(paid=paid):
                self.simulated_fee = paid
                with self.assertRaises(HTTPException) as ctx:
                    self.order("SELL")
                self.assertEqual(ctx.exception.status_code, 409)
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeIntent).count(), 0)

    def test_signal_is_linked_to_the_confirmed_trade(self):
        with Session(self.engine) as db:
            db.add(m.SignalHistory(user_id="fee-user", signal_id="s1", symbol="T", chain_id="solana", token_address=MINT,
                                   setup="LONG_SETUP", timeframe="1h"))
            db.commit()
        body = {"wallet_address": self.address, "token_mint": MINT, "side": "BUY", "amount_usd": 100}
        with self.assertRaises(HTTPException):
            sol.create_trading_order({**body, "signal_id": "someone-elses"}, ME)
        order = sol.create_trading_order({**body, "signal_id": "s1"}, ME)
        self.assertEqual(m.my_signal_history(10, ME)["items"][0]["trades"], [])  # nothing confirmed yet
        signed = self.sign(order)
        self.onchain = self.chain_tx(signed)
        self.submit(order, signed)
        self.assertEqual(m.my_signal_history(10, ME)["items"][0]["trades"][0]["side"], "BUY")
        self.assertEqual(m.my_trade_history(10, ME)["items"][0]["signal_id"], "s1")

    def test_dropped_transaction_releases_its_position_slot(self):
        order = self.order()
        self.submit(order)
        self.height = 500
        sol.reconcile_submitted("fee-user")
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeIntent).one().status, "EXPIRED")

    def test_no_solana_order_without_a_fee_wallet(self):
        with mock.patch.object(sol, "SOLANA_FEE_RECIPIENT", ""):
            with self.assertRaises(HTTPException) as caught:
                sol.create_trading_order({"wallet_address": self.address, "token_mint": MINT, "side": "BUY",
                                          "amount_usd": 10}, ME)
        self.assertEqual(caught.exception.status_code, 503)

    def test_sell_is_refused_until_fee_account_exists(self):
        self.fee_account_exists = False
        with self.assertRaises(HTTPException) as ctx:
            self.order("SELL")
        self.assertEqual(ctx.exception.status_code, 503)

    def test_buy_without_configured_limits_is_refused(self):
        with Session(self.engine) as db:
            db.query(m.RiskPolicy).update({"user_configured": None})  # legacy auto-created row
            db.commit()
        with self.assertRaises(HTTPException) as ctx:
            self.order("BUY")
        self.assertIn("RISK_LIMITS_NOT_CONFIGURED", ctx.exception.detail["risk"]["reasons"])
        self.assertEqual(m.get_my_risk_settings(ME), {"ok": True, "configured": False, "settings": None})

    def test_user_limits_are_validated_and_enforced(self):
        good = {"max_trade_usd": 50, "max_open_positions": 2, "daily_loss_limit_usd": 5, "daily_profit_target_usd": 9}
        for bad in ({"max_trade_usd": 0}, {"max_trade_usd": float("inf")}, {"max_open_positions": 1001}, {"daily_loss_limit_usd": -1}):
            with self.assertRaises(HTTPException):
                m.update_my_risk_settings({**good, **bad}, ME)
        m.update_my_risk_settings(good, ME)
        with self.assertRaises(HTTPException):
            self.order("BUY")  # 100 USD exceeds the saved 50

    def test_pending_buy_consumes_open_position_limit(self):
        m.update_my_risk_settings({"max_trade_usd": 500, "max_open_positions": 1,
                                   "daily_loss_limit_usd": 50, "daily_profit_target_usd": 500}, ME)
        self.order("BUY")
        with self.assertRaises(HTTPException) as ctx:
            self.order("BUY")
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("MAX_OPEN_POSITIONS_REACHED", ctx.exception.detail["risk"]["reasons"])

    def test_emergency_stop_still_allows_sell_orders(self):
        m.set_emergency_stop({"active": True}, ME)
        order = self.order("SELL")
        self.assertEqual(order["side"], "SELL")
        self.assertEqual(order["network"], "solana-mainnet")

    def test_failing_simulation_creates_no_order(self):
        self.sim_error = "InsufficientFundsForRent"
        with self.assertRaises(HTTPException):
            self.order()
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeIntent).count(), 0)

    def test_missing_router_key_fails_closed(self):
        with mock.patch.dict(os.environ, {"JUPITER_API_KEY": ""}):
            with self.assertRaises(HTTPException) as ctx:
                self.order()
        self.assertEqual(ctx.exception.status_code, 503)


class SubmitTests(FlowCase):
    def assert_rejected(self, order, signed, status=403):
        with self.assertRaises(HTTPException) as ctx:
            self.submit(order, signed)
        self.assertEqual(ctx.exception.status_code, status)
        self.assertEqual(self.sent, [])

    def test_extra_transfer_is_rejected(self):
        order = self.order()
        drain = transfer(TransferParams(from_pubkey=self.wallet.pubkey(), to_pubkey=Keypair().pubkey(), lamports=5))
        self.assert_rejected(order, self.sign(order, extra=drain))

    def test_wallet_guard_instruction_is_accepted(self):
        order = self.order()
        guard = Instruction(Pubkey.from_string(stx.LIGHTHOUSE), b"\x01", [])
        signed = self.sign(order, extra=guard)
        self.assertFalse(self.submit(order, signed)["record"]["ok"])  # not final yet
        self.assertEqual(len(self.sent), 1)

    def test_wrong_signer_and_bad_signature_are_rejected(self):
        order = self.order()
        other = Keypair()
        message = VersionedTransaction.from_bytes(base64.b64decode(order["transaction"])).message
        forged = VersionedTransaction.populate(message, [other.sign_message(to_bytes_versioned(message))])
        self.assert_rejected(order, base64.b64encode(bytes(forged)).decode())

    def test_expired_order_is_not_sent(self):
        order = self.order()
        with Session(self.engine) as db:
            db.query(m.TradeIntent).update({"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)})
            db.commit()
        self.assert_rejected(order, self.sign(order), 410)

    def test_order_cannot_be_sent_twice(self):
        order = self.order()
        self.submit(order)
        with self.assertRaises(HTTPException) as ctx:
            self.submit(order)
        self.assertEqual(ctx.exception.status_code, 410)
        self.assertEqual(len(self.sent), 1)

    def test_emergency_stop_after_quote_blocks_submission(self):
        order = self.order()
        m.set_emergency_stop({"active": True}, ME)
        self.assert_rejected(order, self.sign(order), 409)

    def test_rpc_rejection_records_nothing(self):
        order = self.order()
        self.send_error = RuntimeError("preflight failure")
        with self.assertRaises(HTTPException):
            self.submit(order)
        self.assertEqual(self.counts(), (0, 0))

    def test_send_timeout_stays_pending_then_confirms(self):
        order = self.order()
        signed = self.sign(order)
        self.send_error = TimeoutError()
        record = self.submit(order, signed)["record"]
        self.assertTrue(record["pending"])
        self.assertEqual(self.counts(), (0, 0))
        self.onchain = self.chain_tx(signed)
        sol.reconcile_submitted("fee-user")
        self.assertEqual(self.counts(), (1, 1))

    def test_expired_blockhash_marks_expired_without_fee(self):
        order = self.order()
        self.height = 500
        with self.assertRaises(HTTPException) as ctx:
            self.submit(order)
        self.assertEqual(ctx.exception.status_code, 410)
        self.assertEqual(self.counts(), (0, 0))


class FinalizedRecordTests(FlowCase):
    def test_buy_is_collected_once(self):
        order, signed, result = self.run_trade("BUY")
        fee = result["record"]["huntx_fee"]
        self.assertEqual((fee["status"], fee["fee_amount_native"], fee["asset"]), ("COLLECTED", "0.01", "SOL"))
        again = sol.confirm_trading_order({"request_id": order["request_id"], "signature": result["execution"]["signature"]}, ME)
        self.assertTrue(again["already_recorded"])
        self.assertEqual(self.counts(), (1, 1))
        report = sol.revenue_report(ME, 30)
        self.assertEqual(report["trading_fees"][0]["amount_atomic"], "10000000")
        self.assertEqual(report["subscriptions"], [])

    def test_sell_collects_one_percent_of_actual_output(self):
        _, _, result = self.run_trade("SELL")
        fee = result["record"]["huntx_fee"]
        self.assertEqual((fee["status"], fee["asset"], fee["fee_amount_native"]), ("COLLECTED", "WSOL", "0.0101"))
        self.assertEqual(result["record"]["side"], "SELL")

    def test_wrong_or_missing_fee_is_never_reported_as_collected(self):
        for paid, expected in ((1, "COLLECTED_RATE_MISMATCH"), (0, "NOT_COLLECTED"), (9_000_000, "COLLECTED_RATE_MISMATCH")):
            with self.subTest(paid=paid):
                _, _, result = self.run_trade("SELL", fee_paid=paid)
                self.assertEqual(result["record"]["huntx_fee"]["status"], expected)

    def test_failed_and_overspend_record_nothing(self):
        for bad in ({"failed": True}, {"extra_spend": 1_000_000}):
            with self.subTest(bad=bad):
                with self.assertRaises(HTTPException):
                    self.run_trade("BUY", **bad)
                self.assertEqual(self.counts(), (0, 0))

    def test_unrelated_signature_and_other_user_are_rejected(self):
        order, _, _ = self.run_trade()
        with self.assertRaises(HTTPException):
            sol.confirm_trading_order({"request_id": order["request_id"], "signature": "6" * 64}, ME)
        with self.assertRaises(HTTPException):
            sol.confirm_trading_order({"request_id": order["request_id"], "signature": "6" * 64}, {"id": "someone"})

    def test_revenue_report_is_owner_only(self):
        with self.assertRaises(HTTPException):
            sol.revenue_report({"id": "someone"}, 30)


class MigrationTests(unittest.TestCase):
    def test_old_ledger_gains_columns_and_keeps_rows(self):
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        with engine.begin() as c:
            c.exec_driver_sql("CREATE TABLE trade_fee_ledger (id INTEGER PRIMARY KEY, status VARCHAR)")
            c.exec_driver_sql("INSERT INTO trade_fee_ledger VALUES (1, 'ACCRUED_NOT_COLLECTED')")
        with mock.patch.object(m, "engine", engine):
            m._migrate_fee_ledger()
            m._migrate_fee_ledger()
        with engine.begin() as c:
            self.assertEqual(c.exec_driver_sql("SELECT status, native_asset FROM trade_fee_ledger").fetchone(),
                             ("ACCRUED_NOT_COLLECTED", None))

class TradeSummaryCase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        m.Base.metadata.create_all(self.engine)
        self.patch = mock.patch.object(m, "engine", self.engine)
        self.patch.start()
        now = datetime.now(timezone.utc)
        with Session(self.engine) as db:
            db.add(m.User(id="paid", email="p@example.test", paid_until=now + timedelta(days=5)))
            db.add(m.User(id="other", email="o@example.test", paid_until=now + timedelta(days=5)))
            for side, status, pnl, closed, owner in (("BUY", "OPEN", None, None, "paid"), ("SELL", "CLOSED", 12.5, now, "paid"),
                                                     ("SELL", "CLOSED", -2.5, now - timedelta(days=3), "paid"),
                                                     ("SELL", "CLOSED", None, now, "paid"), ("SELL", "CLOSED", 99.0, now, "other")):
                db.add(m.TradeRecord(user_id=owner, symbol="T", side=side, status=status, pnl_usd=pnl, closed_at=closed))
            db.commit()

    def tearDown(self):
        self.patch.stop()
        self.engine.dispose()

    def test_summary_counts_only_this_users_priced_sells(self):
        out = m.my_trade_summary({"id": "paid"})
        self.assertEqual(out["realized_pnl_usd"], 10.0)
        self.assertEqual(out["realized_today_usd"], 12.5)
        self.assertEqual((out["sells"], out["winning_sells"], out["losing_sells"], out["sells_without_cost_basis"]), (3, 1, 1, 1))
        self.assertEqual(out["open_positions"], 1)

    def test_summary_requires_premium(self):
        with self.assertRaises(HTTPException) as caught:
            m.my_trade_summary({"id": "nobody"})
        self.assertEqual(caught.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
