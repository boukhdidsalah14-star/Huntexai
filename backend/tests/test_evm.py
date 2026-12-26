"""Ethereum and BNB Chain (BSC) buyer-authorized trade execution and 1% fee tests."""
import os
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import evm as evm_engine
from app.evm import NATIVE_PSEUDO
from app.fees import TRANSFER_TOPIC
from app.main import (
    Base,
    EvmTradeOrder,
    EvmWalletSession,
    PlatformFee,
    RiskPolicy,
    TradeRecord,
    User,
    _fee_summary,
    _evm_session_lookup,
    collect_evm_platform_fee,
    confirm_evm_trading_order,
    create_evm_trade_handoff,
    create_evm_trading_order,
    exchange_evm_trade_handoff,
    cancel_evm_trading_order,
    evm_trade_page,
    evm_trading_status,
)

ETH_WALLET = "0x" + "1" * 40
BSC_WALLET = "0x" + "2" * 40
OTHER_WALLET = "0x" + "7" * 40
TOKEN = "0x" + "a" * 40
BSC_TOKEN = "0x" + "b" * 40
FEE_TOKEN = "0x" + "c" * 40
ROUTER = "0x" + "9" * 40
POOL = "0x" + "8" * 40
ETH_RPC = "https://eth.example.invalid"
BSC_RPC = "https://bsc.example.invalid"

BASE_ENV = {
    "SOLANA_FEE_WALLET_ADDRESS": "",
    "SOLANA_FEE_TOKEN_MINT": "",
    "SOLANA_FEE_CURRENCY": "",
    "SOLANA_FEE_DECIMALS": "",
    "ETH_FEE_WALLET_ADDRESS": ETH_WALLET,
    "ETH_FEE_TOKEN_ADDRESS": "",
    "ETH_FEE_CURRENCY": "",
    "ETH_FEE_DECIMALS": "",
    "ETH_RPC_URL": ETH_RPC,
    "BSC_FEE_WALLET_ADDRESS": BSC_WALLET,
    "BSC_FEE_TOKEN_ADDRESS": "",
    "BSC_FEE_CURRENCY": "",
    "BSC_FEE_DECIMALS": "",
    "BSC_RPC_URL": BSC_RPC,
    "ZEROX_API_KEY": "test-zeroex-key",
    "ZEROX_API_URL": "https://api.0x.invalid",
    "EVM_MAX_SLIPPAGE_BPS": "100",
    "EVM_CONFIRMATIONS": "1",
    "ADMIN_USER_IDS": "",
    "ADMIN_EMAILS": "",
}


def _topic(address):
    return "0x" + "0" * 24 + address.lower()[2:]


def _transfer_log(token, sender, recipient, amount):
    return {
        "address": token.lower(),
        "topics": [TRANSFER_TOPIC, _topic(sender), _topic(recipient)],
        "data": hex(int(amount)),
    }


def _buy_quote(token, native_atomic, buy_atomic, min_buy_atomic, *, to=ROUTER, data="0x1234abcd", expiration=None):
    return {
        "chain": "ethereum",
        "chain_id": 1,
        "router": "0x AllowanceHolder Swap API v2",
        "sell_token": NATIVE_PSEUDO,
        "buy_token": token,
        "sell_amount": str(native_atomic),
        "buy_amount": str(buy_atomic),
        "min_buy_amount": str(min_buy_atomic),
        "transaction": {"to": to, "data": data, "value": str(native_atomic), "gas": "250000", "gasPrice": "1000000000"},
        "allowance_issue": None,
        "allowance_target": None,
        "expiration": expiration,
        "block_number": "100",
        "zid": "zid-1",
        "total_network_fee": "1000000000000000",
    }


def _sell_quote(token, token_atomic, native_out_atomic, min_out_atomic, *, allowance_issue=None, spender=None, data="0x9876fedcba"):
    return {
        "chain": "ethereum",
        "chain_id": 1,
        "router": "0x AllowanceHolder Swap API v2",
        "sell_token": token,
        "buy_token": NATIVE_PSEUDO,
        "sell_amount": str(token_atomic),
        "buy_amount": str(native_out_atomic),
        "min_buy_amount": str(min_out_atomic),
        "transaction": {"to": ROUTER, "data": data, "value": "0", "gas": "250000", "gasPrice": "1000000000"},
        "allowance_issue": allowance_issue,
        "allowance_target": spender,
        "expiration": None,
        "block_number": "100",
        "zid": "zid-2",
        "total_network_fee": "1000000000000000",
    }


class EvmExecutionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.env = patch.dict(os.environ, BASE_ENV, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.engine.dispose)
        with Session(self.engine) as db:
            db.add(User(id="eth-user", email="eth@example.test", paid_until=datetime.now(timezone.utc) + timedelta(days=30)))
            db.add(RiskPolicy(user_id="eth-user", max_trade_usd=500.0, max_open_positions=5,
                              daily_loss_limit_usd=100.0, daily_profit_target_usd=200.0))
            db.commit()

    def _order_buy(self, *, amount_usd=200, native_price=2000.0, wallet=ETH_WALLET, token=TOKEN,
                   buy_atomic=None, min_buy_atomic=None, quote_data="0x1234abcd"):
        native_atomic = int(Decimal(str(amount_usd)) / Decimal(str(native_price)) * Decimal(10 ** 18))
        if buy_atomic is None:
            buy_atomic = native_atomic * 1000
        if min_buy_atomic is None:
            min_buy_atomic = int(buy_atomic * 0.99)
        quote = _buy_quote(token, native_atomic, buy_atomic, min_buy_atomic, data=quote_data)
        with patch("app.main.engine", self.engine), \
             patch("app.evm.fetch_native_usd_price", return_value=native_price), \
             patch("app.evm.fetch_token_metadata", return_value={"symbol": "TST", "name": "Test Token", "logo": None, "pool_address": "pool-1"}), \
             patch("app.evm.has_code", return_value=True), \
             patch("app.evm.erc20_decimals", return_value=18), \
             patch("app.evm.erc20_balance_of", return_value=10 ** 30), \
             patch("app.evm.get_swap_quote", return_value=quote):
            result = create_evm_trading_order(
                {"chain": "ethereum", "wallet_address": wallet, "token_address": token, "side": "BUY", "amount_usd": amount_usd},
                {"id": "eth-user", "email": "eth@example.test"},
            )
        return result, quote, native_atomic

    def _confirm_buy(self, order, quote, native_atomic, *, tx_hash, received_atomic, sender=ETH_WALLET,
                     to=ROUTER, data="0x1234abcd", value=None, receipt_status="0x1", block_logs=None):
        logs = block_logs if block_logs is not None else [_transfer_log(TOKEN, POOL, ETH_WALLET, received_atomic)]
        receipt = {"status": receipt_status, "blockNumber": "0x64", "logs": logs,
                   "gasUsed": "0x5208", "effectiveGasPrice": "0x3b9aca00"}
        tx = {"from": sender, "to": to, "input": data, "value": hex(native_atomic if value is None else value), "chainId": "0x1"}

        def rpc(url, method, params):
            if method == "eth_getTransactionReceipt":
                return receipt
            if method == "eth_getTransactionByHash":
                return tx
            if method == "eth_blockNumber":
                return "0x64"
            raise AssertionError("Unexpected RPC method: " + method)

        with patch("app.main.engine", self.engine), patch("app.fees._evm_rpc", side_effect=rpc):
            return confirm_evm_trading_order(
                {"order_id": order["order_id"], "tx_hash": tx_hash},
                {"id": "eth-user", "email": "eth@example.test"},
            )

    # ---- Configuration and status ----

    def test_status_reports_configured_chains_and_missing_quote_key(self):
        status = evm_trading_status()
        self.assertTrue(status["chains"]["ethereum"]["configured"])
        self.assertEqual(status["chains"]["ethereum"]["status"], "CONFIGURED")
        self.assertEqual(status["chains"]["bsc"]["status"], "CONFIGURED")
        with patch.dict(os.environ, {"ZEROX_API_KEY": ""}, clear=False):
            missing = evm_trading_status()
            self.assertEqual(missing["chains"]["ethereum"]["status"], "NOT_CONFIGURED")
            self.assertIn("ZEROX_API_KEY", missing["chains"]["ethereum"]["reason"])
            self.assertEqual(missing["chains"]["bsc"]["status"], "NOT_CONFIGURED")
        with patch.dict(os.environ, {"ETH_FEE_WALLET_ADDRESS": ""}, clear=False):
            missing_fee = evm_trading_status()
            self.assertEqual(missing_fee["chains"]["ethereum"]["status"], "NOT_CONFIGURED")
            self.assertEqual(missing_fee["chains"]["bsc"]["status"], "CONFIGURED")

    def test_evm_order_is_blocked_when_chain_is_not_configured(self):
        with patch.dict(os.environ, {"ETH_FEE_WALLET_ADDRESS": ""}, clear=False), \
             patch("app.main.engine", self.engine):
            with self.assertRaises(HTTPException) as ctx:
                create_evm_trading_order(
                    {"chain": "ethereum", "wallet_address": ETH_WALLET, "token_address": TOKEN, "side": "BUY", "amount_usd": 100},
                    {"id": "eth-user", "email": "eth@example.test"},
                )
        self.assertEqual(ctx.exception.status_code, 503)
        self.assertIn("NOT CONFIGURED", str(ctx.exception.detail))

    def test_trade_page_route_serves_real_wallet_page(self):
        response = evm_trade_page()
        html = response.body.decode("utf-8")
        self.assertIn("HUNTX", html)
        self.assertIn("eth_sendTransaction", html)
        self.assertIn("1% PLATFORM FEE", html)

    # ---- Order preparation and fee disclosure ----

    def test_ethereum_buy_order_previews_one_percent_fee_before_wallet_approval(self):
        order, quote, native_atomic = self._order_buy(amount_usd=200, native_price=2000.0)
        self.assertEqual(order["status"], "ORDERED")
        self.assertEqual(order["chain"], "ethereum")
        self.assertEqual(order["swap_transaction"]["from"], ETH_WALLET)
        self.assertEqual(order["swap_transaction"]["to"], ROUTER)
        self.assertEqual(order["swap_transaction"]["data"], quote["transaction"]["data"])
        self.assertEqual(int(order["swap_transaction"]["value"], 16), native_atomic)
        fee = order["platform_fee"]
        self.assertEqual(fee["fee_bps"], 100)
        self.assertEqual(fee["fee_percent"], "1%")
        self.assertEqual(fee["side"], "BUY")
        self.assertTrue(fee["configured"])
        self.assertTrue(fee["estimated"])
        self.assertEqual(fee["fee_amount"], "0.001000000000000000")  # 1% of 0.1 ETH
        self.assertEqual(fee["fee_usd"], 2.0)
        self.assertEqual(fee["currency"], "ETH")
        self.assertEqual(fee["receiving_wallet"], ETH_WALLET)
        self.assertIn("1%", order["platform_fee_notice"])
        with Session(self.engine) as db:
            row = db.query(EvmTradeOrder).one()
            self.assertEqual(row.order_id, order["order_id"])
            self.assertEqual(row.status, "ORDERED")
            self.assertEqual(row.quote_to, ROUTER)
            self.assertEqual(row.quote_data, quote["transaction"]["data"])
            self.assertEqual(row.quote_value, str(native_atomic))

    def test_evm_buy_order_honours_user_risk_limit_and_pending_orders(self):
        with Session(self.engine) as db:
            policy = db.get(RiskPolicy, "eth-user")
            policy.max_trade_usd = 100.0
            policy.max_open_positions = 1
            db.commit()
        with patch("app.main.engine", self.engine):
            with self.assertRaises(HTTPException) as ctx:
                create_evm_trading_order(
                    {"chain": "ethereum", "wallet_address": ETH_WALLET, "token_address": TOKEN, "side": "BUY", "amount_usd": 150},
                    {"id": "eth-user", "email": "eth@example.test"},
                )
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("risk", str(ctx.exception.detail).lower())
        self._order_buy(amount_usd=50)
        with patch("app.main.engine", self.engine):
            with self.assertRaises(HTTPException) as ctx:
                create_evm_trading_order(
                    {"chain": "ethereum", "wallet_address": ETH_WALLET, "token_address": TOKEN, "side": "BUY", "amount_usd": 40},
                    {"id": "eth-user", "email": "eth@example.test"},
                )
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("MAX_OPEN_POSITIONS_REACHED", str(ctx.exception.detail))

    def test_slippage_request_cannot_exceed_server_cap(self):
        with self.assertRaises(ValueError):
            evm_engine.slippage_bps(101)
        self.assertEqual(evm_engine.slippage_bps(50), 50)
        self.assertEqual(evm_engine.slippage_bps(None), 100)
        with patch("app.main.engine", self.engine):
            with self.assertRaises(HTTPException) as ctx:
                create_evm_trading_order(
                    {"chain": "ethereum", "wallet_address": ETH_WALLET, "token_address": TOKEN, "side": "BUY", "amount_usd": 10, "slippage_bps": 500},
                    {"id": "eth-user", "email": "eth@example.test"},
                )
        self.assertEqual(ctx.exception.status_code, 400)

    def test_bsc_sell_requires_exact_token_allowance_then_prepares_swap_for_connected_wallet(self):
        token_atomic = 50 * 10 ** 18
        quote_needing_approval = _sell_quote(BSC_TOKEN, token_atomic, 10 ** 17, 99 * 10 ** 15,
                                            allowance_issue={"spender": ROUTER, "actual": "0"}, spender=ROUTER)
        quote_ready = _sell_quote(BSC_TOKEN, token_atomic, 10 ** 17, 99 * 10 ** 15)
        calls = []

        def quote_side_effect(chain, sell_token, buy_token, sell_amount, taker, slippage):
            calls.append((chain, sell_token, buy_token, sell_amount, taker, slippage))
            return quote_needing_approval if len(calls) == 1 else quote_ready

        with patch("app.main.engine", self.engine), \
             patch("app.evm.fetch_native_usd_price", return_value=600.0), \
             patch("app.evm.fetch_token_metadata", return_value={"symbol": "BSCX", "name": "BSC Token", "logo": None, "pool_address": "pool-bsc"}), \
             patch("app.evm.has_code", return_value=True), \
             patch("app.evm.erc20_decimals", return_value=18), \
             patch("app.evm.erc20_balance_of", return_value=token_atomic + 1), \
             patch("app.evm.get_swap_quote", side_effect=quote_side_effect):
            approval = create_evm_trading_order(
                {"chain": "bsc", "wallet_address": BSC_WALLET, "token_address": BSC_TOKEN, "side": "SELL", "token_amount": 50},
                {"id": "eth-user", "email": "eth@example.test"},
            )
            self.assertEqual(approval["status"], "APPROVAL_REQUIRED")
            approval_tx = approval["approval_transaction"]
            self.assertEqual(approval_tx["to"], BSC_TOKEN)
            self.assertEqual(approval_tx["from"], BSC_WALLET)
            self.assertEqual(approval_tx["value"], "0x0")
            self.assertTrue(approval_tx["data"].startswith("0x095ea7b3"))
            self.assertIn(ROUTER.lower()[2:], approval_tx["data"])
            self.assertIn(hex(token_atomic)[2:].zfill(64), approval_tx["data"])
            self.assertEqual(approval["approval"]["amount_atomic"], str(token_atomic))
            self.assertEqual(approval["platform_fee"]["side"], "SELL")
            self.assertIsNotNone(approval["platform_fee"]["fee_amount"])
            with Session(self.engine) as db:
                self.assertEqual(db.query(EvmTradeOrder).count(), 0)
            prepared = create_evm_trading_order(
                {"chain": "bsc", "wallet_address": BSC_WALLET, "token_address": BSC_TOKEN, "side": "SELL", "token_amount": 50},
                {"id": "eth-user", "email": "eth@example.test"},
            )
        self.assertEqual(prepared["status"], "ORDERED")
        self.assertEqual(prepared["chain"], "bsc")
        self.assertEqual(prepared["swap_transaction"]["value"], "0x0")
        self.assertEqual(prepared["swap_transaction"]["to"], ROUTER)
        self.assertEqual(prepared["swap_transaction"]["from"], BSC_WALLET)
        # Expected SELL proceeds = 0.1 BNB at $600 = $60 -> 1% = $0.60, fee = 0.001 BNB.
        fee = prepared["platform_fee"]
        self.assertEqual(fee["side"], "SELL")
        self.assertEqual(fee["fee_amount"], "0.001000000000000000")
        self.assertEqual(fee["fee_usd"], 0.6)
        self.assertEqual(fee["receiving_wallet"], BSC_WALLET)
        self.assertEqual(calls[0][0], "bsc")
        self.assertEqual(calls[0][1], BSC_TOKEN)
        self.assertEqual(calls[0][2], NATIVE_PSEUDO)
        self.assertEqual(calls[0][4], BSC_WALLET)

    # ---- Confirmation, fee calculation and collection ----

    def test_ethereum_confirmed_buy_records_trade_pending_fee_and_collects_verified_fee(self):
        buy_atomic = (10 ** 17) * 10000  # 1000 tokens at 18 decimals
        order, quote, native_atomic = self._order_buy(amount_usd=200, native_price=2000.0, buy_atomic=buy_atomic)
        tx_hash = "0x" + "3" * 64
        result = self._confirm_buy(order, quote, native_atomic, tx_hash=tx_hash, received_atomic=buy_atomic)
        self.assertFalse(result["already_recorded"])
        self.assertEqual(result["chain"], "ethereum")
        self.assertEqual(result["side"], "BUY")
        self.assertEqual(result["status"], "OPEN")
        self.assertEqual(result["quantity"], 1000.0)
        self.assertAlmostEqual(result["entry_price"], 0.2, places=9)  # $200 / 1000 tokens
        self.assertEqual(result["tx_hash"], tx_hash)
        self.assertEqual(result["verified_execution"]["sender"], ETH_WALLET)
        self.assertEqual(result["verified_execution"]["native_basis_atomic"], str(native_atomic))
        fee = result["platform_fee"]
        self.assertEqual(fee["status"], "PENDING")
        self.assertFalse(fee["onchain_verified"])
        self.assertEqual(fee["chain"], "ethereum")
        self.assertEqual(fee["side"], "BUY")
        self.assertEqual(fee["source"], "EVM_BUYER_WALLET")
        self.assertEqual(fee["fee_amount"], "0.001000000000000000")
        self.assertEqual(fee["fee_usd"], 2.0)
        self.assertEqual(fee["currency"], "ETH")
        self.assertEqual(fee["receiving_wallet"], ETH_WALLET)
        self.assertEqual(fee["trade_tx_id"], tx_hash)
        self.assertEqual(fee["fee_atomic"], 10 ** 15)
        fee_tx = fee["fee_transaction"]
        self.assertEqual(fee_tx["kind"], "NATIVE_TRANSFER")
        self.assertEqual(fee_tx["from"], ETH_WALLET)
        self.assertEqual(fee_tx["to"], ETH_WALLET)
        self.assertEqual(fee_tx["chainId"], "0x1")
        self.assertEqual(int(fee_tx["value"], 16), 10 ** 15)
        with Session(self.engine) as db:
            trade = db.query(TradeRecord).one()
            self.assertEqual(trade.chain_id, "ethereum")
            self.assertEqual(trade.tx_signature, tx_hash)
            self.assertEqual(trade.symbol, "TST")
            self.assertEqual(db.query(PlatformFee).count(), 1)
            self.assertEqual(_fee_summary(db, "eth-user")["total_collected_count"], 0)
            self.assertEqual(_fee_summary(db, "eth-user")["pending_count"], 1)

        # Duplicate confirmation must not create another trade or fee row.
        again = self._confirm_buy(order, quote, native_atomic, tx_hash=tx_hash, received_atomic=buy_atomic)
        self.assertTrue(again["already_recorded"])
        with Session(self.engine) as db:
            self.assertEqual(db.query(TradeRecord).count(), 1)
            self.assertEqual(db.query(PlatformFee).count(), 1)

        fee_tx_hash = "0x" + "4" * 64
        fee_atomic = 10 ** 15

        def rpc(url, method, params):
            self.assertEqual(url, ETH_RPC)
            if method == "eth_getTransactionReceipt":
                return {"status": "0x1", "blockNumber": "0x65", "logs": []}
            if method == "eth_getTransactionByHash":
                return {"to": ETH_WALLET, "value": hex(fee_atomic), "from": ETH_WALLET}
            raise AssertionError(method)

        with patch("app.main.engine", self.engine), patch("app.fees._evm_rpc", side_effect=rpc):
            collected = collect_evm_platform_fee(
                {"chain": "ethereum", "side": "BUY", "trade_id": result["trade_id"],
                 "trade_tx_id": tx_hash, "fee_tx_hash": fee_tx_hash},
                {"id": "eth-user", "email": "eth@example.test"},
            )
            self.assertFalse(collected["already_recorded"])
            self.assertEqual(collected["platform_fee"]["status"], "COLLECTED")
            self.assertTrue(collected["platform_fee"]["onchain_verified"])
            self.assertEqual(collected["platform_fee"]["fee_tx_id"], fee_tx_hash)
            self.assertEqual(collected["verified"]["received_atomic"], fee_atomic)
            self.assertAlmostEqual(collected["platform_fee"]["fee_usd"], 2.0)
            repeat = collect_evm_platform_fee(
                {"chain": "ethereum", "side": "BUY", "trade_id": result["trade_id"],
                 "trade_tx_id": tx_hash, "fee_tx_hash": fee_tx_hash},
                {"id": "eth-user", "email": "eth@example.test"},
            )
            self.assertTrue(repeat["already_recorded"])
        with Session(self.engine) as db:
            self.assertEqual(db.query(PlatformFee).count(), 1)
            summary = _fee_summary(db, "eth-user")
            self.assertEqual(summary["total_collected_count"], 1)
            self.assertEqual(summary["total_collected_usd"], 2.0)

    def test_underpaid_or_failed_fee_transfer_keeps_fee_pending_and_is_never_collected(self):
        order, quote, native_atomic = self._order_buy(amount_usd=200, native_price=2000.0)
        tx_hash = "0x" + "5" * 64
        result = self._confirm_buy(order, quote, native_atomic, tx_hash=tx_hash, received_atomic=native_atomic * 1000)
        fee_atomic = 10 ** 15
        fee_tx_hash = "0x" + "6" * 64

        def underpaid_rpc(url, method, params):
            if method == "eth_getTransactionReceipt":
                return {"status": "0x1", "blockNumber": "0x65", "logs": []}
            if method == "eth_getTransactionByHash":
                return {"to": ETH_WALLET, "value": hex(fee_atomic - 1)}
            raise AssertionError(method)

        with patch("app.main.engine", self.engine), patch("app.fees._evm_rpc", side_effect=underpaid_rpc):
            with self.assertRaises(HTTPException) as ctx:
                collect_evm_platform_fee(
                    {"chain": "ethereum", "side": "BUY", "trade_id": result["trade_id"],
                     "trade_tx_id": tx_hash, "fee_tx_hash": fee_tx_hash},
                    {"id": "eth-user", "email": "eth@example.test"},
                )
        self.assertEqual(ctx.exception.status_code, 409)
        with patch("app.main.engine", self.engine), patch("app.fees._evm_rpc", return_value={"status": "0x0", "blockNumber": "0x65", "logs": []}):
            with self.assertRaises(HTTPException) as ctx:
                collect_evm_platform_fee(
                    {"chain": "ethereum", "side": "BUY", "trade_id": result["trade_id"],
                     "trade_tx_id": tx_hash, "fee_tx_hash": "0x" + "7" * 64},
                    {"id": "eth-user", "email": "eth@example.test"},
                )
        self.assertEqual(ctx.exception.status_code, 409)
        with Session(self.engine) as db:
            row = db.query(PlatformFee).one()
            self.assertEqual(row.status, "PENDING")
            self.assertFalse(row.onchain_verified)
            self.assertEqual(_fee_summary(db, "eth-user")["total_collected_count"], 0)

    def test_reverted_wrong_sender_or_tampered_evm_swap_is_never_charged(self):
        # Failed transaction: no trade, no fee.
        order, quote, native_atomic = self._order_buy(amount_usd=200, native_price=2000.0)
        with self.assertRaises(HTTPException) as ctx:
            self._confirm_buy(order, quote, native_atomic, tx_hash="0x" + "8" * 64,
                              received_atomic=0, receipt_status="0x0")
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("reverted", str(ctx.exception.detail).lower())
        # Wrong sender: buyer wallet authorization failed.
        with self.assertRaises(HTTPException) as ctx:
            self._confirm_buy(order, quote, native_atomic, tx_hash="0x" + "9" * 64,
                              received_atomic=native_atomic * 1000, sender=OTHER_WALLET)
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertIn("not signed by the connected buyer wallet", str(ctx.exception.detail))
        # Tampered calldata.
        with self.assertRaises(HTTPException) as ctx:
            self._confirm_buy(order, quote, native_atomic, tx_hash="0x" + "a" * 64,
                              received_atomic=native_atomic * 1000, data="0xdeadbeef")
        self.assertEqual(ctx.exception.status_code, 409)
        # Received less than the slippage-protected minimum.
        with self.assertRaises(HTTPException) as ctx:
            self._confirm_buy(order, quote, native_atomic, tx_hash="0x" + "b" * 64,
                              received_atomic=native_atomic * 100)
        self.assertEqual(ctx.exception.status_code, 409)
        with Session(self.engine) as db:
            self.assertEqual(db.query(TradeRecord).count(), 0)
            self.assertEqual(db.query(PlatformFee).count(), 0)

    def test_ethereum_confirmed_sell_uses_actual_proceeds_excluding_gas_and_closes_position(self):
        with Session(self.engine) as db:
            db.add(TradeRecord(user_id="eth-user", external_id="prior-buy", symbol="TST", chain_id="ethereum",
                               token_address=TOKEN, side="BUY", status="OPEN", entry_price=0.2, quantity=1000.0,
                               tx_signature="0x" + "c" * 64, opened_at=datetime.now(timezone.utc)))
            db.commit()
        token_atomic = 400 * 10 ** 18
        native_out = 8 * 10 ** 16  # 0.08 ETH = $160 at $2000
        sell_quote = _sell_quote(TOKEN, token_atomic, native_out, int(native_out * 0.99))
        with patch("app.main.engine", self.engine), \
             patch("app.evm.fetch_native_usd_price", return_value=2000.0), \
             patch("app.evm.fetch_token_metadata", return_value={"symbol": "TST", "name": "Test Token", "logo": None, "pool_address": "pool-1"}), \
             patch("app.evm.has_code", return_value=True), \
             patch("app.evm.erc20_decimals", return_value=18), \
             patch("app.evm.erc20_balance_of", return_value=token_atomic), \
             patch("app.evm.get_swap_quote", return_value=sell_quote):
            prepared = create_evm_trading_order(
                {"chain": "ethereum", "wallet_address": ETH_WALLET, "token_address": TOKEN, "side": "SELL", "token_amount": 400},
                {"id": "eth-user", "email": "eth@example.test"},
            )
        self.assertEqual(prepared["status"], "ORDERED")
        self.assertEqual(prepared["platform_fee"]["fee_amount"], "0.000800000000000000")
        self.assertEqual(prepared["platform_fee"]["fee_usd"], 1.6)
        tx_hash = "0x" + "d" * 64
        gas_cost = 21000 * 10 ** 9
        pre_balance = 10 ** 18
        post_balance = pre_balance - gas_cost + native_out

        def rpc(url, method, params):
            if method == "eth_getTransactionReceipt":
                return {"status": "0x1", "blockNumber": "0x64",
                        "logs": [_transfer_log(TOKEN, ETH_WALLET, POOL, token_atomic)],
                        "gasUsed": hex(21000), "effectiveGasPrice": hex(10 ** 9)}
            if method == "eth_getTransactionByHash":
                return {"from": ETH_WALLET, "to": ROUTER, "input": sell_quote["transaction"]["data"],
                        "value": "0x0", "chainId": "0x1"}
            if method == "eth_getBalance":
                block = params[1].lower()
                return hex(pre_balance) if block == hex(0x63) else hex(post_balance)
            if method == "eth_blockNumber":
                return "0x64"
            raise AssertionError(method)

        with patch("app.main.engine", self.engine), patch("app.fees._evm_rpc", side_effect=rpc):
            result = confirm_evm_trading_order(
                {"order_id": prepared["order_id"], "tx_hash": tx_hash},
                {"id": "eth-user", "email": "eth@example.test"},
            )
        self.assertEqual(result["side"], "SELL")
        self.assertEqual(result["status"], "CLOSED")
        self.assertEqual(result["quantity"], 400.0)
        self.assertAlmostEqual(result["exit_price"], 0.4, places=9)
        self.assertAlmostEqual(result["pnl_usd"], 160.0 - 400.0 * 0.2, places=6)
        # Actual proceeds exclude gas: 0.08 ETH, so 1% = 0.0008 ETH = $1.60.
        self.assertEqual(result["verified_execution"]["native_basis_atomic"], str(native_out))
        fee = result["platform_fee"]
        self.assertEqual(fee["status"], "PENDING")
        self.assertEqual(fee["side"], "SELL")
        self.assertEqual(fee["fee_amount"], "0.000800000000000000")
        self.assertEqual(fee["fee_usd"], 1.6)
        self.assertEqual(int(fee["fee_transaction"]["value"], 16), 8 * 10 ** 14)
        with Session(self.engine) as db:
            open_buy = db.query(TradeRecord).filter_by(external_id="prior-buy").one()
            self.assertEqual(open_buy.status, "OPEN")
            self.assertAlmostEqual(open_buy.quantity, 600.0, places=9)
            sell_row = db.query(TradeRecord).filter_by(external_id=prepared["order_id"]).one()
            self.assertEqual(sell_row.chain_id, "ethereum")
            self.assertEqual(sell_row.status, "CLOSED")
            self.assertEqual(sell_row.tx_signature, tx_hash)
            self.assertEqual(db.query(PlatformFee).filter_by(side="SELL", source="EVM_BUYER_WALLET").count(), 1)

    def test_bsc_token_fee_configuration_calculates_and_collects_fee_in_bep20_token(self):
        with patch.dict(os.environ, {
            "BSC_FEE_TOKEN_ADDRESS": FEE_TOKEN,
            "BSC_FEE_CURRENCY": "USDT",
            "BSC_FEE_DECIMALS": "6",
        }, clear=False):
            status = evm_trading_status()
            self.assertEqual(status["chains"]["bsc"]["fee"]["currency"], "USDT")
            self.assertEqual(status["chains"]["bsc"]["fee"]["token_contract"], FEE_TOKEN)
            self.assertTrue(status["chains"]["bsc"]["configured"])
            # 120 USD of BNB at $600 = 0.2 BNB. Conversion quote: 0.2 BNB = 200 USDT.
            native_atomic = 2 * 10 ** 17
            trade_quote = _buy_quote(BSC_TOKEN, native_atomic, native_atomic * 100, native_atomic * 99)
            trade_quote["chain"] = "bsc"
            trade_quote["chain_id"] = 56
            conversion_quote = {
                "chain": "bsc", "chain_id": 56, "router": "0x AllowanceHolder Swap API v2",
                "sell_token": NATIVE_PSEUDO, "buy_token": FEE_TOKEN,
                "sell_amount": str(native_atomic), "buy_amount": str(200_000_000), "min_buy_amount": str(198_000_000),
                "transaction": {"to": ROUTER, "data": "0xfeeconversion", "value": str(native_atomic), "gas": "200000", "gasPrice": "1000000000"},
                "allowance_issue": None, "allowance_target": None, "expiration": None,
                "block_number": "200", "zid": "zid-fee", "total_network_fee": "1000000000000000",
            }

            def quote_side_effect(chain, sell_token, buy_token, sell_amount, taker, slippage):
                if buy_token.lower() == FEE_TOKEN.lower():
                    return conversion_quote
                return trade_quote

            with patch("app.main.engine", self.engine), \
                 patch("app.evm.fetch_native_usd_price", return_value=600.0), \
                 patch("app.evm.fetch_token_metadata", return_value={"symbol": "BSCX", "name": "BSC Token", "logo": None, "pool_address": "pool-bsc"}), \
                 patch("app.evm.has_code", return_value=True), \
                 patch("app.evm.erc20_decimals", return_value=18), \
                 patch("app.evm.erc20_balance_of", return_value=10 ** 30), \
                 patch("app.evm.get_swap_quote", side_effect=quote_side_effect):
                order = create_evm_trading_order(
                    {"chain": "bsc", "wallet_address": BSC_WALLET, "token_address": BSC_TOKEN, "side": "BUY", "amount_usd": 120},
                    {"id": "eth-user", "email": "eth@example.test"},
                )
                preview = order["platform_fee"]
                self.assertEqual(preview["currency"], "USDT")
                self.assertEqual(preview["fee_amount"], "2.000000")
                self.assertEqual(preview["fee_usd"], 1.2)
                self.assertEqual(preview["receiving_wallet"], BSC_WALLET)
                self.assertTrue(preview.get("conversion", {}).get("converted"))

            tx_hash = "0x" + "e" * 64
            received_atomic = native_atomic * 100

            def rpc(url, method, params):
                if method == "eth_getTransactionReceipt":
                    return {"status": "0x1", "blockNumber": "0xc8",
                            "logs": [_transfer_log(BSC_TOKEN, POOL, BSC_WALLET, received_atomic)],
                            "gasUsed": "0x5208", "effectiveGasPrice": "0x3b9aca00"}
                if method == "eth_getTransactionByHash":
                    return {"from": BSC_WALLET, "to": ROUTER, "input": trade_quote["transaction"]["data"],
                            "value": hex(native_atomic), "chainId": "0x38"}
                if method == "eth_blockNumber":
                    return "0xc8"
                raise AssertionError(method)

            with patch.dict(os.environ, {
                "BSC_FEE_TOKEN_ADDRESS": FEE_TOKEN, "BSC_FEE_CURRENCY": "USDT", "BSC_FEE_DECIMALS": "6",
            }, clear=False), \
                 patch("app.main.engine", self.engine), \
                 patch("app.fees._evm_rpc", side_effect=rpc), \
                 patch("app.evm.get_swap_quote", side_effect=quote_side_effect):
                result = confirm_evm_trading_order(
                    {"order_id": order["order_id"], "tx_hash": tx_hash},
                    {"id": "eth-user", "email": "eth@example.test"},
                )
                fee = result["platform_fee"]
                self.assertEqual(fee["chain"], "bsc")
                self.assertEqual(fee["currency"], "USDT")
                self.assertEqual(fee["token_contract"], FEE_TOKEN)
                self.assertEqual(fee["fee_amount"], "2.000000")
                self.assertEqual(fee["fee_usd"], 1.2)
                self.assertEqual(fee["status"], "PENDING")
                fee_tx = fee["fee_transaction"]
                self.assertEqual(fee_tx["kind"], "ERC20_TRANSFER")
                self.assertEqual(fee_tx["to"], FEE_TOKEN)
                self.assertEqual(fee_tx["from"], BSC_WALLET)
                self.assertEqual(fee_tx["chainId"], "0x38")
                self.assertTrue(fee_tx["data"].startswith("0xa9059cbb"))
                self.assertIn(BSC_WALLET.lower()[2:], fee_tx["data"])
                self.assertEqual(fee["fee_atomic"], 2000000)

                fee_tx_hash = "0x" + "f" * 64
                fee_receipt = {
                    "status": "0x1", "blockNumber": "0xc9",
                    "logs": [_transfer_log(FEE_TOKEN, BSC_WALLET, BSC_WALLET, 2_000_000)],
                }

                def fee_rpc(url, method, params):
                    if method == "eth_getTransactionReceipt":
                        return fee_receipt
                    if method == "eth_getTransactionByHash":
                        return {"to": FEE_TOKEN, "value": "0x0", "from": BSC_WALLET}
                    raise AssertionError(method)

                with patch("app.fees._evm_rpc", side_effect=fee_rpc):
                    collected = collect_evm_platform_fee(
                        {"chain": "bsc", "side": "BUY", "trade_id": result["trade_id"],
                         "trade_tx_id": tx_hash, "fee_tx_hash": fee_tx_hash},
                        {"id": "eth-user", "email": "eth@example.test"},
                    )
            self.assertEqual(collected["platform_fee"]["status"], "COLLECTED")
            self.assertTrue(collected["platform_fee"]["onchain_verified"])
            self.assertEqual(collected["platform_fee"]["fee_tx_id"], fee_tx_hash)
            self.assertEqual(collected["verified"]["received_atomic"], 2_000_000)
            with Session(self.engine) as db:
                summary = _fee_summary(db, "eth-user")
                self.assertEqual(summary["total_collected_count"], 1)
                self.assertEqual(summary["total_collected_usd"], 1.2)

    # ---- Handoff session and cancel ----

    def test_wallet_handoff_code_is_single_use_and_creates_scoped_session(self):
        with patch("app.main.engine", self.engine):
            handoff = create_evm_trade_handoff({"id": "eth-user", "email": "eth@example.test"})
            self.assertTrue(handoff["ok"])
            self.assertTrue(len(handoff["code"]) >= 20)
            exchange = exchange_evm_trade_handoff({"code": handoff["code"]})
            self.assertTrue(exchange["ok"])
            token = exchange["session_token"]
            self.assertTrue(len(token) >= 20)
            with self.assertRaises(HTTPException) as ctx:
                exchange_evm_trade_handoff({"code": handoff["code"]})
            self.assertEqual(ctx.exception.status_code, 409)
            identity = _evm_session_lookup(token)
            self.assertEqual(identity["id"], "eth-user")
            self.assertIsNone(_evm_session_lookup("not-a-real-session"))
        with Session(self.engine) as db:
            self.assertEqual(db.query(EvmWalletSession).count(), 1)
            self.assertNotIn(handoff["code"], [row.code_hash for row in db.query(EvmWalletSession).all()])

    def test_cancel_prepared_evm_order_prevents_confirmation(self):
        order, quote, native_atomic = self._order_buy(amount_usd=100, native_price=2000.0)
        with patch("app.main.engine", self.engine):
            cancelled = cancel_evm_trading_order({"order_id": order["order_id"]}, {"id": "eth-user", "email": "eth@example.test"})
        self.assertEqual(cancelled["status"], "CANCELLED")
        with self.assertRaises(HTTPException) as ctx:
            self._confirm_buy(order, quote, native_atomic, tx_hash="0x" + "2" * 64, received_atomic=native_atomic * 1000)
        self.assertEqual(ctx.exception.status_code, 410)


if __name__ == "__main__":
    unittest.main()
