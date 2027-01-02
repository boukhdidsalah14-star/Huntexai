"""Additional API surface: market data, launch radar, payments, push tokens, assistant preferences.
Imported by app.main at the bottom of that module (it depends on main's models and auth).
Import app.main first; importing this module directly first is a circular import."""
import json
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import Boolean, DateTime, Float, Integer, String, UniqueConstraint
from sqlalchemy.orm import Session, mapped_column

from app import payments
from app.launch.scoring import evaluate
from app.intelligence import risk_summary, configured_smart_wallet_labels, match_smart_wallets
from app.main import Base, User, current_user, require_standard_access, engine, entitlement, _audit, _solana_rpc
from app.market import providers as mp

router = APIRouter()
_cache = mp.MarketCache(ttl=30, stale_ttl=1800)
_dex = mp.DexScreenerProvider()
_birdeye = mp.BirdeyeProvider()
ADDR = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")


class PaymentInvoice(Base):
    __tablename__ = "payment_invoices"
    id = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id = mapped_column(String, index=True, nullable=False)
    reference = mapped_column(String, unique=True, nullable=False)
    amount = mapped_column(String, nullable=False)
    mint = mapped_column(String, nullable=False)
    wallet = mapped_column(String, nullable=False)
    days = mapped_column(Integer, nullable=False)
    status = mapped_column(String, nullable=False, default="PENDING")
    tx_signature = mapped_column(String, unique=True, nullable=True)
    created_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    paid_at = mapped_column(DateTime(timezone=True), nullable=True)


class PaymentPayer(Base):
    """Public address that paid an invoice, so a refund can be sent back to it."""
    __tablename__ = "payment_payers"
    reference = mapped_column(String, primary_key=True)
    wallet = mapped_column(String, nullable=False)


class PushToken(Base):
    __tablename__ = "push_tokens"
    __table_args__ = (UniqueConstraint("token", name="uq_push_token"),)
    id = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id = mapped_column(String, index=True, nullable=False)
    token = mapped_column(String, nullable=False)
    platform = mapped_column(String, nullable=True)
    prefs_json = mapped_column(String, nullable=False, default="{}")
    updated_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AssistantPref(Base):
    __tablename__ = "assistant_prefs"
    user_id = mapped_column(String, primary_key=True)
    prefs_json = mapped_column(String, nullable=False, default="{}")
    updated_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class PortfolioHolding(Base):
    __tablename__ = "portfolio_holdings"
    __table_args__ = (UniqueConstraint("user_id", "chain_id", "token_address", name="uq_portfolio_user_chain_token"),)
    id = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id = mapped_column(String, index=True, nullable=False)
    chain_id = mapped_column(String, nullable=False)
    token_address = mapped_column(String, nullable=False)
    symbol = mapped_column(String, nullable=True)
    name = mapped_column(String, nullable=True)
    logo = mapped_column(String, nullable=True)
    amount = mapped_column(Float, nullable=False)
    price_usd = mapped_column(Float, nullable=True)
    change_24h = mapped_column(Float, nullable=True)
    updated_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


Base.metadata.create_all(engine)

PUSH_CATEGORIES = {"signals", "trade_execution", "trade_failures", "stop_loss", "take_profit", "portfolio_pnl", "new_launches", "watchlist", "system"}
PREF_FIELDS = {"identity": {"HUNTX_NEURAL", "JARVIS", "OVERLORD"}, "language": {"en", "fr", "ar"}}
SECRET_WORDS = re.compile(r"(seed|mnemonic|private|secret|password|phrase)", re.I)


def _require_standard(user_id):
    with Session(engine) as db:
        user = db.get(User, user_id)
        if not user or not entitlement(user)["standard_access"]:
            raise HTTPException(403, "Your trial has ended. Subscribe to keep using HUNTX AI.")


def _require_premium(user_id):
    with Session(engine) as db:
        user = db.get(User, user_id)
        if not user or not entitlement(user)["premium_access"]:
            raise HTTPException(403, "An active premium subscription is required for this feature.")


