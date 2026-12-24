import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.main as m
import app.evm_routes as evm

WALLET, TOKEN, ROUTER = "0x" + "a1" * 20, "0x" + "b2" * 20, "0x" + "c3" * 20
ME = {"id": "u"}
HASH = "0x" + "d" * 64
ETH = 10 ** 18


class EvmFlow(unittest.TestCase):
    chain = "ethereum"

    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        m.Base.metadata.create_all(self.engine)
        self.side, self.status, self.data, self.finalized = "BUY", 1, "0x1234", 110
        self.fee = ETH // 100
        self.allowance = None
        self.patches = [mock.patch.object(m, "engine", self.engine), mock.patch.object(evm, "_rpc", self.rpc),
                        mock.patch.object(evm, "_zerox", self.quote), mock.patch.object(evm, "_native_usd", lambda c: 100.0),
                        mock.patch.dict(os.environ, {"ZEROX_API_KEY": "k", "ETHEREUM_RPC_URL": "x", "BSC_RPC_URL": "y"})]
        for p in self.patches:
            p.start()
        with Session(self.engine) as db:
            db.add(m.User(id="u", email="u@x.test", paid_until=datetime.now(timezone.utc) + timedelta(days=3)))
            db.add(m.RiskPolicy(user_id="u", max_trade_usd=1000.0, max_open_positions=3, daily_loss_limit_usd=50.0, daily_profit_target_usd=500.0, user_configured=True))
            db.commit()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.engine.dispose()

    def quote(self, params):
        self.params = params
        buying = self.side == "BUY"
        return {"liquidityAvailable": True, "buyAmount": "5000000" if buying else str(ETH),
                "minBuyAmount": "4900000" if buying else str(ETH * 99 // 100),
                "fees": {"integratorFee": {"amount": str(ETH // 100), "token": evm.NATIVE}},
                "issues": {"allowance": self.allowance, "balance": None},
                "transaction": {"to": ROUTER, "data": "0x1234", "value": str(ETH) if buying else "0", "gas": "200000"}}

    def rpc(self, chain, method, params):
        recipient = evm.CHAINS[chain]["fee_recipient"].lower()
        pad = "0x" + WALLET[2:].rjust(64, "0")
        other = "0x" + ROUTER[2:].rjust(64, "0")
        buying = self.side == "BUY"
        calls = [{"type": "CALL", "from": ROUTER, "to": recipient, "value": hex(self.fee)},
                 {"type": "CALL", "from": ROUTER, "to": recipient, "value": hex(ETH), "error": "reverted"}]
        if not buying:
            calls.append({"type": "CALL", "from": ROUTER, "to": WALLET, "value": hex(ETH - self.fee)})
        return {"eth_chainId": hex(evm.CHAINS[chain]["chain_id"]), "debug_traceCall": {}, "eth_blockNumber": hex(100),
                "eth_call": hex(6),
                "eth_getTransactionByHash": {"from": WALLET, "to": ROUTER, "input": self.data, "value": hex(ETH if buying else 0),
                                             "chainId": hex(evm.CHAINS[chain]["chain_id"])},
                "eth_getTransactionReceipt": {"blockNumber": hex(105), "status": hex(self.status), "gasUsed": "0x5208",
                                              "effectiveGasPrice": "0x1", "logs": [{"address": TOKEN, "data": hex(5000000),
                                              "topics": [evm.TRANSFER_TOPIC, other if buying else pad, pad if buying else other]}]},
                "eth_getBlockByNumber": {"number": hex(self.finalized)},
                "debug_traceTransaction": {"type": "CALL", "from": WALLET, "to": ROUTER, "value": "0x0", "calls": calls}}[method]

    def order(self):
        key = "native_amount" if self.side == "BUY" else "token_amount"
        return evm.create_evm_order({"chain": self.chain, "wallet_address": WALLET, "token_address": TOKEN,
                                     "side": self.side, key: 1 if self.side == "BUY" else 5}, ME)

    def send(self, order):
        return evm.submit_evm_hash({"request_id": order["request_id"], "tx_hash": HASH}, ME)

    def rows(self):
        with Session(self.engine) as db:
            return db.query(m.TradeFeeLedger).all()

    def test_buy_and_sell_collect_native_fee_once(self):
        for side in ("BUY", "SELL"):
            with self.subTest(side=side):
                self.side = side
                if side == "SELL":
                    with Session(self.engine) as db:
                        db.query(m.TradeFeeLedger).delete()
                        db.query(m.TradeIntent).delete()
                        db.commit()
                order = self.order()
                self.assertEqual(self.params["swapFeeToken"], evm.NATIVE)
                out = self.send(order) if side == "BUY" else evm.submit_evm_hash(
                    {"request_id": order["request_id"], "tx_hash": "0x" + "e" * 64}, ME)
                self.assertEqual(out["huntx_fee"]["fee_amount_wei"], str(ETH // 100))
                self.assertEqual([(r.status, r.native_asset) for r in self.rows()], [("COLLECTED", "ETH")])
                self.assertTrue(evm.confirm_evm("u", order["request_id"])["already_recorded"])

    def test_bsc_uses_bnb_and_chain_56(self):
        self.chain = "bsc"
        out = self.send(self.order())
        self.assertEqual((self.params["chainId"], out["huntx_fee"]["asset"]), (56, "BNB"))

    def test_not_final_is_pending(self):
        self.finalized = 101
        self.assertTrue(self.send(self.order())["pending"])
        self.assertEqual(self.rows(), [])

    def test_missing_fee_is_recorded_but_not_collected(self):
        order = self.order()
        self.fee = 0
        self.assertEqual(self.send(order)["huntx_fee"]["status"], "NOT_COLLECTED")
        self.assertIsNone(self.rows()[0].collected_at)

    def test_rate_mismatch_is_never_timestamped_as_collected(self):
        order = self.order()
        self.fee = ETH // 100 + 10**14
        result = self.send(order)
        self.assertEqual(result["huntx_fee"]["status"], "COLLECTED_RATE_MISMATCH")
        self.assertIsNone(self.rows()[0].collected_at)

    def test_revert_and_wrong_data_record_nothing(self):
        for name, value in (("status", 0), ("data", "0xdead")):
            with self.subTest(name=name):
                original = getattr(self, name)
                order = self.order()
                setattr(self, name, value)
                with self.assertRaises(HTTPException):
                    evm.submit_evm_hash({"request_id": order["request_id"], "tx_hash": "0x" + str(len(name)) * 64}, ME)
                self.assertEqual(self.rows(), [])
                setattr(self, name, original)

    def test_sell_approval_is_exact_and_pinned(self):
        self.side = "SELL"
        self.allowance = {"spender": evm.ALLOWANCE_HOLDER}
        out = self.order()
        self.assertTrue(out["needs_approval"])
        self.assertTrue(out["approval_transaction"]["data"].endswith(format(5_000_000, "064x")))
        self.allowance = {"spender": ROUTER}
        with self.assertRaises(HTTPException):
            self.order()

    def test_missing_configuration_fails_closed(self):
        with mock.patch.dict(os.environ, {"ZEROX_API_KEY": ""}):
            with self.assertRaises(HTTPException) as ctx:
                self.order()
        self.assertEqual(ctx.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
