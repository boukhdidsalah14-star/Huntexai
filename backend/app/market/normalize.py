"""Normalise provider payloads into one token schema.

Unknown or malformed values become ``None``. They are never defaulted to zero
or invented, so the UI can show "unavailable" truthfully.
"""
from __future__ import annotations

import math

WINDOWS = ("m5", "h1", "h6", "h24")


def num(value):
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _count(value):
    x = num(value)
    return int(x) if x is not None and x >= 0 else None


def _windows(source):
    source = source if isinstance(source, dict) else {}
    return {w: num(source.get(w)) for w in WINDOWS}


def normalize_dex_pair(pair, source="dexscreener"):
    """DexScreener pair object -> normalised token dict (None if unusable)."""
    if not isinstance(pair, dict):
        return None
    base = pair.get("baseToken") or {}
    quote = pair.get("quoteToken") or {}
    info = pair.get("info") or {}
    address = base.get("address")
    chain = pair.get("chainId")
    if not address or not chain:
        return None
    created = num(pair.get("pairCreatedAt"))
    txns = pair.get("txns") or {}
    return {
        "chainId": str(chain).lower(),
        "tokenAddress": str(address),
        "name": base.get("name") or base.get("symbol"),
        "symbol": base.get("symbol"),
        "logo": info.get("imageUrl"),
        "priceUsd": num(pair.get("priceUsd")),
        "change": _windows(pair.get("priceChange")),
        "volume": _windows(pair.get("volume")),
        "txns": {
            w: {"buys": _count((txns.get(w) or {}).get("buys")), "sells": _count((txns.get(w) or {}).get("sells"))}
            for w in WINDOWS
        },
        "liquidityUsd": num((pair.get("liquidity") or {}).get("usd")),
        "marketCap": num(pair.get("marketCap")),
        "fdv": num(pair.get("fdv")),
        "pairAddress": pair.get("pairAddress"),
        "dexId": pair.get("dexId"),
        "quoteSymbol": quote.get("symbol"),
        "pairCreatedAt": int(created) if created and created > 0 else None,
        "url": pair.get("url"),
        "source": source,
    }


def normalize_birdeye_token(row, chain="solana", source="birdeye"):
    """Birdeye token row -> normalised token dict (None if unusable).

    Birdeye field names vary by endpoint/tier, so every field is read
    defensively and missing values stay ``None``.
    """
    if not isinstance(row, dict):
        return None
    address = row.get("address")
    if not address:
        return None
    created = num(row.get("recent_listing_time") or row.get("liquidityAddedAt") or row.get("listing_time"))
    # Birdeye returns unix seconds for listing times; the schema uses ms.
    created_ms = int(created * 1000) if created and created > 0 else None
    change24 = num(row.get("price24hChangePercent", row.get("priceChange24hPercent")))
    return {
        "chainId": chain,
        "tokenAddress": str(address),
        "name": row.get("name") or row.get("symbol"),
        "symbol": row.get("symbol"),
        "logo": row.get("logoURI") or row.get("logo_uri"),
        "priceUsd": num(row.get("price")),
        "change": {"m5": None, "h1": num(row.get("price1hChangePercent")), "h6": None, "h24": change24},
        "volume": {"m5": None, "h1": num(row.get("volume1hUSD")), "h6": None, "h24": num(row.get("volume24hUSD", row.get("v24hUSD")))},
        "txns": {w: {"buys": None, "sells": None} for w in WINDOWS},
        "liquidityUsd": num(row.get("liquidity")),
        "marketCap": num(row.get("marketcap", row.get("market_cap"))),
        "fdv": num(row.get("fdv")),
        "pairAddress": None,
        "dexId": None,
        "quoteSymbol": None,
        "pairCreatedAt": created_ms,
        "url": None,
        "source": source,
    }


def token_key(token):
    return (str(token.get("chainId") or "").lower(), str(token.get("tokenAddress") or "").lower())


def dedupe(tokens):
    """One entry per (chain, token); keep the deepest-liquidity listing."""
    best = {}
    for token in tokens:
        if not token:
            continue
        key = token_key(token)
        if not key[1]:
            continue
        old = best.get(key)
        if old is None or (token.get("liquidityUsd") or 0) > (old.get("liquidityUsd") or 0):
            best[key] = token
    return list(best.values())


def with_age(token, now_ms):
    """Copy of ``token`` with ``ageMinutes`` computed from the real pair-creation time."""
    out = dict(token)
    created = token.get("pairCreatedAt")
    out["ageMinutes"] = round((now_ms - created) / 60000, 1) if created and now_ms >= created else None
    return out