# ---------- market ----------
@router.get("/market/{category}", tags=["market"])
def market_category(category: str, limit: int = Query(30, ge=1, le=100), identity: dict = Depends(current_user)):
    """Return one market category from the shared three-chain live crawler, not a Solana-only search."""
    _require_standard(identity["id"])
    if category not in ("gainers", "losers", "new", "trending"):
        raise HTTPException(404, "Unknown market category.")

    # Import lazily: crawler is also mounted by main.py and owns the canonical chain/pool normalisation.
    from app import crawler as crawler_service
    scan = crawler_service.scan(limit=150, chain="all", q="", sort="")
    rows = mp.dedupe(scan.get("tokens") or [])

    if category == "gainers":
        rows = mp.sort_movers(rows, "gain", min_liquidity=5000)
    elif category == "losers":
        rows = mp.sort_movers(rows, "loss", min_liquidity=5000)
    elif category == "new":
        rows = [row for row in rows if row.get("isNew") is True]
        rows.sort(key=lambda row: row.get("ageMinutes") if row.get("ageMinutes") is not None else float("inf"))
    else:
        rows = [row for row in rows if mp._num(row.get("volume24h")) is not None]
        rows.sort(key=lambda row: mp._num(row.get("volume24h")) or 0, reverse=True)

    state = scan.get("dataState") or ("LIVE" if rows else "UNAVAILABLE")
    sources = sorted({source for row in rows for source in (row.get("sources") or []) if source})
    return {
        "state": state,
        "source": ", ".join(sources) if sources else "DexScreener / GeckoTerminal public feeds",
        "fetched_at": scan.get("scannedAt"),
        "count": len(rows[:limit]),
        "items": rows[:limit],
        "errors": [{"source": name, "error": error} for name, error in (scan.get("sourceErrors") or {}).items()],
        "dataState": state,
        "supportedChains": scan.get("networkCoverage", {}).get("supportedChains", ["ethereum", "solana", "bsc"]),
        "notice": scan.get("notice"),
    }


# ---------- launch radar ----------
def _facts_for(mint, pair):
    """Collect verified facts for the safety gate. Anything we cannot verify stays None."""
    facts = {"liquidity_usd": pair.get("liquidityUsd"), "volume_24h": pair.get("volume24h"), "change_1h": pair.get("change1h"),
             "buys": pair.get("buys24h"), "sells": pair.get("sells24h")}
    try:
        info = _solana_rpc("getAccountInfo", [mint, {"encoding": "jsonParsed", "commitment": "confirmed"}])
        parsed = (((info or {}).get("value") or {}).get("data") or {}).get("parsed", {}).get("info", {})
        if "mintAuthority" in parsed:
            facts["mint_authority_active"] = parsed.get("mintAuthority") is not None
        if "freezeAuthority" in parsed:
            facts["freeze_authority_active"] = parsed.get("freezeAuthority") is not None
        supply = float(parsed.get("supply") or 0)
        largest = _solana_rpc("getTokenLargestAccounts", [mint, {"commitment": "confirmed"}])
        if supply > 0 and largest:
            decimals = int(parsed.get("decimals") or 0)
            top = sum(float(a.get("amount") or 0) for a in (largest.get("value") or [])[:10])
            facts["top10_holder_percent"] = round(top / supply * 100, 2) if decimals >= 0 else None
    except Exception:
        pass  # leave unverified
    return facts


@router.get("/launch/evaluate/{mint}", tags=["launch"])
def launch_evaluate(mint: str, mode: str = Query("CONFIRMED_OPPORTUNITY"), identity: dict = Depends(current_user)):
    _require_standard(identity["id"])
    if not ADDR.fullmatch(mint):
        raise HTTPException(400, "Enter a valid Solana token mint.")
    if mode not in ("EARLY_LAUNCH", "CONFIRMED_OPPORTUNITY"):
        raise HTTPException(400, "Mode must be EARLY_LAUNCH or CONFIRMED_OPPORTUNITY.")
    result = mp.resolve(_cache, "pair:" + mint, [("dexscreener", lambda: [r for r in _dex.search(mint) if r["tokenAddress"] == mint][:1])])
    if not result.data:
        raise HTTPException(404, "No market data available for this token from any provider.")
    pair = result.data[0]
    report = evaluate(_facts_for(mint, pair), mode)
    return {"token": pair, "data_state": result.state, "data_source": result.source, "fetched_at": result.fetched_at, "report": report}


