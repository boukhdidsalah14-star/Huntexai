"""Regression tests for live Solana wallet/token intelligence and account portfolios."""
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import main
from app import wallet
from app import ext_routes as ext


WALLET = "11111111111111111111111111111111"
MINT = "So11111111111111111111111111111111111111112"
TOKEN_PROGRAM = wallet.TOKEN_PROGRAMS[0][1]
TOKEN_2022_PROGRAM = wallet.TOKEN_PROGRAMS[1][1]


def token_account(mint, amount, decimals, program):
    return {
        "account": {"owner": program, "data": {"parsed": {"info": {
            "mint": mint,
            "tokenAmount": {"amount": str(amount), "decimals": decimals, "uiAmount": None, "uiAmountString": None},
        }}}},
    }


class SolanaWalletHelperTests(unittest.TestCase):
    def test_aggregates_spl_and_token_2022_accounts_by_mint(self):
        holdings = wallet._aggregate_token_accounts([
            {"value": [token_account(MINT, "1234", 2, TOKEN_PROGRAM)]},
            {"value": [token_account(MINT, "500", 2, TOKEN_2022_PROGRAM)]},
        ])
        self.assertEqual(len(holdings), 1)
        self.assertAlmostEqual(holdings[0]["amount"], 17.34)
        self.assertEqual(set(holdings[0]["tokenPrograms"]), {"spl-token", "token-2022"})

    def test_wallet_snapshot_includes_native_sol_and_priced_tokens(self):
        def fake_rpc(method, params):
            if method == "getBalance":
                return {"value": 2_000_000_000}
            if method == "getSignaturesForAddress":
                return [{"signature": "confirmed-signature", "slot": 7, "blockTime": 1766000000, "err": None}]
            if method == "getTokenAccountsByOwner":
                program = params[1]["programId"]
                return {"value": [token_account(MINT, "5000000", 6, program)]} if program == TOKEN_PROGRAM else {"value": []}
            raise AssertionError(method)

        prices = {
            MINT: {"baseToken": {"symbol": "WSOL", "name": "Wrapped SOL"}, "priceUsd": "2",
                   "liquidity": {"usd": "10000"}, "priceChange": {"h24": "4"}},
        }
        with patch.object(wallet, "_rpc", side_effect=fake_rpc), patch.object(
            wallet, "_market_pairs", return_value=prices
        ):
            result = wallet._wallet_snapshot(WALLET)
        self.assertEqual(result["solBalance"], 2)
        self.assertEqual(result["tokenCount"], 1)
        self.assertAlmostEqual(result["tokenHoldings"][0]["amount"], 5)
        self.assertEqual(result["tokenPortfolioValueUsd"], 10)
        self.assertEqual(result["solEstimatedValueUsd"], 4)
        self.assertEqual(result["portfolioValueUsd"], 14)
        self.assertEqual(result["pricedTokenCount"], 1)
        self.assertEqual(result["unpricedTokenCount"], 0)
        self.assertEqual(result["unpricedAssetCount"], 0)
        self.assertTrue(result["portfolioValueComplete"])
        self.assertEqual(result["priceState"], "LIVE")
        self.assertEqual(result["recentTransactionCount"], 1)

    def test_unpriced_sol_is_counted_in_partial_portfolio_estimate(self):
        def fake_rpc(method, params):
            if method == "getBalance":
                return {"value": 1_000_000_000}
            if method == "getSignaturesForAddress":
                return []
            if method == "getTokenAccountsByOwner":
                program = params[1]["programId"]
                return {"value": [token_account("EPjFWdd5AufqSSqeM2q1xzybapC8G4wEGGkZwyTDt1v", "1000000", 6, program)]} if program == TOKEN_PROGRAM else {"value": []}
            raise AssertionError(method)

        priced_token = "EPjFWdd5AufqSSqeM2q1xzybapC8G4wEGGkZwyTDt1v"
        with patch.object(wallet, "_rpc", side_effect=fake_rpc), patch.object(
            wallet, "_market_pairs", return_value={priced_token: {
                "baseToken": {"symbol": "USDC", "name": "USD Coin"},
                "priceUsd": "1", "liquidity": {"usd": "100000"},
            }}
        ):
            result = wallet._wallet_snapshot(WALLET)
        self.assertEqual(result["priceState"], "PARTIAL")
        self.assertFalse(result["portfolioValueComplete"])
        self.assertEqual(result["unpricedAssetCount"], 1)
        self.assertEqual(result["portfolioValueUsd"], 1)

    def test_wallet_cache_marks_data_cached(self):
        payload = {"ok": True, "address": WALLET, "dataState": "LIVE"}
        wallet._CACHE[WALLET] = {"at": wallet.time.time(), "data": payload}
        try:
            result = wallet.solana_wallet(WALLET)
            self.assertTrue(result["cacheHit"])
            self.assertEqual(result["dataState"], "CACHED")
        finally:
            wallet._CACHE.pop(WALLET, None)

    def test_invalid_wallet_and_token_addresses_are_rejected(self):
        with self.assertRaises(HTTPException) as wallet_error:
            wallet.solana_wallet("not-a-wallet")
        self.assertEqual(wallet_error.exception.status_code, 400)
        with self.assertRaises(HTTPException) as token_error:
            wallet.solana_token("not-a-mint")
        self.assertEqual(token_error.exception.status_code, 400)

    def test_token_inspection_reports_authorities_and_top_account_share(self):
        def fake_rpc(method, params):
            if method == "getAccountInfo":
                return {"value": {"data": {"parsed": {"info": {
                    "mintAuthority": None, "freezeAuthority": "freeze-authority",
                    "supply": "1000000000", "decimals": 6,
                }}}}}
            if method == "getTokenSupply":
                return {"value": {"amount": "1000000000", "decimals": 6}}
            if method == "getTokenLargestAccounts":
                return {"value": [{"address": "account-a", "amount": "500000000", "decimals": 6},
                                  {"address": "account-b", "amount": "250000000", "decimals": 6}]}
            raise AssertionError(method)

        with patch.object(wallet, "_rpc", side_effect=fake_rpc), patch.object(
            wallet, "_market_pairs", return_value={MINT: {
                "baseToken": {"name": "Wrapped SOL", "symbol": "WSOL"},
                "priceUsd": "100", "liquidity": {"usd": "200000"},
                "priceChange": {"h24": "3"}, "volume": {"h24": "500000"},
            }}
        ):
            result = wallet.solana_token(MINT)
        self.assertEqual(result["symbol"], "WSOL")
        self.assertFalse(result["mintAuthorityActive"])
        self.assertTrue(result["freezeAuthorityActive"])
        self.assertAlmostEqual(result["largest10TokenAccountsPercent"], 75.0)
        self.assertIn("not verified beneficial owners", result["notice"])


class AccountPortfolioTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        main.Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine)
        self.patches = [
            patch.object(ext, "engine", self.engine),
            patch.object(ext, "Session", lambda _engine: self.session_factory()),
            patch.object(ext, "_require_standard"),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.engine.dispose()

    def test_portfolio_round_trip_is_account_scoped(self):
        items = [{
            "chainId": "solana", "tokenAddress": MINT, "symbol": "SOL",
            "name": "Solana", "amount": 2.5, "priceUsd": 100, "change24h": 2,
        }]
        saved = ext.replace_portfolio({"items": items}, {"id": "user-a"})
        self.assertTrue(saved["synced"])
        result = ext.get_portfolio({"id": "user-a"})
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["items"][0]["symbol"], "SOL")
        self.assertEqual(result["estimatedValueUsd"], 250)
        other = ext.get_portfolio({"id": "user-b"})
        self.assertEqual(other["count"], 0)

    def test_portfolio_replacement_removes_stale_rows(self):
        first = [{"chainId": "solana", "tokenAddress": MINT, "amount": 1}]
        second = [{"chainId": "solana", "tokenAddress": MINT, "amount": 3}]
        ext.replace_portfolio({"items": first}, {"id": "user-a"})
        ext.replace_portfolio({"items": second}, {"id": "user-a"})
        result = ext.get_portfolio({"id": "user-a"})
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["items"][0]["amount"], 3)

    def test_portfolio_validates_evm_and_solana_addresses(self):
        with self.assertRaises(HTTPException) as invalid:
            ext.replace_portfolio({"items": [{"chainId": "solana", "tokenAddress": "0x" + "a" * 40, "amount": 1}]}, {"id": "user-a"})
        self.assertEqual(invalid.exception.status_code, 400)
        evm = [{"chainId": "ethereum", "tokenAddress": "0x" + "a" * 40, "amount": 1, "priceUsd": 3}]
        self.assertTrue(ext.replace_portfolio({"items": evm}, {"id": "user-a"})["synced"])


if __name__ == "__main__":
    unittest.main()
