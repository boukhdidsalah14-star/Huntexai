"""Read-only EVM token security screening through the free GoPlus Token Security API.

The provider is advisory and incomplete by design. Missing fields remain unverified;
this module never turns absent evidence into a clean/safe result.
"""
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fastapi import HTTPException

from app.intelligence import risk_summary

CHAIN_IDS = {"ethereum": "1", "eth": "1", "1": "1", "bsc": "56", "bnb": "56", "56": "56"}
CHAIN_NAMES = {"1": "ethereum", "56": "bsc"}
ADDRESS_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
_CACHE = {}
_CACHE_TTL = 60
_REQUEST_TIMES = []
_RATE_LOCK = threading.Lock()


def _number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result == result and abs(result) != float("inf") else None


def _flag(data, field, label, critical=None, warning=None, unverified=None):
    value = data.get(field)
    if value not in ("0", "1", 0, 1, True, False):
        if unverified is not None:
            unverified.append(unverified)
        return "UNKNOWN"
    enabled = str(value) == "1" or value is True
    if enabled and critical is not None:
        critical.append(label)
        return "CRITICAL"
    if enabled and warning is not None:
        warning.append(label)
        return "WARNING"
    return "PRESENT"


def _rate_limit():
    now = time.monotonic()
    with _RATE_LOCK:
        while _REQUEST_TIMES and now - _REQUEST_TIMES[0] >= 60:
            _REQUEST_TIMES.pop(0)
        if len(_REQUEST_TIMES) >= 25:
            raise RuntimeError("Local GoPlus request budget reached; retry after one minute.")
        _REQUEST_TIMES.append(now)