# ---------- token danger scanner + smart-wallet evidence ----------
def _holder_intelligence(mint):
    """Resolve the largest token accounts to their owning public wallets when RPC supports it."""
    largest = _solana_rpc("getTokenLargestAccounts", [mint, {"commitment": "confirmed"}])
    accounts = (largest or {}).get("value") or []
    selected = [row for row in accounts[:20] if row.get("address")]
    addresses = [str(row["address"]) for row in selected]
    if not addresses:
        return {"holders": [], "state": "UNAVAILABLE", "notice": "Largest-holder data was not returned by the Solana RPC."}
    details = _solana_rpc("getMultipleAccounts", [addresses, {"encoding": "jsonParsed", "commitment": "confirmed"}])
    values = (details or {}).get("value") or []
    supply_result = _solana_rpc("getTokenSupply", [mint, {"commitment": "confirmed"}])
    supply_amount = float((((supply_result or {}).get("value") or {}).get("amount")) or 0)
    holders = []
    for index, row in enumerate(selected[:len(values)]):
        account = values[index] or {}
        parsed = (((account.get("data") or {}).get("parsed") or {}).get("info") or {})
        wallet = parsed.get("owner")
        raw_amount = float(((parsed.get("tokenAmount") or {}).get("amount")) or row.get("amount") or 0)
        percent = round(raw_amount / supply_amount * 100, 4) if supply_amount > 0 else None
        holders.append({"token_account": addresses[index], "wallet_address": wallet, "supply_percent": percent})
    labels = configured_smart_wallet_labels()
    matches = match_smart_wallets(holders, labels)
    return {
        "holders": holders,
        "smart_wallet_matches": matches,
        "smart_wallet_labels_configured": bool(labels),
        "state": "LIVE" if holders else "UNAVAILABLE",
        "notice": "Top token accounts are not necessarily distinct beneficial owners. Smart-wallet matches appear only when an operator-maintained public-address label map is configured; no unlabelled wallet is called smart money.",
    }


@router.get("/intelligence/token/{mint}", tags=["intelligence"])
def token_intelligence(mint: str, mode: str = Query("CONFIRMED_OPPORTUNITY"), identity: dict = Depends(current_user)):
    _require_standard(identity["id"])
    if not ADDR.fullmatch(mint):
        raise HTTPException(400, "Enter a valid Solana token mint.")
    if mode not in ("EARLY_LAUNCH", "CONFIRMED_OPPORTUNITY"):
        raise HTTPException(400, "Mode must be EARLY_LAUNCH or CONFIRMED_OPPORTUNITY.")
    result = mp.resolve(_cache, "pair:" + mint, [("dexscreener", lambda: [r for r in _dex.search(mint) if r["tokenAddress"] == mint][:1])])
    if not result.data:
        raise HTTPException(404, "No market data available for this token from any provider.")
    pair = result.data[0]
    facts = _facts_for(mint, pair)
    report = evaluate(facts, mode)
    try:
        holders = _holder_intelligence(mint)
    except Exception as exc:
        holders = {"holders": [], "smart_wallet_matches": [], "smart_wallet_labels_configured": bool(configured_smart_wallet_labels()),
                   "state": "UNAVAILABLE", "notice": "Holder-owner details could not be verified: " + str(exc)[:120]}
    return {
        "token": pair,
        "data_state": result.state,
        "data_source": result.source,
        "fetched_at": result.fetched_at,
        "danger": risk_summary(report),
        "report": report,
        "holder_intelligence": holders,
    }


@router.get("/intelligence/token/{chain}/{address}", tags=["intelligence"])
def evm_token_intelligence(chain: str, address: str, identity: dict = Depends(current_user)):
    """Read-only GoPlus security screening for Ethereum and BNB Smart Chain tokens."""
    _require_standard(identity["id"])
    if str(chain).strip().lower() in ("solana", "sol"):
        from app.solana_security import token_security
        return token_security(address)
    from app.evm_security import token_security
    return token_security(chain, address)


