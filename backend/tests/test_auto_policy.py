"""Every state and event, plus the token risk rules. No database or network."""
import unittest

from app import auto_policy as p
from app import token_risk as r

# (state, event) -> new state. Every pair not listed must be refused.
EXPECTED = {
    **{(s, "activate"): p.ACTIVE for s in p.STATES},
    **{(s, "revoke"): p.REVOKED for s in p.STATES if s != p.REVOKED},
    (p.ACTIVE, "stop_entries"): p.PAUSED, (p.PAUSED, "resume"): p.ACTIVE, (p.HALTED, "resume"): p.PAUSED,
    (p.ACTIVE, "expire"): p.EXIT_ONLY, (p.PAUSED, "expire"): p.EXIT_ONLY,
    (p.ACTIVE, "halt"): p.HALTED, (p.PAUSED, "halt"): p.HALTED, (p.EXIT_ONLY, "halt"): p.HALTED,
}


class StateMachineTests(unittest.TestCase):
    def test_every_transition(self):
        for state in p.STATES:
            for event in p.TRANSITIONS:
                self.assertEqual(p.next_state(state, event), EXPECTED.get((state, event)), (state, event))

    def test_what_each_state_may_sign(self):
        self.assertEqual([s for s in p.STATES if p.allows(s, "BUY")], [p.ACTIVE])
        self.assertEqual([s for s in p.STATES if p.allows(s, "SELL")], [p.ACTIVE, p.PAUSED, p.EXIT_ONLY])
        self.assertFalse(p.allows(None, "SELL"))

    def test_expiry_never_reopens_a_stopped_state(self):
        for state in (p.HALTED, p.REVOKED, p.EXPIRED, p.INACTIVE):
            self.assertEqual(p.effective(state, True), state)


def account(owner=r.TOKEN_PROGRAM, **info):
    base = {"mintAuthority": None, "freezeAuthority": None, **info}
    return {"value": {"owner": owner, "data": {"parsed": {"type": "mint", "info": base}}}}


PAIR = {"liquidity": {"usd": 50000}, "pairCreatedAt": 1_000_000}
NOW = 1_000 + 7200
GOOD = {"account": account(), "spent": 1000, "returned": 980}


class TokenRiskTests(unittest.TestCase):
    def check(self, facts=None, pair=PAIR):
        return r.assess({**GOOD, **(facts or {})}, pair, 1000, now=NOW)

    def test_a_clean_token_passes(self):
        self.assertIsNone(self.check())

    def test_each_risk_blocks(self):
        hook = account(r.TOKEN_2022, extensions=[{"extension": "transferHook"}])
        tax = account(r.TOKEN_2022, extensions=[{"extension": "transferFeeConfig", "state": {
            "transferFeeConfigAuthority": None, "olderTransferFee": {"transferFeeBasisPoints": 0},
            "newerTransferFee": {"transferFeeBasisPoints": 500}}}])
        for facts in ({"account": None}, {"account": account(mintAuthority="x")}, {"account": account(freezeAuthority="x")},
                      {"account": account("other-program")}, {"account": hook}, {"account": tax},
                      {"returned": 0}, {"returned": 800}):
            self.assertIsNotNone(self.check(facts), facts)

    def test_missing_or_weak_market_data_blocks(self):
        for pair in ({}, {"liquidity": {"usd": 9000}, "pairCreatedAt": 1_000_000}, {"liquidity": {"usd": 50000}},
                     {"liquidity": {"usd": 50000}, "pairCreatedAt": NOW * 1000}):
            self.assertIsNotNone(self.check(pair=pair), pair)

    def test_quotes_both_directions_and_rejects_a_mismatch(self):
        calls = []

        def build(q):
            calls.append((q["inputMint"], q["outputMint"]))
            return {**q, "inAmount": q["amount"], "outAmount": "900"}
        out = r.gather("mint", 100, "w", 100, rpc=lambda *a: account(), build=build, sol_price=lambda: 100)
        self.assertEqual((calls, out["spent"], out["returned"]), ([(r.SOL_MINT, "mint"), ("mint", r.SOL_MINT)], 10 ** 9, 900))
        with self.assertRaises(ValueError):
            r.gather("mint", 100, "w", 100, rpc=lambda *a: account(), build=lambda q: {}, sol_price=lambda: 100)


if __name__ == "__main__":
    unittest.main()
