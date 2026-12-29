"""Provider-based market data layer.

Every result carries its source, a fetch timestamp and an explicit data state:
  LIVE        fresh response from a provider
  CACHED      served from the local cache because the provider was slow/failed but a recent copy exists
  DELAYED     stale copy served because every provider failed (older than the cache TTL)
  UNAVAILABLE no provider and no copy; the caller must show "unavailable", never filler data

No provider ever fabricates values. Fetchers are injected so tests never touch the network.
"""
import json
import math
import os
import time
from dataclasses import dataclass, field
from urllib.request import Request, urlopen

LIVE, CACHED, DELAYED, UNAVAILABLE = "LIVE", "CACHED", "DELAYED", "UNAVAILABLE"


def http_get_json(url, headers=None, timeout=12):
    req = Request(url, headers={"Accept": "application/json", "User-Agent": "HUNTX-AI/0.3", **(headers or {})})
    with urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode())


@dataclass
class MarketResult:
    state: str
    source: str | None
    fetched_at: float | None
    data: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    def as_dict(self):
        return {"state": self.state, "source": self.source, "fetched_at": self.fetched_at,
                "count": len(self.data), "items": self.data, "errors": self.errors}


def _num(v):
    try:
        f = float(v)
        return f if f == f and f not in (float("inf"), float("-inf")) else None
    except (TypeError, ValueError):
        return None


SUPPORTED_DEX_CHAINS = {"solana", "ethereum", "bsc"}
DEX_CHAIN_ALIASES = {"eth": "ethereum", "bnb": "bsc", "binance-smart-chain": "bsc"}


def normalise_dexscreener_pair(pair):
    """Map supported-chain DexScreener pairs to HUNTX's token shape without inventing fields."""
    if not isinstance(pair, dict):
        return None
    chain = str(pair.get("chainId") or "").strip().lower()
    chain = DEX_CHAIN_ALIASES.get(chain, chain)
    if chain not in SUPPORTED_DEX_CHAINS:
        return None
    base = pair.get("baseToken") or {}
    if not base.get("address") or not pair.get("pairAddress"):
        return None
    created = _num(pair.get("pairCreatedAt"))
    return {
        "chainId": chain, "tokenAddress": base["address"], "symbol": base.get("symbol"), "name": base.get("name"),
        "pairAddress": pair["pairAddress"], "pool": pair["pairAddress"], "dex": pair.get("dexId"),
        "priceUsd": _num(pair.get("priceUsd")), "liquidityUsd": _num((pair.get("liquidity") or {}).get("usd")),
        "volume24h": _num((pair.get("volume") or {}).get("h24")), "marketCap": _num(pair.get("marketCap") or pair.get("fdv")),
        "change5m": _num((pair.get("priceChange") or {}).get("m5")), "change1h": _num((pair.get("priceChange") or {}).get("h1")),
        "change24h": _num((pair.get("priceChange") or {}).get("h24")),
        "buys24h": _num(((pair.get("txns") or {}).get("h24") or {}).get("buys")),
        "sells24h": _num(((pair.get("txns") or {}).get("h24") or {}).get("sells")),
        "createdAt": created / 1000 if created else None, "logo": (pair.get("info") or {}).get("imageUrl"),
        "url": pair.get("url"),
    }


def normalise_birdeye_token(row):
    if not isinstance(row, dict) or not row.get("address"):
        return None
    return {
        "chainId": "solana", "tokenAddress": row["address"], "symbol": row.get("symbol"), "name": row.get("name"),
        "pairAddress": None, "pool": None, "dex": None, "priceUsd": _num(row.get("price")),
        "liquidityUsd": _num(row.get("liquidity")), "volume24h": _num(row.get("v24hUSD") or row.get("volume24hUSD")),
        "marketCap": _num(row.get("marketcap") or row.get("mc") or row.get("fdv")),
        "change5m": None, "change1h": _num(row.get("price1hChangePercent")), "change24h": _num(row.get("price24hChangePercent")),
        "buys24h": None, "sells24h": None, "createdAt": None, "logo": row.get("logoURI"), "url": None,
    }


