"""Command Center intent parsing and spoken-briefing composition.

The assistant never invents data: every sentence is composed from structured findings returned by real
backend calls, and states plainly when data is unavailable. Voice/text commands can never place trades.
"""
import re

ADDR = r"[1-9A-HJ-NP-Za-km-z]{32,44}"
IDENTITIES = {
    "HUNTX_NEURAL": {"name": "HUNTX NEURAL", "tagline": "THE COSMIC INTELLIGENCE", "colors": ["#22d3ee", "#8b5cf6", "#3b82f6"], "style": "adaptive, analytical"},
    "JARVIS": {"name": "ATLAS", "tagline": "THE INTELLIGENCE", "colors": ["#38bdf8", "#22d3ee", "#e0f2fe"], "style": "calm, precise, courteous"},
    "OVERLORD": {"name": "VEXOR", "tagline": "THE OVERLORD", "colors": ["#dc2626", "#7f1d1d", "#fca5a5"], "style": "controlled, deep, commanding"},
}
DEFAULT_IDENTITY = "HUNTX_NEURAL"


def parse_intent(text):
    t = (text or "").strip()
    low = t.lower()
    if not t:
        return {"intent": "empty"}
    trend = re.match(r"(?:trend search|search trend(?: for)?|memecoin idea(?: for)?|meme coin idea(?: for)?|find (?:a )?memecoin trend|trend-to-memecoin)\s*[:\-]?\s*(.{2,200})", t, re.I)
    if trend:
        return {"intent": "trend_search", "query": trend.group(1).strip()}
    web = re.match(r"(?:search (?:the )?web(?: for)?|web search(?: for)?|cherche sur le web|ابحث في الويب عن)\s*:?\s+(.{2,200})", t, re.I)
    if web:
        return {"intent": "web_search", "query": web.group(1).strip()}
    if re.search(r"\b(buy|sell|swap|purchase|ape|long|short)\b", low):
        return {"intent": "refuse_trade"}
    evm = re.search(r"\b0x[0-9a-fA-F]{40}\b", t)
    if evm:
        return {"intent": "evm_wallet", "address": evm.group(0), "chain": "bsc" if re.search(r"\b(bsc|bnb)\b", low) else "ethereum"}
    addr = re.search(ADDR, t)
    if (re.search(r"\b(pause|stop|halt)\b.*\b(trad|auto|bot)", low) or re.search(r"\bemergency stop\b", low)
            or any(x in low for x in ("arrête le trading", "arrete le trading", "أوقف التداول", "إيقاف التداول"))):
        return {"intent": "emergency_stop" if "emergency" in low or "stop" in low or "أوقف" in low or "إيقاف" in low else "pause_trading"}
    if re.search(r"\b(resume|unpause)\b", low) or any(x in low for x in ("reprendre le trading", "استئناف التداول")):
        return {"intent": "resume_trading"}
    if (re.search(r"\b(wallet|address)\b", low) or any(x in low for x in ("portefeuille", "محفظة", "عنوان"))) and addr:
        return {"intent": "wallet", "address": addr.group(0)}
    if addr and (re.search(r"\b(analy[sz]e|check|safe|safety|risk|token|scan|explain)\b", low) or any(x in low for x in ("analyse", "vérifie", "حلل", "افحص"))):
        return {"intent": "token", "mint": addr.group(0)}
    if addr:
        return {"intent": "token", "mint": addr.group(0)}
    if (re.search(r"\b(signals?|signal history|recommendations)\b", low)
            or any(x in low for x in ("historique des signaux", "mes signaux", "الإشارات", "سجل الإشارات"))):
        return {"intent": "signals"}
    if re.search(r"\b(position|portfolio|holding)s?\b", low) or any(x in low for x in ("portefeuille", "mes positions", "محفظتي", "مراكزي")):
        return {"intent": "positions"}
    if (re.search(r"\b(new launch|new token|launches|just launched|fresh)\b", low) or "promising new" in low
            or any(x in low for x in ("nouveaux lancements", "nouveaux tokens", "عملات جديدة", "إطلاقات جديدة"))):
        return {"intent": "new_launches"}
    if (re.search(r"\b(scan|briefing|brief|market|overview|trending|gainers|losers)\b", low)
            or any(x in low for x in ("marché", "marche", "résumé du marché", "حلل السوق", "السوق", "ملخص السوق"))):
        return {"intent": "market_briefing"}
    return {"intent": "unknown"}


