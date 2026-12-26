import unittest
from unittest.mock import patch
from types import SimpleNamespace
import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.crawler import _pair_token, _normalise_profile, _score_token
from app.main import Base, RiskPolicy, TradeIntent, SpiderExecution, TradeRecord, User, entitlement, _risk_guard, _trial_due_slots, _high_priority_trial_signals, _stripe_signature_ok, _build_unsigned_spider_transfer, app, health, _extract_solana_mints
from app.spider_worker import _token_delta, _wallet_sol_delta, _record_confirmed_trade, _execute_signal
from solders.hash import Hash
from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.transaction import Transaction
import base64
import os


def _registered_routes(items):
    """Collect routes from flat routers and Starlette 1.x lazy included routers."""
    routes = set()
    for route in items:
        nested = getattr(route, "original_router", None)
        if nested is not None:
            routes |= _registered_routes(getattr(nested, "routes", None) or [])
            continue
        path = getattr(route, "path", None)
        if not path or path.startswith(("/openapi", "/docs", "/redoc")):
            continue
        for method in (getattr(route, "methods", None) or set()):
            routes.add((method, path))
    return routes


class CrawlerCoreTests(unittest.TestCase):
    def test_score_is_bounded_and_has_disclaimer(self):
        result = _score_token({
            "liquidityUsd": 150000,
            "volume24h": 300000,
            "change24h": 12,
            "buys1h": 120,
            "sells1h": 60,
            "ageMinutes": 2000,
        })
        self.assertGreaterEqual(result["opportunityScore"], 0)
        self.assertLessEqual(result["opportunityScore"], 100)
        self.assertGreaterEqual(result["riskScore"], 0)
        self.assertLessEqual(result["riskScore"], 100)
        self.assertIn("not a forecast", result["scoreDisclaimer"])

    def test_missing_market_evidence_lowers_confidence(self):
        result = _score_token({})
        self.assertEqual(result["analysisConfidence"], "low")
        self.assertIn("scoreDisclaimer", result)

    def test_pair_normalisation_preserves_market_identity(self):
        token = _pair_token({
            "chainId": "solana",
            "pairAddress": "pool123",
            "baseToken": {"address": "mint123", "name": "Example", "symbol": "EX"},
            "quoteToken": {"address": "sol", "symbol": "SOL"},
            "priceUsd": "0.25",
            "liquidity": {"usd": 50000},
        })
        self.assertEqual(token["chainId"], "solana")
        self.assertEqual(token["tokenAddress"], "mint123")
        self.assertEqual(token["pairAddress"], "pool123")
        self.assertEqual(token["priceUsd"], "0.25")

    def test_profile_normalisation_uses_public_profile_fields(self):
        token = _normalise_profile({
            "chainId": "solana",
            "tokenAddress": "mint123",
            "name": "Example",
            "symbol": "EX",
            "icon": "https://example.invalid/logo.png",
        }, "test")
        self.assertEqual(token["tokenAddress"], "mint123")
        self.assertEqual(token["symbol"], "EX")
        self.assertEqual(token["source"], "test")


