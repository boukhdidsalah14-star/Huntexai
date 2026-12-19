"""Offline tests for the market-data layer. No network, no web framework required."""
import math
import unittest

from app.market import LIVE, CACHED, DELAYED, UNAVAILABLE, classify
from app.market.cache import SnapshotCache
from app.market.normalize import dedupe, normalize_birdeye_token, normalize_dex_pair, num, with_age
from app.market import sections
from app.market.providers import BirdeyeProvider, DexScreenerProvider, MarketProvider, ProviderError
from app.market.service import MarketService

NOW_MS = 1_800_000_000_000


def tok(symbol, *, chain="solana", liq=50000, vol24=40000, vol1=1000, ch24=0.0, created=None, mcap=None, fdv=None, source="t"):
    return {
        "chainId": chain, "tokenAddress": "addr_" + symbol, "name": symbol + " coin", "symbol": symbol, "logo": None,
        "priceUsd": 1.0, "change": {"m5": None, "h1": None, "h6": None, "h24": ch24},
        "volume": {"m5": None, "h1": vol1, "h6": None, "h24": vol24},
        "txns": {}, "liquidityUsd": liq, "marketCap": mcap, "fdv": fdv, "pairAddress": "pool_" + symbol,
        "dexId": "x", "quoteSymbol": "SOL", "pairCreatedAt": created, "url": None, "source": source,
    }


class StatusTests(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(classify(0), LIVE)
        self.assertEqual(classify(45), LIVE)
        self.assertEqual(classify(46), CACHED)
        self.assertEqual(classify(300), CACHED)
        self.assertEqual(classify(301), DELAYED)
        self.assertEqual(classify(3600), DELAYED)
        self.assertEqual(classify(3601), UNAVAILABLE)

    def test_no_data_is_unavailable(self):
        self.assertEqual(classify(None), UNAVAILABLE)
        self.assertEqual(classify(-5), UNAVAILABLE)


class NormalizeTests(unittest.TestCase):
    def test_num_rejects_garbage(self):
        self.assertEqual(num("1.5"), 1.5)
        self.assertIsNone(num(None))
        self.assertIsNone(num("abc"))
        self.assertIsNone(num(float("nan")))
        self.assertIsNone(num(float("inf")))

    def test_dex_pair_normalised_without_inventing_values(self):
        t = normalize_dex_pair({
            "chainId": "Solana", "pairAddress": "P", "dexId": "raydium",
            "baseToken": {"address": "M", "name": "Ex", "symbol": "EX"}, "quoteToken": {"symbol": "SOL"},
            "priceUsd": "0.25", "priceChange": {"h24": "12.5", "h1": "bad"},
            "volume": {"h24": 1000}, "liquidity": {"usd": 5000}, "fdv": 9000,
            "pairCreatedAt": NOW_MS, "info": {"imageUrl": "https://example.invalid/l.png"},
            "txns": {"h1": {"buys": 5, "sells": 2}},
        })
        self.assertEqual(t["chainId"], "solana")
        self.assertEqual(t["priceUsd"], 0.25)
        self.assertEqual(t["change"]["h24"], 12.5)
        self.assertIsNone(t["change"]["h1"])  # malformed -> None, not 0
        self.assertIsNone(t["marketCap"])  # absent -> None, not copied from fdv
        self.assertEqual(t["fdv"], 9000)
        self.assertEqual(t["txns"]["h1"], {"buys": 5, "sells": 2})
        self.assertIsNone(t["txns"]["h24"]["buys"])
        self.assertEqual(t["logo"], "https://example.invalid/l.png")

    def test_unusable_pairs_dropped(self):
        self.assertIsNone(normalize_dex_pair({"chainId": "solana", "baseToken": {}}))
        self.assertIsNone(normalize_dex_pair("nope"))

    def test_birdeye_row(self):
        t = normalize_birdeye_token({"address": "A", "symbol": "B", "price": 2, "liquidity": 100,
                                     "volume24hUSD": 50, "price24hChangePercent": -3, "recent_listing_time": 1_700_000_000})
        self.assertEqual(t["tokenAddress"], "A")
        self.assertEqual(t["change"]["h24"], -3)
        self.assertEqual(t["pairCreatedAt"], 1_700_000_000_000)
        self.assertIsNone(t["pairAddress"])
        self.assertIsNone(normalize_birdeye_token({"symbol": "x"}))

    def test_dedupe_keeps_deepest_liquidity(self):
        a, b = tok("A", liq=10), tok("A", liq=99)
        out = dedupe([a, b, None])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["liquidityUsd"], 99)

    def test_age_from_real_creation_time_only(self):
        self.assertEqual(with_age(tok("A", created=NOW_MS - 600000), NOW_MS)["ageMinutes"], 10.0)
        self.assertIsNone(with_age(tok("A", created=None), NOW_MS)["ageMinutes"])


