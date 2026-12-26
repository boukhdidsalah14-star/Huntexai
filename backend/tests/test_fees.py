"""Platform trading fee tests: 1% on confirmed BUY and SELL across Solana, Ethereum and BSC."""
import os
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from solders.hash import Hash
from solders.keypair import Keypair

from app.fees import (
    FEE_BPS,
    FeeNotConfigured,
    FeeVerificationError,
    calculate_fee_amount,
    calculate_fee_usd,
    fee_preview,
    get_chain_fee_config,
    require_chain_fee_config,
    sol_tx_fee_lamports,
    solana_fee_tx_received_lamports,
    verify_evm_fee_transfer,
)
from app.main import (
    Base,
    PlatformFee,
    RiskPolicy,
    SpiderWallet,
    TradeIntent,
    TradeRecord,
    User,
    _fee_row_with_transaction,
    _fee_summary,
    _get_or_create_pending_fee,
    admin_platform_fees,
    collect_evm_platform_fee,
    collect_manual_platform_fee,
    create_trading_order,
    my_platform_fees,
    platform_fee_status,
)
from app.spider_worker import (
    _collect_spider_platform_fee,
    _record_confirmed_trade,
)

SOL_WALLET = str(Keypair().pubkey())
SOL_WALLET_B = str(Keypair().pubkey())
SOL_USER = str(Keypair().pubkey())
SOL_MINT = str(Keypair().pubkey())
ETH_WALLET = "0x" + "1" * 40
BSC_WALLET = "0x" + "2" * 40
ETH_TOKEN = "0x" + "a" * 40
BSC_TOKEN = "0x" + "b" * 40
ETH_RPC = "https://eth.example.invalid"
BSC_RPC = "https://bsc.example.invalid"

SOL_ENV = {
    "SOLANA_FEE_WALLET_ADDRESS": SOL_WALLET,
    "SOLANA_FEE_TOKEN_MINT": "",
    "SOLANA_FEE_CURRENCY": "",
    "SOLANA_FEE_DECIMALS": "",
    "ETH_FEE_WALLET_ADDRESS": "",
    "ETH_FEE_TOKEN_ADDRESS": "",
    "ETH_FEE_CURRENCY": "",
    "ETH_FEE_DECIMALS": "",
    "ETH_RPC_URL": "",
    "BSC_FEE_WALLET_ADDRESS": "",
    "BSC_FEE_TOKEN_ADDRESS": "",
    "BSC_FEE_CURRENCY": "",
    "BSC_FEE_DECIMALS": "",
    "BSC_RPC_URL": "",
    "ADMIN_USER_IDS": "",
    "ADMIN_EMAILS": "",
}


def _fee_tx(fee_wallet, lamports, err=None):
    return {
        "meta": {
            "err": err,
            "preBalances": [5_000_000, 0],
            "postBalances": [4_995_000, int(lamports)],
        },
        "transaction": {
            "signatures": ["f" * 88],
            "message": {
                "accountKeys": [
                    {"pubkey": SOL_WALLET_B, "signer": True},
                    {"pubkey": fee_wallet, "signer": False},
                ]
            },
        },
    }


