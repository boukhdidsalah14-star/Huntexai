import os
import unittest
from unittest.mock import patch
from decimal import Decimal

from app import payments


class PaymentConfigurationTests(unittest.TestCase):
    def test_valid_configuration_is_parsed(self):
        env = {
            "PAYMENT_WALLET_ADDRESS": "11111111111111111111111111111111",
            "PLAN_PRICE_USDC": "19.99",
            "PLAN_DAYS": "30",
        }
        with patch.dict(os.environ, env, clear=False):
            cfg = payments.config()
        self.assertIsNotNone(cfg)
        self.assertEqual(cfg["amount"], Decimal("19.99"))
        self.assertEqual(cfg["days"], 30)
        self.assertEqual(cfg["mint"], payments.USDC_MINT_MAINNET)

    def test_non_finite_or_invalid_price_fails_closed(self):
        base = {
            "PAYMENT_WALLET_ADDRESS": "11111111111111111111111111111111",
            "PLAN_DAYS": "30",
        }
        for price in ("NaN", "Infinity", "0", "-1", "not-a-price"):
            with self.subTest(price=price), patch.dict(os.environ, base | {"PLAN_PRICE_USDC": price}, clear=False):
                self.assertIsNone(payments.config())

    def test_invalid_merchant_or_mint_fails_closed(self):
        env = {
            "PAYMENT_WALLET_ADDRESS": "not-a-wallet",
            "PLAN_PRICE_USDC": "10",
            "PLAN_DAYS": "30",
        }
        with patch.dict(os.environ, env, clear=False):
            self.assertIsNone(payments.config())
        env["PAYMENT_WALLET_ADDRESS"] = "11111111111111111111111111111111"
        env["PAYMENT_MINT"] = "bad-mint"
        with patch.dict(os.environ, env, clear=False):
            self.assertIsNone(payments.config())

    def test_payment_requires_reference_and_matching_token_credit(self):
        tx = {
            "meta": {
                "err": None,
                "preTokenBalances": [{"owner": "merchant", "mint": "mint", "uiTokenAmount": {"uiAmountString": "2"}}],
                "postTokenBalances": [{"owner": "merchant", "mint": "mint", "uiTokenAmount": {"uiAmountString": "12"}}],
            },
            "transaction": {"message": {"accountKeys": ["payer", "reference", "merchant"]}},
        }
        ok, reason, received = payments.verify_payment(tx, "merchant", "mint", "10", "reference")
        self.assertTrue(ok, reason)
        self.assertEqual(received, Decimal("10"))
        ok, _, _ = payments.verify_payment(tx, "merchant", "mint", "10", "wrong-reference")
        self.assertFalse(ok)


    def test_payment_rejects_failed_transaction(self):
        tx = {
            "meta": {"err": {"InstructionError": [0, "Custom"]},
                     "preTokenBalances": [],
                     "postTokenBalances": [{"owner": "merchant", "mint": "mint",
                                            "uiTokenAmount": {"uiAmountString": "20"}}]},
            "transaction": {"message": {"accountKeys": ["reference", "merchant"]}},
        }
        ok, reason, received = payments.verify_payment(tx, "merchant", "mint", "10", "reference")
        self.assertFalse(ok)
        self.assertIn("failed", reason.lower())
        self.assertEqual(received, Decimal("0"))

    def test_payment_rejects_wrong_merchant_or_mint(self):
        tx = {
            "meta": {"err": None,
                     "preTokenBalances": [],
                     "postTokenBalances": [{"owner": "other-wallet", "mint": "other-mint",
                                            "uiTokenAmount": {"uiAmountString": "20"}}]},
            "transaction": {"message": {"accountKeys": ["reference", "other-wallet"]}},
        }
        ok, _, received = payments.verify_payment(tx, "merchant", "mint", "10", "reference")
        self.assertFalse(ok)
        self.assertEqual(received, Decimal("0"))

    def test_payment_rejects_insufficient_credit(self):
        tx = {
            "meta": {"err": None,
                     "preTokenBalances": [],
                     "postTokenBalances": [{"owner": "merchant", "mint": "mint",
                                            "uiTokenAmount": {"uiAmountString": "9.99"}}]},
            "transaction": {"message": {"accountKeys": ["reference", "merchant"]}},
        }
        ok, reason, received = payments.verify_payment(tx, "merchant", "mint", "10", "reference")
        self.assertFalse(ok)
        self.assertIn("requires", reason)
        self.assertEqual(received, Decimal("9.99"))


if __name__ == "__main__":
    unittest.main()
