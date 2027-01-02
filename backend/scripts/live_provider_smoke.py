#!/usr/bin/env python3
"""Live, read-only HUNTX provider smoke test. No credentials are printed."""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

UA = {"User-Agent": "HUNTX-Live-Smoke/1.0", "Accept": "application/json"}
results = []

def get(url, headers=None):
    request = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(request, timeout=18) as response:
        body = response.read(3_000_000)
        if response.status != 200:
            raise RuntimeError("HTTP " + str(response.status))
        return body

def json_get(url, headers=None):
    return json.loads(get(url, headers).decode("utf-8"))

def check(name, fn, required=False):
    try:
        detail = fn()
        results.append((name, "PASS", str(detail)[:180]))
    except Exception as exc:
        results.append((name, "FAIL" if required else "WARN", type(exc).__name__ + ": " + str(exc)[:140]))

def dex_search():
    data = json_get("https://api.dexscreener.com/latest/dex/search?q=PEPE")
    pairs = data.get("pairs") or []
    if not pairs:
        raise RuntimeError("No indexed pairs returned")
    return str(len(pairs)) + " pairs"

check("DexScreener token search", dex_search, True)

gecko_pools = {}
gecko_trending = {}
for chain, network in (("Solana", "solana"), ("Ethereum", "eth"), ("BNB Chain", "bsc")):
    def probe(network=network):
        data = json_get("https://api.geckoterminal.com/api/v2/networks/" + network + "/new_pools?page=1")
        rows = data.get("data") or []
        if not rows:
            raise RuntimeError("No new pools returned")
        gecko_pools[network] = rows
        trending_count = 0
        if network == "solana":
            trending_url = "https://api.geckoterminal.com/api/v2/networks/" + network + "/trending_pools?page=1"
            trending = json_get(trending_url).get("data") or []
            gecko_trending[network] = trending
            trending_count = len(trending)
        return str(len(rows)) + " new / " + str(trending_count) + " Solana trending pools"
    check("GeckoTerminal " + chain + " new pools", probe, False)

def gecko_candles():
    # Newly-created pools may legitimately have only one candle. Signal
    # generation needs a mature pool with at least 24 hourly observations.
    rows = gecko_trending.get("solana") or gecko_pools.get("solana") or []
    errors = []
    for row in rows[:3]:
        pool = (row.get("attributes") or {}).get("address")
        if not pool:
            continue
        url = "https://api.geckoterminal.com/api/v2/networks/solana/pools/" + urllib.parse.quote(pool, safe="") + "/ohlcv/hour?aggregate=1&limit=100&currency=usd"
        try:
            data = json_get(url)
            candles = (((data.get("data") or {}).get("attributes") or {}).get("ohlcv_list")) or []
            if len(candles) >= 24:
                return str(len(candles)) + " hourly candles on an established pool"
            errors.append(str(len(candles)) + " candles")
        except Exception as exc:
            errors.append(type(exc).__name__)
    raise RuntimeError("No tested pool returned 24+ hourly candles: " + ", ".join(errors[:6]))
check("GeckoTerminal signal-ready OHLCV history", gecko_candles, False)

def google_news():
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q":"memecoin", "hl":"en-US", "gl":"US", "ceid":"US:en"})
    root = ET.fromstring(get(url, {"Accept":"application/rss+xml"}))
    rows = root.findall(".//item")
    if not rows:
        raise RuntimeError("No RSS articles returned")
    return str(len(rows)) + " articles"
check("Google News RSS search", google_news, True)

def wikipedia():
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action":"query","list":"search","format":"json","srsearch":"memecoin","srlimit":5})
    rows = (json_get(url).get("query") or {}).get("search") or []
    if not rows:
        raise RuntimeError("No encyclopedia results")
    return str(len(rows)) + " results"
check("Wikipedia background search", wikipedia)

