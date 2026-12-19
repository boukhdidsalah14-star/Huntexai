"""Pure ranking/filtering functions behind the market sections.

Every function takes already-normalised tokens, so rankings are derived only
from provider data. Nothing here generates or pads values.
"""
from __future__ import annotations

from app.market.normalize import dedupe, with_age

SECTIONS = ("gainers", "losers", "new", "trending", "discovery")
SORT_KEYS = ("liquidity", "volume24h", "marketCap", "change24h", "age")


def _liq(t):
    return t.get("liquidityUsd") or 0


def _vol(t, window="h24"):
    return (t.get("volume") or {}).get(window) or 0


def _chg(t, window="h24"):
    return (t.get("change") or {}).get(window)


def _eligible(tokens, min_liquidity, min_volume24h, chain):
    out = []
    for t in tokens:
        if chain and chain != "all" and t.get("chainId") != chain:
            continue
        if _liq(t) < min_liquidity or _vol(t) < min_volume24h:
            continue
        out.append(t)
    return out


def gainers(tokens, *, min_liquidity=5000, min_volume24h=1000, chain="all", limit=50):
    pool = [t for t in _eligible(tokens, min_liquidity, min_volume24h, chain) if (_chg(t) or 0) > 0]
    pool.sort(key=lambda t: _chg(t), reverse=True)
    return pool[:limit]


def losers(tokens, *, min_liquidity=5000, min_volume24h=1000, chain="all", limit=50):
    pool = [t for t in _eligible(tokens, min_liquidity, min_volume24h, chain) if (_chg(t) is not None and _chg(t) < 0)]
    pool.sort(key=lambda t: _chg(t))
    return pool[:limit]


def new_launches(tokens, *, now_ms, max_age_hours=24, min_liquidity=0, chain="all", limit=50):
    """Tokens whose trading pair was created within ``max_age_hours`` (newest first).

    Tokens with no known creation time are excluded rather than guessed.
    """
    cutoff = now_ms - max_age_hours * 3600 * 1000
    pool = [t for t in _eligible(tokens, min_liquidity, 0, chain) if t.get("pairCreatedAt") and cutoff <= t["pairCreatedAt"] <= now_ms]
    pool.sort(key=lambda t: t["pairCreatedAt"], reverse=True)
    return pool[:limit]


def trending(tokens, *, min_liquidity=10000, chain="all", limit=50):
    """Ranked by traded volume over the last hour (tokens without 1h volume are skipped).

    The ranking basis is deliberately simple and is returned to the client so
    users can see exactly why a token is listed.
    """
    pool = [t for t in _eligible(tokens, min_liquidity, 0, chain) if _vol(t, "h1") > 0]
    pool.sort(key=lambda t: _vol(t, "h1"), reverse=True)
    return pool[:limit]


def _market_value(t):
    return t.get("marketCap") if t.get("marketCap") is not None else (t.get("fdv") or 0)


def discovery(tokens, *, q="", chain="all", min_liquidity=0, min_volume24h=0, max_mcap=None, sort="liquidity", now_ms=0, limit=50):
    """Broad filterable list: text search, chain, liquidity, volume, market-cap ceiling."""
    needle = (q or "").strip().lower()
    pool = []
    for t in _eligible(tokens, min_liquidity, min_volume24h, chain):
        if needle and needle not in " ".join(str(t.get(k) or "") for k in ("name", "symbol", "tokenAddress")).lower():
            continue
        if max_mcap is not None and _market_value(t) > max_mcap:
            continue
        pool.append(t)
    keyfns = {
        "liquidity": lambda t: _liq(t),
        "volume24h": lambda t: _vol(t),
        "marketCap": lambda t: _market_value(t),
        "change24h": lambda t: _chg(t) if _chg(t) is not None else float("-inf"),
        "age": lambda t: t.get("pairCreatedAt") or 0,
    }
    pool.sort(key=keyfns.get(sort, keyfns["liquidity"]), reverse=True)
    return pool[:limit]


RANK_BASIS = {
    "gainers": "24h price change, highest first",
    "losers": "24h price change, lowest first",
    "new": "pair creation time, newest first",
    "trending": "traded volume over the last hour",
    "discovery": "selected sort key",
}


def build_section(name, tokens, *, now_ms, **params):
    """Dispatch to a section and attach token ages. ``tokens`` need not be deduped."""
    if name not in SECTIONS:
        raise ValueError("unknown section: " + str(name))
    tokens = dedupe(tokens)
    if name == "gainers":
        rows = gainers(tokens, **params)
    elif name == "losers":
        rows = losers(tokens, **params)
    elif name == "new":
        rows = new_launches(tokens, now_ms=now_ms, **params)
    elif name == "trending":
        rows = trending(tokens, **params)
    else:
        rows = discovery(tokens, now_ms=now_ms, **params)
    return [with_age(t, now_ms) for t in rows]
