"""Live public-source crawler for HUNTX AI.
Fetches public DEX Screener discovery feeds on demand; never asks for wallet secrets.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from urllib.parse import quote
import re
from fastapi import APIRouter, Query
import json, time

router = APIRouter(prefix="/crawler", tags=["crawler"])
BASE = "https://api.dexscreener.com"
HEADERS = {"User-Agent": "HUNTX-AI/0.2 (+public market discovery)", "Accept": "application/json"}
TIMEOUT = 9
_SCAN_CACHE = {"at": 0.0, "payload": None}

def _get_url(url: str):
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=TIMEOUT) as response:
        if response.status != 200:
            raise RuntimeError(f"upstream HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))

def _get(path: str):
    return _get_url(BASE + path)

def _sources():
    # Independent public feeds. Failures are isolated so one provider endpoint
    # cannot prevent the rest of the scan from returning.
    paths = {
        "latest_profiles": "/token-profiles/latest/v1",
        "latest_boosts": "/token-boosts/latest/v1",
        "top_boosts": "/token-boosts/top/v1",
        "pump_fun_search": "/latest/dex/search?q=pump.fun",
        "meme_search": "/latest/dex/search?q=meme",
        "solana_meme_search": "/latest/dex/search?q=solana%20meme",
    }
    results, errors = {}, {}
    with ThreadPoolExecutor(max_workers=len(paths) + 1) as pool:
        jobs = {pool.submit(_get, path): name for name, path in paths.items()}
        jobs[pool.submit(_get_url, "https://api.geckoterminal.com/api/v2/networks/solana/new_pools?page=1")] = "gecko_new_pools"
        for future in as_completed(jobs):
            name = jobs[future]
            try:
                results[name] = future.result()
            except Exception as exc:
                errors[name] = str(exc)[:180]
    return results, errors

def _token_key(token):
    return (str(token.get("chainId", "")).lower(), str(token.get("tokenAddress", "")).lower())

def _pair_token(pair):
    base = pair.get("baseToken") or {}
    quote = pair.get("quoteToken") or {}
    return {
        "chainId": pair.get("chainId"),
        "tokenAddress": base.get("address"),
        "name": base.get("name"),
        "symbol": base.get("symbol"),
        "logo": base.get("logoURI") or base.get("icon"),
        "priceUsd": pair.get("priceUsd"),
        "priceChange": pair.get("priceChange") or {},
        "volume": pair.get("volume") or {},
        "liquidity": pair.get("liquidity") or {},
        "marketCap": pair.get("marketCap") or pair.get("fdv"),
        "fdv": pair.get("fdv"),
        "pairAddress": pair.get("pairAddress"),
        "dexId": pair.get("dexId"),
        "url": pair.get("url"),
        "pairCreatedAt": pair.get("pairCreatedAt"),
        "txns": pair.get("txns") or {},
        "source": "dexscreener_pairs",
    }

def _normalise_profile(p, source):
    return {
        "chainId": p.get("chainId"),
        "tokenAddress": p.get("tokenAddress"),
        "name": p.get("description") or p.get("name") or p.get("symbol") or "Unknown token",
        "symbol": p.get("symbol") or "",
        "logo": p.get("icon") or p.get("header"),
        "url": p.get("url"),
        "source": source,
    }

@router.get("/status")
def crawler_status():
    return {"ok": True, "crawler": "on-demand-public-source-crawler", "sources": [
        "DexScreener latest token profiles", "DexScreener latest boosts",
        "DexScreener top boosts", "DexScreener pair search (pump.fun, meme, Solana meme)", "GeckoTerminal Solana newest pools"
    ], "mode": "live scan on request", "lastScan": None}

@router.get("/scan")
def scan(limit: int = Query(60, ge=10, le=150), chain: str = Query("all"), q: str = Query("")):
    started = time.time()
    cached = _SCAN_CACHE.get("payload")
    if cached and time.time() - _SCAN_CACHE.get("at", 0.0) < 45:
        cached_tokens = cached.get("tokens", [])
        if chain.lower() != "all":
            cached_tokens = [t for t in cached_tokens if str(t.get("chainId", "")).lower() == chain.lower()]
        if q.strip():
            term = q.strip().lower()
            cached_tokens = [t for t in cached_tokens if term in (str(t.get("name", "")) + " " + str(t.get("symbol", "")) + " " + str(t.get("tokenAddress", ""))).lower()]
        return {**cached, "count": len(cached_tokens[:limit]), "tokens": cached_tokens[:limit], "cacheHit": True}
    feeds, errors = _sources()
    tokens = {}
    def merge(token, source):
        address = token.get("tokenAddress")
        chain_id = token.get("chainId")
        if not address or not chain_id:
            return
        key = (str(chain_id).lower(), str(address).lower())
        existing = tokens.get(key, {})
        # Prefer actual pair market data, but retain profile image/source metadata.
        merged = {**existing, **{k:v for k,v in token.items() if v not in (None, "", {})}}
        merged["sources"] = sorted(set(existing.get("sources", []) + [source]))
        tokens[key] = merged

    for name in ("latest_profiles", "latest_boosts", "top_boosts"):
        data = feeds.get(name) or []
        if isinstance(data, list):
            for p in data:
                merge(_normalise_profile(p, name), name)

    for name in ("pump_fun_search", "meme_search", "solana_meme_search"):
        data = feeds.get(name) or {}
        for pair in (data.get("pairs") or []) if isinstance(data, dict) else []:
            merge(_pair_token(pair), name)

    gecko = feeds.get("gecko_new_pools") or {}
    included = {item.get("id"): item.get("attributes", {}) for item in gecko.get("included", []) if item.get("type") == "token"}
    for pool in gecko.get("data", []) if isinstance(gecko, dict) else []:
        attrs = pool.get("attributes") or {}
        rel = (pool.get("relationships") or {}).get("base_token", {}).get("data") or {}
        token = included.get(rel.get("id"), {})
        created = attrs.get("pool_created_at")
        created_ms = None
        if created:
            try:
                created_ms = int(datetime.fromisoformat(created.replace("Z", "+00:00")).timestamp() * 1000)
            except Exception:
                pass
        tx = attrs.get("transactions") or {}
        h1 = tx.get("h1") or {}
        h24 = tx.get("h24") or {}
        merge({
            "chainId": "solana",
            "tokenAddress": token.get("address"),
            "name": token.get("name") or attrs.get("name"),
            "symbol": token.get("symbol") or "",
            "logo": token.get("image_url"),
            "priceUsd": attrs.get("base_token_price_usd"),
            "priceChange": {"h24": (attrs.get("price_change_percentage") or {}).get("h24")},
            "volume": attrs.get("volume_usd") or {},
            "liquidity": {"usd": attrs.get("reserve_in_usd")},
            "marketCap": attrs.get("market_cap_usd") or attrs.get("fdv_usd"),
            "fdv": attrs.get("fdv_usd"),
            "pairAddress": attrs.get("address"),
            "dexId": "geckoterminal",
            "url": "https://www.geckoterminal.com/solana/pools/" + str(attrs.get("address") or ""),
            "pairCreatedAt": created_ms,
            "txns": {"h1": h1, "h24": h24},
            "source": "geckoterminal_new_pools",
        }, "geckoterminal_new_pools")

    # Enrich discovered profiles by exact token address, grouped in bounded batches.
    candidates = list(tokens.values())
    addresses_by_chain = {}
    for t in candidates:
        addresses_by_chain.setdefault(t.get("chainId"), []).append(t.get("tokenAddress"))
    enrich_jobs = []
    for chain_id, addresses in addresses_by_chain.items():
        for i in range(0, min(len(addresses), 120), 30):
            batch = addresses[i:i+30]
            if batch:
                enrich_jobs.append((chain_id, batch))
    def enrich(job):
        chain_id, addresses = job
        return _get(f"/tokens/v1/{chain_id}/" + ",".join(addresses))
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(enrich, job) for job in enrich_jobs]
        for future in as_completed(jobs):
            try:
                for pair in future.result():
                    merge(_pair_token(pair), "token_pair_enrichment")
            except Exception as exc:
                errors["token_enrichment"] = str(exc)[:180]

    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    output = []
    for t in tokens.values():
        created = t.get("pairCreatedAt")
        age_minutes = max(0, int((now_ms - created) / 60000)) if isinstance(created, (int, float)) else None
        changes = t.get("priceChange") or {}
        h24 = changes.get("h24")
        volume = t.get("volume") or {}
        liq = t.get("liquidity") or {}
        txns = t.get("txns") or {}
        h1 = txns.get("h1") or {}
        buys, sells = h1.get("buys", 0) or 0, h1.get("sells", 0) or 0
        t.update({
            "ageMinutes": age_minutes,
            "isNew": bool(age_minutes is not None and age_minutes <= 1440),
            "change24h": h24,
            "volume24h": volume.get("h24"),
            "liquidityUsd": liq.get("usd"),
            "buys1h": buys, "sells1h": sells,
            "txns1h": buys + sells,
            "buySellRatio1h": round(buys / max(sells, 1), 2),
            "scannedAt": datetime.now(timezone.utc).isoformat(),
        })
        risk_flags = []
        liquidity_value = float(t.get("liquidityUsd") or 0)
        volume_value = float(t.get("volume24h") or 0)
        if liquidity_value and liquidity_value < 10000:
            risk_flags.append("Low reported liquidity")
        if age_minutes is not None and age_minutes < 60:
            risk_flags.append("Very new pool")
        if liquidity_value and volume_value > liquidity_value * 8:
            risk_flags.append("Unusually high volume-to-liquidity ratio")
        if buys + sells < 5:
            risk_flags.append("Limited recent trading activity")
        t["riskFlags"] = risk_flags
        t["marketRiskLevel"] = "elevated" if len(risk_flags) >= 2 else ("watch" if risk_flags else "market-data-only")
        output.append(t)
    output.sort(key=lambda t: (t.get("isNew", False), float(t.get("volume24h") or 0)), reverse=True)
    payload = {
        "ok": bool(output) or not errors,
        "mode": "live_public_data",
        "scannedAt": datetime.now(timezone.utc).isoformat(),
        "durationMs": int((time.time() - started) * 1000),
        "sourceCount": len(feeds),
        "sourceErrors": errors,
        "count": len(output),
        "tokens": output,
        "notice": "Public market discovery only. New-launch status uses pair creation timestamps when supplied; contract safety is not certified by this feed.",
        "cacheHit": False
    }
    _SCAN_CACHE["at"] = time.time()
    _SCAN_CACHE["payload"] = payload
    selected = output
    if chain.lower() != "all":
        selected = [t for t in selected if str(t.get("chainId", "")).lower() == chain.lower()]
    if q.strip():
        term = q.strip().lower()
        selected = [t for t in selected if term in (str(t.get("name", "")) + " " + str(t.get("symbol", "")) + " " + str(t.get("tokenAddress", ""))).lower()]
    return {**payload, "count": len(selected[:limit]), "tokens": selected[:limit]}

@router.get("/chart/{chain_id}/{pool_address}")
def historical_chart(chain_id: str, pool_address: str, limit: int = Query(1000, ge=20, le=1000)):
    # GeckoTerminal OHLCV is public market data; return raw monthly candles only.
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", chain_id) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,160}", pool_address):
        from fastapi import HTTPException
        raise HTTPException(400, "Invalid chain or pool identifier")
    network_aliases = {"ethereum": "eth", "polygon": "polygon_pos", "avalanche": "avax", "binance-smart-chain": "bsc"}
    network = network_aliases.get(chain_id.lower(), chain_id.lower())
    url = ("https://api.geckoterminal.com/api/v2/networks/" + quote(network, safe="") +
           "/pools/" + quote(pool_address, safe="") +
           "/ohlcv/month?aggregate=1&limit=" + str(limit) + "&currency=usd")
    try:
        payload = _get_url(url)
        data = payload.get("data") or {}
        attrs = data.get("attributes") or {}
        rows = attrs.get("ohlcv_list") or []
        candles = [{"time": row[0], "open": row[1], "high": row[2], "low": row[3], "close": row[4], "volume": row[5]}
                   for row in reversed(rows) if isinstance(row, list) and len(row) >= 6]
        return {"ok": True, "timeframe": "1M", "candles": candles, "count": len(candles)}
    except Exception as exc:
        from fastapi import HTTPException
        raise HTTPException(502, "Historical candle feed unavailable: " + str(exc)[:120])