class DexScreenerProvider:
    name = "dexscreener"

    def __init__(self, fetch=http_get_json):
        self.fetch = fetch

    def search(self, query):
        data = self.fetch("https://api.dexscreener.com/latest/dex/search?q=" + query)
        rows = [normalise_dexscreener_pair(p) for p in (data.get("pairs") or [])]
        return [r for r in rows if r]

    def new_launches(self):
        profiles = self.fetch("https://api.dexscreener.com/token-profiles/latest/v1")
        by_chain = {}
        for profile in profiles if isinstance(profiles, list) else []:
            if not isinstance(profile, dict) or not profile.get("tokenAddress"):
                continue
            chain = DEX_CHAIN_ALIASES.get(str(profile.get("chainId") or "").lower(), str(profile.get("chainId") or "").lower())
            if chain in SUPPORTED_DEX_CHAINS:
                by_chain.setdefault(chain, [])
                if profile["tokenAddress"] not in by_chain[chain] and len(by_chain[chain]) < 30:
                    by_chain[chain].append(profile["tokenAddress"])
        rows = []
        for chain, addresses in by_chain.items():
            if not addresses:
                continue
            data = self.fetch("https://api.dexscreener.com/tokens/v1/" + chain + "/" + ",".join(addresses))
            pairs = data if isinstance(data, list) else (data.get("pairs") or [])
            rows.extend(normalise_dexscreener_pair(pair) for pair in pairs)
        return sorted([row for row in rows if row], key=lambda row: row["createdAt"] or 0, reverse=True)


class BirdeyeProvider:
    """Requires BIRDEYE_API_KEY. Without it the provider reports itself unavailable instead of guessing."""
    name = "birdeye"

    def __init__(self, fetch=http_get_json, api_key=None):
        self.fetch = fetch
        self.api_key = api_key if api_key is not None else os.getenv("BIRDEYE_API_KEY", "")

    @property
    def configured(self):
        return bool(self.api_key)

    def _get(self, path):
        if not self.configured:
            raise RuntimeError("BIRDEYE_API_KEY is not configured")
        return self.fetch("https://public-api.birdeye.so" + path, headers={"X-API-KEY": self.api_key, "x-chain": "solana"})

    def trending(self):
        data = self._get("/defi/token_trending?sort_by=rank&sort_type=asc&limit=20")
        tokens = ((data.get("data") or {}).get("tokens")) or []
        return [r for r in (normalise_birdeye_token(t) for t in tokens) if r]


class MarketCache:
    def __init__(self, ttl=30, stale_ttl=1800, clock=time.time):
        self.ttl, self.stale_ttl, self.clock, self._store = ttl, stale_ttl, clock, {}

    def put(self, key, source, data):
        self._store[key] = (self.clock(), source, data)

    def get(self, key):
        item = self._store.get(key)
        if not item:
            return None
        at, source, data = item
        age = self.clock() - at
        if age <= self.ttl:
            return CACHED, source, at, data
        if age <= self.stale_ttl:
            return DELAYED, source, at, data
        return None


def resolve(cache, key, providers, clock=time.time):
    """Try each (name, callable) in order. Fall back to cache/stale copy, else UNAVAILABLE."""
    errors = []
    for name, call in providers:
        try:
            rows = call()
        except Exception as exc:
            errors.append({"source": name, "error": str(exc)[:160]})
            continue
        if rows:
            cache.put(key, name, rows)
            return MarketResult(LIVE, name, clock(), rows, errors)
        errors.append({"source": name, "error": "empty response"})
    hit = cache.get(key)
    if hit:
        state, source, at, data = hit
        return MarketResult(state, source, at, data, errors)
    return MarketResult(UNAVAILABLE, None, None, [], errors)


def sort_movers(rows, direction="gain", min_liquidity=5000):
    """Gainers/losers from real 24h change. Coerce provider strings safely; unknown values are excluded."""
    ok = []
    for row in rows:
        change = _num(row.get("change24h"))
        liquidity = _num(row.get("liquidityUsd"))
        if change is not None and liquidity is not None and liquidity >= min_liquidity:
            ok.append(row)
    return sorted(ok, key=lambda row: _num(row.get("change24h")), reverse=(direction == "gain"))


def dedupe(rows):
    """Keep one listing per chain/token, preferring the listing with deepest liquidity."""
    best = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        address = str(row.get("tokenAddress") or "").strip().lower()
        chain = str(row.get("chainId") or "").strip().lower()
        if not address or not chain:
            continue
        key = (chain, address)
        previous = best.get(key)
        try:
            liquidity = float(row.get("liquidityUsd") or 0)
            if not math.isfinite(liquidity):
                liquidity = 0
        except (TypeError, ValueError):
            liquidity = 0
        try:
            previous_liquidity = float((previous or {}).get("liquidityUsd") or 0)
            if not math.isfinite(previous_liquidity):
                previous_liquidity = 0
        except (TypeError, ValueError):
            previous_liquidity = 0
        if previous is None or liquidity > previous_liquidity:
            best[key] = row
    return list(best.values())
