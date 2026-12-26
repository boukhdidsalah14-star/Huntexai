"""Signing-link flow for Ethereum / BSC, reusing the fake router and chain from test_evm_trading."""
import pathlib
import unittest
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

import app.main as m
import app.signing_routes as sign
from tests.test_evm_trading import HASH, ME, TOKEN, WALLET, EvmFlow

# Re-use only the fixture, not EvmFlow's own tests.
Fixture = type("Fixture", (unittest.TestCase,), {k: EvmFlow.__dict__[k] for k in ("setUp", "tearDown", "quote", "rpc", "rows")})
Fixture.chain = "ethereum"


class SigningSessionTests(Fixture):
    def link(self, **extra):
        return sign.create_session({"chain": "ethereum", "token_address": TOKEN, "side": "BUY", "amount": "1", **extra}, ME)

    def test_link_prepares_and_records_one_trade_without_any_key(self):
        code = self.link()["code"]
        self.assertEqual(sign.session_details({"code": code})["asset"], "ETH")
        order = sign.session_order({"code": code, "wallet_address": WALLET})
        self.assertEqual(order["transaction"]["from"], WALLET)
        out = sign.session_submit({"code": code, "tx_hash": HASH})
        self.assertEqual(out["huntx_fee"]["status"], "COLLECTED")
        self.assertEqual(len(self.rows()), 1)
        with self.assertRaises(HTTPException):
            sign.session_order({"code": code, "wallet_address": WALLET})
        with Session(self.engine) as db:
            self.assertNotIn(code, [r.code_hash for r in db.query(sign.EvmSigningSession).all()])

    def test_requote_cancels_the_unsent_order_and_wallet_cannot_change(self):
        code = self.link()["code"]
        sign.session_order({"code": code, "wallet_address": WALLET})
        sign.session_order({"code": code, "wallet_address": WALLET})
        with Session(self.engine) as db:
            self.assertEqual(sorted(i.status for i in db.query(m.TradeIntent).all()), ["CANCELLED", "ORDERED"])
        with self.assertRaises(HTTPException):
            sign.session_order({"code": code, "wallet_address": "0x" + "9" * 40})

    def test_bad_expired_and_non_premium_links_are_refused(self):
        with self.assertRaises(HTTPException):
            sign.session_details({"code": "x" * 43})
        code = self.link()["code"]
        with Session(self.engine) as db:
            db.query(sign.EvmSigningSession).update({"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)})
            db.commit()
        with self.assertRaises(HTTPException) as ctx:
            sign.session_order({"code": code, "wallet_address": WALLET})
        self.assertEqual(ctx.exception.status_code, 410)
        with Session(self.engine) as db:
            db.query(m.User).update({"paid_until": None})
            db.commit()
        with self.assertRaises(HTTPException):
            self.link()

    def test_page_has_a_strict_policy_and_no_third_party_scripts(self):
        page = sign.signing_page()
        self.assertIn("script-src 'self'", page.headers["content-security-policy"])
        self.assertNotIn(b"http", page.body)


class CustodyTests(unittest.TestCase):
    def test_server_code_cannot_sign_or_hold_keys(self):
        banned = ("Keypair", "from_mnemonic", "from_seed", "sign_message", "sign_transaction", "eth_sendTransaction",
                  "eth_sign", "private_key")
        root = pathlib.Path(__file__).resolve().parents[1] / "app"
        # turnkey.py asks a provider to sign and holds only the delegated API user's key, never a wallet key.
        allowed = {"turnkey.py": {"sign_transaction", "private_key"}}
        for path in root.rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            for word in banned:
                if word not in allowed.get(path.name, set()):
                    self.assertNotIn(word, text, f"{path.name}: {word}")

    def test_no_table_has_a_column_for_wallet_secrets(self):
        for table in m.Base.metadata.tables.values():
            for column in table.columns:
                self.assertNotRegex(column.name.lower(), r"private|seed|mnemonic|secret_key")


if __name__ == "__main__":
    unittest.main()