class SectionTests(unittest.TestCase):
    def setUp(self):
        self.tokens = [
            tok("UP1", ch24=300), tok("UP2", ch24=50), tok("DN1", ch24=-60), tok("DN2", ch24=-5),
            tok("FLAT", ch24=0), tok("THIN", ch24=900, liq=100),
            tok("NEW1", created=NOW_MS - 5 * 60000), tok("NEW2", created=NOW_MS - 3 * 3600000),
            tok("OLD", created=NOW_MS - 90 * 3600000), tok("UNKNOWN_AGE", created=None),
            tok("ETH", chain="eth", ch24=10),
        ]

    def test_gainers_sorted_and_filtered(self):
        rows = sections.gainers(self.tokens)
        self.assertEqual([t["symbol"] for t in rows][:2], ["UP1", "UP2"])
        self.assertNotIn("THIN", [t["symbol"] for t in rows])  # below liquidity floor
        self.assertNotIn("FLAT", [t["symbol"] for t in rows])

    def test_losers_sorted(self):
        self.assertEqual([t["symbol"] for t in sections.losers(self.tokens)], ["DN1", "DN2"])

    def test_chain_filter(self):
        self.assertEqual([t["symbol"] for t in sections.gainers(self.tokens, chain="eth")], ["ETH"])

    def test_new_launches_exclude_old_and_unknown_age(self):
        rows = sections.new_launches(self.tokens, now_ms=NOW_MS, max_age_hours=24)
        self.assertEqual([t["symbol"] for t in rows], ["NEW1", "NEW2"])

    def test_trending_uses_hourly_volume(self):
        toks = [tok("A", vol1=10), tok("B", vol1=500), tok("C", vol1=0)]
        self.assertEqual([t["symbol"] for t in sections.trending(toks)], ["B", "A"])

    def test_discovery_search_and_sort(self):
        toks = [tok("DOGE", liq=1000), tok("DOGGO", liq=9000), tok("CAT", liq=5000)]
        rows = sections.discovery(toks, q="dog", sort="liquidity")
        self.assertEqual([t["symbol"] for t in rows], ["DOGGO", "DOGE"])
        capped = sections.discovery([tok("BIG", mcap=1e9), tok("SMALL", mcap=1e5)], max_mcap=1e6)
        self.assertEqual([t["symbol"] for t in capped], ["SMALL"])

    def test_build_section_adds_age_and_rejects_unknown(self):
        rows = sections.build_section("new", self.tokens, now_ms=NOW_MS)
        self.assertEqual(rows[0]["ageMinutes"], 5.0)
        with self.assertRaises(ValueError):
            sections.build_section("bogus", [], now_ms=NOW_MS)


class FakeFetch:
    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, url):
        self.calls.append(url)
        for fragment, value in self.routes.items():
            if fragment in url:
                if isinstance(value, Exception):
                    raise value
                return value
        raise ProviderError("no route for " + url)


def dex_pair(address, symbol, chain="solana", liq=20000, ch24=5):
    return {"chainId": chain, "pairAddress": "pool_" + symbol, "baseToken": {"address": address, "name": symbol, "symbol": symbol},
            "quoteToken": {"symbol": "SOL"}, "priceUsd": "1", "priceChange": {"h24": ch24}, "volume": {"h24": 9000, "h1": 100},
            "liquidity": {"usd": liq}, "pairCreatedAt": NOW_MS}


