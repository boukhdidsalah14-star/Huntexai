"""Regression tests for the Stage 2 market provider helpers."""
import unittest

from app.market.providers import dedupe


class DedupeTests(unittest.TestCase):
    def test_same_mint_on_different_chains_is_not_collapsed(self):
        rows = [
            {"chainId": "solana", "tokenAddress": "same-mint", "symbol": "SOL"},
            {"chainId": "base", "tokenAddress": "same-mint", "symbol": "BASE"},
        ]
        result = dedupe(rows)
        self.assertEqual(len(result), 2)
        self.assertEqual({row["chainId"] for row in result}, {"solana", "base"})

    def test_duplicate_listing_keeps_deepest_liquidity(self):
        shallow = {"chainId": "solana", "tokenAddress": "mint", "liquidityUsd": 100}
        deep = {"chainId": "solana", "tokenAddress": "MINT", "liquidityUsd": 900}
        self.assertEqual(dedupe([shallow, deep]), [deep])

    def test_invalid_rows_and_missing_identity_are_ignored(self):
        rows = [None, {}, {"chainId": "solana"}, {"tokenAddress": "mint"}]
        self.assertEqual(dedupe(rows), [])

    def test_non_finite_liquidity_does_not_break_deduplication(self):
        rows = [
            {"chainId": "solana", "tokenAddress": "mint", "liquidityUsd": float("nan")},
            {"chainId": "solana", "tokenAddress": "mint", "liquidityUsd": 1},
        ]
        self.assertEqual(dedupe(rows)[0]["liquidityUsd"], 1)


if __name__ == "__main__":
    unittest.main()