def _usd(v):
    return "unavailable" if v is None else (f"${v:,.0f}" if v >= 100 else f"${v:,.4f}".rstrip("0").rstrip("."))


def _status_line(state, source):
    if state == "UNAVAILABLE":
        return "Market data is currently unavailable from every provider."
    return f"Data state {state} from {source}."


def brief_market(gainers, new, trending):
    parts, sources = [], []
    for label, res in (("gainers", gainers), ("new launches", new), ("trending", trending)):
        sources.append({"category": label, "state": res["state"], "source": res["source"], "fetched_at": res["fetched_at"]})
        if res["state"] == "UNAVAILABLE" or not res["items"]:
            parts.append(f"No {label} data is available right now.")
        else:
            tops = ", ".join(f"{i.get('symbol') or 'unknown'}" + (f" ({i['change24h']:+.0f}% 24h)" if i.get("change24h") is not None else "") for i in res["items"][:3])
            parts.append(f"Top {label}: {tops}.")
    parts.append("These are market observations from public data, not recommendations.")
    return {"speech": " ".join(parts), "sources": sources}


def brief_category(label, res):
    src = [{"category": label, "state": res["state"], "source": res["source"], "fetched_at": res["fetched_at"]}]
    if res["state"] == "UNAVAILABLE" or not res["items"]:
        return {"speech": f"No {label} data is available right now.", "sources": src}
    tops = ", ".join(f"{i.get('symbol') or 'unknown'}" for i in res["items"][:5])
    return {"speech": f"Most recent {label}: {tops}. Newly listed tokens carry high risk; ask me to analyze any address. {_status_line(res['state'], res['source'])}", "sources": src}


def brief_token(data):
    t, r = data["token"], data["report"]
    name = t.get("symbol") or "This token"
    lines = [f"{name} scores {r['score']:.0f} out of 100, verdict {r['verdict'].lower()}."]
    if r["critical"]:
        lines.append("Critical warnings: " + " ".join(r["critical"]))
    if r["warnings"]:
        lines.append("Warnings: " + " ".join(r["warnings"]))
    if r["unverified"]:
        lines.append("Could not verify: " + ", ".join(r["unverified"]) + ". Unverified does not mean safe.")
    lines.append(f"Liquidity {_usd(t.get('liquidityUsd'))}, 24 hour volume {_usd(t.get('volume24h'))}. {_status_line(data['data_state'], data['data_source'])}")
    return {"speech": " ".join(lines), "sources": [{"category": "token", "state": data["data_state"], "source": data["data_source"], "fetched_at": data["fetched_at"]}]}


def brief_wallet(data):
    data = data if isinstance(data, dict) else {}
    sol = data.get("solBalance", data.get("sol"))
    holdings = data.get("tokenHoldings") or data.get("tokens") or data.get("holdings") or []
    count = len(holdings) if isinstance(holdings, list) else int(data.get("tokenCount") or 0)
    s = "This is public on-chain data. "
    s += f"The wallet holds {float(sol):.4f} SOL and {count} token accounts." if sol is not None else f"The wallet has {count} token accounts; SOL balance was not returned."
    value = data.get("tokenPortfolioValueUsd")
    if value is not None:
        s += f" Estimated priced token value is ${float(value):,.2f}; unpriced holdings are excluded."
    s += " I cannot say who owns it."
    state = "CACHED" if data.get("cacheHit") else "LIVE"
    return {"speech": s, "sources": [{"category": "wallet", "state": state, "source": "solana-rpc", "fetched_at": None}]}


def brief_positions(paper, trades):
    open_p = [p for p in paper["items"] if p["status"] == "OPEN"]
    s = f"You have {len(open_p)} open simulated positions."
    if paper["summary"]["closed_trades"]:
        s += f" Simulated realized P and L is {paper['summary']['realized_pnl_usd']:.2f} dollars across {paper['summary']['closed_trades']} closed trades."
    s += f" Confirmed real trade records: {len(trades)}." if trades is not None else " Real trade history is not available on your plan."
    return {"speech": s, "sources": [{"category": "positions", "state": "LIVE", "source": "huntx-db", "fetched_at": None}]}