def hackernews():
    url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode({"query":"memecoin","tags":"story","hitsPerPage":5})
    rows = json_get(url).get("hits") or []
    if not rows:
        raise RuntimeError("No community stories")
    return str(len(rows)) + " stories"
check("Hacker News search", hackernews)

def bluesky():
    params = urllib.parse.urlencode({"q":"memecoin","limit":10,"sort":"latest"})
    urls = (
        "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?" + params,
        "https://public.api.bsky.app/xrpc/app.bsky.feed.SEARCHPOSTS?" + params,
        "https://api.bsky.app/xrpc/app.bsky.feed.searchposts?" + params,
    )
    errors = []
    for url in urls:
        try:
            rows = json_get(url).get("posts") or []
            if rows:
                return str(len(rows)) + " posts"
            errors.append("empty response")
        except Exception as exc:
            errors.append(type(exc).__name__)
    raise RuntimeError("All public search endpoints refused the request: " + ", ".join(errors))
check("Bluesky public social search", bluesky)

def solana_rpc():
    payload = json.dumps({"jsonrpc":"2.0","id":1,"method":"getBalance","params":["So11111111111111111111111111111111111111112",{"commitment":"confirmed"}]}).encode()
    errors = []
    for endpoint in ("https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"):
        try:
            request = urllib.request.Request(endpoint, data=payload, headers={"User-Agent":"HUNTX-Live-Smoke/1.0","Content-Type":"application/json","Accept":"application/json"})
            with urllib.request.urlopen(request, timeout=18) as response:
                data = json.loads(response.read().decode("utf-8"))
            if data.get("error") or not isinstance((data.get("result") or {}).get("value"), int):
                raise RuntimeError("RPC returned an invalid balance response")
            return "public Solana mainnet RPC responded"
        except Exception as exc:
            errors.append(type(exc).__name__)
    raise RuntimeError("All public Solana RPCs failed: " + ", ".join(errors))

check("Solana public RPC for read-only wallet research", solana_rpc, True)

def rugcheck():
    mint = "So11111111111111111111111111111111111111112"
    data = json_get("https://api.rugcheck.xyz/v1/tokens/" + mint + "/report")
    if not isinstance(data, dict) or not (data.get("mint") or data.get("tokenMeta")):
        raise RuntimeError("Unrecognised token report shape")
    return "Solana report returned"
check("RugCheck Solana security report", rugcheck, True)

def goplus(chain_id, address):
    url = "https://api.gopluslabs.io/api/v1/token_security/" + chain_id + "?" + urllib.parse.urlencode({"contract_addresses":address})
    data = json_get(url)
    result = data.get("result") or {}
    if not result:
        raise RuntimeError("No token security record")
    return "security record returned"

check("GoPlus Ethereum token security", lambda: goplus("1","0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"), True)
check("GoPlus BNB Chain token security", lambda: goplus("56","0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c"), True)

x_token = os.getenv("X_BEARER_TOKEN", "").strip()
if x_token:
    def x_search():
        url = "https://api.x.com/2/tweets/search/recent?" + urllib.parse.urlencode({"query":"memecoin -is:retweet","max_results":10})
        data = json_get(url, {"Authorization":"Bearer " + x_token})
        rows = data.get("data") or []
        if not rows:
            raise RuntimeError("No recent posts returned")
        return str(len(rows)) + " posts"
    check("X API recent search", x_search, False)
else:
    results.append(("X API recent search", "SKIP", "No X_BEARER_TOKEN supplied to this CI smoke run; server-side key remains private."))

failed = False
for name, state, detail in results:
    print(f"{state:4} | {name} | {detail}")
    failed = failed or state == "FAIL"
print(f"\nHUNTX live provider checks: {sum(s == 'PASS' for _, s, _ in results)} passed, {sum(s == 'WARN' for _, s, _ in results)} warnings, {sum(s == 'FAIL' for _, s, _ in results)} required failures.")
sys.exit(1 if failed else 0)