class ApiSmokeTests(unittest.TestCase):
    def test_health_payload(self):
        self.assertEqual(health(), {"ok": True, "service": "huntx-ai-api"})

    def test_important_routes_are_registered(self):
        routes = _registered_routes(app.routes)
        expected = {
            ("GET", "/health"),
            ("GET", "/crawler/scan"),
            ("GET", "/crawler/search"),
            ("GET", "/crawler/chart/{chain_id}/{pool_address}"),
            ("GET", "/crawler/signals/live"),
            ("GET", "/me/entitlements"),
            ("POST", "/me/billing/checkout"),
            ("GET", "/me/billing/status"),
            ("POST", "/me/billing/portal"),
            ("GET", "/me/spider-wallet"),
            ("POST", "/me/spider-wallet/create"),
            ("POST", "/me/spider-wallet/withdraw"),
            ("PUT", "/me/spider-wallet/automation"),
            ("POST", "/me/spider-wallet/pause"),
            ("POST", "/me/push/register"),
            ("DELETE", "/me/push/register"),
            ("POST", "/me/assistant/chat"),
            ("POST", "/webhooks/stripe"),
            ("GET", "/me/trial/recommendations"),
            ("GET", "/me/risk-settings"),
            ("PUT", "/me/risk-settings"),
            ("POST", "/me/trading/order"),
            ("POST", "/me/trading/execute"),
            ("GET", "/me/signals/history"),
            ("GET", "/me/trades"),
            ("GET", "/fees/status"),
            ("GET", "/me/fees"),
            ("GET", "/admin/fees"),
            ("POST", "/me/trading/fees/collect"),
            ("POST", "/me/fees/evm/collect"),
            ("GET", "/trading/evm/status"),
            ("GET", "/evm-trade.html"),
            ("POST", "/me/trading/evm/handoff"),
            ("POST", "/trading/evm/handoff/exchange"),
            ("POST", "/me/trading/evm/order"),
            ("POST", "/me/trading/evm/cancel"),
            ("POST", "/me/trading/evm/confirm"),
        }
        self.assertTrue(expected.issubset(routes), f"Missing routes: {expected - routes}")

    def test_trial_signal_slots_follow_each_users_local_timezone(self):
        utc_now = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
        new_york = utc_now.astimezone(ZoneInfo("America/New_York"))
        tokyo = utc_now.astimezone(ZoneInfo("Asia/Tokyo"))
        self.assertEqual(_trial_due_slots(new_york), [])
        self.assertEqual(_trial_due_slots(tokyo), ["10:00", "19:00"])

    def test_trial_recommendations_require_real_high_liquidity_clean_long_setups(self):
        payload = {"signals": [
            {"symbol":"GOOD","tokenAddress":"mint-good","chainId":"solana","setup":"LONG_SETUP","liquidityUsd":90000,"volume24h":80000,"priceUsd":0.01,"riskFlags":[]},
            {"symbol":"GOOD-DUP","tokenAddress":"mint-good","chainId":"solana","setup":"LONG_SETUP","liquidityUsd":85000,"volume24h":75000,"priceUsd":0.01,"riskFlags":[]},
            {"symbol":"SECOND","tokenAddress":"mint-second","chainId":"solana","setup":"LONG_SETUP","liquidityUsd":70000,"volume24h":60000,"priceUsd":0.02,"riskFlags":[]},
            {"symbol":"LOWVOL","setup":"LONG_SETUP","liquidityUsd":90000,"volume24h":1000,"priceUsd":0.01,"riskFlags":[]},
            {"symbol":"FLAGGED","setup":"LONG_SETUP","liquidityUsd":90000,"volume24h":80000,"priceUsd":0.01,"riskFlags":["RISK"]},
            {"symbol":"EXIT","setup":"EXIT_SETUP","liquidityUsd":90000,"volume24h":80000,"priceUsd":0.01,"riskFlags":[]},
        ]}
        picks = _high_priority_trial_signals(payload)
        self.assertEqual([item["symbol"] for item in picks], ["GOOD", "SECOND"])

    def test_prepared_buy_is_excluded_from_its_own_pending_slot_recheck(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as db:
            db.add(RiskPolicy(
                user_id="risk-test",
                max_trade_usd=2.0,
                max_open_positions=1,
                daily_loss_limit_usd=5.0,
                daily_profit_target_usd=10.0,
            ))
            db.add(TradeIntent(
                user_id="risk-test",
                request_id="pending-buy-1",
                wallet_address="wallet",
                token_mint="mint",
                side="BUY",
                amount_usd=1.0,
                amount_atomic="10000000",
                token_decimals=6,
                sol_price_usd=100.0,
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),
            ))
            db.commit()

            _, rechecked = _risk_guard(
                db, "risk-test", 1.0, exclude_request_id="pending-buy-1"
            )
            _, ordinary = _risk_guard(db, "risk-test", 1.0)

            self.assertTrue(rechecked["allowed"])
            self.assertEqual(rechecked["pending_orders"], 0)
            self.assertFalse(ordinary["allowed"])
            self.assertIn("MAX_OPEN_POSITIONS_REACHED", ordinary["reasons"])
        test_engine.dispose()


    def test_pending_spider_wallet_buys_count_against_open_position_limit(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as db:
            db.add(RiskPolicy(
                user_id="spider-pending",
                max_trade_usd=100.0,
                max_open_positions=1,
                daily_loss_limit_usd=20.0,
                daily_profit_target_usd=30.0,
            ))
            db.add(SpiderExecution(
                user_id="spider-pending",
                signal_id="signal-1",
                wallet_address="wallet",
                token_mint="mint",
                side="BUY",
                status="QUEUED",
                amount_usd=10.0,
            ))
            db.commit()
            current_execution = db.query(SpiderExecution).filter_by(user_id="spider-pending").first()
            _, current_guard = _risk_guard(
                db, "spider-pending", 10.0,
                exclude_spider_execution_id=current_execution.id,
            )
            _, next_guard = _risk_guard(db, "spider-pending", 10.0)
            self.assertTrue(current_guard["allowed"])
            self.assertEqual(current_guard["pending_orders"], 0)
            self.assertFalse(next_guard["allowed"])
            self.assertEqual(next_guard["pending_orders"], 1)
            self.assertIn("MAX_OPEN_POSITIONS_REACHED", next_guard["reasons"])
        test_engine.dispose()

    def test_spider_worker_executes_and_confirms_a_jupiter_buy_with_mocked_providers(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as db:
            db.add(RiskPolicy(
                user_id="worker-user",
                max_trade_usd=10.0,
                max_open_positions=3,
                daily_loss_limit_usd=20.0,
                daily_profit_target_usd=30.0,
            ))
            db.commit()

        def rpc(method, params):
            if method == "getTokenSupply":
                return {"value": {"decimals": 6}}
            if method == "getBalance":
                return {"value": 1_000_000_000}
            if method == "getTransaction":
                return {"meta": {"err": None}}
            raise AssertionError("Unexpected Solana RPC method: " + method)

        wallet = SimpleNamespace(public_address="spider-wallet", provider_wallet_id="privy-wallet")
        policy = SimpleNamespace(
            max_trade_usd=10.0, max_open_positions=3,
            daily_loss_limit_usd=20.0, daily_profit_target_usd=30.0,
        )
        signal = {
            "id": "solana:mint-worker", "timeframe": "1h", "candleTime": 123456,
            "chainId": "solana", "tokenAddress": "mint-worker", "poolAddress": "pool-worker",
            "symbol": "WORK", "name": "Worker Test", "priceUsd": 0.01,
            "setup": "LONG_SETUP", "riskFlags": [],
        }
        with patch.dict(os.environ, {"SOLANA_FEE_WALLET_ADDRESS": str(Keypair().pubkey())}, clear=False), \
             patch("app.spider_worker.engine", test_engine), \
             patch("app.spider_worker._solana_rpc", side_effect=rpc), \
             patch("app.spider_worker._sol_usd_price", return_value=100.0), \
             patch("app.spider_worker._json_request", return_value={
                 "transaction": "signed-by-provider-after-user-approval-placeholder",
                 "requestId": "jupiter-request-worker", "outAmount": "1000000000",
             }), \
             patch("app.spider_worker._privy_rpc", return_value={"data": {"signature": "5" * 64}}), \
             patch("app.spider_worker._wait_for_confirmation", return_value={"confirmationStatus": "confirmed"}), \
             patch("app.spider_worker._record_confirmed_trade", return_value={"trade_ids": [1], "executed_sol_atomic": 99_995_000, "executed_usd": 9.9995, "sol_price_usd": 100.0}), \
             patch("app.spider_worker._collect_spider_platform_fee") as collect_fee, \
             patch("app.spider_worker._send_push"):
            result = _execute_signal("worker-user", wallet, signal, policy)

        self.assertEqual(result, "CONFIRMED")
        self.assertEqual(collect_fee.call_count, 1)
        with Session(test_engine) as db:
            execution = db.query(SpiderExecution).filter_by(
                user_id="worker-user", signal_id="solana:mint-worker:1h:123456:BUY"
            ).one()
            self.assertEqual(execution.status, "CONFIRMED")
            self.assertEqual(execution.tx_signature, "5" * 64)
            self.assertAlmostEqual(execution.amount_usd, 10.0, places=6)
            self.assertIsNotNone(execution.provider_reference_id)
        test_engine.dispose()

    def test_spider_trade_history_uses_confirmed_fill_prices_not_signal_prices(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        signal = {"tokenAddress": "mint-fill", "symbol": "FILL"}
        buy_tx = {
            "transaction": {"message": {"accountKeys": [{"pubkey": "spider-wallet", "signer": True}]}},
            "meta": {
                "preBalances": [1_000_000_000],
                "postBalances": [900_000_000],
                "fee": 5000,
                "preTokenBalances": [],
                "postTokenBalances": [{"owner": "spider-wallet", "mint": "mint-fill",
                    "uiTokenAmount": {"uiAmountString": "1000"}}],
            },
        }
        sell_tx = {
            "transaction": {"message": {"accountKeys": [{"pubkey": "spider-wallet", "signer": True}]}},
            "meta": {
                "preBalances": [900_000_000],
                "postBalances": [1_100_000_000],
                "fee": 5000,
                "preTokenBalances": [{"owner": "spider-wallet", "mint": "mint-fill",
                    "uiTokenAmount": {"uiAmountString": "1000"}}],
                "postTokenBalances": [],
            },
        }
        with patch("app.spider_worker.engine", test_engine):
            _record_confirmed_trade("fill-user", "spider-wallet", signal, "BUY",
                "buy-signature", 10.0, buy_tx, 100.0)
            _record_confirmed_trade("fill-user", "spider-wallet", signal, "SELL",
                "sell-signature", 0.0, sell_tx, 100.0)
        with Session(test_engine) as db:
            rows = db.query(TradeRecord).filter_by(user_id="fill-user").order_by(TradeRecord.id).all()
            self.assertEqual(len(rows), 1)
            self.assertAlmostEqual(rows[0].entry_price, 0.01, places=8)
            self.assertEqual(rows[0].status, "CLOSED")
            self.assertEqual(rows[0].side, "SELL")
            self.assertAlmostEqual(rows[0].exit_price, 0.0200005, places=8)
            self.assertAlmostEqual(rows[0].pnl_usd, 10.0005, places=6)
        test_engine.dispose()

    def test_spider_sol_balance_delta_uses_the_wallet_account_index(self):
        tx = {
            "transaction": {"message": {"accountKeys": [
                {"pubkey": "fee-payer", "signer": True},
                {"pubkey": "spider-wallet", "signer": True},
            ]}},
            "meta": {"preBalances": [5000, 900000000], "postBalances": [4000, 700000000], "fee": 5000},
        }
        self.assertEqual(_wallet_sol_delta(tx, "spider-wallet"), -200000000)
        with self.assertRaises(RuntimeError):
            _wallet_sol_delta(tx, "unknown-wallet")

    def test_custom_trade_limit_is_user_defined_not_a_fixed_six_dollar_cap(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as db:
            db.add(RiskPolicy(
                user_id="custom-limit",
                max_trade_usd=75.0,
                max_open_positions=4,
                daily_loss_limit_usd=25.0,
                daily_profit_target_usd=100.0,
            ))
            db.commit()
            _, allowed = _risk_guard(db, "custom-limit", 74.99)
            _, blocked = _risk_guard(db, "custom-limit", 75.01)
            self.assertTrue(allowed["allowed"])
            self.assertEqual(allowed["max_trade_usd"], 75.0)
            self.assertFalse(blocked["allowed"])
            self.assertIn("TRADE_AMOUNT_EXCEEDS_USER_LIMIT", blocked["reasons"])
        test_engine.dispose()

    def test_daily_loss_and_profit_stops_use_realised_closed_trade_pnl(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        today = datetime.now(timezone.utc)
        with Session(test_engine) as db:
            db.add(RiskPolicy(
                user_id="daily-stops",
                max_trade_usd=100.0,
                max_open_positions=5,
                daily_loss_limit_usd=20.0,
                daily_profit_target_usd=30.0,
            ))
            db.add(TradeRecord(
                user_id="daily-stops",
                symbol="LOSS",
                side="SELL",
                status="CLOSED",
                quantity=1.0,
                pnl_usd=-20.0,
                closed_at=today,
            ))
            db.commit()
            _, loss_guard = _risk_guard(db, "daily-stops", 1.0)
            self.assertFalse(loss_guard["allowed"])
            self.assertIn("DAILY_LOSS_LIMIT_REACHED", loss_guard["reasons"])
        test_engine.dispose()

        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as db:
            db.add(RiskPolicy(
                user_id="daily-target",
                max_trade_usd=100.0,
                max_open_positions=5,
                daily_loss_limit_usd=20.0,
                daily_profit_target_usd=30.0,
            ))
            db.add(TradeRecord(
                user_id="daily-target",
                symbol="WIN",
                side="SELL",
                status="CLOSED",
                quantity=1.0,
                pnl_usd=30.0,
                closed_at=today,
            ))
            db.commit()
            _, profit_guard = _risk_guard(db, "daily-target", 1.0)
            self.assertFalse(profit_guard["allowed"])
            self.assertIn("DAILY_PROFIT_TARGET_REACHED", profit_guard["reasons"])
        test_engine.dispose()





    def test_spider_withdrawal_transaction_contains_only_expected_system_transfer(self):
        sender=str(Keypair().pubkey())
        recipient=str(Keypair().pubkey())
        lamports=123456789
        encoded=_build_unsigned_spider_transfer(sender,recipient,lamports,str(Hash.default()))
        transaction=Transaction.from_bytes(base64.b64decode(encoded))
        message=transaction.message
        self.assertEqual(str(message.account_keys[0]),sender)
        self.assertEqual(len(message.instructions),1)
        instruction=message.instructions[0]
        self.assertEqual(str(message.account_keys[instruction.program_id_index]),"11111111111111111111111111111111")
        self.assertEqual(list(instruction.accounts),[0,1])
        raw=bytes(instruction.data)
        self.assertEqual(int.from_bytes(raw[:4],"little"),2)
        self.assertEqual(int.from_bytes(raw[4:],"little"),lamports)

    def test_spider_wallet_token_delta_is_scoped_to_wallet_owner_and_mint(self):
        tx={"meta":{
            "preTokenBalances":[
                {"owner":"wallet-a","mint":"mint-a","uiTokenAmount":{"uiAmountString":"10"}},
                {"owner":"wallet-b","mint":"mint-a","uiTokenAmount":{"uiAmountString":"100"}},
                {"owner":"wallet-a","mint":"mint-b","uiTokenAmount":{"uiAmountString":"5"}},
            ],
            "postTokenBalances":[
                {"owner":"wallet-a","mint":"mint-a","uiTokenAmount":{"uiAmountString":"13.5"}},
                {"owner":"wallet-b","mint":"mint-a","uiTokenAmount":{"uiAmountString":"100"}},
                {"owner":"wallet-a","mint":"mint-b","uiTokenAmount":{"uiAmountString":"5"}},
            ],
        }}
        self.assertEqual(_token_delta(tx,"wallet-a","mint-a"),Decimal("3.5"))
        self.assertEqual(_token_delta(tx,"wallet-a","mint-b"),Decimal("0"))

    def test_entitlement_handles_naive_database_timestamps(self):
        user=User(id="naive-user",email="naive@example.test",
                  trial_started_at=datetime.now()-timedelta(days=20),
                  paid_until=datetime.now()+timedelta(days=2))
        result=entitlement(user)
        self.assertTrue(result["paid"])
        self.assertFalse(result["trial_active"])

    def test_stripe_webhook_signature_accepts_valid_payload_and_rejects_tampering(self):
        payload=b'{"id":"evt_test","type":"invoice.paid"}'
        secret="whsec_test"
        timestamp=1800000000
        digest=hmac.new(secret.encode(),str(timestamp).encode()+b"."+payload,hashlib.sha256).hexdigest()
        header=f"t={timestamp},v1={digest}"
        self.assertTrue(_stripe_signature_ok(payload,header,secret,now=timestamp))
        self.assertFalse(_stripe_signature_ok(payload+b" ",header,secret,now=timestamp))
        self.assertFalse(_stripe_signature_ok(payload,header,secret,now=timestamp+301))
        self.assertFalse(_stripe_signature_ok(payload,"t=bad,v1=no",secret,now=timestamp))


    def test_assistant_mint_extraction_returns_unique_solana_mints_only(self):
        self.assertEqual(_extract_solana_mints("No contract address was supplied."), [])
        wrapped = "So11111111111111111111111111111111111111112"
        self.assertEqual(_extract_solana_mints("Wrapped SOL " + wrapped), [])
        mints = [
            "9xQeWvG816bUx9EPjHmaT23yvVM2ZWbrrpZb9PusVFin",
            "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
            "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
        ]
        reply = "Check " + mints[0] + " and " + mints[1] + ", then " + mints[0] + " again."
        self.assertEqual(_extract_solana_mints(reply), mints[:2])
        many = " ".join(mints + ["DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"])
        self.assertEqual(_extract_solana_mints(many), mints + ["DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"])


if __name__ == "__main__":
    unittest.main()
