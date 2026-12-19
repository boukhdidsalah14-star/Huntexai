"""DexScreener provider (public API, no key required)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote

from app.market.normalize import normalize_dex_pair
from app.market.providers.base import MarketProvider, ProviderError, default_fetch

BASE = "https://api.dexscreener.com"
# Feeds that list tokens (address only); market data is resolved afterwards.
ADDRESS_FEEDS = {
    "profiles_latest": "/token-profiles/latest/v1",
    "boosts_latest": "/token-boosts/latest/v1",
    "boosts_top": "/token-boosts/top/v1",
}
# Search feeds return full pair objects directly.
DEFAULT_SEARCHES = ("pump.fun", "meme", "solana meme", "pepe", "doge", "cat", "bonk", "wif", "inu", "frog")
BATCH = 30  # DexScreener accepts up to 30 comma-separated addresses.


class DexScreenerProvider(MarketProvider):
    name = "dexscreener"
    supports_search = True

    def __init__(self, fetch=None, chains=("solana",), searches=DEFAULT_SEARCHES, max_workers=8):
        self._fetch = fetch or default_fetch()
        self.chains = tuple(c.lower() for c in chains)
        self.searches = tuple(searches)
        self.max_workers = max_workers

    def _search_pairs(self, query):
        data = self._fetch(BASE + "/latest/dex/search?q=" + quote(query))
        pairs = data.get("pairs") if isinstance(data, dict) else None
        return pairs if isinstance(pairs, list) else []

    def _resolve(self, chain, addresses):
        data = self._fetch(BASE + "/tokens/v1/" + quote(chain, safe="") + "/" + ",".join(addresses))
        return data if isinstance(data, list) else []

    def universe(self):
        errors, pairs, addresses = {}, [], {}
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            jobs = {pool.submit(self._fetch, BASE + path): ("feed", name) for name, path in ADDRESS_FEEDS.items()}
            for term in self.searches:
                jobs[pool.submit(self._search_pairs, term)] = ("search", term)
            for future in as_completed(jobs):
                kind, name = jobs[future]
                try:
                    result = future.result()
                except Exception as exc:
                    errors[name] = str(exc)[:160]
                    continue
                if kind == "search":
                    pairs.extend(result)
                else:
                    rows = result if isinstance(result, list) else []
                    for row in rows:
                        chain = str(row.get("chainId") or "").lower()
                        address = row.get("tokenAddress")
                        if chain in self.chains and address:
                            addresses.setdefault(chain, set()).add(str(address))
            resolves = {}
            for chain, addrs in addresses.items():
                addrs = sorted(addrs)
                for i in range(0, len(addrs), BATCH):
                    resolves[pool.submit(self._resolve, chain, addrs[i:i + BATCH])] = chain
            for future in as_completed(resolves):
                try:
                    pairs.extend(future.result())
                except Exception as exc:
                    errors["resolve:" + resolves[future]] = str(exc)[:160]
        tokens = [t for t in (normalize_dex_pair(p, self.name) for p in pairs) if t and t["chainId"] in self.chains]
        if not tokens:
            raise ProviderError("DexScreener returned no usable tokens (" + ("; ".join(sorted(errors)) or "empty feeds") + ")")
        return tokens, errors

    def search(self, query):
        tokens = [t for t in (normalize_dex_pair(p, self.name) for p in self._search_pairs(query)) if t]
        return [t for t in tokens if t["chainId"] in self.chains] if self.chains else tokens