# ---------- payments ----------
def settle_invoice(db, inv, signature, tx):
    """Activate or extend premium from a finalized payment, at most once per invoice and signature."""
    if inv.status in ("PAID", "REFUNDED") or db.query(PaymentInvoice).filter_by(tx_signature=signature).first():
        return False
    ok, _, _ = payments.verify_payment(tx, inv.wallet, inv.mint, inv.amount, inv.reference)
    if not ok:
        return False
    user = db.query(User).filter_by(id=inv.user_id).with_for_update().first()
    now = datetime.now(timezone.utc)
    paid_until = user.paid_until
    if paid_until and paid_until.tzinfo is None:
        paid_until = paid_until.replace(tzinfo=timezone.utc)
    user.paid_until = (paid_until if paid_until and paid_until > now else now) + timedelta(days=inv.days)
    inv.status, inv.tx_signature, inv.paid_at = "PAID", signature, now
    payer = payments.paying_wallet(tx, inv.mint)
    if payer and not db.get(PaymentPayer, inv.reference):
        db.add(PaymentPayer(reference=inv.reference, wallet=payer))
    reference, user_id = inv.reference, inv.user_id
    db.commit()
    _audit(user_id, "PAYMENT_VERIFIED", {"reference": reference, "signature": signature})
    notify_user(user_id, "system", "HUNTX Premium active", "Your payment was verified. Premium access is on.",
                {"event": "subscription_activated"})
    return True


@router.get("/billing/plan", tags=["billing"])
def billing_plan(identity: dict = Depends(current_user)):
    cfg = payments.config()
    if not cfg:
        return {"configured": False, "message": "Payments are not configured yet."}
    return {"configured": True, "amount": str(cfg["amount"]), "mint": cfg["mint"], "days": cfg["days"], "currency": "USDC"}


@router.post("/billing/invoice", tags=["billing"])
def billing_invoice(identity: dict = Depends(current_user)):
    cfg = payments.config()
    if not cfg:
        raise HTTPException(503, "Payments are not configured yet.")
    ref = payments.new_reference()
    with Session(engine) as db:
        from app.billing_routes import SubscriptionState
        state = db.get(SubscriptionState, identity["id"])
        if state:
            state.cancelled_at = None
        db.add(PaymentInvoice(user_id=identity["id"], reference=ref, amount=str(cfg["amount"]), mint=cfg["mint"], wallet=cfg["wallet"], days=cfg["days"]))
        db.commit()
    _audit(identity["id"], "INVOICE_CREATED", {"reference": ref, "amount": str(cfg["amount"])})
    return {"reference": ref, "pay_to": cfg["wallet"], "days": cfg["days"],
            "payment_url": f'solana:{cfg["wallet"]}?amount={cfg["amount"]}&spl-token={cfg["mint"]}&reference={ref}&label=HUNTX%20Premium', "amount": str(cfg["amount"]), "mint": cfg["mint"],
            "instructions": "Send exactly this amount of USDC to the address and include the reference as a read-only account (Solana Pay). Then call /billing/verify."}


@router.post("/billing/verify", tags=["billing"])
def billing_verify(payload: dict = Body(...), identity: dict = Depends(current_user)):
    ref = str(payload.get("reference") or "")
    with Session(engine) as db:
        inv = db.query(PaymentInvoice).filter_by(reference=ref, user_id=identity["id"]).with_for_update().first()
        if not inv:
            raise HTTPException(404, "Invoice not found for this account.")
        if inv.status in ("PAID", "REFUNDED"):
            return {"ok": True, "status": inv.status, "already_processed": True}
        try:
            sigs = _solana_rpc("getSignaturesForAddress", [ref, {"commitment": "finalized", "limit": 5}]) or []
        except Exception as exc:
            raise HTTPException(502, "Could not query the Solana network: " + str(exc)[:120])
        for s in sigs:
            if s.get("err") is not None:
                continue
            if db.query(PaymentInvoice).filter_by(tx_signature=s["signature"]).first():
                continue
            try:
                tx = _solana_rpc("getTransaction", [s["signature"], {"encoding": "jsonParsed", "commitment": "finalized", "maxSupportedTransactionVersion": 0}])
            except Exception:
                continue
            if settle_invoice(db, inv, s["signature"], tx):
                user = db.get(User, identity["id"])
                return {"ok": True, "status": "PAID", "paid_until": user.paid_until.isoformat()}
        return {"ok": False, "status": "PENDING", "message": "No finalized payment matching this invoice was found yet."}


