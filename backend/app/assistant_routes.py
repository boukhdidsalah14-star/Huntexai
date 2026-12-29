"""Command Center and push routes. Import app.main first."""
import json
import os
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session

from app import assistant as ai
from app import crawler as crawlermod
from app import ext_routes as ext
from app import push as pushmod
from app import trading_routes as tr
from app import web_search
from app import trend_memecoin
from app.main import AuditLog, EmergencyStop, TrialSignalDelivery, User, _audit, current_user, engine, entitlement, my_signal_history, my_trade_history
from app.wallet import evm_wallet, solana_wallet

router = APIRouter(tags=["assistant"])


def _trial_cap():
    try:
        return int(os.getenv("ASSISTANT_TRIAL_DAILY_LIMIT", "20"))
    except ValueError:
        return 20


def _metric(item, key):
    try:
        value = float(item.get(key) or 0)
        return value if value == value and abs(value) != float("inf") else 0.0
    except (TypeError, ValueError, OverflowError):
        return 0.0


def _market_snapshot(category, uid):
    """Use the shared Ethereum, Solana and BNB crawler so Command Center never reports a Solana-only market view."""
    data = crawlermod.scan(limit=120, chain="all", q="")
    items = list(data.get("tokens") or [])
    if category == "gainers":
        items = [x for x in items if x.get("change24h") is not None and _metric(x, "change24h") > 0 and _metric(x, "liquidityUsd") >= 5000]
        items.sort(key=lambda x: _metric(x, "change24h"), reverse=True)
    elif category == "losers":
        items = [x for x in items if x.get("change24h") is not None and _metric(x, "change24h") < 0 and _metric(x, "liquidityUsd") >= 5000]
        items.sort(key=lambda x: _metric(x, "change24h"))
    elif category == "new":
        items = [x for x in items if x.get("isNew") is True or (x.get("ageMinutes") is not None and _metric(x, "ageMinutes") <= 1440)]
        items.sort(key=lambda x: _metric(x, "ageMinutes"))
    elif category == "trending":
        items.sort(key=lambda x: _metric(x, "volume24h"), reverse=True)
    state = data.get("dataState") or ("LIVE" if items else "UNAVAILABLE")
    if not items and state not in ("DELAYED", "CACHED"):
        state = "UNAVAILABLE"
    provider_names = sorted({str(name) for item in items for name in (item.get("sources") or []) if name})
    source = ", ".join(provider_names) if provider_names else "public market providers"
    return {"state": state, "source": source, "fetched_at": data.get("scannedAt"), "items": items[:10]}


def _commands_today(uid):
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    with Session(engine) as db:
        return db.query(AuditLog).filter(AuditLog.user_id == uid, AuditLog.event == "ASSISTANT_COMMAND", AuditLog.created_at >= start).count()


@router.get("/assistant/identities")
def identities():
    return {"default": ai.DEFAULT_IDENTITY, "identities": ai.IDENTITIES}