def _fetch_json(chain_id, address):
    url = "https://api.gopluslabs.io/api/v1/token_security/" + chain_id + "?" + urlencode({"contract_addresses": address})
    headers = {"Accept": "application/json", "User-Agent": "HUNTX-AI/1.0"}
    token = os.getenv("GOPLUS_API_TOKEN", "").strip()
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise RuntimeError("GoPlus access was rejected. If this endpoint requires authentication, configure the free GOPLUS_API_TOKEN.")
        if exc.code == 429:
            raise RuntimeError("GoPlus free rate limit reached. Retry later.")
        raise RuntimeError("GoPlus returned HTTP " + str(exc.code))
    except (URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError("GoPlus security data is temporarily unavailable: " + str(exc)[:120])
    if not isinstance(payload, dict) or str(payload.get("code")) not in ("1", "0"):
        raise RuntimeError("GoPlus returned an unrecognised response.")
    result = payload.get("result")
    if not isinstance(result, dict):
        raise RuntimeError("GoPlus did not return token security data.")
    row = result.get(address.lower()) or result.get(address) or next(iter(result.values()), None)
    if not isinstance(row, dict) or not row:
        raise LookupError("GoPlus has no indexed security report for this token.")
    return row


def build_report(data):
    critical, warnings, unverified = [], [], []
    checks = {}

    def flag(field, label, severity="warning", core=None):
        value = data.get(field)
        if value not in ("0", "1", 0, 1, True, False):
            checks[field] = {"state": "UNVERIFIED", "value": None}
            if core and core not in unverified:
                unverified.append(core)
            return
        enabled = str(value) == "1" or value is True
        checks[field] = {"state": "FLAGGED" if enabled else "CLEAR", "value": enabled}
        if enabled:
            (critical if severity == "critical" else warnings).append(label)

    flag("is_open_source", "Contract source is not verified", "critical")
    flag("is_honeypot", "GoPlus flags this token as a honeypot", "critical", "Sellability")
    flag("is_mintable", "Token contract has a mint function", "warning", "Mint authority")
    flag("owner_change_balance", "Owner can change holder balances", "critical")
    flag("hidden_owner", "Contract has a hidden owner", "critical")
    flag("selfdestruct", "Contract can self-destruct", "critical")
    flag("transfer_pausable", "Owner may be able to pause transfers", "warning", "Freeze authority")
    flag("is_blacklisted", "Contract has a blacklist function", "warning")
    flag("slippage_modifiable", "Trading tax may be modifiable", "warning")
    flag("cannot_buy", "GoPlus reports that the token cannot be bought", "critical")
    flag("cannot_sell_all", "Contract may prevent selling the full balance", "warning")

    sell_tax = _number(data.get("sell_tax"))
    buy_tax = _number(data.get("buy_tax"))
    if sell_tax is None:
        checks["sell_tax"] = {"state": "UNVERIFIED", "value": None}
        if "Sellability" not in unverified:
            unverified.append("Sellability")
    else:
        checks["sell_tax"] = {"state": "FLAGGED" if sell_tax >= 0.05 else "CLEAR", "value_percent": round(sell_tax * 100, 4)}
        if sell_tax >= 0.90:
            critical.append("Reported sell tax is at least 90%; selling may be effectively blocked")
        elif sell_tax >= 0.05:
            warnings.append("Reported sell tax is " + str(round(sell_tax * 100, 2)) + "%")
    if buy_tax is None:
        checks["buy_tax"] = {"state": "UNVERIFIED", "value": None}
    elif buy_tax >= 0.50:
        critical.append("Reported buy tax is at least 50%")
    elif buy_tax >= 0.05:
        warnings.append("Reported buy tax is " + str(round(buy_tax * 100, 2)) + "%")

    is_in_dex = data.get("is_in_dex")
    dex_rows = data.get("dex") if isinstance(data.get("dex"), list) else []
    if is_in_dex in ("1", 1, True) and dex_rows:
        checks["liquidity"] = {"state": "PRESENT", "pools_reported": len(dex_rows)}
    elif is_in_dex in ("0", 0, False):
        checks["liquidity"] = {"state": "NOT_FOUND", "pools_reported": 0}
        warnings.append("GoPlus did not find a supported DEX trading pair")
        unverified.append("Liquidity")
    else:
        checks["liquidity"] = {"state": "UNVERIFIED", "pools_reported": len(dex_rows)}
        unverified.append("Liquidity")

    holders = data.get("holders") if isinstance(data.get("holders"), list) else []
    if holders:
        percentages = [_number(row.get("percent")) for row in holders if isinstance(row, dict)]
        percentages = [value for value in percentages if value is not None and value >= 0]
        if percentages:
            top10 = min(100.0, sum(percentages) * 100)
            checks["holder_concentration"] = {"state": "PRESENT", "top10_percent": round(top10, 3)}
            if top10 >= 80:
                critical.append("Top ten reported holders control at least 80% of supply")
            elif top10 >= 50:
                warnings.append("Top ten reported holders control at least 50% of supply")
        else:
            checks["holder_concentration"] = {"state": "UNVERIFIED"}
            unverified.append("Holder concentration")
    else:
        checks["holder_concentration"] = {"state": "UNVERIFIED"}
        unverified.append("Holder concentration")

    owner_percent = _number(data.get("owner_percent"))
    if owner_percent is not None and owner_percent > 0:
        owner_pct = owner_percent * 100
        checks["owner_concentration"] = {"state": "PRESENT", "percent": round(owner_pct, 3)}
        if owner_pct >= 20:
            critical.append("Contract owner holds at least 20% of supply")
        elif owner_pct >= 5:
            warnings.append("Contract owner holds at least 5% of supply")

    fake = data.get("fake_token")
    if isinstance(fake, dict) and str(fake.get("value")) == "1":
        critical.append("GoPlus flags this token as a counterfeit of a mainstream asset")
    if str(data.get("is_airdrop_scam") or "") == "1":
        critical.append("GoPlus flags this token as an airdrop scam")
    extra = str(data.get("other_potential_risks") or "").strip()
    if extra:
        warnings.append("Additional provider finding: " + extra[:240])

    if "Mint authority" not in unverified and "is_mintable" not in data:
        unverified.append("Mint authority")
    if "Freeze authority" not in unverified and "transfer_pausable" not in data:
        unverified.append("Freeze authority")
    if "Sellability" not in unverified and "is_honeypot" not in data and sell_tax is None:
        unverified.append("Sellability")

    score = max(0, min(100, 100 - len(critical) * 30 - len(warnings) * 10))
    report = {
        "score": score,
        "critical": list(dict.fromkeys(critical)),
        "warnings": list(dict.fromkeys(warnings)),
        "unverified": list(dict.fromkeys(unverified)),
        "checks": checks,
        "score_basis": "Transparent rule-based flags from GoPlus fields; not a probability, audit, guarantee or proof of safety.",
    }
    holder_rows = []
    for holder in holders[:10]:
        if not isinstance(holder, dict):
            continue
        percent = _number(holder.get("percent"))
        holder_rows.append({
            "wallet_address": holder.get("address"),
            "label": holder.get("tag") or "Unlabelled holder",
            "token_percent": round(percent * 100, 4) if percent is not None else None,
            "is_locked": str(holder.get("is_locked") or "0") == "1",
            "source": "GoPlus Security API",
        })
    return report, holder_rows


def token_security(chain, address):
    chain_key = str(chain or "").strip().lower()
    chain_id = CHAIN_IDS.get(chain_key)
    if not chain_id:
        raise HTTPException(400, "EVM security screening supports Ethereum and BNB Smart Chain.")
    if not ADDRESS_RE.fullmatch(str(address or "")):
        raise HTTPException(400, "Enter a valid EVM token contract address.")
    key = chain_id + ":" + address.lower()
    now = time.time()
    cached = _CACHE.get(key)
    if cached and now - cached["at"] < _CACHE_TTL:
        row, fetched_at, state = cached["data"], cached["at"], "CACHED"
    else:
        try:
            _rate_limit()
            row = _fetch_json(chain_id, address)
        except LookupError as exc:
            raise HTTPException(404, str(exc))
        except Exception as exc:
            raise HTTPException(502, str(exc)[:220])
        fetched_at, state = now, "LIVE"
        _CACHE[key] = {"at": now, "data": row}

    report, holder_rows = build_report(row)
    chain_name = CHAIN_NAMES[chain_id]
    return {
        "token": {"chainId": chain_name, "tokenAddress": address, "symbol": row.get("token_symbol"),
                  "name": row.get("token_name")},
        "data_state": state,
        "data_source": "GoPlus Security API",
        "fetched_at": datetime.fromtimestamp(fetched_at, timezone.utc).isoformat(),
        "danger": risk_summary(report),
        "report": report,
        "holder_intelligence": {
            "holders": holder_rows,
            "smart_wallet_matches": [],
            "smart_wallet_labels_configured": False,
            "state": "LIVE" if holder_rows else "UNAVAILABLE",
            "notice": "Top-holder tags and lock indicators are provider metadata, not verified beneficial ownership. No wallet is labelled smart money unless a separate trusted label source is configured.",
        },
        "notice": "Read-only contract and holder screening. Provider coverage may be incomplete, and a clean report does not prove a token is safe or liquid.",
    }