class DexScreenerProviderTests(unittest.TestCase):
    def test_universe_combines_feeds_and_search(self):
        fetch = FakeFetch({
            "/token-profiles/latest": [{"chainId": "solana", "tokenAddress": "AAA"}, {"chainId": "eth", "tokenAddress": "ETHX"}],
            "/token-boosts/latest": [{"chainId": "solana", "tokenAddress": "BBB"}],
            "/token-boosts/top": ProviderError("boom"),
            "/tokens/v1/solana/": [dex_pair("AAA", "AAA"), dex_pair("BBB", "BBB")],
            "/latest/dex/search": {"pairs": [dex_pair("CCC", "CCC"), dex_pair("ETH1", "E", chain="eth")]},
        })
        provider = DexScreenerProvider(fetch=fetch, searches=("meme",))
        tokens, errors = provider.universe()
        self.assertEqual({t["symbol"] for t in tokens}, {"AAA", "BBB", "CCC"})  # eth filtered out
        self.assertIn("boosts_top", errors)  # failed feed reported, not hidden
        self.assertFalse(any("ETHX" in u for u in fetch.calls))

    def test_all_failing_raises(self):
        provider = DexScreenerProvider(fetch=FakeFetch({"dexscreener": ProviderError("down")}), searches=("meme",))
        with self.assertRaises(ProviderError):
            provider.universe()

    def test_search(self):
        provider = DexScreenerProvider(fetch=FakeFetch({"/latest/dex/search": {"pairs": [dex_pair("ZZZ", "ZZZ")]}}))
        self.assertEqual(provider.search("zzz")[0]["tokenAddress"], "ZZZ")


class BirdeyeProviderTests(unittest.TestCase):
    def test_unconfigured_never_calls_network(self):
        fetch = FakeFetch({})
        provider = BirdeyeProvider(api_key="", fetch=fetch)
        self.assertFalse(provider.configured())
        with self.assertRaises(ProviderError):
            provider.universe()
        self.assertEqual(fetch.calls, [])

    def test_configured_parses_and_reports_failed_feed(self):
        fetch = FakeFetch({
            "token_trending": {"data": {"tokens": [{"address": "T1", "symbol": "T", "price": 1, "liquidity": 10, "volume24hUSD": 5}]}},
            "new_listing": ProviderError("tier does not allow"),
        })
        tokens, errors = BirdeyeProvider(api_key="k", fetch=fetch).universe()
        self.assertEqual(tokens[0]["source"], "birdeye")
        self.assertIn("new_listing", errors)


class StubProvider(MarketProvider):
    def __init__(self, name, tokens=None, error=None, configured=True, searchable=False):
        self.name, self._tokens, self._error, self._configured = name, tokens or [], error, configured
        self.supports_search = searchable
        self.calls = 0

    def configured(self):
        return self._configured

    def universe(self):
        self.calls += 1
        if self._error:
            raise ProviderError(self._error)
        return list(self._tokens), {}

    def search(self, query):
        self.calls += 1
        if self._error:
            raise ProviderError(self._error)
        return [t for t in self._tokens if query.lower() in t["symbol"].lower()]


class Clock:
    def __init__(self, now=NOW_MS / 1000):
        self.now = now

    def __call__(self):
        return self.now