@router.post("/assistant/command")
def command(payload: dict = Body(...), identity: dict = Depends(current_user)):
    uid = identity["id"]
    text = str(payload.get("text") or "")[:500]
    if re.search(r"\b(seed phrase|recovery phrase|mnemonic|private key|secret key|password)\b", text, re.I):
        raise HTTPException(400, "Never enter a wallet recovery phrase, private key, or password in Command Center.")
    persona = str(payload.get("identity") or ai.DEFAULT_IDENTITY).upper()
    language = str(payload.get("language") or "en").lower()
    if persona not in ai.IDENTITIES:
        raise HTTPException(400, "Choose a supported HUNTX assistant identity.")
    if language not in ("en", "fr", "ar"):
        raise HTTPException(400, "Choose English, French or Arabic.")
    with Session(engine) as db:
        user = db.get(User, uid)
        ent = entitlement(user) if user else {"standard_access": False, "premium_access": False}
    if not ent["standard_access"]:
        raise HTTPException(403, "Your trial has ended. Subscribe to keep using HUNTX AI.")
    if not ent["premium_access"] and _commands_today(uid) >= _trial_cap():
        raise HTTPException(429, f"Trial assistant limit of {_trial_cap()} commands per day reached. Premium removes this limit.")
    parsed = ai.parse_intent(text)
    intent = parsed["intent"]
    _audit(uid, "ASSISTANT_COMMAND", {"intent": intent})
    out = {"intent": intent, "identity": persona, "language": language, "findings": None, "speech": None, "sources": [], "requires_confirmation": False}
    try:
        if intent == "empty":
            out["speech"] = "I did not catch a command."
        elif intent == "unknown":
            out["speech"] = "I can scan the market, find new launches, analyze a token, research a trend, search the web, or show your signal history."
        elif intent == "refuse_trade":
            out["speech"] = "I cannot place trades from voice or chat. Open the Auto Trader or paper trading screen and confirm there."
            out["requires_confirmation"] = True
        elif intent == "market_briefing":
            g, n, t = (_market_snapshot(c, uid) for c in ("gainers", "new", "trending"))
            out["findings"] = {"gainers": g, "new": n, "trending": t}
            out.update(ai.brief_market(g, n, t))
        elif intent == "new_launches":
            n = _market_snapshot("new", uid)
            out["findings"] = {"new": n}
            out.update(ai.brief_category("new launches", n))
        elif intent == "token":
            data = ext.launch_evaluate(parsed["mint"], "CONFIRMED_OPPORTUNITY", identity)
            out["findings"] = data
            out.update(ai.brief_token(data))
        elif intent == "wallet":
            data = solana_wallet(parsed["address"])
            out["findings"] = data
            out.update(ai.brief_wallet(data))
        elif intent == "signals":
            if ent["premium_access"]:
                data = my_signal_history(20, identity)
                records = list(data.get("items") or [])
                plan = "premium"
            else:
                with Session(engine) as db:
                    rows = db.query(TrialSignalDelivery).filter_by(user_id=uid).order_by(TrialSignalDelivery.id.desc()).limit(10).all()
                records = [{"slot": row.slot, "date": row.local_date, "signal": json.loads(row.signal_json)} for row in rows]
                plan = "trial"
            out["findings"] = {"plan": plan, "items": records}
            if not records:
                out["speech"] = "No qualifying HUNTX signals have been recorded for your account yet. Signals are only saved when live market evidence meets the screening rules."
            else:
                summaries = []
                for record in records[:5]:
                    signal = record.get("signal") if isinstance(record.get("signal"), dict) else record
                    symbol = signal.get("symbol") or signal.get("name") or "Unknown token"
                    chain = signal.get("chainId") or signal.get("chain_id") or "chain unverified"
                    setup = str(signal.get("setup") or "signal").replace("_", " ").lower()
                    summaries.append(f"{symbol} ({chain}): {setup}")
                out["speech"] = "Recent HUNTX signals: " + "; ".join(summaries) + ". These are evidence-based observations, not profit guarantees."
            out["sources"] = [{"category": "signals", "state": "CACHED" if records else "UNAVAILABLE",
                               "source": "HUNTX saved signal history", "fetched_at": None}]
        elif intent == "trend_search":
            data = trend_memecoin.search_trend_subject(parsed["query"])
            out["findings"] = data
            background = data.get("background") or {}
            subject = background.get("title") or data.get("query") or parsed["query"]
            speech = f"Subject: {subject}. "
            if background.get("summary"):
                speech += "Background: " + background["summary"] + " "
            speech += f"Trend momentum: {data.get('momentum', 'unverified')}. {data.get('resultCount', 0)} public evidence records from {', '.join(data.get('sources') or []) or 'no returned sources'}. "
            concepts = data.get("coinConcepts") or []
            if concepts:
                speech += "Creative coin concepts: " + "; ".join(item["name"] + " (" + item["ticker"] + ")" for item in concepts[:3]) + ". "
            else:
                speech += "There is not enough current news or social discussion evidence to suggest a coin concept. "
            out["speech"] = speech + data.get("coverageNotice", "")
            out["sources"] = [{"category": "trend discovery", "state": data.get("dataState", "UNAVAILABLE"),
                               "source": ", ".join(data.get("sources") or []) or "public trend sources",
                               "fetched_at": data.get("scannedAt")}]
        elif intent == "web_search":
            data = web_search.web_search(parsed["query"], 8)
            out["findings"] = data
            titles = "; ".join(r["title"] for r in data["results"][:3])
            out["speech"] = (f"Top web results: {titles}. " if titles else "No web results were returned. ") + data["notice"]
            out["sources"] = [{"category": "web", "state": "LIVE" if data["results"] else "UNAVAILABLE",
                               "source": ", ".join(sorted({r["source"] for r in data["results"]})) or "web search", "fetched_at": None}]
        elif intent == "evm_wallet":
            data = evm_wallet(parsed["chain"], parsed["address"])
            out["findings"] = data
            out["speech"] = (f"Public on-chain data: this address holds {float(data['nativeBalance']):.4f} {data['asset']} "
                             f"and has sent {data['sentTransactionCount']} transactions. {data['notice']}")
            out["sources"] = [{"category": "wallet", "state": "LIVE", "source": data["chain"] + " RPC", "fetched_at": data["scannedAt"]}]
        elif intent == "positions":
            paper = tr.paper_positions(identity)
            trades = my_trade_history(100, identity)["items"] if ent["premium_access"] else None
            out["findings"] = {"paper": paper, "trades": trades}
            out.update(ai.brief_positions(paper, trades))
        elif intent in ("pause_trading", "emergency_stop"):
            with Session(engine) as db:
                row = db.get(EmergencyStop, uid)
                if not row:
                    row = EmergencyStop(user_id=uid, active=True, reason="voice/chat command")
                    db.add(row)
                else:
                    row.active, row.reason = True, "voice/chat command"
                db.commit()
            _audit(uid, "EMERGENCY_STOP_ON", {"reason": "assistant command"})
            out["speech"] = "Emergency stop is on. New buys are blocked. Turn it off in the Auto Trader screen."
        elif intent == "resume_trading":
            out["speech"] = "Resuming is a consequential action. Please turn off the emergency stop in the Auto Trader screen."
            out["requires_confirmation"] = True
    except HTTPException as exc:
        detail = exc.detail if isinstance(exc.detail, str) else "The request was blocked."
        out["speech"] = "I could not complete that. " + detail
        out["error"] = {"status": exc.status_code, "detail": detail}
    return out


@router.post("/me/push/test")
def push_test(identity: dict = Depends(current_user)):
    with Session(engine) as db:
        devices = [(r.token, json.loads(r.prefs_json or "{}")) for r in db.query(ext.PushToken).filter_by(user_id=identity["id"]).all()]
    if not devices:
        raise HTTPException(404, "No registered device. Enable notifications in the app first.")
    res = pushmod.send(devices, "system", "HUNTX AI", "Push notifications are working on this device.")
    if res["invalid_tokens"]:
        with Session(engine) as db:
            for t in res["invalid_tokens"]:
                db.query(ext.PushToken).filter_by(token=t).delete()
            db.commit()
    return res
