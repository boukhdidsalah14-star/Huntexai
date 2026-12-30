"""Read-only Solana token security screening through RugCheck's public report API.

The free API serves cached reports and is rate-limited. Missing evidence is always
reported as UNVERIFIED; a low risk score is not a safety guarantee.
"""
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException

from app.intelligence import risk_summary

ADDRESS_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
BASE_URL = "https://api.rugcheck.xyz/v1/tokens/"
_CACHE = {}
_CACHE_TTL = 120
_REQUEST_TIMES = []
_LOCK = threading.Lock()


def _rate_limit(now=None):
    now = time.monotonic() if now is None else now
    with _LOCK:
        while _REQUEST_TIMES and now - _REQUEST_TIMES[0] >= 1:
            _REQUEST_TIMES.pop(0)
        # Stay below the documented free-tier ceiling (commonly 3 req/s).
        if len(_REQUEST_TIMES) >= 2:
            raise RuntimeError("Local RugCheck request budget reached; retry shortly.")
        _REQUEST_TIMES.append(now)


def _fetch_report(mint):
    headers = {"Accept": "application/json", "User-Agent": "HUNTX-AI/1.0"}
    api_key = os.getenv("RUGCHECK_API_KEY", "").strip()
    if api_key:
        headers["X-API-KEY"] = api_key
    request = Request(BASE_URL + mint + "/report", headers=headers)
    try:
        with urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 404:
            raise LookupError("RugCheck has no report for this Solana mint yet.")
        if exc.code == 429:
            raise RuntimeError("RugCheck free API rate limit reached. Retry shortly.")
        if exc.code in (401, 403):
            raise RuntimeError("RugCheck rejected the request. Check RUGCHECK_API_KEY if configured.")
        raise RuntimeError("RugCheck returned HTTP " + str(exc.code))
    except (URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError("RugCheck security data is temporarily unavailable: " + str(exc)[:140])
    if not isinstance(payload, dict) or not payload.get("mint"):
        raise RuntimeError("RugCheck returned an unrecognised token report.")
    if str(payload.get("mint")) != mint:
        raise RuntimeError("RugCheck report mint does not match the requested token.")
    return payload


def _number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result == result and abs(result) != float("inf") else None


def build_report(data):
    token = data.get("token") if isinstance(data.get("token"), dict) else {}
    meta = data.get("tokenMeta") if isinstance(data.get("tokenMeta"), dict) else {}
    risks = data.get("risks") if isinstance(data.get("risks"), list) else []
    holders = data.get("topHolders") if isinstance(data.get("topHolders"), list) else []
    markets = data.get("markets") if isinstance(data.get("markets"), list) else []
    extensions = data.get("token_extensions") if isinstance(data.get("token_extensions"), dict) else {}

    critical, warnings, unverified = [], [], []
    checks = {}

    def record(name, state, value=None, detail=None):
        checks[name] = {"state": state, "value": value, **({"detail": detail} if detail else {})}
        if state == "UNVERIFIED":
            unverified.append({
                "mint_authority": "Mint authority",
                "freeze_authority": "Freeze authority",
                "holder_concentration": "Holder concentration",
                "market_liquidity": "Liquidity",
                "lp_lock_evidence": "Liquidity",
                "sellability": "Sellability",
                "mutable_metadata": "Metadata mutability",
                "insider_networks": "Insider networks",
            }.get(name, name.replace("_", " ").title()))

    mint_authority = token.get("mintAuthority", data.get("mintAuthority"))
    if "mintAuthority" in token or "mintAuthority" in data:
        active = bool(mint_authority)
        record("mint_authority", "FLAGGED" if active else "CLEAR", mint_authority)
        if active:
            critical.append("Mint authority remains active")
    else:
        record("mint_authority", "UNVERIFIED")

    freeze_authority = token.get("freezeAuthority", data.get("freezeAuthority"))
    if "freezeAuthority" in token or "freezeAuthority" in data:
        active = bool(freeze_authority)
        record("freeze_authority", "FLAGGED" if active else "CLEAR", freeze_authority)
        if active:
            critical.append("Freeze authority remains active")
    else:
        record("freeze_authority", "UNVERIFIED")

    mutable = meta.get("mutable")
    if isinstance(mutable, bool):
        record("mutable_metadata", "FLAGGED" if mutable else "CLEAR", mutable)
        if mutable:
            warnings.append("Token metadata can still be changed")
    else:
        record("mutable_metadata", "UNVERIFIED")

    top10 = None
    if holders:
        pct_values = [_number(h.get("pct")) for h in holders[:10] if isinstance(h, dict)]
        if pct_values and all(v is not None for v in pct_values):
            top10 = round(sum(pct_values), 4)
            record("holder_concentration", "FLAGGED" if top10 >= 50 else "CLEAR", top10,
                   "Combined reported top-ten holder share (%)")
            if top10 >= 50:
                critical.append("Top ten holders control at least 50% of reported supply")
            elif top10 >= 30:
                warnings.append("Top-ten holder concentration is elevated")
        else:
            record("holder_concentration", "UNVERIFIED")
    else:
        record("holder_concentration", "UNVERIFIED")

    liquidity = _number(data.get("totalMarketLiquidity"))
    if liquidity is not None:
        record("market_liquidity", "FLAGGED" if liquidity < 10000 else "CLEAR", liquidity)
        if liquidity < 10000:
            warnings.append("RugCheck reports low aggregate market liquidity")
    else:
        record("market_liquidity", "UNVERIFIED")

    locked_values = []
    for market in markets:
        lp = market.get("lp") if isinstance(market, dict) else None
        pct = _number((lp or {}).get("lpLockedPct")) if isinstance(lp, dict) else None
        if pct is not None:
            locked_values.append(pct)
    if locked_values:
        record("lp_lock_evidence", "CLEAR" if max(locked_values) > 0 else "FLAGGED",
               max(locked_values), "Highest reported LP locked percentage across returned markets")
        if max(locked_values) <= 0:
            warnings.append("No locked LP share was reported in the returned markets")
    else:
        record("lp_lock_evidence", "UNVERIFIED")

    # RugCheck does not perform a live sell simulation; keep sellability explicitly unknown.
    record("sellability", "UNVERIFIED")

    insider_count = data.get("graphInsidersDetected")
    networks = data.get("insiderNetworks") if isinstance(data.get("insiderNetworks"), list) else []
    if isinstance(insider_count, (int, float)):
        record("insider_networks", "FLAGGED" if insider_count > 0 else "CLEAR", int(insider_count))
        if insider_count > 0:
            warnings.append("RugCheck detected active insider-network accounts")
    elif networks:
        count = sum(int(n.get("activeAccounts") or n.get("size") or 0) for n in networks if isinstance(n, dict))
        record("insider_networks", "FLAGGED" if count else "CLEAR", count)
        if count:
            warnings.append("RugCheck reported coordinated insider networks")
    else:
        record("insider_networks", "UNVERIFIED")

    for risk in risks:
        if not isinstance(risk, dict):
            continue
        label = str(risk.get("name") or "Unspecified RugCheck risk")[:140]
        level = str(risk.get("level") or "").lower()
        description = str(risk.get("description") or "")[:300]
        text = label + (": " + description if description else "")
        if level == "danger":
            if text not in critical:
                critical.append(text)
        elif level == "warn" and text not in warnings:
            warnings.append(text)

    score_risk = _number(data.get("score_normalised"))
    if score_risk is None:
        raw = _number(data.get("score"))
        score_risk = raw if raw is not None and 0 <= raw <= 100 else None
    # HUNTX's shared risk_summary expects a higher score to mean lower risk.
    safety_score = round(100 - score_risk, 2) if score_risk is not None else None
    report = {
        "critical": critical, "warnings": warnings, "unverified": unverified,
        "score": safety_score, "risk_score": score_risk,
        "score_basis": "RugCheck normalized risk score inverted to HUNTX safety-score direction; not a probability.",
        "checks": checks,
        "raw_risks": [r for r in risks if isinstance(r, dict)][:40],
        "holder_concentration": {"top10_percent": top10, "reported_holders": len(holders)},
        "liquidity": {"total_market_usd": liquidity, "market_count": len(markets),
                      "reported_lp_locked_percent": max(locked_values) if locked_values else None},
        "token_extensions": extensions,
        "insider_networks": {"detected_accounts": insider_count, "networks": networks[:20]},
        "creator": data.get("creator"),
        "creator_balance": data.get("creatorBalance"),
        "creator_tokens": data.get("creatorTokens"),
        "token_program": data.get("tokenProgram"),
    }
    return report


def token_security(mint):
    if not ADDRESS_RE.fullmatch(str(mint or "")):
        raise HTTPException(400, "Enter a valid Solana token mint address.")
    now = time.time()
    cached = _CACHE.get(mint)
    if cached and now - cached["at"] < _CACHE_TTL:
        data, fetched_at, state = cached["data"], cached["at"], "CACHED"
    else:
        try:
            _rate_limit()
            data = _fetch_report(mint)
        except LookupError as exc:
            raise HTTPException(404, str(exc))
        except Exception as exc:
            raise HTTPException(502, str(exc)[:220])
        fetched_at, state = now, "LIVE"
        _CACHE[mint] = {"at": now, "data": data}
    report = build_report(data)
    return {
        "token": {"chainId": "solana", "tokenAddress": mint,
                  "symbol": (data.get("tokenMeta") or {}).get("symbol"),
                  "name": (data.get("tokenMeta") or {}).get("name")},
        "data_state": state,
        "data_source": "RugCheck public Solana token report API",
        "fetched_at": datetime.fromtimestamp(fetched_at, timezone.utc).isoformat(),
        "provider_reported_at": data.get("detectedAt"),
        "danger": risk_summary(report),
        "report": report,
        "holder_intelligence": {
            "holders": [{"wallet_address": h.get("owner"), "token_account": h.get("address"),
                         "token_percent": _number(h.get("pct")), "is_insider": h.get("insider")}
                        for h in (data.get("topHolders") or [])[:20] if isinstance(h, dict)],
            "state": "LIVE" if data.get("topHolders") else "UNAVAILABLE",
            "notice": "RugCheck top-holder entries are provider-reported accounts and may not represent distinct beneficial owners.",
        },
        "notice": "Read-only Solana token screening from RugCheck. Free reports may be cached for up to 10 minutes; HUNTX adds a short local cache. Missing fields remain unverified. A low risk score is not proof of safety or sellability.",
    }
