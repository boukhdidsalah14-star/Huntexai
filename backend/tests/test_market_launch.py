import unittest

from app.market import providers as p
from app.launch.scoring import WEIGHTS, evaluate, safety_gate

PAIR = {"chainId": "solana", "pairAddress": "Pool1", "dexId": "raydium", "baseToken": {"address": "Mint1", "symbol": "AAA", "name": "Aaa"},
        "priceUsd": "0.01", "liquidity": {"usd": 50000}, "volume": {"h24": 120000}, "marketCap": 900000,
        "priceChange": {"m5": 1, "h1": 4, "h24": 55}, "txns": {"h24": {"buys": 300, "sells": 200}}, "pairCreatedAt": 1700000000000,
        "info": {"imageUrl": "http://x/logo.png"}}


class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t


class ProviderTests(unittest.TestCase):
    def test_normalise_keeps_pool_and_does_not_invent_missing_fields(self):
        row = p.normalise_dexscreener_pair({**PAIR, "marketCap": None, "fdv": None, "info": None})
        self.assertEqual(row["pool"], "Pool1")
        self.assertIsNone(row["marketCap"])
        self.assertIsNone(row["logo"])

    def test_supported_evm_pairs_are_normalised_and_unknown_chains_dropped(self):
        eth = p.normalise_dexscreener_pair({**PAIR, "chainId": "ethereum"})
        bsc = p.normalise_dexscreener_pair({**PAIR, "chainId": "bsc"})
        self.assertEqual(eth["chainId"], "ethereum")
        self.assertEqual(bsc["chainId"], "bsc")
        self.assertEqual(eth["pool"], "Pool1")
        self.assertIsNone(p.normalise_dexscreener_pair({**PAIR, "chainId": "base"}))
        self.assertIsNone(p.normalise_dexscreener_pair({**PAIR, "pairAddress": None}))

    def test_live_then_cached_then_delayed_then_unavailable(self):
        clock, cache = Clock(), None
        cache = p.MarketCache(ttl=30, stale_ttl=600, clock=clock)
        ok = lambda: [{"tokenAddress": "Mint1"}]
        def boom(): raise RuntimeError("down")
        r = p.resolve(cache, "k", [("dex", ok)], clock)
        self.assertEqual((r.state, r.source), (p.LIVE, "dex"))
        clock.t += 10
        r = p.resolve(cache, "k", [("dex", boom)], clock)
        self.assertEqual(r.state, p.CACHED)
        self.assertEqual(r.errors[0]["source"], "dex")
        clock.t += 100
        self.assertEqual(p.resolve(cache, "k", [("dex", boom)], clock).state, p.DELAYED)
        clock.t += 1000
        r = p.resolve(cache, "k", [("dex", boom)], clock)
        self.assertEqual(r.state, p.UNAVAILABLE)
        self.assertEqual(r.data, [])

    def test_fallback_to_second_provider(self):
        cache = p.MarketCache()
        def boom(): raise RuntimeError("down")
        r = p.resolve(cache, "k", [("birdeye", boom), ("dex", lambda: [{"tokenAddress": "M"}])])
        self.assertEqual(r.source, "dex")
        self.assertEqual(r.errors[0]["source"], "birdeye")

    def test_birdeye_unconfigured_fails_closed(self):
        be = p.BirdeyeProvider(fetch=lambda *a, **k: self.fail("must not call network"), api_key="")
        with self.assertRaises(RuntimeError):
            be.trending()

    def test_movers_exclude_missing_change_and_thin_liquidity(self):
        rows = [{"tokenAddress": "a", "change24h": 50, "liquidityUsd": 9000}, {"tokenAddress": "b", "change24h": 90, "liquidityUsd": 100},
                {"tokenAddress": "c", "change24h": None, "liquidityUsd": 90000}, {"tokenAddress": "d", "change24h": -40, "liquidityUsd": 20000}]
        self.assertEqual([r["tokenAddress"] for r in p.sort_movers(rows, "gain")], ["a", "d"])
        self.assertEqual([r["tokenAddress"] for r in p.sort_movers(rows, "loss")], ["d", "a"])

    def test_movers_sort_provider_numeric_strings_numerically(self):
        rows = [{"tokenAddress": "a", "change24h": "9.5", "liquidityUsd": "9000"},
                {"tokenAddress": "b", "change24h": "12.0", "liquidityUsd": "12000"},
                {"tokenAddress": "c", "change24h": "-2.5", "liquidityUsd": "15000"}]
        self.assertEqual([r["tokenAddress"] for r in p.sort_movers(rows, "gain")], ["b", "a", "c"])
        self.assertEqual([r["tokenAddress"] for r in p.sort_movers(rows, "loss")], ["c", "a", "b"])

    def test_new_launches_group_profiles_and_fetch_each_supported_chain(self):
        urls = []
        def fetch(url, **k):
            urls.append(url)
            if "token-profiles" in url:
                return [{"chainId": "solana", "tokenAddress": "S"},
                        {"chainId": "ethereum", "tokenAddress": "E"},
                        {"chainId": "bsc", "tokenAddress": "B"},
                        {"chainId": "base", "tokenAddress": "X"}]
            chain = url.split("/tokens/v1/")[1].split("/")[0]
            address = {"solana": "S", "ethereum": "E", "bsc": "B"}[chain]
            return [{**PAIR, "chainId": chain, "baseToken": {"address": address}, "pairCreatedAt": 5000}]
        rows = p.DexScreenerProvider(fetch).new_launches()
        self.assertEqual({r["chainId"] for r in rows}, {"solana", "ethereum", "bsc"})
        self.assertEqual({r["tokenAddress"] for r in rows}, {"S", "E", "B"})
        self.assertEqual(sum("/tokens/v1/" in url for url in urls), 3)