class ServiceTests(unittest.TestCase):
    def make(self, provider, **kw):
        self.clock = Clock()
        return MarketService([provider], clock=self.clock, **kw)

    def test_fresh_fetch_is_live_and_stamped(self):
        svc = self.make(StubProvider("p", [tok("UP", ch24=40)]))
        r = svc.section("gainers")
        self.assertEqual(r["status"], LIVE)
        self.assertTrue(r["ok"])
        self.assertEqual(r["items"][0]["symbol"], "UP")
        self.assertIsNotNone(r["items"][0]["lastUpdated"])
        self.assertEqual(r["sources"], ["p"])
        self.assertEqual(r["rankBasis"], sections.RANK_BASIS["gainers"])

    def test_cache_prevents_refetch_within_ttl(self):
        p = StubProvider("p", [tok("UP", ch24=40)])
        svc = self.make(p, ttl=30)
        svc.section("gainers")
        self.clock.now += 10
        svc.section("losers")
        self.assertEqual(p.calls, 1)

    def test_provider_failure_serves_labelled_stale_data(self):
        p = StubProvider("p", [tok("UP", ch24=40)])
        svc = self.make(p, ttl=30)
        svc.section("gainers")
        p._error = "provider down"
        self.clock.now += 120
        r = svc.section("gainers")
        self.assertEqual(r["status"], CACHED)
        self.assertEqual(r["items"][0]["symbol"], "UP")
        self.assertIn("provider down", r["providerErrors"]["p"])
        self.assertIn("last verified data", r["notice"])
        self.clock.now += 1000
        self.assertEqual(svc.section("gainers")["status"], DELAYED)

    def test_very_old_data_is_unavailable_and_empty(self):
        p = StubProvider("p", [tok("UP", ch24=40)])
        svc = self.make(p, ttl=30)
        svc.section("gainers")
        p._error = "down"
        self.clock.now += 5000
        r = svc.section("gainers")
        self.assertEqual(r["status"], UNAVAILABLE)
        self.assertEqual(r["items"], [])
        self.assertFalse(r["ok"])

    def test_nothing_ever_fetched_is_unavailable_not_fake(self):
        svc = self.make(StubProvider("p", error="down"))
        r = svc.section("trending")
        self.assertEqual(r["status"], UNAVAILABLE)
        self.assertEqual(r["count"], 0)

    def test_unconfigured_provider_is_skipped_and_reported(self):
        svc = self.make(StubProvider("p", [tok("UP", ch24=5)], configured=False))
        r = svc.section("gainers")
        self.assertEqual(r["status"], UNAVAILABLE)
        self.assertEqual(r["providerErrors"]["p"], "not configured")

    def test_multi_provider_merge_survives_one_failure(self):
        good = StubProvider("good", [tok("UP", ch24=9)])
        bad = StubProvider("bad", error="x")
        svc = MarketService([bad, good], clock=Clock())
        r = svc.section("gainers")
        self.assertEqual(r["status"], LIVE)
        self.assertEqual(r["sources"], ["good"])
        self.assertIn("bad", r["providerErrors"])

    def test_search_is_cached_and_filtered(self):
        p = StubProvider("p", [tok("DOGE"), tok("CAT")], searchable=True)
        svc = self.make(p, search_ttl=20)
        r = svc.search("dog")
        self.assertEqual([t["symbol"] for t in r["items"]], ["DOGE"])
        svc.search("dog")
        self.assertEqual(p.calls, 1)
        self.assertEqual(r["query"], "dog")

    def test_search_without_search_providers_is_unavailable(self):
        r = self.make(StubProvider("p", [tok("X")])).search("x")
        self.assertEqual(r["status"], UNAVAILABLE)

    def test_status_report(self):
        p = StubProvider("p", [tok("UP", ch24=1)])
        svc = self.make(p)
        svc.section("gainers")
        s = svc.status()
        self.assertEqual(s["providers"][0]["name"], "p")
        self.assertIsNotNone(s["providers"][0]["lastOkAt"])
        self.assertEqual(s["universe"]["cachedTokens"], 1)

    def test_unknown_section(self):
        with self.assertRaises(ValueError):
            self.make(StubProvider("p")).section("nope")


class CacheTests(unittest.TestCase):
    def test_eviction_and_age(self):
        clock = Clock(100)
        cache = SnapshotCache(clock, max_entries=2)
        cache.set("a", 1)
        clock.now = 101
        cache.set("b", 2)
        clock.now = 102
        cache.set("c", 3)
        self.assertIsNone(cache.get("a"))
        self.assertEqual(cache.age("c"), 0)
        self.assertTrue(math.isclose(cache.age("b"), 1))


if __name__ == "__main__":
    unittest.main()