@router.get("/billing/history", tags=["billing"])
def billing_history(identity: dict = Depends(current_user)):
    from app import tron
    with Session(engine) as db:
        rows = db.query(PaymentInvoice).filter_by(user_id=identity["id"]).order_by(PaymentInvoice.id.desc()).limit(50).all()
        return {"items": [{
            "reference": r.reference, "amount": r.amount, "status": r.status, "tx_signature": r.tx_signature,
            "currency": "USDT" if r.mint == tron.USDT_CONTRACT else "USDC",
            "network": "TRON (TRC-20)" if r.mint == tron.USDT_CONTRACT else "Solana",
            "created_at": r.created_at.isoformat() if r.created_at else None
        } for r in rows]}


# ---------- push tokens ----------
@router.post("/me/push/register", tags=["push"])
def push_register(payload: dict = Body(...), identity: dict = Depends(current_user)):
    token = str(payload.get("token") or "")
    if not re.fullmatch(r"Expo(nent)?PushToken\[[A-Za-z0-9_\-]{10,60}\]", token):
        raise HTTPException(400, "A valid Expo push token is required.")
    prefs = payload.get("prefs") or {}
    prefs = {k: bool(v) for k, v in prefs.items() if k in PUSH_CATEGORIES} if isinstance(prefs, dict) else {}
    with Session(engine) as db:
        row = db.query(PushToken).filter_by(token=token).first()
        if row:
            row.user_id, row.platform, row.prefs_json = identity["id"], str(payload.get("platform") or "")[:20], json.dumps(prefs)
        else:
            db.add(PushToken(user_id=identity["id"], token=token, platform=str(payload.get("platform") or "")[:20], prefs_json=json.dumps(prefs)))
        db.commit()
    return {"ok": True}


def forget_tokens(tokens):
    if tokens:
        with Session(engine) as db:
            db.query(PushToken).filter(PushToken.token.in_(list(tokens))).delete(synchronize_session=False)
            db.commit()


def _after_send(result):
    """Drop dead devices and keep receipts to check. Never affects the send itself."""
    try:
        forget_tokens(result.get("invalid_tokens"))
        if result.get("tickets"):
            from app.reminders import PushTicket
            with Session(engine) as db:
                for ticket_id, token in result["tickets"]:
                    db.merge(PushTicket(ticket_id=str(ticket_id), token=token))
                db.commit()
    except Exception:
        pass


def notify_user(user_id, category, title, body, data=None):
    """Send a best-effort category-filtered push after a verified server-side event."""
    if category not in PUSH_CATEGORIES:
        return {"attempted": 0, "accepted": 0, "errors": ["unsupported_category"], "invalid_tokens": []}
    try:
        with Session(engine) as db:
            rows = db.query(PushToken).filter_by(user_id=str(user_id)).all()
            devices = []
            for row in rows:
                try:
                    prefs = json.loads(row.prefs_json or "{}")
                except (TypeError, ValueError):
                    prefs = {}
                devices.append((row.token, prefs))
        from app.push import send
        result = send(devices, category, title, body, data or {})
        _after_send(result)
        return result
    except Exception as exc:
        return {"attempted": 0, "accepted": 0, "errors": [str(exc)[:120]], "invalid_tokens": []}


@router.delete("/me/push/register", tags=["push"])
def push_unregister(token: str = Query(...), identity: dict = Depends(current_user)):
    with Session(engine) as db:
        db.query(PushToken).filter_by(token=token, user_id=identity["id"]).delete()
        db.commit()
    return {"ok": True}


# ---------- assistant preferences ----------
@router.get("/me/assistant/preferences", tags=["assistant"])
def get_prefs(identity: dict = Depends(current_user)):
    with Session(engine) as db:
        row = db.get(AssistantPref, identity["id"])
        return {"preferences": json.loads(row.prefs_json) if row else {}}