GOOD = {"mint_authority_active": False, "freeze_authority_active": False, "sellable": True, "tax_percent": 0, "top10_holder_percent": 25,
        "deployer_percent": 3, "known_malicious_association": False, "liquidity_usd": 120000, "liquidity_drop_percent_1h": 0, "buys": 400, "sells": 150, "unique_buyers": 90,
        "volume_24h": 250000, "change_1h": 6, "smart_wallet_buyers": 2, "social_mentions": 10}


class ScoringTests(unittest.TestCase):
    def test_weights_match_specification(self):
        self.assertEqual(WEIGHTS, {"liquidity_quality": 20, "buyer_activity": 15, "volume_momentum": 15, "holder_distribution": 15,
                                   "contract_safety": 15, "smart_wallet": 10, "social_traction": 5, "liquidity_stability": 5})

    def test_clean_token_scores_high_and_can_be_candidate(self):
        r = evaluate(GOOD)
        self.assertGreater(r["score"], 70)
        self.assertEqual(r["verdict"], "CANDIDATE")
        self.assertEqual(set(r["breakdown"]), set(WEIGHTS))

    def test_critical_threat_rejects_regardless_of_score(self):
        for field, val in [("mint_authority_active", True), ("freeze_authority_active", True), ("sellable", False), ("tax_percent", 30),
                           ("known_malicious_association", True), ("top10_holder_percent", 90)]:
            r = evaluate({**GOOD, field: val})
            self.assertEqual(r["verdict"], "REJECTED", field)
            self.assertTrue(r["critical"])

    def test_liquidity_collapse_is_critical(self):
        self.assertEqual(evaluate({**GOOD, "liquidity_drop_percent_1h": 55})["verdict"], "REJECTED")

    def test_unverified_data_earns_no_credit_and_blocks_confirmation(self):
        r = evaluate({"liquidity_usd": 120000})
        self.assertIn("Mint authority", r["unverified"])
        self.assertNotEqual(r["verdict"], "CANDIDATE")
        self.assertEqual(r["breakdown"]["contract_safety"]["score"], 0)
        self.assertEqual(r["breakdown"]["smart_wallet"]["score"], 0)

    def test_early_mode_watches_but_confirmed_needs_evidence(self):
        young = {**GOOD, "buys": 8, "sells": 3}
        self.assertEqual(evaluate(young, "EARLY_LAUNCH")["verdict"], "WATCH")
        self.assertNotEqual(evaluate(young, "CONFIRMED_OPPORTUNITY")["verdict"], "CANDIDATE")

    def test_score_never_exceeds_100_and_has_disclaimer(self):
        r = evaluate({**GOOD, "liquidity_usd": 10**9, "volume_24h": 10**12, "change_1h": 500, "social_mentions": 999, "smart_wallet_buyers": 99})
        self.assertLessEqual(r["score"], 100)
        self.assertIn("not proven", r["notice"])

    def test_unknown_mode_rejected(self):
        with self.assertRaises(ValueError):
            evaluate(GOOD, "YOLO")

    def test_gate_reports_unverified_separately_from_critical(self):
        crit, warn, unv = safety_gate({})
        self.assertEqual(crit, [])
        self.assertIn("Sellability", unv)


if __name__ == "__main__":
    unittest.main()
