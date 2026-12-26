import unittest

import app.crawler as crawler
import app.trace as trace

A, B, ATA_A, ATA_B, MINT = "A" * 44, "B" * 44, "C" * 44, "D" * 44, "E" * 44


def tx(err=None):
    balance = lambda i, owner: {"accountIndex": i, "owner": owner, "mint": MINT, "uiTokenAmount": {"decimals": 6}}
    return {"blockTime": 5, "meta": {"err": err, "preTokenBalances": [balance(2, A)], "postTokenBalances": [balance(3, B)],
                                     "innerInstructions": [{"instructions": [{"program": "spl-token", "parsed": {
                                         "type": "transfer", "info": {"source": ATA_A, "destination": ATA_B, "amount": "2500000"}}}]}]},
            "transaction": {"message": {"accountKeys": [{"pubkey": k} for k in (A, B, ATA_A, ATA_B)], "instructions": [
                {"program": "system", "parsed": {"type": "transfer", "info": {"source": A, "destination": B, "lamports": 1500000000}}}]}}}


class TraceTests(unittest.TestCase):
    def test_sol_and_token_transfers_are_reported_between_owners(self):
        self.assertEqual(trace.transfers(tx()), [(A, B, "SOL", 1.5), (A, B, MINT, 2.5)])

    def test_failed_transactions_move_nothing(self):
        self.assertEqual(trace.transfers(tx(err={"x": 1})), [])

    def test_links_are_filtered_aggregated_and_unreadable_ones_counted(self):
        out = trace.build(MINT, "token", [("s1", tx()), ("s2", tx()), ("s3", None)])
        self.assertEqual([(x["asset"], x["amount"], x["count"]) for x in out["links"]], [(MINT, 5.0, 2)])
        self.assertEqual((out["transactionsChecked"], out["unreadable"]), (2, 1))
        self.assertEqual(trace.build("Z" * 44, "wallet", [("s1", tx())])["links"], [])


class SignalLevelTests(unittest.TestCase):
    def test_levels_are_ordered_and_targets_match_their_risk_reward(self):
        candles = [{"high": 11, "low": 9, "close": 10} for _ in range(20)]
        levels = crawler._levels(candles)
        self.assertEqual((levels["entryLow"], levels["entryHigh"], levels["stopLoss"]), (9.0, 10.5, 8.0))
        self.assertEqual([t["price"] for t in levels["takeProfits"]], [9.75 + 1.5 * 1.75, 9.75 + 3 * 1.75])

    def test_no_levels_from_too_little_or_flat_data(self):
        self.assertIsNone(crawler._levels([{"high": 1, "low": 1, "close": 1}] * 20))
        self.assertIsNone(crawler._levels([{"high": 11, "low": 9, "close": 10}] * 5))
        self.assertIsNone(crawler._levels([{}] * 20))


class SignalRatingTests(unittest.TestCase):
    def test_a_forming_candle_is_ignored(self):
        candles = [{"time": 0}, {"time": 3600}]
        self.assertEqual(crawler._completed_candles(candles, "1h", now=5000), candles[:1])
        self.assertEqual(crawler._completed_candles(candles, "1h", now=7200), candles)

    def test_flags_raise_risk_and_lower_strength(self):
        clean = crawler._rate_signal({"liquidityUsd": 900000, "volume24h": 900000}, 1.03, 1.0)
        risky = crawler._rate_signal({"liquidityUsd": 60000, "volume24h": 60000, "riskFlags": ["x"], "change24h": 80}, 1.03, 1.0)
        self.assertEqual((clean["riskLevel"], clean["confidence"]), ("MEDIUM", "HIGH"))
        self.assertEqual((risky["riskLevel"], risky["confidence"]), ("HIGH", "LOW"))