@router.put("/me/assistant/preferences", tags=["assistant"])
def put_prefs(payload: dict = Body(...), identity: dict = Depends(current_user)):
    prefs = payload.get("preferences")
    if not isinstance(prefs, dict):
        raise HTTPException(400, "'preferences' must be an object.")
    for k, allowed in PREF_FIELDS.items():
        if k in prefs and prefs[k] not in allowed:
            raise HTTPException(400, f"Invalid value for {k}.")
    if SECRET_WORDS.search(json.dumps(prefs)):
        raise HTTPException(400, "Wallet secrets and credentials cannot be stored in assistant memory.")
    text = json.dumps(prefs)
    if len(text) > 8000:
        raise HTTPException(400, "Preferences are too large.")
    with Session(engine) as db:
        row = db.get(AssistantPref, identity["id"])
        if row:
            row.prefs_json = text
        else:
            db.add(AssistantPref(user_id=identity["id"], prefs_json=text))
        db.commit()
    return {"ok": True, "preferences": prefs}


@router.delete("/me/assistant/preferences", tags=["assistant"])
def delete_prefs(identity: dict = Depends(current_user)):
    with Session(engine) as db:
        db.query(AssistantPref).filter_by(user_id=identity["id"]).delete()
        db.commit()
    return {"ok": True}



# ---------- account portfolio sync ----------
PORTFOLIO_SOLANA_ADDRESS = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
PORTFOLIO_EVM_ADDRESS = re.compile(r"^0x[a-fA-F0-9]{40}$")
PORTFOLIO_CHAINS = {"solana", "ethereum", "bsc"}


def _portfolio_item(row):
    return {
        "chainId": row.chain_id, "tokenAddress": row.token_address,
        "symbol": row.symbol, "name": row.name, "logo": row.logo,
        "amount": row.amount, "priceUsd": row.price_usd,
        "change24h": row.change_24h,
        "updatedAt": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.get("/me/portfolio", tags=["portfolio"])
def get_portfolio(identity: dict = Depends(require_standard_access)):
    with Session(engine) as db:
        rows = db.query(PortfolioHolding).filter_by(user_id=identity["id"]).order_by(PortfolioHolding.chain_id, PortfolioHolding.symbol).limit(200).all()
        items = [_portfolio_item(row) for row in rows]
        total = sum((item["amount"] * item["priceUsd"]) for item in items if item["priceUsd"] is not None)
        priced = sum(1 for item in items if item["priceUsd"] is not None)
        return {"ok": True, "items": items, "count": len(items), "pricedCount": priced,
                "unpricedCount": len(items) - priced, "estimatedValueUsd": round(total, 2),
                "notice": "Account-synced quantities and latest saved price estimates. Refresh market prices before relying on valuations."}


@router.put("/me/portfolio", tags=["portfolio"])
def replace_portfolio(payload: dict = Body(...), identity: dict = Depends(require_standard_access)):
    items = payload.get("items")
    if not isinstance(items, list) or len(items) > 200:
        raise HTTPException(400, "Portfolio items must be an array containing at most 200 holdings.")
    normalized = {}
    for item in items:
        if not isinstance(item, dict):
            raise HTTPException(400, "Every portfolio holding must be an object.")
        chain = str(item.get("chainId") or "").lower()
        address = str(item.get("tokenAddress") or "")
        amount = mp._num(item.get("amount"))
        price = mp._num(item.get("priceUsd")) if item.get("priceUsd") is not None else None
        change = mp._num(item.get("change24h")) if item.get("change24h") is not None else None
        valid_address = PORTFOLIO_SOLANA_ADDRESS.fullmatch(address) if chain == "solana" else PORTFOLIO_EVM_ADDRESS.fullmatch(address)
        if chain not in PORTFOLIO_CHAINS or not valid_address:
            raise HTTPException(400, "Each holding needs a supported Ethereum, Solana or BNB Smart Chain and a valid public token address.")
        if amount is None or amount <= 0 or (price is not None and price < 0):
            raise HTTPException(400, "Holding quantities must be positive and prices must be non-negative finite numbers.")
        key = (chain, address.lower())
        normalized[key] = {
            "chain_id": chain, "token_address": address,
            "symbol": str(item.get("symbol") or "")[:40] or None,
            "name": str(item.get("name") or "")[:120] or None,
            "logo": str(item.get("logo") or "")[:500] or None,
            "amount": amount, "price_usd": price, "change_24h": change,
        }
    with Session(engine) as db:
        db.query(PortfolioHolding).filter_by(user_id=identity["id"]).delete()
        for item in normalized.values():
            db.add(PortfolioHolding(user_id=identity["id"], **item))
        db.commit()
    return {"ok": True, "count": len(normalized), "synced": True}
