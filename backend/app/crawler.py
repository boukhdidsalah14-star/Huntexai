"""Live public-source crawler for HUNTX AI.
Fetches public DEX Screener discovery feeds on demand; never asks for wallet secrets.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from urllib.parse import quote, urlencode
import math
import re
from fastapi import APIRouter, Query, Header, Depends, HTTPException
import json, time
import os
import jwt
from jwt import PyJWKClient
from sqlalchemy import text
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, UniqueConstraint, func, case
from sqlalchemy.orm import declarative_base, sessionmaker

router = APIRouter(prefix="/crawler", tags=["crawler"])
BASE = "https://api.dexscreener.com"
HEADERS = {"User-Agent": "HUNTX-AI/0.2 (+public market discovery)", "Accept": "application/json"}
TIMEOUT = 9
_SCAN_CACHE = {"at": 0.0, "payload": None}
_NETWORK_CACHE = {"at": 0.0, "ids": []}
_CHART_CACHE = {}
_CHAIN_ORDER = ["ethereum", "solana", "bsc"]
_SUPPORTED_CHAIN_IDS = set(_CHAIN_ORDER)
_GECKO_NETWORK = {"ethereum": "eth", "solana": "solana", "bsc": "bsc"}
_FALLBACK_NETWORKS = ["solana", "eth", "bsc"]

def _normalise_chain_id(chain_id):
    value = str(chain_id or "").strip().lower()
    return {"eth": "ethereum", "bnb": "bsc", "binance-smart-chain": "bsc"}.get(value, value)

def _normalise_chain_filter(chain):
    value = str(chain or "all").strip().lower()
    if value in ("", "all"):
        return "all"
    value = _normalise_chain_id(value)
    if value not in _SUPPORTED_CHAIN_IDS:
        raise HTTPException(400, "HUNTX Market Intelligence supports Ethereum, Solana and BNB Smart Chain only.")
    return value

def _is_supported_chain(chain_id):
    return _normalise_chain_id(chain_id) in _SUPPORTED_CHAIN_IDS

def _get_url(url: str):
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=TIMEOUT) as response:
        if response.status != 200:
            raise RuntimeError(f"upstream HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))

def _get(path: str):
    return _get_url(BASE + path)

def _discover_networks():
    """Query the explicitly supported GeckoTerminal networks on every scan."""
    global _NETWORK_CURSOR
    now = time.time()
    ids = list(_FALLBACK_NETWORKS)
    _NETWORK_CACHE.update({"at": now, "ids": ids})
    return ids, len(ids)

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
        "broad_solana_search": "/latest/dex/search?q=solana",
        "memecoin_search": "/latest/dex/search?q=memecoin",
    }
    for keyword in ("doge", "inu", "pepe", "frog", "cat", "bonk", "wif", "wojak", "mog", "elon", "trump"):
        paths["meme_keyword_" + keyword] = "/latest/dex/search?q=" + quote(keyword)
    results, errors = {}, {}
    gecko_networks, total_networks = _discover_networks()
    results["_network_directory"] = {"sampled": gecko_networks, "total": total_networks}
    with ThreadPoolExecutor(max_workers=12) as pool:
        jobs = {pool.submit(_get, path): name for name, path in paths.items()}
        for network in gecko_networks:
            base_url = "https://api.geckoterminal.com/api/v2/networks/" + quote(network, safe="")
            jobs[pool.submit(_get_url, base_url + "/new_pools?include=base_token&page=1")] = "gecko_new_pools:" + network
            jobs[pool.submit(_get_url, base_url + "/trending_pools?include=base_token&page=1")] = "gecko_trending_pools:" + network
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
        "logo": (pair.get("info") or {}).get("imageUrl") or base.get("logoURI") or base.get("icon"),
        "socials": (pair.get("info") or {}).get("socials") or [],
        "websites": (pair.get("info") or {}).get("websites") or [],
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


def _clean_logo(value):
    """Only real image URLs; providers send placeholders such as 'missing.png'."""
    url = str(value or "").strip()
    return url if url.startswith("https://") and not url.endswith("missing.png") else None


def _liquidity(token):
    try:
        return float((token.get("liquidity") or {}).get("usd") or 0)
    except (TypeError, ValueError):
        return 0.0


def _number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and abs(number) != float("inf") else None


_POOL_FIELDS = ("pairAddress", "dexId", "url", "liquidity", "priceUsd", "priceChange", "volume", "txns",
                "marketCap", "fdv", "pairCreatedAt")


def _rank(tokens, sort):
    """Order the whole scan before the response limit is applied."""
    if sort in ("gain", "loss"):
        movers = []
        for t in tokens:
            change = _number(t.get("change24h"))
            if change is None or (_number(t.get("liquidityUsd")) or 0) < 5000:
                continue
            if (change > 0) if sort == "gain" else (change < 0):
                movers.append((change, t))
        movers.sort(key=lambda item: item[0], reverse=sort == "gain")
        return [t for _, t in movers]
    if sort == "trending":
        return sorted(tokens, key=lambda t: _number(t.get("volume24h")) or 0, reverse=True)
    return tokens


def _score_token(t):
    """Evidence-based market snapshot scores; not a prediction or safety audit."""
    liq = float(t.get("liquidityUsd") or 0)
    vol = float(t.get("volume24h") or 0)
    change = t.get("change24h")
    try: change = float(change) if change is not None else None
    except (TypeError, ValueError): change = None
    buys = int(t.get("buys1h") or 0)
    sells = int(t.get("sells1h") or 0)
    age = t.get("ageMinutes")
    flags = list(t.get("riskFlags") or [])
    score = 50.0
    evidence = []
    if liq >= 100000: score += 12; evidence.append("Deep reported liquidity")
    elif liq >= 25000: score += 7; evidence.append("Moderate reported liquidity")
    elif liq < 10000: score -= 18
    if vol >= 100000: score += 8; evidence.append("Strong reported 24h volume")
    elif vol >= 10000: score += 4
    if liq > 0 and vol > 0:
        ratio = vol / liq
        if 0.15 <= ratio <= 3: score += 6; evidence.append("Volume/liquidity ratio in a moderate range")
        elif ratio > 8: score -= 12
    if change is not None:
        if 0 < change <= 20: score += 6; evidence.append("Positive 24h momentum")
        elif change > 50: score -= 8; evidence.append("Extreme 24h price move")
        elif change < -20: score -= 8; evidence.append("Negative 24h momentum")
    total = buys + sells
    if total >= 100 and buys > sells: score += 7; evidence.append("Active recent buys exceed sells")
    elif total >= 100 and sells > buys: score -= 7; evidence.append("Recent sells exceed buys")
    elif total < 5: score -= 8
    if age is not None and age < 60: score -= 10
    elif age is not None and age >= 1440: evidence.append("Pool has at least one day of history")
    score = max(0, min(100, round(score)))
    # Missing evidence lowers confidence; this is deliberately separate from score.
    available = sum([liq > 0, vol > 0, change is not None, total > 0, age is not None])
    confidence = "high" if available >= 5 else ("medium" if available >= 3 else "low")
    risk = max(0, min(100, 100 - score + min(30, len(flags) * 10)))
    if len(flags) >= 2 or risk >= 70: stance = "high risk"
    elif risk >= 45: stance = "caution"
    else: stance = "watchlist candidate"
    return {"opportunityScore": score, "riskScore": risk, "analysisConfidence": confidence,
            "researchStance": stance, "positiveEvidence": evidence,
            "scoreDisclaimer": "Heuristic market snapshot, not a forecast, guarantee, personalised recommendation or contract security audit. Validate independently."}

@router.get("/status")
def crawler_status():
    return {"ok": True, "crawler": "on-demand-public-source-crawler", "sources": [
        "DexScreener token profiles, boosts and pair search (filtered to Ethereum, Solana and BNB Smart Chain)",
        "GeckoTerminal newest and trending pools on Ethereum, Solana and BNB Smart Chain"
    ], "supportedChains": list(_CHAIN_ORDER), "mode": "live scan on request", "lastScan": None}

def _normalise_x_posts(payload, limit=20):
    """Convert official X API v2 recent-search data into a stable, source-labelled shape."""
    users = {str(user.get("id")): user for user in (payload.get("includes") or {}).get("users", [])
             if isinstance(user, dict) and user.get("id")}
    posts = []
    for post in payload.get("data") or []:
        if not isinstance(post, dict) or not post.get("id") or not post.get("text"):
            continue
        author = users.get(str(post.get("author_id")), {})
        metrics = post.get("public_metrics") or {}
        posts.append({
            "id": str(post["id"]),
            "text": str(post["text"])[:4000],
            "createdAt": post.get("created_at"),
            "language": post.get("lang"),
            "author": {"id": author.get("id"), "name": author.get("name"),
                       "username": author.get("username"), "profileImageUrl": author.get("profile_image_url")},
            "metrics": {"likes": metrics.get("like_count"), "reposts": metrics.get("retweet_count"),
                        "replies": metrics.get("reply_count"), "quotes": metrics.get("quote_count")},
            "url": "https://x.com/" + str(author.get("username") or "i") + "/status/" + str(post["id"]),
            "source": "X API v2",
            "platform": "x",
        })
    return posts[:limit]


@router.get("/x-search")
def x_social_search(q: str = Query(..., min_length=2, max_length=120),
                    limit: int = Query(20, ge=1, le=100)):
    """Official X recent search. No scraping or access-control bypass; requires an authorised bearer token."""
    token = os.getenv("X_BEARER_TOKEN", "").strip()
    if not token:
        return {"ok": False, "provider": "X API v2", "dataState": "UNAVAILABLE",
                "query": q.strip(), "count": 0, "posts": [],
                "sourceErrors": {"x": "X_BEARER_TOKEN is not configured"},
                "notice": "Official X search is unavailable until an authorised X API bearer token is configured. No posts are fabricated."}
    params = urlencode({"query": q.strip(), "max_results": max(10, min(100, limit)),
                        "tweet.fields": "created_at,lang,public_metrics,author_id",
                        "expansions": "author_id", "user.fields": "name,username,profile_image_url"})
    request = Request("https://api.x.com/2/tweets/search/recent?" + params,
                      headers={"Authorization": "Bearer " + token, "Accept": "application/json",
                               "User-Agent": "HUNTX-AI/1.0"})
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.loads(response.read(2_000_000).decode("utf-8"))
    except HTTPError as exc:
        state = "RATE_LIMITED" if exc.code == 429 else "AUTH_ERROR" if exc.code in (401, 403) else "UNAVAILABLE"
        return {"ok": False, "provider": "X API v2", "dataState": state, "query": q.strip(),
                "count": 0, "posts": [], "sourceErrors": {"x": "X API returned HTTP " + str(exc.code)},
                "notice": "X search could not be completed. Check authorised API access, plan limits and quota."}
    except Exception as exc:
        return {"ok": False, "provider": "X API v2", "dataState": "UNAVAILABLE", "query": q.strip(),
                "count": 0, "posts": [], "sourceErrors": {"x": type(exc).__name__},
                "notice": "X search is temporarily unavailable. No posts are fabricated."}
    posts = _normalise_x_posts(payload, limit)
    return {"ok": True, "provider": "X API v2", "dataState": "LIVE" if posts else "UNAVAILABLE",
            "query": q.strip(), "count": len(posts), "posts": posts,
            "sourceErrors": {}, "scannedAt": datetime.now(timezone.utc).isoformat(),
            "notice": "Official X recent-search results. Coverage and recency depend on the authorised X API plan and query."}


@router.get("/scan")
def scan(limit: int = Query(60, ge=10, le=150), chain: str = Query("all"), q: str = Query(""), sort: str = Query("")):
    chain = _normalise_chain_filter(chain)
    started = time.time()
    cached = _SCAN_CACHE.get("payload")
    if cached and time.time() - _SCAN_CACHE.get("at", 0.0) < 45:
        cached_tokens = cached.get("tokens", [])
        if chain != "all":
            cached_tokens = [t for t in cached_tokens if _normalise_chain_id(t.get("chainId")) == chain]
        if q.strip():
            term = q.strip().lower()
            cached_tokens = [t for t in cached_tokens if term in (str(t.get("name", "")) + " " + str(t.get("symbol", "")) + " " + str(t.get("tokenAddress", ""))).lower()]
        cached_tokens = _rank(cached_tokens, sort)
        return {**cached, "count": len(cached_tokens[:limit]), "tokens": cached_tokens[:limit], "cacheHit": True, "dataState": "CACHED"}
    feeds, errors = _sources()
    tokens = {}
    def merge(token, source):
        address = token.get("tokenAddress")
        chain_id = token.get("chainId")
        if not address or not _is_supported_chain(chain_id):
            return
        chain_id = _normalise_chain_id(chain_id)
        key = (chain_id, str(address).lower())
        existing = tokens.get(key, {})
        # Prefer actual pair market data, but retain profile image/source metadata.
        fresh = {k: v for k, v in token.items() if v not in (None, "", {})}
        logo = _clean_logo(fresh.pop("logo", None))
        if logo:
            fresh["logo"] = logo
        # A token has many pools; keep price, chart and volume from the deepest one.
        if existing.get("pairAddress") and fresh.get("pairAddress") != existing["pairAddress"] \
                and _liquidity(fresh) < _liquidity(existing):
            fresh = {k: v for k, v in fresh.items() if k not in _POOL_FIELDS}
        merged = {**existing, **fresh}
        merged.setdefault("logo", None)
        merged["sources"] = sorted(set(existing.get("sources", []) + [source]))
        tokens[key] = merged

    for name in ("latest_profiles", "latest_boosts", "top_boosts"):
        data = feeds.get(name) or []
        if isinstance(data, list):
            for p in data:
                merge(_normalise_profile(p, name), name)

    for name, data in feeds.items():
        if name not in ("pump_fun_search", "meme_search", "solana_meme_search", "broad_solana_search", "memecoin_search") and not name.startswith("meme_keyword_"):
            continue
        for pair in (data.get("pairs") or []) if isinstance(data, dict) else []:
            merge(_pair_token(pair), name)

    # Merge newest pools from every supported GeckoTerminal network feed.
    gecko_aliases = {"polygon_pos": "polygon", "eth": "ethereum", "avax": "avalanche"}
    for feed_name, gecko in feeds.items():
        if not (feed_name.startswith("gecko_new_pools:") or feed_name.startswith("gecko_trending_pools:")) or not isinstance(gecko, dict):
            continue
        network = feed_name.split(":", 1)[1]
        chain_id = gecko_aliases.get(network, network)
        included = {item.get("id"): item.get("attributes", {}) for item in gecko.get("included", []) if item.get("type") == "token"}
        for pool in gecko.get("data", []):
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
                "chainId": chain_id,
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
                "url": "https://www.geckoterminal.com/" + network + "/pools/" + str(attrs.get("address") or ""),
                "pairCreatedAt": created_ms,
                "txns": {"h1": h1, "h24": h24},
                "source": feed_name,
            }, feed_name)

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
            "volume1h": volume.get("h1"),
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
        t.update(_score_token(t))
        output.append(t)
    output.sort(key=lambda t: (t.get("isNew", False), float(t.get("volume24h") or 0)), reverse=True)
    payload = {
        "ok": bool(output) or not errors,
        "dataState": "LIVE" if output else "UNAVAILABLE",
        "mode": "live_public_data",
        "scannedAt": datetime.now(timezone.utc).isoformat(),
        "durationMs": int((time.time() - started) * 1000),
        "sourceCount": len([k for k in feeds if k != "_network_directory"]),
        "networkCoverage": {"sampledNetworks": (feeds.get("_network_directory") or {}).get("sampled", []),
                            "discoveredNetworks": (feeds.get("_network_directory") or {}).get("total", 0),
                            "supportedChains": list(_CHAIN_ORDER)},
        "sourceErrors": errors,
        "count": len(output),
        "tokens": output,
        "notice": "Public market discovery only. New-launch status uses pair creation timestamps when supplied; contract safety is not certified by this feed.",
        "cacheHit": False
    }
    _SCAN_CACHE["at"] = time.time()
    _SCAN_CACHE["payload"] = payload
    selected = output
    if chain != "all":
        selected = [t for t in selected if _normalise_chain_id(t.get("chainId")) == chain]
    if q.strip():
        term = q.strip().lower()
        selected = [t for t in selected if term in (str(t.get("name", "")) + " " + str(t.get("symbol", "")) + " " + str(t.get("tokenAddress", ""))).lower()]
    selected = _rank(selected, sort)
    return {**payload, "count": len(selected[:limit]), "tokens": selected[:limit]}


@router.get("/search")
def research_search(q: str = Query(..., min_length=2, max_length=120), chain: str = Query("all"), limit: int = Query(40, ge=1, le=100)):
    """Search indexed Ethereum, Solana and BNB Smart Chain DEX pools only."""
    chain = _normalise_chain_filter(chain)
    query = q.strip()
    started = time.time()
    if len(query) < 2:
        from fastapi import HTTPException
        raise HTTPException(400, "Enter at least two search characters.")
    results_by_key, errors = {}, {}
    urls = {
        "dexscreener": BASE + "/latest/dex/search?q=" + quote(query, safe=""),
        "geckoterminal": "https://api.geckoterminal.com/api/v2/search/pools?query=" + quote(query, safe="") + "&include=base_token&page=1",
    }
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {pool.submit(_get_url, url): name for name, url in urls.items()}
        payloads = {}
        for future in as_completed(jobs):
            name = jobs[future]
            try:
                payloads[name] = future.result()
            except Exception as exc:
                errors[name] = str(exc)[:160]

    dex_payload = payloads.get("dexscreener") or {}
    for pair in dex_payload.get("pairs") or []:
        token = _pair_token(pair)
        if not token.get("tokenAddress") or not _is_supported_chain(token.get("chainId")):
            continue
        token["chainId"] = _normalise_chain_id(token["chainId"])
        key = _token_key(token)
        changes, volume, liq, txns = token.get("priceChange") or {}, token.get("volume") or {}, token.get("liquidity") or {}, token.get("txns") or {}
        h1 = txns.get("h1") or {}
        buys, sells = int(h1.get("buys") or 0), int(h1.get("sells") or 0)
        created = token.get("pairCreatedAt")
        age = max(0, int((datetime.now(timezone.utc).timestamp()*1000-created)/60000)) if isinstance(created,(int,float)) else None
        token.update({"change24h":changes.get("h24"),"volume1h":volume.get("h1"),"volume24h":volume.get("h24"),
                      "liquidityUsd":liq.get("usd"),"buys1h":buys,"sells1h":sells,
                      "ageMinutes":age,"isNew":bool(age is not None and age<=1440)})
        old = results_by_key.get(key)
        if not old or float(token.get("liquidityUsd") or 0) > float(old.get("liquidityUsd") or 0):
            results_by_key[key] = token

    gecko_payload = payloads.get("geckoterminal") or {}
    included_tokens = {item.get("id"): (item.get("attributes") or {}) for item in gecko_payload.get("included", []) if item.get("type") == "token"}
    for pool in gecko_payload.get("data") or []:
        attrs = pool.get("attributes") or {}
        rels = pool.get("relationships") or {}
        base_ref = (rels.get("base_token") or {}).get("data") or {}
        network_ref = (rels.get("network") or {}).get("data") or {}
        token_attrs = included_tokens.get(base_ref.get("id"), {})
        chain_id = _normalise_chain_id(network_ref.get("id") or str(pool.get("id") or "").split("_", 1)[0])
        address = token_attrs.get("address")
        if not _is_supported_chain(chain_id) or not address:
            continue
        changes = attrs.get("price_change_percentage") or {}
        volume = attrs.get("volume_usd") or {}
        txns = attrs.get("transactions") or {}
        h1 = txns.get("h1") or {}
        h24 = txns.get("h24") or {}
        created_ms = None
        created = attrs.get("pool_created_at")
        if created:
            try:
                created_ms = int(datetime.fromisoformat(created.replace("Z", "+00:00")).timestamp()*1000)
            except Exception:
                pass
        age = max(0, int((datetime.now(timezone.utc).timestamp()*1000-created_ms)/60000)) if created_ms else None
        token = {
            "chainId": chain_id, "tokenAddress": address,
            "name": token_attrs.get("name") or attrs.get("name") or "Unknown token",
            "symbol": token_attrs.get("symbol") or "",
            "logo": _clean_logo(token_attrs.get("image_url")),
            "priceUsd": attrs.get("base_token_price_usd"),
            "priceChange": changes, "change24h": changes.get("h24"),
            "volume": volume, "volume24h": volume.get("h24"),
            "liquidity": {"usd": attrs.get("reserve_in_usd")},
            "liquidityUsd": attrs.get("reserve_in_usd"),
            "marketCap": attrs.get("market_cap_usd") or attrs.get("fdv_usd"),
            "fdv": attrs.get("fdv_usd"),
            "pairAddress": attrs.get("address"),
            "dexId": "geckoterminal", "url": "https://www.geckoterminal.com/" + str(chain_id) + "/pools/" + str(attrs.get("address") or ""),
            "pairCreatedAt": created_ms, "ageMinutes": age,
            "isNew": bool(age is not None and age <= 1440),
            "txns": txns, "buys1h": int(h1.get("buys") or 0), "sells1h": int(h1.get("sells") or 0),
            "source": "geckoterminal_search",
        }
        key = _token_key(token)
        old = results_by_key.get(key)
        if not old or float(token.get("liquidityUsd") or 0) > float((old.get("liquidity") or {}).get("usd") or old.get("liquidityUsd") or 0):
            results_by_key[key] = token

    results = list(results_by_key.values())
    for token in results:
        buys, sells = int(token.get("buys1h") or 0), int(token.get("sells1h") or 0)
        age = token.get("ageMinutes")
        liquidity = float(token.get("liquidityUsd") or 0)
        volume = float(token.get("volume24h") or 0)
        flags = []
        if liquidity and liquidity < 10000: flags.append("Low reported liquidity")
        if age is not None and age < 60: flags.append("Very new pool")
        if liquidity and volume > liquidity * 8: flags.append("Unusually high volume-to-liquidity ratio")
        if buys + sells < 5: flags.append("Limited recent trading activity")
        token["riskFlags"] = flags
        token["marketRiskLevel"] = "elevated" if len(flags) >= 2 else ("watch" if flags else "market-data-only")
        token["txns1h"] = buys + sells
        token["buySellRatio1h"] = round(buys / max(sells, 1), 2)
        token.update(_score_token(token))
    if chain != "all":
        results = [t for t in results if _normalise_chain_id(t.get("chainId")) == chain]
    results.sort(key=lambda t: (t.get("opportunityScore", 0), float(t.get("volume24h") or 0)), reverse=True)
    return {
        "ok": bool(results) or not errors, "dataState": "LIVE" if results else "UNAVAILABLE", "query": query, "mode": "multi_provider_live_dex_search",
        "count": len(results[:limit]), "sourceCount": len(payloads), "sourceErrors": errors,
        "durationMs": int((time.time()-started)*1000), "scannedAt": datetime.now(timezone.utc).isoformat(),
        "tokens": results[:limit],
        "networkCoverage": {"supportedChains": list(_CHAIN_ORDER)},
        "notice": "Search combines indexed DexScreener pairs and GeckoTerminal pools on Ethereum mainnet, Solana and BNB Smart Chain only. It cannot guarantee every token or pool. Scores are heuristic market research, not forecasts or contract security audits."
    }


# Persistent cross-pool wallet observation store. The database URL is supplied by
# the deployment environment; no private keys or seed phrases are ever requested.
_DB_URL = os.getenv("DATABASE_URL", "sqlite:///./huntx.db")
if _DB_URL.startswith("postgres://"):
    _DB_URL = _DB_URL.replace("postgres://", "postgresql://", 1)
_DB_ENGINE = create_engine(
    _DB_URL,
    connect_args={"check_same_thread": False} if _DB_URL.startswith("sqlite") else {},
    pool_pre_ping=True,
)
_DB_BASE = declarative_base()
_DB_SESSION = sessionmaker(bind=_DB_ENGINE, expire_on_commit=False)
_DB_READY = False
_NEON_AUTH_BASE_URL = os.getenv("NEON_AUTH_BASE_URL", "").rstrip("/")
_NEON_AUTH_JWKS_URL = os.getenv("NEON_AUTH_JWKS_URL", "")
_NEON_JWKS = PyJWKClient(_NEON_AUTH_JWKS_URL, cache_keys=True) if _NEON_AUTH_JWKS_URL else None

def _require_active_premium(authorization: str | None = Header(default=None)):
    if not _NEON_JWKS or not _NEON_AUTH_BASE_URL:
        raise HTTPException(503, "Premium authentication is not configured.")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in with an active premium account to view trading signals.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        signing_key = _NEON_JWKS.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, signing_key, algorithms=["EdDSA"],
                            options={"verify_aud": False, "require": ["sub", "exp"]})
        issuer = claims.get("iss")
        if issuer and issuer.rstrip("/") != _NEON_AUTH_BASE_URL:
            raise HTTPException(401, "Invalid authentication issuer.")
        user_id = str(claims["sub"])
        with _DB_ENGINE.connect() as connection:
            row = connection.execute(text("SELECT paid_until FROM users WHERE id = :uid"), {"uid": user_id}).first()
        if not row or not row[0]:
            raise HTTPException(403, "Trading signals require an active premium subscription.")
        paid_until = row[0]
        if paid_until.tzinfo is None:
            paid_until = paid_until.replace(tzinfo=timezone.utc)
        if paid_until <= datetime.now(timezone.utc):
            raise HTTPException(403, "Your premium subscription is not active.")
        return user_id
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(401, "Your session is invalid or expired. Sign in again.")

class _WalletObservation(_DB_BASE):
    __tablename__ = "wallet_observations"
    __table_args__ = (UniqueConstraint("network", "pool_address", "tx_hash", "wallet", name="uq_wallet_observation_tx_pool"),)
    id = Column(Integer, primary_key=True, autoincrement=True)
    network = Column(String(40), nullable=False, index=True)
    pool_address = Column(String(160), nullable=False, index=True)
    wallet = Column(String(160), nullable=False, index=True)
    side = Column(String(12), nullable=False)
    volume_usd = Column(Float, nullable=False, default=0)
    tx_hash = Column(String(180), nullable=False)
    traded_at = Column(String(64), nullable=True)
    observed_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

def _ensure_wallet_db():
    global _DB_READY
    if not _DB_READY:
        _DB_BASE.metadata.create_all(_DB_ENGINE)
        _DB_READY = True

def _wallet_history_rows(wallet_addresses, network=None):
    if not wallet_addresses:
        return {}
    _ensure_wallet_db()
    with _DB_SESSION() as db:
        query = db.query(
            _WalletObservation.wallet.label("address"),
            func.count(_WalletObservation.id).label("totalTrades"),
            func.count(func.distinct(_WalletObservation.pool_address)).label("poolsObserved"),
            func.sum(case((_WalletObservation.side == "buy", 1), else_=0)).label("buys"),
            func.sum(case((_WalletObservation.side == "sell", 1), else_=0)).label("sells"),
            func.sum(case((_WalletObservation.side == "buy", _WalletObservation.volume_usd), else_=0.0)).label("buyVolumeUsd"),
            func.sum(case((_WalletObservation.side == "sell", _WalletObservation.volume_usd), else_=0.0)).label("sellVolumeUsd"),
            func.min(_WalletObservation.traded_at).label("firstSeen"),
            func.max(_WalletObservation.traded_at).label("lastSeen"),
        ).filter(_WalletObservation.wallet.in_(wallet_addresses))
        if network:
            query = query.filter(_WalletObservation.network == network)
        result = {}
        for row in query.group_by(_WalletObservation.wallet).all():
            buy_volume = float(row.buyVolumeUsd or 0)
            sell_volume = float(row.sellVolumeUsd or 0)
            result[row.address] = {
                "totalTrades": int(row.totalTrades or 0),
                "poolsObserved": int(row.poolsObserved or 0),
                "buys": int(row.buys or 0),
                "sells": int(row.sells or 0),
                "buyVolumeUsd": round(buy_volume, 2),
                "sellVolumeUsd": round(sell_volume, 2),
                "netBuyVolumeUsd": round(buy_volume - sell_volume, 2),
                "firstSeen": row.firstSeen,
                "lastSeen": row.lastSeen,
                "trackingBasis": "observed by HUNTX since persistent tracking was enabled",
            }
        return result

def _save_wallet_observations(network, pool_address, trades):
    _ensure_wallet_db()
    valid = [t for t in trades if t.get("wallet") and t.get("txHash")]
    if not valid:
        return 0
    with _DB_SESSION() as db:
        hashes = list({str(t["txHash"]) for t in valid})
        existing = set(db.query(_WalletObservation.tx_hash, _WalletObservation.wallet)
                       .filter(_WalletObservation.network == network,
                               _WalletObservation.pool_address == pool_address,
                               _WalletObservation.tx_hash.in_(hashes)).all())
        inserted = 0
        for trade in valid:
            key = (str(trade["txHash"]), str(trade["wallet"]))
            if key in existing:
                continue
            db.add(_WalletObservation(
                network=network, pool_address=pool_address, wallet=str(trade["wallet"]),
                side=trade.get("side") if trade.get("side") in ("buy", "sell") else "unknown",
                volume_usd=float(trade.get("volumeUsd") or 0),
                tx_hash=str(trade["txHash"]), traded_at=trade.get("timestamp"),
            ))
            existing.add(key)
            inserted += 1
        db.commit()
        return inserted

_TRADER_CACHE = {}

@router.get("/new-launches")
def new_launches(limit: int = Query(60, ge=10, le=150), chain: str = Query("all"), max_age_hours: int = Query(24, ge=1, le=168)):
    """Return recently-created pools from the same live multi-chain public scan."""
    result = scan(limit=1000, chain=chain, q="", sort="")
    cutoff = max_age_hours * 60
    launches = [t for t in result.get("tokens", [])
                if t.get("ageMinutes") is not None and t["ageMinutes"] <= cutoff]
    launches.sort(key=lambda t: t["ageMinutes"])
    return {**result, "mode": "live_new_launches", "count": len(launches[:limit]),
            "tokens": launches[:limit], "maxAgeHours": max_age_hours,
            "notice": "New-launch list uses reported pool creation timestamps. Tokens without a timestamp are excluded; this is not a complete chain-wide launch index."}


@router.get("/wallet-activity/{network}/{pool_address}")
def pool_wallet_activity(network: str, pool_address: str, limit: int = Query(100, ge=10, le=300)):
    """Aggregate publicly indexed pool trades by transaction sender; no wallet labels or PnL claims."""
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", network) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,160}", pool_address):
        from fastapi import HTTPException
        raise HTTPException(400, "Invalid network or pool identifier")
    cache_key = network.lower() + ":" + pool_address.lower() + ":" + str(limit)
    cached = _TRADER_CACHE.get(cache_key)
    if cached and time.time() - cached["at"] < 60:
        return {**cached["data"], "cacheHit": True}
    network_aliases = {"ethereum": "eth", "polygon": "polygon_pos", "avalanche": "avax", "binance-smart-chain": "bsc"}
    gecko_network = network_aliases.get(network.lower(), network.lower())
    url = ("https://api.geckoterminal.com/api/v2/networks/" + quote(gecko_network, safe="") +
           "/pools/" + quote(pool_address, safe="") + "/trades")
    try:
        payload = _get_url(url)
        rows = payload.get("data") or []
        wallets = {}
        trades = []
        for item in rows[:limit]:
            attrs = item.get("attributes") or {}
            address = attrs.get("tx_from_address")
            side = str(attrs.get("kind") or "").lower()
            try: usd = float(attrs.get("volume_in_usd") or 0)
            except (TypeError, ValueError): usd = 0.0
            stamp = attrs.get("block_timestamp")
            trade = {"wallet": address, "side": side if side in ("buy", "sell") else "unknown",
                     "volumeUsd": round(usd, 4), "timestamp": stamp,
                     "txHash": attrs.get("tx_hash")}
            trades.append(trade)
            if not address:
                continue
            entry = wallets.setdefault(address, {"address": address, "buys": 0, "sells": 0,
                                                  "buyVolumeUsd": 0.0, "sellVolumeUsd": 0.0,
                                                  "tradeCount": 0, "lastSeen": stamp})
            entry["tradeCount"] += 1
            if side == "buy":
                entry["buys"] += 1; entry["buyVolumeUsd"] += usd
            elif side == "sell":
                entry["sells"] += 1; entry["sellVolumeUsd"] += usd
            if stamp and (not entry["lastSeen"] or stamp > entry["lastSeen"]):
                entry["lastSeen"] = stamp
        history_tracking = "active"
        try:
            _save_wallet_observations(gecko_network, pool_address, trades)
            history = _wallet_history_rows(list(wallets.keys()))
            for wallet in wallets.values():
                wallet["allTimeObserved"] = history.get(wallet["address"], {
                    "totalTrades": 0, "poolsObserved": 0, "buys": 0, "sells": 0,
                    "buyVolumeUsd": 0, "sellVolumeUsd": 0, "netBuyVolumeUsd": 0,
                    "firstSeen": None, "lastSeen": None,
                    "trackingBasis": "No prior HUNTX observations yet",
                })
        except Exception:
            history_tracking = "unavailable"
        ranked = sorted(wallets.values(), key=lambda x: (x.get("allTimeObserved", {}).get("poolsObserved", 0),
                                                          x.get("allTimeObserved", {}).get("totalTrades", 0),
                                                          x["tradeCount"]), reverse=True)
        for item in ranked:
            item["buyVolumeUsd"] = round(item["buyVolumeUsd"], 2)
            item["sellVolumeUsd"] = round(item["sellVolumeUsd"], 2)
            item["netBuyVolumeUsd"] = round(item["buyVolumeUsd"] - item["sellVolumeUsd"], 2)
            item["activityTag"] = "repeat trader" if item["tradeCount"] >= 3 else "recent trader"
        result = {"ok": True, "network": network, "poolAddress": pool_address,
                  "tradeCount": len(trades), "walletCount": len(wallets),
                  "wallets": ranked[:40], "recentTrades": trades[:30],
                  "source": "GeckoTerminal public pool trades",
                  "historyTracking": history_tracking,
                  "notice": "Recent activity is pool-level. allTimeObserved aggregates only trades HUNTX has actually collected since persistent tracking was enabled; it is not complete wallet history, PnL, a smart-money label, identity, or recommendation."}
        _TRADER_CACHE[cache_key] = {"at": time.time(), "data": result}
        return {**result, "cacheHit": False}
    except Exception as exc:
        from fastapi import HTTPException
        raise HTTPException(502, "Public pool trade feed unavailable: " + str(exc)[:140])


@router.get("/wallet-history/{address}")
def wallet_history(address: str, network: str = Query("")):
    """Return persistent HUNTX-observed public trade history for one wallet address."""
    if not (re.fullmatch(r"0x[a-fA-F0-9]{40}", address) or re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{20,100}", address)):
        from fastapi import HTTPException
        raise HTTPException(400, "Enter a valid public wallet address.")
    if network and not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", network):
        from fastapi import HTTPException
        raise HTTPException(400, "Invalid network.")
    try:
        history = _wallet_history_rows([address], network.lower() or None).get(address)
        return {
            "ok": True, "address": address, "network": network or "all",
            "history": history or {"totalTrades": 0, "poolsObserved": 0, "buys": 0, "sells": 0,
                                    "buyVolumeUsd": 0, "sellVolumeUsd": 0, "netBuyVolumeUsd": 0,
                                    "firstSeen": None, "lastSeen": None},
            "notice": "This is only HUNTX-collected public trade data since tracking was enabled. It is not complete historical wallet activity, profitability or smart-money attribution."
        }
    except Exception:
        raise HTTPException(503, "Persistent wallet history is not available. Check database configuration.")

@router.get("/chart/{chain_id}/{pool_address}")
def historical_chart(
    chain_id: str,
    pool_address: str,
    timeframe: str = Query("1h", pattern="^(1m|5m|15m|30m|1h|4h|12h|1d)$"),
    limit: int = Query(240, ge=20, le=1000),
):
    """Return real GeckoTerminal OHLCV candles at a user-selected timeframe."""
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", chain_id) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,160}", pool_address):
        raise HTTPException(400, "Invalid chain or pool identifier")
    normalized_chain = _normalise_chain_id(chain_id)
    if normalized_chain not in _SUPPORTED_CHAIN_IDS:
        raise HTTPException(400, "HUNTX Market Intelligence charts support Ethereum, Solana and BNB Smart Chain only.")
    network = _GECKO_NETWORK[normalized_chain]
    cache_key = network + ":" + pool_address + ":" + timeframe + ":" + str(limit)
    cached = _CHART_CACHE.get(cache_key)
    if cached and time.time() - cached["at"] < 90:
        return {**cached["payload"], "cacheHit": True}
    frame = {
        "1m": ("minute", 1), "5m": ("minute", 5),
        "15m": ("minute", 15), "30m": ("minute", 30),
        "1h": ("hour", 1), "4h": ("hour", 4),
        "12h": ("hour", 12), "1d": ("day", 1),
    }[timeframe]
    url = ("https://api.geckoterminal.com/api/v2/networks/" + quote(network, safe="") +
           "/pools/" + quote(pool_address, safe="") +
           "/ohlcv/" + frame[0] + "?aggregate=" + str(frame[1]) +
           "&limit=" + str(limit) + "&currency=usd")
    try:
        # GeckoTerminal can intermittently return 429/5xx responses, especially
        # when users switch timeframes quickly. Retry once and keep the last
        # verified candle payload available rather than replacing it with fake data.
        payload = None
        last_error = None
        for attempt in range(2):
            try:
                payload = _get_url(url)
                break
            except Exception as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(0.45)
        if payload is None:
            if cached:
                return {**cached["payload"], "cacheHit": True, "stale": True, "dataState": "DELAYED",
                        "notice": "Showing the last verified candles; the live provider is temporarily unavailable."}
            raise last_error or RuntimeError("No response from historical candle provider")
        data = payload.get("data") or {}
        attrs = data.get("attributes") or {}
        rows = attrs.get("ohlcv_list") or []
        candles = [{"time": row[0], "open": row[1], "high": row[2], "low": row[3], "close": row[4], "volume": row[5]}
                   for row in reversed(rows) if isinstance(row, list) and len(row) >= 6]
        result = {"ok": True, "dataState": "LIVE", "timeframe": timeframe, "candles": candles, "count": len(candles)}
        if candles:
            _CHART_CACHE[cache_key] = {"at": time.time(), "payload": result}
        return {**result, "cacheHit": False}
    except Exception as exc:
        if cached:
            return {**cached["payload"], "cacheHit": True, "stale": True, "dataState": "DELAYED",
                    "notice": "Showing the last verified candles; the live provider is temporarily unavailable."}
        raise HTTPException(502, "Live candle provider temporarily unavailable: " + str(exc)[:100])


def _signal_levels(candles, direction):
    """Derive transparent levels from actual OHLC candles; return None when inputs are incomplete."""
    rows = []
    for candle in (candles or [])[-30:]:
        try:
            opened, high, low, close = (float(candle[k]) for k in ("open", "high", "low", "close"))
        except (KeyError, TypeError, ValueError):
            continue
        values = (opened, high, low, close)
        if not all(math.isfinite(value) and value > 0 for value in values):
            continue
        if high < max(opened, close, low) or low > min(opened, close):
            continue
        rows.append({"open": opened, "high": high, "low": low, "close": close})
    if len(rows) < 22:
        return None

    entry = rows[-1]["close"]
    result = {"entryPrice": round(entry, 12), "stopLossPrice": None, "takeProfitPrice": None,
              "riskRewardRatio": None,
              "invalidation": "A completed candle reverses the SMA 9/21 crossover. EXIT_SETUP is a momentum warning, not a short-sale instruction."}
    if direction != "LONG_SETUP":
        return result

    true_ranges = []
    for index in range(max(1, len(rows) - 14), len(rows)):
        current = rows[index]
        previous_close = rows[index - 1]["close"]
        true_ranges.append(max(current["high"] - current["low"],
                               abs(current["high"] - previous_close),
                               abs(current["low"] - previous_close)))
    if not true_ranges:
        return None
    atr = sum(true_ranges) / len(true_ranges)
    swing_low = min(row["low"] for row in rows[-9:])
    stop = min(swing_low, entry - max(atr * 1.5, entry * 0.005))
    risk = entry - stop
    if not math.isfinite(stop) or stop <= 0 or risk <= 0:
        return None
    target = entry + risk * 2
    if not math.isfinite(target) or target <= entry:
        return None
    result.update({"stopLossPrice": round(stop, 12), "takeProfitPrice": round(target, 12),
                   "riskRewardRatio": 2.0, "atr14": round(atr, 12),
                   "invalidation": "A completed candle closes at or below the stop-loss, or SMA 9 crosses back below SMA 21."})
    return result


def _signal_confidence(token, closes, fast_sma, slow_sma):
    """Heuristic evidence score, never a probability or claimed win rate."""
    score = 40
    liquidity = _number(token.get("liquidityUsd")) or 0
    volume = _number(token.get("volume24h")) or 0
    flags = list(token.get("riskFlags") or [])
    if liquidity >= 100000:
        score += 15
    elif liquidity >= 50000:
        score += 10
    if volume >= 100000:
        score += 15
    elif volume >= 50000:
        score += 10
    if len(closes) >= 50:
        score += 10
    if slow_sma > 0:
        spread_pct = (fast_sma - slow_sma) / slow_sma * 100
        if 0 < spread_pct <= 1:
            score += 10
        elif 0 < spread_pct <= 3:
            score += 5
        elif spread_pct > 3:
            score -= 5
    score -= min(30, len(flags) * 10)
    score = max(0, min(100, int(round(score))))
    label = "HIGH" if score >= 75 else ("MEDIUM" if score >= 55 else "LOW")
    return score, label


@router.get("/signals/live")
def live_technical_signals(
    limit: int = Query(12, ge=3, le=30),
    timeframe: str = Query("1h", pattern="^(15m|1h|4h|1d)$"),
    min_liquidity_usd: float = Query(20000, ge=0, le=10000000),
    min_volume_24h: float = Query(20000, ge=0, le=100000000),
    premium_user: str = Depends(_require_active_premium),
):
    """Scan real OHLCV data for a recent SMA 9/21 crossover; this is not a forecast."""
    market = scan(limit=150, chain="all", q="", sort="")
    market_state = str(market.get("dataState") or "UNAVAILABLE").upper()
    if market_state in ("UNAVAILABLE", "DELAYED"):
        return {"ok": True, "strategy": "SMA 9/21 crossover on completed public OHLCV candles",
                "timeframe": timeframe, "scannedCandidates": 0, "signals": [], "count": 0,
                "scannedAt": datetime.now(timezone.utc).isoformat(), "dataState": market_state,
                "notice": "Market data is unavailable or stale. No signals were generated."}
    candidates = []
    for token in market.get("tokens", []):
        try:
            liquidity = float(token.get("liquidityUsd") or 0)
            volume = float(token.get("volume24h") or 0)
        except (TypeError, ValueError):
            continue
        pool = token.get("pairAddress") or token.get("poolAddress")
        if pool and liquidity >= min_liquidity_usd and volume >= min_volume_24h:
            candidates.append(token)
    candidates.sort(key=lambda t: (
        float(t.get("liquidityUsd") or 0),
        float(t.get("volume24h") or 0)
    ), reverse=True)
    candidates = candidates[:limit]

    def evaluate(token):
        try:
            chart = historical_chart(
                str(token.get("chainId") or ""),
                str(token.get("pairAddress") or token.get("poolAddress") or ""),
                timeframe,
                100,
            )
            chart_state = str(chart.get("dataState") or "UNAVAILABLE").upper()
            if chart_state in ("UNAVAILABLE", "DELAYED"):
                return None
            candles = chart.get("candles") or []
            closes = [float(c.get("close")) for c in candles if c.get("close") is not None]
            if len(closes) < 24:
                return None
            fast_now = sum(closes[-9:]) / 9
            slow_now = sum(closes[-21:]) / 21
            fast_prev = sum(closes[-10:-1]) / 9
            slow_prev = sum(closes[-22:-1]) / 21
            direction = "LONG_SETUP" if fast_prev <= slow_prev and fast_now > slow_now else (
                "EXIT_SETUP" if fast_prev >= slow_prev and fast_now < slow_now else None
            )
            if not direction:
                return None
            levels = _signal_levels(candles, direction)
            if not levels:
                return None
            evidence_score, evidence_label = _signal_confidence(token, closes, fast_now, slow_now)
            data_state = "CACHED" if market_state == "CACHED" or chart.get("cacheHit") else "LIVE"
            return {
                "id": str(token.get("chainId")) + ":" + str(token.get("tokenAddress")),
                "chainId": token.get("chainId"),
                "tokenAddress": token.get("tokenAddress"),
                "poolAddress": token.get("pairAddress") or token.get("poolAddress"),
                "symbol": token.get("symbol") or token.get("name") or "Unknown",
                "name": token.get("name"),
                "logo": token.get("logo"),
                "priceUsd": token.get("priceUsd"),
                "entryPrice": levels["entryPrice"],
                "stopLossPrice": levels["stopLossPrice"],
                "takeProfitPrice": levels["takeProfitPrice"],
                "riskRewardRatio": levels["riskRewardRatio"],
                "atr14": levels.get("atr14"),
                "invalidation": levels["invalidation"],
                "confidenceScore": evidence_score,
                "confidenceLabel": evidence_label,
                "confidenceDisclaimer": "Evidence score is a heuristic ranking, not a probability of profit or a win-rate estimate.",
                "change24h": token.get("change24h"),
                "liquidityUsd": token.get("liquidityUsd"),
                "volume24h": token.get("volume24h"),
                "timeframe": timeframe,
                "strategy": "SMA 9/21 crossover",
                "setup": direction,
                "candleTime": candles[-1].get("time"),
                "fastSma": round(fast_now, 12),
                "slowSma": round(slow_now, 12),
                "riskFlags": token.get("riskFlags") or [],
                "marketRiskLevel": token.get("marketRiskLevel") or "market-data-only",
                "dataState": data_state,
                "source": "GeckoTerminal OHLCV + public DEX market data",
            }
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(evaluate, candidates))
    signals = [item for item in results if item]
    signals.sort(key=lambda item: (item["setup"] == "LONG_SETUP", float(item.get("liquidityUsd") or 0)), reverse=True)
    return {
        "ok": True,
        "strategy": "SMA 9/21 crossover on completed public OHLCV candles",
        "timeframe": timeframe,
        "scannedCandidates": len(candidates),
        "signals": signals,
        "count": len(signals),
        "scannedAt": datetime.now(timezone.utc).isoformat(),
        "dataState": "CACHED" if market_state == "CACHED" else "LIVE",
        "notice": "Entry, stop and target levels are derived from observed OHLC candles, not guarantees. Evidence scores are heuristic rankings, not probabilities. Public DEX data can be delayed, incomplete or manipulated; verify contract risks and execution conditions independently. EXIT_SETUP is not a short-sale instruction.",
    }


@router.get("/backtest/{chain_id}/{pool_address}")
def backtest_pair(
    chain_id: str,
    pool_address: str,
    limit: int = Query(1000, ge=100, le=1000),
    fast_window: int = Query(9, ge=2, le=50),
    slow_window: int = Query(21, ge=5, le=100),
    cost_bps: float = Query(15, ge=0, le=100),
):
    """Historical hourly SMA crossover test. Executes signals on the next candle open."""
    from math import isfinite
    if fast_window >= slow_window:
        from fastapi import HTTPException
        raise HTTPException(400, "fast_window must be smaller than slow_window")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", chain_id) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,160}", pool_address):
        from fastapi import HTTPException
        raise HTTPException(400, "Invalid chain or pool identifier")
    aliases = {"ethereum": "eth", "polygon": "polygon_pos", "avalanche": "avax", "binance-smart-chain": "bsc"}
    network = aliases.get(chain_id.lower(), chain_id.lower())
    url = ("https://api.geckoterminal.com/api/v2/networks/" + quote(network, safe="") +
           "/pools/" + quote(pool_address, safe="") +
           "/ohlcv/hour?aggregate=1&limit=" + str(limit) + "&currency=usd")
    try:
        payload = _get_url(url)
        attrs = ((payload.get("data") or {}).get("attributes") or {})
        rows = attrs.get("ohlcv_list") or []
        candles = [row for row in reversed(rows) if isinstance(row, list) and len(row) >= 6]
        if len(candles) < slow_window + 3:
            return {"ok": True, "available": False, "reason": "Not enough hourly candle history for this test.",
                    "candleCount": len(candles), "requiredCandles": slow_window + 3}
        closes = [float(row[4]) for row in candles]
        opens = [float(row[1]) for row in candles]
        if any(not isfinite(x) or x <= 0 for x in closes + opens):
            raise ValueError("Invalid candle price returned by provider")
        def average(end, window):
            return sum(closes[end-window+1:end+1]) / window
        trades = []
        in_trade = False
        entry_price = None
        entry_time = None
        equity = 1.0
        peak_equity = 1.0
        max_drawdown = 0.0
        fee = cost_bps / 10000.0
        for i in range(slow_window, len(candles)-1):
            if in_trade and entry_price:
                marked_equity = equity * (closes[i] * (1-fee) / entry_price)
                peak_equity = max(peak_equity, marked_equity)
                max_drawdown = max(max_drawdown, (peak_equity-marked_equity)/peak_equity)
            fast_now, slow_now = average(i, fast_window), average(i, slow_window)
            fast_prev, slow_prev = average(i-1, fast_window), average(i-1, slow_window)
            cross_up = fast_prev <= slow_prev and fast_now > slow_now
            cross_down = fast_prev >= slow_prev and fast_now < slow_now
            execution_open = opens[i+1]
            if not in_trade and cross_up:
                entry_price = execution_open * (1 + fee)
                entry_time = candles[i+1][0]
                in_trade = True
            elif in_trade and cross_down:
                exit_price = execution_open * (1 - fee)
                ret = exit_price / entry_price - 1
                equity *= (1 + ret)
                peak_equity = max(peak_equity, equity)
                max_drawdown = max(max_drawdown, (peak_equity-equity)/peak_equity)
                trades.append({"entryTime": entry_time, "exitTime": candles[i+1][0],
                               "netReturnPct": round(ret * 100, 4), "win": ret > 0})
                in_trade = False
                entry_price = None
        if in_trade:
            exit_price = closes[-1] * (1 - fee)
            ret = exit_price / entry_price - 1
            equity *= (1 + ret)
            peak_equity = max(peak_equity, equity)
            max_drawdown = max(max_drawdown, (peak_equity-equity)/peak_equity)
            trades.append({"entryTime": entry_time, "exitTime": candles[-1][0],
                           "netReturnPct": round(ret * 100, 4), "win": ret > 0, "openAtEnd": True})
        wins = sum(1 for t in trades if t["win"])
        losses = len(trades) - wins
        gross_profit = sum(t["netReturnPct"] for t in trades if t["netReturnPct"] > 0)
        gross_loss = abs(sum(t["netReturnPct"] for t in trades if t["netReturnPct"] < 0))
        return {
            "ok": True, "available": bool(trades), "strategy": "SMA crossover (long-only)",
            "timeframe": "1h", "fastWindow": fast_window, "slowWindow": slow_window,
            "candleCount": len(candles), "trades": len(trades), "wins": wins, "losses": losses,
            "winRatePct": round(wins/len(trades)*100, 2) if trades else None,
            "lossRatePct": round(losses/len(trades)*100, 2) if trades else None,
            "netReturnPct": round((equity-1)*100, 2),
            "maxDrawdownPct": round(max_drawdown*100, 2),
            "drawdownMethod": "Hourly close-to-market equity; intrahour price swings are not captured.",
            "profitFactor": round(gross_profit/gross_loss, 3) if gross_loss else (None if not gross_profit else "infinite"),
            "estimatedCostBpsPerSide": cost_bps,
            "recentTrades": trades[-20:],
            "disclaimer": "Historical simulation only, not a prediction or recommendation. Uses available hourly candles, next-candle-open execution and an assumed per-side cost. Does not model liquidity, spread, failed fills, taxes, MEV, survivorship bias or future market conditions. Results can be misleading on thin or manipulated tokens."
        }
    except Exception as exc:
        from fastapi import HTTPException
        raise HTTPException(502, "Hourly backtest feed unavailable: " + str(exc)[:140])


@router.get("/x-search")
def x_search(q: str = Query(..., min_length=2, max_length=240), limit: int = Query(20, ge=1, le=100)):
    """Search recent public X posts through the official API when a bearer token is configured."""
    import os
    from urllib.parse import urlencode
    from urllib.error import HTTPError
    from fastapi import HTTPException

    bearer = os.getenv("X_BEARER_TOKEN", "").strip()
    if not bearer:
        raise HTTPException(
            status_code=503,
            detail="X integration is not configured. Add an authorised X API bearer token as X_BEARER_TOKEN in the backend environment."
        )
    query = q.strip()
    if len(query) < 2:
        raise HTTPException(400, "Enter at least two search characters.")
    params = urlencode({
        "query": query + " -is:retweet",
        "max_results": max(10, min(100, limit)),
        "tweet.fields": "created_at,public_metrics,lang",
        "sort_order": "recency",
    })
    request = Request(
        "https://api.x.com/2/tweets/search/recent?" + params,
        headers={"Authorization": "Bearer " + bearer, "User-Agent": "HUNTX-AI/0.2", "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = "X API request failed."
        if exc.code in (401, 403):
            detail = "X API rejected the configured bearer token or its access tier."
        elif exc.code == 429:
            detail = "X API rate limit reached. Try again later."
        raise HTTPException(502, detail)
    except Exception:
        raise HTTPException(502, "X API is temporarily unavailable.")
    posts = []
    for item in payload.get("data") or []:
        post_id = item.get("id")
        metrics = item.get("public_metrics") or {}
        posts.append({
            "id": post_id,
            "text": item.get("text") or "",
            "createdAt": item.get("created_at"),
            "language": item.get("lang"),
            "metrics": {
                "likes": metrics.get("like_count", 0),
                "reposts": metrics.get("retweet_count", 0),
                "replies": metrics.get("reply_count", 0),
                "quotes": metrics.get("quote_count", 0),
            },
            "url": "https://x.com/i/web/status/" + str(post_id) if post_id else None,
        })
    posts = posts[:limit]
    return {
        "ok": True,
        "query": query,
        "count": len(posts),
        "posts": posts,
        "nextToken": (payload.get("meta") or {}).get("next_token"),
        "notice": "Recent public X posts returned by the official API. Post metrics are engagement counts, not proof of token legitimacy or investment quality.",
    }
