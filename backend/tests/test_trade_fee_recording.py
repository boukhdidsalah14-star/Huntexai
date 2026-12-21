import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.main as m
import app.ext_routes as ext


class ConfirmedTradeFeeLedgerTests(unittest.TestCase):
    WALLET = "Wbk" + "4" * 40
    MINT = "Mint" + "1" * 40
    SIGNATURE = "5" * 64

    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        m.Base.metadata.create_all(self.engine)
        self.patches = [mock.patch.object(x, "engine", self.engine) for x in (m, ext)]
        for p in self.patches:
            p.start()
        with Session(self.engine) as db:
            db.add(m.User(id="fee-user", email="fee@example.test",
                          trial_started_at=datetime.now(timezone.utc) - timedelta(days=20),
                          paid_until=datetime.now(timezone.utc) + timedelta(days=5)))
            db.add(m.TradeIntent(
                user_id="fee-user", request_id="fee-request", wallet_address=self.WALLET,
                token_mint=self.MINT, side="BUY", amount_usd=150.0, amount_atomic="1000000000",
                token_decimals=6, sol_price_usd=150.0, symbol="TEST", name="Test Token",
                status="ORDERED", execution_signature=self.SIGNATURE,
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),
            ))
            db.commit()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.engine.dispose()

    def _tx(self, *, side="BUY", failed=False):
        pre_tokens = []
        post_tokens = []
        if side == "BUY":
            post_tokens = [{"owner": self.WALLET, "mint": self.MINT,
                            "uiTokenAmount": {"amount": "1000000"}}]
            post_sol = 9_000_000_000
        else:
            pre_tokens = [{"owner": self.WALLET, "mint": self.MINT,
                           "uiTokenAmount": {"amount": "2000000"}}]
            post_tokens = [{"owner": self.WALLET, "mint": self.MINT,
                            "uiTokenAmount": {"amount": "1000000"}}]
            post_sol = 11_000_000_000
        return {
            "meta": {"err": {"InstructionError": [0, "Custom"]} if failed else None,
                     "fee": 5000, "preBalances": [10_000_000_000], "postBalances": [post_sol],
                     "preTokenBalances": pre_tokens, "postTokenBalances": post_tokens},
            "transaction": {"signatures": [self.SIGNATURE],
                            "message": {"accountKeys": [{"pubkey": self.WALLET, "signer": True}]}},
        }

    def test_successful_buy_accrues_exactly_one_percent_once(self):
        with mock.patch.object(m, "_solana_rpc", return_value=self._tx()):
            result = m.confirm_trading_order({"request_id": "fee-request", "signature": self.SIGNATURE}, {"id": "fee-user"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["huntx_fee"]["rate_percent"], 1.0)
        self.assertEqual(result["huntx_fee"]["status"], "ACCRUED_NOT_COLLECTED")
        self.assertEqual(result["huntx_fee"]["fee_amount_usd"], "1.49999250")
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeFeeLedger).count(), 1)
            self.assertEqual(db.query(m.TradeRecord).count(), 1)
            self.assertEqual(db.query(m.TradeFeeLedger).first().status, "ACCRUED_NOT_COLLECTED")
        repeated = m.confirm_trading_order({"request_id": "fee-request", "signature": self.SIGNATURE}, {"id": "fee-user"})
        self.assertTrue(repeated["already_recorded"])
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeFeeLedger).count(), 1)

    def test_successful_sell_also_accrues_one_percent(self):
        with Session(self.engine) as db:
            intent = db.query(m.TradeIntent).filter_by(request_id="fee-request").first()
            intent.side = "SELL"
            intent.amount_usd = 0
            db.commit()
        with mock.patch.object(m, "_solana_rpc", return_value=self._tx(side="SELL")):
            result = m.confirm_trading_order({"request_id": "fee-request", "signature": self.SIGNATURE}, {"id": "fee-user"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["huntx_fee"]["rate_percent"], 1.0)
        self.assertEqual(result["huntx_fee"]["fee_amount_usd"], "1.50000750")
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeFeeLedger).count(), 1)
            self.assertEqual(db.query(m.TradeFeeLedger).first().side, "SELL")

    def test_confirmation_rejects_signature_not_bound_to_order(self):
        with self.assertRaises(Exception):
            m.confirm_trading_order({"request_id": "fee-request", "signature": "6" * 64}, {"id": "fee-user"})
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeFeeLedger).count(), 0)
            self.assertEqual(db.query(m.TradeRecord).count(), 0)

    def test_failed_on_chain_trade_never_accrues_fee(self):
        with mock.patch.object(m, "_solana_rpc", return_value=self._tx(failed=True)):
            with self.assertRaises(Exception):
                m.confirm_trading_order({"request_id": "fee-request", "signature": self.SIGNATURE}, {"id": "fee-user"})
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeFeeLedger).count(), 0)
            self.assertEqual(db.query(m.TradeRecord).count(), 0)

    def test_confirmation_requires_explicit_wallet_signer_metadata(self):
        tx = self._tx()
        tx["transaction"]["message"]["accountKeys"][0]["signer"] = False
        with mock.patch.object(m, "_solana_rpc", return_value=tx):
            with self.assertRaises(Exception):
                m.confirm_trading_order({"request_id": "fee-request", "signature": self.SIGNATURE}, {"id": "fee-user"})
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeFeeLedger).count(), 0)
            self.assertEqual(db.query(m.TradeRecord).count(), 0)

    def test_buy_cannot_spend_more_sol_than_authorized_order(self):
        tx = self._tx()
        tx["meta"]["postBalances"] = [8_000_000_000]
        with mock.patch.object(m, "_solana_rpc", return_value=tx):
            with self.assertRaises(Exception):
                m.confirm_trading_order({"request_id": "fee-request", "signature": self.SIGNATURE}, {"id": "fee-user"})
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeFeeLedger).count(), 0)
            self.assertEqual(db.query(m.TradeRecord).count(), 0)

    def test_sell_cannot_spend_more_tokens_than_authorized_order(self):
        with Session(self.engine) as db:
            intent = db.query(m.TradeIntent).filter_by(request_id="fee-request").first()
            intent.side = "SELL"
            intent.amount_atomic = "500000"
            db.commit()
        with mock.patch.object(m, "_solana_rpc", return_value=self._tx(side="SELL")):
            with self.assertRaises(Exception):
                m.confirm_trading_order({"request_id": "fee-request", "signature": self.SIGNATURE}, {"id": "fee-user"})
        with Session(self.engine) as db:
            self.assertEqual(db.query(m.TradeFeeLedger).count(), 0)
            self.assertEqual(db.query(m.TradeRecord).count(), 0)


if __name__ == "__main__":
    unittest.main()