class FeeConfigTests(unittest.TestCase):
    def test_missing_addresses_report_not_configured_for_all_chains(self):
        with patch.dict(os.environ, {**SOL_ENV, "SOLANA_FEE_WALLET_ADDRESS": ""}, clear=False):
            status = platform_fee_status()
            self.assertEqual(status["fee_bps"], 100)
            self.assertEqual(status["fee_percent"], "1%")
            for chain in ("solana", "ethereum", "bsc"):
                item = status["chains"][chain]
                self.assertFalse(item["configured"])
                self.assertEqual(item["status"], "NOT_CONFIGURED")
                self.assertIsNone(item["receiving_wallet"])
                self.assertTrue(item["reason"])

    def test_valid_chain_configs_use_owner_addresses_without_substitution(self):
        env = {
            **SOL_ENV,
            "SOLANA_FEE_WALLET_ADDRESS": SOL_WALLET,
            "ETH_FEE_WALLET_ADDRESS": ETH_WALLET,
            "ETH_RPC_URL": ETH_RPC,
            "BSC_FEE_WALLET_ADDRESS": BSC_WALLET,
            "BSC_RPC_URL": BSC_RPC,
            "BSC_FEE_TOKEN_ADDRESS": BSC_TOKEN,
            "BSC_FEE_CURRENCY": "USDT",
            "BSC_FEE_DECIMALS": "6",
        }
        with patch.dict(os.environ, env, clear=False):
            sol = get_chain_fee_config("solana")
            eth = get_chain_fee_config("ethereum")
            bsc = get_chain_fee_config("bsc")
            self.assertEqual(sol["status"], "CONFIGURED")
            self.assertEqual(sol["receiving_wallet"], SOL_WALLET)
            self.assertEqual(sol["currency"], "SOL")
            self.assertIsNone(sol["token_contract"])
            self.assertEqual(eth["status"], "CONFIGURED")
            self.assertEqual(eth["receiving_wallet"], ETH_WALLET)
            self.assertEqual(eth["currency"], "ETH")
            self.assertEqual(bsc["status"], "CONFIGURED")
            self.assertEqual(bsc["receiving_wallet"], BSC_WALLET)
            self.assertEqual(bsc["currency"], "USDT")
            self.assertEqual(bsc["token_contract"], BSC_TOKEN)
            self.assertEqual(bsc["decimals"], 6)
            # Never reuse another chain's address when one chain is missing.
            with patch.dict(os.environ, {**env, "ETH_FEE_WALLET_ADDRESS": ""}, clear=False):
                self.assertEqual(get_chain_fee_config("ethereum")["status"], "NOT_CONFIGURED")
                self.assertIsNone(get_chain_fee_config("ethereum")["receiving_wallet"])
                self.assertEqual(get_chain_fee_config("bsc")["receiving_wallet"], BSC_WALLET)

    def test_invalid_address_or_incomplete_token_config_is_not_configured(self):
        with patch.dict(os.environ, {**SOL_ENV, "SOLANA_FEE_WALLET_ADDRESS": "not-a-wallet"}, clear=False):
            self.assertEqual(get_chain_fee_config("solana")["status"], "NOT_CONFIGURED")
        with patch.dict(os.environ, {**SOL_ENV, "ETH_FEE_WALLET_ADDRESS": ETH_WALLET, "ETH_RPC_URL": ETH_RPC}, clear=False):
            self.assertEqual(get_chain_fee_config("ethereum")["status"], "CONFIGURED")
        with patch.dict(os.environ, {
            **SOL_ENV, "ETH_FEE_WALLET_ADDRESS": ETH_WALLET, "ETH_RPC_URL": ETH_RPC,
            "ETH_FEE_TOKEN_ADDRESS": ETH_TOKEN, "ETH_FEE_CURRENCY": "", "ETH_FEE_DECIMALS": "",
        }, clear=False):
            config = get_chain_fee_config("ethereum")
            self.assertEqual(config["status"], "NOT_CONFIGURED")
            self.assertIn("ETH_FEE_CURRENCY", config["reason"])
            self.assertIn("ETH_FEE_DECIMALS", config["reason"])
        with patch.dict(os.environ, {
            **SOL_ENV, "SOLANA_FEE_TOKEN_MINT": SOL_MINT,
        }, clear=False):
            config = get_chain_fee_config("solana")
            self.assertEqual(config["status"], "NOT_CONFIGURED")
            self.assertIn("SOLANA_FEE_CURRENCY", config["reason"])
            self.assertIn("SOLANA_FEE_DECIMALS", config["reason"])

    def test_require_chain_fee_config_raises_not_configured(self):
        with patch.dict(os.environ, {**SOL_ENV, "SOLANA_FEE_WALLET_ADDRESS": ""}, clear=False):
            with self.assertRaises(FeeNotConfigured):
                require_chain_fee_config("solana")


class FeeCalculationTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, SOL_ENV, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_solana_buy_and_sell_are_one_percent_of_actual_amount(self):
        self.assertEqual(calculate_fee_amount("10", "solana"), Decimal("0.100000000"))
        self.assertEqual(calculate_fee_amount("2.5", "solana"), Decimal("0.025000000"))
        self.assertEqual(sol_tx_fee_lamports(2_000_000_000), 20_000_000)
        self.assertEqual(sol_tx_fee_lamports(100_000), 1_000)

    def test_solana_rounding_rounds_down_to_lamports_never_overcharges(self):
        # 999,999 lamports = 0.000999999 SOL. 1% = 9,999.99 lamports -> 9,999 lamports.
        self.assertEqual(sol_tx_fee_lamports(999_999), 9_999)
        self.assertEqual(calculate_fee_amount("0.000999999", "solana"), Decimal("0.000009999"))
        self.assertEqual(sol_tx_fee_lamports(99), 0)
        self.assertEqual(sol_tx_fee_lamports(0), 0)
        with self.assertRaises(ValueError):
            calculate_fee_amount("-1", "solana")

    def test_ethereum_and_bsc_buy_and_sell_are_one_percent_with_18_decimals(self):
        one_ether = Decimal("1")
        self.assertEqual(calculate_fee_amount(one_ether, "ethereum"), Decimal("0.010000000000000000"))
        self.assertEqual(calculate_fee_amount("0.5", "bsc"), Decimal("0.005000000000000000"))
        wei_one_percent = Decimal("0.01") * (Decimal(10) ** 18)
        self.assertEqual(calculate_fee_amount(Decimal(123456789012345678) / Decimal(10) ** 18, "bsc"),
                         Decimal(int(Decimal(123456789012345678) / 100)) / Decimal(10) ** 18)
        self.assertEqual(calculate_fee_amount(Decimal(99) / Decimal(10) ** 18, "ethereum"), Decimal(0))
        self.assertEqual(calculate_fee_amount(Decimal(100) / Decimal(10) ** 18, "ethereum"), Decimal("0.000000000000000001"))
        self.assertGreater(wei_one_percent, 0)

    def test_fee_usd_uses_collected_fee_amount_and_rounds_for_display(self):
        self.assertEqual(calculate_fee_usd("0.00099995", 100), 0.10)
        self.assertEqual(calculate_fee_usd("0.02", 100), 2.0)
        self.assertEqual(calculate_fee_usd("0.01", 2000), 20.0)

    def test_preview_discloses_one_percent_buy_and_sell_before_confirmation(self):
        buy = fee_preview("solana", "BUY", "2", 100, estimated=True)
        self.assertEqual(buy["fee_bps"], FEE_BPS)
        self.assertEqual(buy["fee_percent"], "1%")
        self.assertEqual(buy["side"], "BUY")
        self.assertEqual(buy["fee_amount"], "0.020000000")
        self.assertEqual(buy["fee_usd"], 2.0)
        self.assertEqual(buy["receiving_wallet"], SOL_WALLET)
        self.assertTrue(buy["estimated"])
        self.assertIn("1%", buy["notice"])
        sell = fee_preview("ethereum", "SELL", "1", 2000, estimated=True)
        self.assertEqual(sell["side"], "SELL")
        self.assertEqual(sell["fee_amount"], "0.010000000000000000")
        self.assertEqual(sell["fee_usd"], 20.0)
        self.assertEqual(sell["status"], "NOT_CONFIGURED")


class FeeDatabaseAndManualCollectionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.env = patch.dict(os.environ, {**SOL_ENV, "SOLANA_FEE_WALLET_ADDRESS": SOL_WALLET}, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.engine.dispose)

    def _pending(self):
        config = require_chain_fee_config("solana")
        with Session(self.engine) as db:
            row = _get_or_create_pending_fee(
                db, "user-1", "trade-1", "trade-tx-1", "solana", "BUY", "MANUAL_PHANTOM",
                9.9995, Decimal("0.00099995"), 0.10, config,
            )
            db.commit()
            row_id = row.id
        return row_id

    def test_confirmed_onchain_solana_fee_is_collected_and_recorded_once(self):
        self._pending()

        def rpc(method, params):
            if method == "sendTransaction":
                return "fee-signature-1"
            if method == "getTransaction":
                return _fee_tx(SOL_WALLET, 999_950)
            raise AssertionError("Unexpected RPC method: " + method)

        with patch("app.main.engine", self.engine), patch("app.main._solana_rpc", side_effect=rpc):
            result = collect_manual_platform_fee(
                {"trade_id": "trade-1", "signed_transaction": "x" * 120},
                {"id": "user-1", "email": None},
            )
            self.assertTrue(result["ok"])
            self.assertFalse(result["already_collected"])
            fee = result["platform_fee"]
            self.assertEqual(fee["status"], "COLLECTED")
            self.assertTrue(fee["onchain_verified"])
            self.assertEqual(fee["fee_tx_id"], "fee-signature-1")
            self.assertEqual(fee["fee_amount"], "0.00099995")
            self.assertEqual(fee["currency"], "SOL")
            self.assertEqual(fee["chain"], "solana")
            self.assertEqual(fee["side"], "BUY")
            self.assertEqual(fee["receiving_wallet"], SOL_WALLET)
            self.assertEqual(fee["trade_id"], "trade-1")
            self.assertIsNotNone(fee["collected_at"])
            # Retry must never record or charge the same trade twice.
            again = collect_manual_platform_fee(
                {"trade_id": "trade-1", "signed_transaction": "x" * 120},
                {"id": "user-1", "email": None},
            )
            self.assertTrue(again["already_collected"])
        with Session(self.engine) as db:
            rows = db.query(PlatformFee).all()
            self.assertEqual(len(rows), 1)
            summary = _fee_summary(db, "user-1")
            self.assertEqual(summary["total_collected_count"], 1)
            self.assertEqual(summary["total_collected_usd"], 0.10)

    def test_failed_or_underpaid_solana_fee_transaction_is_not_charged(self):
        self._pending()
        with self.assertRaises(FeeVerificationError):
            solana_fee_tx_received_lamports(_fee_tx(SOL_WALLET, 999_950, err={"InstructionError": [0, "Custom"]}), SOL_WALLET, 999_950)
        with self.assertRaises(FeeVerificationError):
            solana_fee_tx_received_lamports(_fee_tx(SOL_WALLET, 500_000), SOL_WALLET, 999_950)
        with self.assertRaises(FeeVerificationError):
            solana_fee_tx_received_lamports(None, SOL_WALLET, 999_950)

        for fake_tx in (_fee_tx(SOL_WALLET, 500_000), _fee_tx(SOL_WALLET, 999_950, err={"InstructionError": [0, "Custom"]})):
            with patch("app.main.engine", self.engine), patch(
                "app.main._solana_rpc",
                side_effect=lambda method, params, tx=fake_tx: "fee-signature-bad" if method == "sendTransaction" else tx if method == "getTransaction" else None,
            ):
                with self.assertRaises(HTTPException) as ctx:
                    collect_manual_platform_fee(
                        {"trade_id": "trade-1", "signed_transaction": "x" * 120},
                        {"id": "user-1", "email": None},
                    )
                self.assertEqual(ctx.exception.status_code, 409)
        with Session(self.engine) as db:
            row = db.query(PlatformFee).one()
            self.assertEqual(row.status, "PENDING")
            self.assertFalse(row.onchain_verified)
            self.assertEqual(_fee_summary(db, "user-1")["total_collected_count"], 0)

    def test_manual_order_shows_one_percent_fee_disclosure_before_confirmation(self):
        with Session(self.engine) as db:
            db.add(User(id="buyer", email="buyer@example.test", paid_until=datetime.now(timezone.utc) + timedelta(days=30)))
            db.add(RiskPolicy(user_id="buyer", max_trade_usd=500.0, max_open_positions=3, daily_loss_limit_usd=50.0, daily_profit_target_usd=100.0))
            db.commit()
        def rpc(method, params):
            if method == "getTokenSupply":
                return {"value": {"decimals": 6}}
            raise AssertionError("Unexpected RPC method: " + method)
        with patch("app.main.engine", self.engine), \
             patch("app.main._solana_rpc", side_effect=rpc), \
             patch("app.main._sol_usd_price", return_value=100.0), \
             patch("app.main._dex_pair", return_value={"baseToken": {"symbol": "TST", "name": "Test"}, "pairAddress": "pool-1"}), \
             patch("app.main._json_request", return_value={"transaction": "unsigned-swap-tx", "requestId": "req-1", "outAmount": "1000000", "feeBps": 10}):
            result = create_trading_order(
                {"wallet_address": SOL_WALLET_B, "token_mint": SOL_MINT, "side": "BUY", "amount_usd": 200},
                {"id": "buyer", "email": "buyer@example.test"},
            )
        fee = result["platform_fee"]
        self.assertEqual(fee["fee_bps"], 100)
        self.assertEqual(fee["fee_percent"], "1%")
        self.assertEqual(fee["fee_amount"], "0.020000000")
        self.assertEqual(fee["fee_usd"], 2.0)
        self.assertEqual(fee["receiving_wallet"], SOL_WALLET)
        self.assertTrue(fee["configured"])
        self.assertTrue(fee["estimated"])
        self.assertEqual(fee["side"], "BUY")
        with Session(self.engine) as db:
            self.assertEqual(db.query(TradeIntent).count(), 1)

    def test_order_is_blocked_when_solana_fee_wallet_is_not_configured(self):
        with patch.dict(os.environ, {"SOLANA_FEE_WALLET_ADDRESS": ""}, clear=False):
            with patch("app.main.engine", self.engine):
                with self.assertRaises(HTTPException) as ctx:
                    create_trading_order(
                        {"wallet_address": SOL_WALLET_B, "token_mint": SOL_MINT, "side": "BUY", "amount_usd": 10},
                        {"id": "buyer", "email": "buyer@example.test"},
                    )
            self.assertEqual(ctx.exception.status_code, 503)
            self.assertIn("NOT CONFIGURED", str(ctx.exception.detail))

    def test_pending_fee_row_is_not_counted_as_collected_in_reporting(self):
        self._pending()
        with Session(self.engine) as db:
            summary = _fee_summary(db, "user-1")
            self.assertEqual(summary["total_collected_count"], 0)
            self.assertEqual(summary["total_collected_usd"], 0.0)
            self.assertEqual(summary["pending_count"], 1)


class SpiderWalletFeeTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.env = patch.dict(os.environ, {**SOL_ENV, "SOLANA_FEE_WALLET_ADDRESS": SOL_WALLET}, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.engine.dispose)
        with Session(self.engine) as db:
            db.add(SpiderWallet(user_id="spider-user", provider_wallet_id="privy-wallet-1", public_address=SOL_WALLET_B, status="ACTIVE"))
            db.commit()

    def _run_fee_collection(self, side, fee_info, trade_signature):
        def rpc(method, params):
            if method == "getLatestBlockhash":
                return {"value": {"blockhash": str(Hash.default())}}
            if method == "getTransaction":
                fee_lamports = sol_tx_fee_lamports(fee_info["executed_sol_atomic"])
                return _fee_tx(SOL_WALLET, fee_lamports)
            raise AssertionError("Unexpected RPC method: " + method)
        with patch("app.spider_worker.engine", self.engine), \
             patch("app.spider_worker._solana_rpc", side_effect=rpc), \
             patch("app.spider_worker._privy_rpc", return_value={"data": {"signature": "spider-fee-sig"}}), \
             patch("app.spider_worker._wait_for_confirmation", return_value={"confirmationStatus": "confirmed"}):
            _collect_spider_platform_fee("spider-user", SOL_WALLET_B, side, trade_signature, fee_info)
            # Second call must be idempotent.
            _collect_spider_platform_fee("spider-user", SOL_WALLET_B, side, trade_signature, fee_info)

    def test_spider_buy_fee_uses_confirmed_sol_spent_excluding_network_gas(self):
        signal = {"tokenAddress": SOL_MINT, "symbol": "FILL"}
        buy_tx = {
            "transaction": {"message": {"accountKeys": [{"pubkey": SOL_WALLET_B, "signer": True}]}},
            "meta": {
                "preBalances": [1_000_000_000], "postBalances": [900_000_000], "fee": 5000,
                "preTokenBalances": [],
                "postTokenBalances": [{"owner": SOL_WALLET_B, "mint": SOL_MINT, "uiTokenAmount": {"uiAmountString": "1000"}}],
            },
        }
        with patch("app.spider_worker.engine", self.engine):
            fee_info = _record_confirmed_trade("spider-user", SOL_WALLET_B, signal, "BUY", "buy-tx-sig", 10.0, buy_tx, 100.0)
        # Spent 100,000,000 lamports including 5,000 network fee -> 99,995,000 actual buy amount -> 999,950 fee.
        self.assertEqual(fee_info["executed_sol_atomic"], 99_995_000)
        self._run_fee_collection("BUY", fee_info, "buy-tx-sig")
        with Session(self.engine) as db:
            rows = db.query(PlatformFee).all()
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.status, "COLLECTED")
            self.assertTrue(row.onchain_verified)
            self.assertEqual(row.chain, "solana")
            self.assertEqual(row.side, "BUY")
            self.assertEqual(row.source, "SPIDER_WALLET")
            self.assertEqual(row.fee_amount, "0.00099995")
            self.assertEqual(row.fee_usd, 0.10)
            self.assertEqual(row.receiving_wallet, SOL_WALLET)
            self.assertEqual(row.fee_tx_id, "spider-fee-sig")
            self.assertEqual(row.trade_id, str(fee_info["trade_ids"][0]))
            self.assertIsNotNone(row.collected_at)
            self.assertEqual(_fee_summary(db, "spider-user")["total_collected_count"], 1)

    def test_spider_sell_fee_uses_actual_confirmed_sell_proceeds(self):
        signal = {"tokenAddress": SOL_MINT, "symbol": "FILL"}
        buy_tx = {
            "transaction": {"message": {"accountKeys": [{"pubkey": SOL_WALLET_B, "signer": True}]}},
            "meta": {
                "preBalances": [1_000_000_000], "postBalances": [900_000_000], "fee": 5000,
                "preTokenBalances": [],
                "postTokenBalances": [{"owner": SOL_WALLET_B, "mint": SOL_MINT, "uiTokenAmount": {"uiAmountString": "1000"}}],
            },
        }
        sell_tx = {
            "transaction": {"message": {"accountKeys": [{"pubkey": SOL_WALLET_B, "signer": True}]}},
            "meta": {
                "preBalances": [900_000_000], "postBalances": [1_100_000_000], "fee": 5000,
                "preTokenBalances": [{"owner": SOL_WALLET_B, "mint": SOL_MINT, "uiTokenAmount": {"uiAmountString": "1000"}}],
                "postTokenBalances": [],
            },
        }
        with patch("app.spider_worker.engine", self.engine):
            _record_confirmed_trade("spider-user", SOL_WALLET_B, signal, "BUY", "buy-tx-sig-2", 10.0, buy_tx, 100.0)
            fee_info = _record_confirmed_trade("spider-user", SOL_WALLET_B, signal, "SELL", "sell-tx-sig", 0.0, sell_tx, 100.0)
        # Actual proceeds = 200,000,000 + 5,000 network fee = 200,005,000 lamports -> 2,000,050 fee.
        self.assertEqual(fee_info["executed_sol_atomic"], 200_005_000)
        self.assertEqual(sol_tx_fee_lamports(fee_info["executed_sol_atomic"]), 2_000_050)
        self._run_fee_collection("SELL", fee_info, "sell-tx-sig")
        with Session(self.engine) as db:
            sell_fee = db.query(PlatformFee).filter_by(side="SELL").one()
            self.assertEqual(sell_fee.status, "COLLECTED")
            self.assertEqual(sell_fee.fee_amount, "0.00200005")
            self.assertEqual(sell_fee.fee_usd, 0.20)
            self.assertEqual(sell_fee.side, "SELL")
            self.assertEqual(sell_fee.fee_tx_id, "spider-fee-sig")

    def test_spider_fee_collection_failure_keeps_pending_and_never_fakes_collection(self):
        fee_info = {"trade_ids": [7], "side": "BUY", "executed_sol_atomic": 100_000_000,
                    "executed_usd": 10.0, "sol_price_usd": 100.0, "already_recorded": False}
        # Simulate on-chain failure: transaction reports an error.
        def rpc(method, params):
            if method == "getLatestBlockhash":
                return {"value": {"blockhash": str(Hash.default())}}
            if method == "getTransaction":
                return _fee_tx(SOL_WALLET, 1_000_000, err={"InstructionError": [0, "Custom"]})
            raise AssertionError("Unexpected RPC method: " + method)
        with patch("app.spider_worker.engine", self.engine), \
             patch("app.spider_worker._solana_rpc", side_effect=rpc), \
             patch("app.spider_worker._privy_rpc", return_value={"data": {"signature": "spider-fee-bad"}}), \
             patch("app.spider_worker._wait_for_confirmation", return_value={"confirmationStatus": "confirmed"}):
            _collect_spider_platform_fee("spider-user", SOL_WALLET_B, "BUY", "buy-tx-fail", fee_info)
        with Session(self.engine) as db:
            row = db.query(PlatformFee).one()
            self.assertEqual(row.status, "PENDING")
            self.assertFalse(row.onchain_verified)
            self.assertIn("failed on-chain", row.error)
            self.assertEqual(_fee_summary(db, "spider-user")["total_collected_count"], 0)

    def test_sell_cannot_charge_failed_transaction(self):
        signal = {"tokenAddress": SOL_MINT, "symbol": "FILL"}
        failed_tx = {
            "transaction": {"message": {"accountKeys": [{"pubkey": SOL_WALLET_B, "signer": True}]}},
            "meta": {"err": {"InstructionError": [0, "Custom"]}, "preBalances": [900_000_000], "postBalances": [900_000_000], "fee": 5000},
        }
        with patch("app.spider_worker.engine", self.engine):
            with self.assertRaises(RuntimeError):
                _record_confirmed_trade("spider-user", SOL_WALLET_B, signal, "SELL", "failed-tx-sig", 0.0, failed_tx, 100.0)


class EvmFeeTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.env = patch.dict(os.environ, {
            **SOL_ENV,
            "SOLANA_FEE_WALLET_ADDRESS": SOL_WALLET,
            "ETH_FEE_WALLET_ADDRESS": ETH_WALLET,
            "ETH_RPC_URL": ETH_RPC,
            "BSC_FEE_WALLET_ADDRESS": BSC_WALLET,
            "BSC_RPC_URL": BSC_RPC,
            "BSC_FEE_TOKEN_ADDRESS": BSC_TOKEN,
            "BSC_FEE_CURRENCY": "USDT",
            "BSC_FEE_DECIMALS": "6",
        }, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.engine.dispose)

    def test_ethereum_confirmed_buy_fee_collection_and_duplicate_prevention(self):
        fee_atomic = 20_000_000_000_000_000  # 1% of 2 ETH actual BUY amount
        receipt = {"status": "0x1", "blockNumber": "0x64", "logs": []}
        tx = {"to": ETH_WALLET, "value": hex(fee_atomic)}

        def rpc(url, method, params):
            self.assertEqual(url, ETH_RPC)
            if method == "eth_getTransactionReceipt":
                return receipt
            if method == "eth_getTransactionByHash":
                return tx
            raise AssertionError(method)

        with patch("app.main.engine", self.engine), patch("app.fees._evm_rpc", side_effect=rpc):
            result = collect_evm_platform_fee({
                "chain": "ethereum", "side": "BUY", "trade_id": "eth-trade-1",
                "trade_tx_id": "0x" + "1" * 64, "fee_tx_hash": "0x" + "3" * 64,
                "executed_amount": "2", "price_usd": 2000,
            }, {"id": "eth-user", "email": None})
            self.assertFalse(result["already_recorded"])
            fee = result["platform_fee"]
            self.assertEqual(fee["chain"], "ethereum")
            self.assertEqual(fee["side"], "BUY")
            self.assertEqual(fee["fee_amount"], "0.020000000000000000")
            self.assertEqual(fee["currency"], "ETH")
            self.assertEqual(fee["fee_usd"], 40.0)
            self.assertEqual(fee["receiving_wallet"], ETH_WALLET)
            self.assertEqual(fee["fee_tx_id"], "0x" + "3" * 64)
            self.assertEqual(fee["status"], "COLLECTED")
            self.assertTrue(fee["onchain_verified"])
            self.assertIsNotNone(fee["collected_at"])
            again = collect_evm_platform_fee({
                "chain": "ethereum", "side": "BUY", "trade_id": "eth-trade-1",
                "trade_tx_id": "0x" + "1" * 64, "fee_tx_hash": "0x" + "3" * 64,
                "executed_amount": "2", "price_usd": 2000,
            }, {"id": "eth-user", "email": None})
            self.assertTrue(again["already_recorded"])
        with Session(self.engine) as db:
            self.assertEqual(db.query(PlatformFee).count(), 1)
            self.assertEqual(_fee_summary(db)["total_collected_usd"], 40.0)

    def test_bsc_confirmed_sell_fee_collection_with_token_contract(self):
        fee_atomic = 10_000_000  # 1% of 1000 USDT sold, 6 decimals
        to_topic = "0x" + "0" * 24 + BSC_WALLET[2:].lower()
        receipt = {
            "status": "0x1", "blockNumber": "0x65",
            "logs": [
                {"address": BSC_TOKEN.lower(), "topics": [
                    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
                    "0x" + "0" * 24 + "9" * 40, to_topic,
                ], "data": hex(fee_atomic)},
                # Unrelated token log must be ignored.
                {"address": ("0x" + "c" * 40), "topics": [
                    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
                    "0x" + "0" * 24 + "9" * 40, to_topic,
                ], "data": hex(999_999_999)},
            ],
        }

        def rpc(url, method, params):
            self.assertEqual(url, BSC_RPC)
            if method == "eth_getTransactionReceipt":
                return receipt
            if method == "eth_getTransactionByHash":
                return {"to": BSC_TOKEN, "value": "0x0"}
            raise AssertionError(method)

        with patch("app.main.engine", self.engine), patch("app.fees._evm_rpc", side_effect=rpc):
            result = collect_evm_platform_fee({
                "chain": "bsc", "side": "SELL", "trade_id": "bsc-trade-1",
                "trade_tx_id": "0x" + "4" * 64, "fee_tx_hash": "0x" + "5" * 64,
                "executed_amount": "1000", "price_usd": 1,
            }, {"id": "bsc-user", "email": None})
        fee = result["platform_fee"]
        self.assertEqual(fee["chain"], "bsc")
        self.assertEqual(fee["side"], "SELL")
        self.assertEqual(fee["currency"], "USDT")
        self.assertEqual(fee["token_contract"], BSC_TOKEN)
        self.assertEqual(fee["fee_amount"], "10.000000")
        self.assertEqual(fee["fee_usd"], 10.0)
        self.assertEqual(fee["receiving_wallet"], BSC_WALLET)
        self.assertEqual(fee["status"], "COLLECTED")
        self.assertTrue(result["verified"]["verified"])
        self.assertEqual(result["verified"]["received_atomic"], 10_000_000)

    def test_reverted_or_underpaid_evm_fee_is_never_charged(self):
        with patch("app.fees._evm_rpc", return_value={"status": "0x0", "blockNumber": "0x1", "logs": []}):
            with self.assertRaises(FeeVerificationError):
                verify_evm_fee_transfer("ethereum", "0x" + "6" * 64, 20_000_000_000_000_000)
        receipt = {"status": "0x1", "blockNumber": "0x1", "logs": []}
        underpaid = {"to": ETH_WALLET, "value": hex(1)}  # far below 1%

        def rpc(url, method, params):
            return receipt if method == "eth_getTransactionReceipt" else underpaid

        with patch("app.main.engine", self.engine), patch("app.fees._evm_rpc", side_effect=rpc):
            with self.assertRaises(HTTPException) as ctx:
                collect_evm_platform_fee({
                    "chain": "ethereum", "side": "SELL", "trade_id": "eth-trade-bad",
                    "trade_tx_id": "0x" + "7" * 64, "fee_tx_hash": "0x" + "8" * 64,
                    "executed_amount": "2", "price_usd": 2000,
                }, {"id": "eth-user", "email": None})
            self.assertEqual(ctx.exception.status_code, 409)
        with Session(self.engine) as db:
            self.assertEqual(db.query(PlatformFee).count(), 0)

    def test_evm_collection_reports_not_configured_when_address_missing(self):
        with patch.dict(os.environ, {"ETH_FEE_WALLET_ADDRESS": ""}, clear=False):
            with patch("app.main.engine", self.engine):
                with self.assertRaises(HTTPException) as ctx:
                    collect_evm_platform_fee({
                        "chain": "ethereum", "side": "BUY", "trade_id": "eth-trade-2",
                        "trade_tx_id": "0x" + "9" * 64, "fee_tx_hash": "0x" + "a" * 64,
                        "executed_amount": "1", "price_usd": 2000,
                    }, {"id": "eth-user", "email": None})
            self.assertEqual(ctx.exception.status_code, 503)
            self.assertIn("NOT CONFIGURED", str(ctx.exception.detail))


class FeeReportingTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.env = patch.dict(os.environ, {
            **SOL_ENV, "SOLANA_FEE_WALLET_ADDRESS": SOL_WALLET,
            "ETH_FEE_WALLET_ADDRESS": ETH_WALLET, "ETH_RPC_URL": ETH_RPC,
            "BSC_FEE_WALLET_ADDRESS": BSC_WALLET, "BSC_RPC_URL": BSC_RPC,
            "ADMIN_USER_IDS": "admin-1",
        }, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.engine.dispose)
        with Session(self.engine) as db:
            db.add(PlatformFee(user_id="alice", trade_id="1", trade_tx_id="tx-sol", fee_tx_id="fee-sol", chain="solana",
                               side="BUY", source="MANUAL_PHANTOM", amount_usd=100.0, fee_amount="0.01",
                               fee_usd=1.0, currency="SOL", receiving_wallet=SOL_WALLET, decimals=9,
                               status="COLLECTED", onchain_verified=True, collected_at=datetime.now(timezone.utc)))
            db.add(PlatformFee(user_id="alice", trade_id="2", trade_tx_id="tx-eth", fee_tx_id="fee-eth", chain="ethereum",
                               side="SELL", source="EVM_TRADE", amount_usd=1000.0, fee_amount="0.1",
                               fee_usd=2.5, currency="ETH", receiving_wallet=ETH_WALLET, decimals=18,
                               status="COLLECTED", onchain_verified=True, collected_at=datetime.now(timezone.utc)))
            db.add(PlatformFee(user_id="bob", trade_id="3", trade_tx_id="tx-bsc", fee_tx_id="fee-bsc", chain="bsc",
                               side="BUY", source="EVM_TRADE", amount_usd=500.0, fee_amount="5",
                               fee_usd=5.0, currency="USDT", receiving_wallet=BSC_WALLET, decimals=6,
                               status="COLLECTED", onchain_verified=True, collected_at=datetime.now(timezone.utc)))
            db.add(PlatformFee(user_id="alice", trade_id="4", trade_tx_id="tx-pending", chain="solana",
                               side="SELL", source="MANUAL_PHANTOM", amount_usd=50.0, fee_amount="0.005",
                               fee_usd=0.5, currency="SOL", receiving_wallet=SOL_WALLET, decimals=9,
                               status="PENDING", onchain_verified=False))
            db.commit()

    def test_my_fee_history_and_totals_are_scoped_to_user_and_collected_only(self):
        with patch("app.main.engine", self.engine):
            result = my_platform_fees(identity={"id": "alice", "email": None})
        self.assertEqual(result["total_collected_count"], 2)
        self.assertEqual(result["total_collected_usd"], 3.5)
        self.assertEqual(result["pending_count"], 1)
        self.assertEqual(result["count"], 3)
        self.assertEqual(len(result["items"]), 3)
        self.assertEqual({item["chain"] for item in result["items"]}, {"solana", "ethereum"})
        by_chain = {item["chain"]: item for item in result["total_collected_by_chain"]}
        self.assertEqual(by_chain["solana"]["count"], 1)
        self.assertEqual(by_chain["ethereum"]["count"], 1)
        self.assertNotIn("bsc", by_chain)

    def test_admin_reporting_requires_configured_admin_and_reports_all_users(self):
        with patch("app.main.engine", self.engine):
            result = admin_platform_fees(identity={"id": "admin-1", "email": None})
            self.assertEqual(result["total_collected_count"], 3)
            self.assertEqual(result["total_collected_usd"], 8.5)
            self.assertEqual(result["count"], 4)
            with self.assertRaises(HTTPException) as ctx:
                admin_platform_fees(identity={"id": "alice", "email": "alice@example.test"})
            self.assertEqual(ctx.exception.status_code, 403)
        with patch.dict(os.environ, {"ADMIN_USER_IDS": "", "ADMIN_EMAILS": ""}, clear=False):
            with patch("app.main.engine", self.engine):
                with self.assertRaises(HTTPException) as ctx:
                    admin_platform_fees(identity={"id": "admin-1", "email": None})
                self.assertEqual(ctx.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
