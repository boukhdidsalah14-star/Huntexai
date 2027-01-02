import unittest
from unittest.mock import patch

from app import wallet


ADDRESS = "0x1234567890abcdef1234567890abcdef12345678"


class EvmWalletIndexerTests(unittest.TestCase):
    def test_ethplorer_response_normalises_balances_and_token_operations(self):
        info = {
            "ETH": {"balance": 0.75, "rawBalance": "750000000000000000"},
            "countTxs": 42,
            "tokens": [{
                "tokenInfo": {
                    "address": "0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                    "name": "Example Token", "symbol": "EXT", "decimals": "18",
                    "price": {"rate": 2.5}, "image": "https://example.test/token.png",
                },
                "rawBalance": "2000000000000000000", "balance": 2,
            }],
        }
        history = {"operations": [{
            "timestamp": 1790000000, "transactionHash": "0x" + "a" * 64,
            "type": "transfer", "from": ADDRESS,
            "to": "0xbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "tokenInfo": {"symbol": "EXT"}, "value": "1000000000000000000",
        }]}
        with patch.object(wallet, "_ethplorer_request", side_effect=[info, history]) as provider:
            result = wallet.evm_wallet("ethereum", ADDRESS)
        self.assertEqual(provider.call_count, 2)
        self.assertEqual(result["dataState"], "LIVE")
        self.assertEqual(result["indexer"], "Ethplorer")
        self.assertEqual(result["nativeBalance"], "0.75")
        self.assertEqual(result["transactionCount"], 42)
        self.assertEqual(result["tokenCount"], 1)
        self.assertEqual(result["tokenHoldings"][0]["amount"], "2")
        self.assertEqual(result["tokenHoldings"][0]["estimatedValueUsd"], 5.0)
        self.assertEqual(result["recentTransactions"][0]["tokenSymbol"], "EXT")

    def test_bnb_uses_binplorer_host_and_reports_live_indexer(self):
        with patch.object(wallet, "_ethplorer_request", side_effect=[
            {"BNB": {"balance": 1.25}, "countTxs": 3, "tokens": []},
            {"operations": []},
        ]) as provider:
            result = wallet.evm_wallet("bsc", ADDRESS)
        self.assertEqual(result["chain"], "bsc")
        self.assertEqual(result["indexer"], "Binplorer")
        self.assertEqual(result["nativeBalance"], "1.25")
        self.assertEqual(provider.call_args_list[0].args[:2], ("bsc", "getAddressInfo"))

    def test_indexer_failure_falls_back_to_public_rpc_without_inventing_tokens(self):
        with patch.object(wallet, "_ethplorer_request", side_effect=RuntimeError("rate limited")), patch.object(
            wallet, "_evm_call", side_effect=["0xde0b6b3a7640000", "0x7"]
        ):
            result = wallet.evm_wallet("ethereum", ADDRESS)
        self.assertEqual(result["dataState"], "PARTIAL")
        self.assertEqual(result["nativeBalance"], "1")
        self.assertEqual(result["sentTransactionCount"], 7)
        self.assertEqual(result["tokenHoldings"], [])
        self.assertEqual(result["indexer"], "UNAVAILABLE")

    def test_invalid_chain_and_address_are_rejected(self):
        from fastapi import HTTPException
        with self.assertRaises(HTTPException):
            wallet.evm_wallet("polygon", ADDRESS)
        with self.assertRaises(HTTPException):
            wallet.evm_wallet("ethereum", "not-a-wallet")


if __name__ == "__main__":
    unittest.main()
