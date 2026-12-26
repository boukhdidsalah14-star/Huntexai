"""Paper trading and trading-authorisation routes. Import app.main first (see ext_routes)."""
import math
import os
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Session, mapped_column

from app import auto_policy as policy
from app import trading_engine as te
from app import turnkey
from app.launch.scoring import evaluate
from app import main as m
from app.main import Base, EmergencyStop, _audit, current_user, engine
from app import ext_routes as ext
from app.market import providers as mp

router = APIRouter(tags=["trading"])
ADDR = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")


class PaperPosition(Base):
    __tablename__ = "paper_positions"
    id = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id = mapped_column(String, index=True, nullable=False)
    mint = mapped_column(String, nullable=False)
    symbol = mapped_column(String, nullable=True)
    status = mapped_column(String, nullable=False, default="OPEN")
    mode = mapped_column(String, nullable=True)
    entry_price = mapped_column(Float, nullable=False)
    quantity = mapped_column(Float, nullable=False)
    cost_usd = mapped_column(Float, nullable=False)
    entry_fee_usd = mapped_column(Float, nullable=False)
    stop_loss_pct = mapped_column(Float, nullable=True)
    take_profit_pct = mapped_column(Float, nullable=True)
    exit_price = mapped_column(Float, nullable=True)
    exit_reason = mapped_column(String, nullable=True)
    pnl_usd = mapped_column(Float, nullable=True)
    score = mapped_column(Float, nullable=True)
    opened_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    closed_at = mapped_column(DateTime(timezone=True), nullable=True)


class TradingAuthorization(Base):
    """Public-key-only record of a user's delegated trading session. Never stores private keys or seed phrases."""
    __tablename__ = "trading_authorizations"
    user_id = mapped_column(String, primary_key=True)
    status = mapped_column(String, nullable=False, default="INACTIVE")  # states: app/auto_policy.py
    session_wallet = mapped_column(String, nullable=True)
    mode = mapped_column(String, nullable=False, default="CONFIRMED_OPPORTUNITY")
    max_trade_usd = mapped_column(Float, nullable=True)
    daily_spend_limit_usd = mapped_column(Float, nullable=True)
    max_open_positions = mapped_column(Integer, nullable=True)
    max_slippage_bps = mapped_column(Integer, nullable=True)
    min_liquidity_usd = mapped_column(Float, nullable=True)
    min_score = mapped_column(Float, nullable=True)
    stop_loss_pct = mapped_column(Float, nullable=True)
    take_profit_pct = mapped_column(Float, nullable=True)
    expires_at = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class ExitSignalOptIn(Base):
    """Present when the user wants the worker to sell a held token on a fresh EXIT_SETUP."""
    __tablename__ = "exit_signal_opt_ins"
    user_id = mapped_column(String, primary_key=True)


class SpiderWallet(Base):
    """A Turnkey wallet created for one account. Public identifiers only.
    status: PENDING (being created) -> CREATED (HUNTX is still a root user) -> READY (limited by policy)."""
    __tablename__ = "spider_wallets"
    user_id = mapped_column(String, primary_key=True)
    status = mapped_column(String, nullable=False, default="PENDING")
    organization_id = mapped_column(String)
    wallet_address = mapped_column(String, unique=True)
    owner_user_id = mapped_column(String)
    delegate_user_id = mapped_column(String)
    policy_id = mapped_column(String)
    updated_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AutoWallet(Base):
    """Which provider-managed wallet the worker may ask to sign for. Public identifiers only."""
    __tablename__ = "auto_wallets"
    user_id = mapped_column(String, primary_key=True)
    organization_id = mapped_column(String, nullable=False)
    wallet_address = mapped_column(String, nullable=False, unique=True)
    updated_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AutoJob(Base):
    """One row per intended automatic order. The unique key is what prevents a duplicate trade."""
    __tablename__ = "auto_jobs"
    id = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_key = mapped_column(String, unique=True, nullable=False)
    user_id = mapped_column(String, index=True, nullable=False)
    side = mapped_column(String, nullable=False)
    mint = mapped_column(String, nullable=False)
    signal_id = mapped_column(String, nullable=True)
    amount_usd = mapped_column(Float, nullable=True)
    token_amount = mapped_column(Float, nullable=True)
    status = mapped_column(String, nullable=False, default="QUEUED")  # QUEUED RUNNING SUBMITTED DONE FAILED
    request_id = mapped_column(String, nullable=True)
    detail = mapped_column(String, nullable=True)
    attempts = mapped_column(Integer, nullable=False, default=0)
    created_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class WorkerHeartbeat(Base):
    __tablename__ = "worker_heartbeats"
    name = mapped_column(String, primary_key=True)
    seen_at = mapped_column(DateTime(timezone=True), nullable=False)


Base.metadata.create_all(engine)

CFG_FIELDS = {"max_trade_usd": float, "daily_spend_limit_usd": float, "max_open_positions": int, "max_slippage_bps": int,
              "min_liquidity_usd": float, "min_score": float, "stop_loss_pct": float, "take_profit_pct": float}


HEARTBEAT_MAX_AGE = timedelta(minutes=3)


def _bound_wallet(user_id):
    """(organization_id, wallet_address) that belongs to this account, or None.
    Ownership comes only from a finished Spider Wallet the server created for this account, or from the
    operator's AUTO_TRADING_WALLETS = "userId=organizationId=solanaAddress,...". Never from the client:
    the server's signing user could otherwise be pointed at another customer's wallet."""
    with Session(engine) as db:
        own = db.get(SpiderWallet, user_id)
        if own:
            return (own.organization_id, own.wallet_address) if own.status == "READY" else None
    rows = [x.strip().split("=") for x in os.getenv("AUTO_TRADING_WALLETS", "").split(",") if x.strip()]
    rows = [tuple(p.strip() for p in row) for row in rows if len(row) == 3]
    mine = [row for row in rows if row[0] == user_id]
    # One Turnkey sub-organisation and one wallet per account.
    if len(mine) != 1 or sum(row[2] == mine[0][2] for row in rows) != 1 or sum(row[1] == mine[0][1] for row in rows) != 1:
        return None
    return mine[0][1], mine[0][2]


def _auto_permitted(user_id):
    """Operator switch, signer credentials and an operator-assigned wallet. All three, or nothing."""
    return bool(_bound_wallet(user_id) and os.getenv("AUTO_TRADING_ENABLED", "").strip().lower() == "true" and turnkey.configured())


def _worker_alive():
    with Session(engine) as db:
        beat = db.get(WorkerHeartbeat, "auto-trading")
        return bool(beat and datetime.now(timezone.utc) - _utc(beat.seen_at) < HEARTBEAT_MAX_AGE)


def _auto_enabled(user_id=None):
    # Fail closed: an environment flag alone never enables unattended trading.
    return bool(user_id and _auto_permitted(user_id) and _worker_alive())


def _expired(auth):
    return not auth.expires_at or _utc(auth.expires_at) <= datetime.now(timezone.utc)


def _effective(auth):
    return policy.effective(auth.status, _expired(auth)) if auth else policy.INACTIVE


def _open_positions(db, user_id, wallet):
    """Open positions bought by this automatic wallet."""
    if not wallet:
        return 0
    return (db.query(m.TradeRecord).join(m.TradeIntent, m.TradeIntent.request_id == m.TradeRecord.external_id)
            .filter(m.TradeRecord.user_id == user_id, m.TradeRecord.side == "BUY", m.TradeRecord.status == "OPEN",
                    m.TradeIntent.wallet_address == wallet).count())


def _cfg(auth):
    return {k: getattr(auth, k) for k in CFG_FIELDS} | {"mode": auth.mode}


def _utc(d):
    return d.replace(tzinfo=timezone.utc) if d is not None and d.tzinfo is None else d


# ---------- paper trading ----------
def _pair(mint):
    r = mp.resolve(ext._cache, "pair:" + mint, [("dexscreener", lambda: [x for x in ext._dex.search(mint) if x["tokenAddress"] == mint][:1])])
    if not r.data:
        raise HTTPException(404, "No market data available for this token from any provider.")
    return r.data[0], r


@router.post("/paper/open")
def paper_open(payload: dict = Body(...), identity: dict = Depends(current_user)):
    ext._require_standard(identity["id"])
    mint = str(payload.get("mint") or "")
    if not ADDR.fullmatch(mint):
        raise HTTPException(400, "Enter a valid Solana token mint.")
    try:
        amount = float(payload.get("amount_usd"))
    except (TypeError, ValueError):
        raise HTTPException(400, "Enter a valid USD amount.")
    mode = str(payload.get("mode") or "CONFIRMED_OPPORTUNITY")
    if mode not in ("EARLY_LAUNCH", "CONFIRMED_OPPORTUNITY"):
        raise HTTPException(400, "Invalid mode.")
    pair, result = _pair(mint)
    if not pair.get("priceUsd"):
        raise HTTPException(409, "Provider returned no price for this token.")
    report = evaluate(ext._facts_for(mint, pair), mode)
    uid = identity["id"]
    with Session(engine) as db:
        auth = db.get(TradingAuthorization, uid)
        cfg = _cfg(auth) if auth and auth.max_trade_usd is not None else None
        if not cfg:
            raise HTTPException(409, "Set your own trading limits first (max trade, daily limit, max positions). HUNTX does not assume any.")
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        rows = db.query(PaperPosition).filter(PaperPosition.user_id == uid).all()
        spent = sum(r.cost_usd for r in rows if _utc(r.opened_at) >= today)
        open_rows = [r for r in rows if r.status == "OPEN"]
        stopped = db.get(EmergencyStop, uid)
        ok, reasons = te.pre_trade_check(cfg, amount_usd=amount, report=report, liquidity_usd=pair.get("liquidityUsd"), spent_today_usd=spent,
                                         open_positions=len(open_rows), duplicate_open=any(r.mint == mint for r in open_rows),
                                         paused=auth.status == "PAUSED", emergency_stop=bool(stopped and stopped.active), mode=mode)
        if not ok:
            raise HTTPException(409, {"message": "Paper trade blocked by safety and risk checks.", "reasons": reasons, "report": report})
        fill = te.simulate_fill("BUY", pair["priceUsd"], usd=amount, slippage_bps=cfg["max_slippage_bps"] or 100)
        pos = PaperPosition(user_id=uid, mint=mint, symbol=pair.get("symbol"), mode=mode, entry_price=fill["exec_price"], quantity=fill["quantity"],
                            cost_usd=amount, entry_fee_usd=fill["fee_usd"], stop_loss_pct=cfg["stop_loss_pct"], take_profit_pct=cfg["take_profit_pct"], score=report["score"])
        db.add(pos)
        db.commit()
        pid = pos.id
    _audit(uid, "PAPER_OPEN", {"position": pid, "mint": mint, "amount_usd": amount})
    return {"label": te.LABEL_SIMULATED, "position_id": pid, "fill": fill, "data_state": result.state, "data_source": result.source}


def _close(db, pos, price, reason):
    fill = te.simulate_fill("SELL", price, quantity=pos.quantity, slippage_bps=100)
    pos.exit_price, pos.exit_reason, pos.status = fill["exec_price"], reason, "CLOSED"
    pos.pnl_usd = round(fill["notional_usd"] - pos.cost_usd, 6)
    pos.closed_at = datetime.now(timezone.utc)
    return fill


@router.post("/paper/close")
def paper_close(payload: dict = Body(...), identity: dict = Depends(current_user)):
    ext._require_standard(identity["id"])
    with Session(engine) as db:
        pos = db.query(PaperPosition).filter_by(id=payload.get("position_id"), user_id=identity["id"]).with_for_update().first()
        if not pos:
            raise HTTPException(404, "Paper position not found.")
        if pos.status != "OPEN":
            raise HTTPException(409, "Position is already closed.")
        pair, result = _pair(pos.mint)
        fill = _close(db, pos, pair["priceUsd"], "MANUAL")
        db.commit()
        out = {"label": te.LABEL_SIMULATED, "pnl_usd": pos.pnl_usd, "fill": fill, "data_state": result.state}
    _audit(identity["id"], "PAPER_CLOSE", {"position": pos.id, "pnl_usd": pos.pnl_usd})
    return out


@router.get("/paper/positions")
def paper_positions(identity: dict = Depends(current_user)):
    ext._require_standard(identity["id"])
    with Session(engine) as db:
        rows = db.query(PaperPosition).filter_by(user_id=identity["id"]).order_by(PaperPosition.id.desc()).limit(200).all()
        items = [{"id": r.id, "label": te.LABEL_SIMULATED, "symbol": r.symbol, "mint": r.mint, "status": r.status, "mode": r.mode, "entry_price": r.entry_price,
                  "quantity": r.quantity, "cost_usd": r.cost_usd, "exit_price": r.exit_price, "exit_reason": r.exit_reason, "pnl_usd": r.pnl_usd,
                  "score": r.score, "opened_at": r.opened_at.isoformat() if r.opened_at else None} for r in rows]
        closed = [{"pnl_usd": r.pnl_usd} for r in rows if r.status == "CLOSED" and r.pnl_usd is not None]
        return {"items": items, "summary": te.summarize(closed)}


@router.post("/paper/check-exits")
def paper_check_exits(identity: dict = Depends(current_user)):
    """Applies each open position's own stop-loss/take-profit using current real prices."""
    ext._require_standard(identity["id"])
    closed = []
    with Session(engine) as db:
        for pos in db.query(PaperPosition).filter_by(user_id=identity["id"], status="OPEN").with_for_update().all():
            try:
                pair, _ = _pair(pos.mint)
            except HTTPException:
                continue
            why = te.exit_reason(pos.entry_price, float(pair["priceUsd"] or 0), pos.stop_loss_pct, pos.take_profit_pct)
            if why:
                _close(db, pos, pair["priceUsd"], why)
                closed.append({"id": pos.id, "reason": why, "pnl_usd": pos.pnl_usd})
        db.commit()
    return {"label": te.LABEL_SIMULATED, "closed": closed}


# ---------- authorisation (public key + limits only) ----------
@router.get("/me/auto-trading")
def auto_get(identity: dict = Depends(current_user)):
    with Session(engine) as db:
        a = db.get(TradingAuthorization, identity["id"])
        wallet = db.get(AutoWallet, identity["id"])
        jobs = db.query(AutoJob).filter_by(user_id=identity["id"]).order_by(AutoJob.id.desc()).limit(20).all()
        enabled = _auto_enabled(identity["id"])
        status = _effective(a)
        positions = _open_positions(db, identity["id"], a.session_wallet if a else None)
        return {"entries_active": enabled and policy.allows(status, "BUY"), "exits_active": enabled and policy.allows(status, "SELL"),
                "open_positions": positions,
                "engine_enabled": enabled, "status": status, "session_wallet": a.session_wallet if a else None,
                "linked_wallet": wallet.wallet_address if wallet else None,
                "expires_at": _utc(a.expires_at).isoformat() if a and a.expires_at else None,
                "jobs": [{"id": j.id, "side": j.side, "mint": j.mint, "status": j.status, "detail": j.detail} for j in jobs],
                "config": _cfg(a) if a else None,
                "sell_on_exit_signal": bool(db.get(ExitSignalOptIn, identity["id"])),
                "notice": "Automatic trading is available for this account. Token checks cannot rule out every scam, and you can lose money."
                          if enabled else "Automated real-money execution is not available for this account right now. Paper trading is available."}


@router.put("/me/auto-trading/config")
def auto_config(payload: dict = Body(...), identity: dict = Depends(current_user)):
    updates = {}
    for k, cast in CFG_FIELDS.items():
        if k in payload and payload[k] is not None:
            try:
                v = cast(payload[k])
            except (TypeError, ValueError, OverflowError):
                raise HTTPException(400, f"Invalid {k}.")
            if not math.isfinite(v) or v <= 0 or v > 1_000_000_000_000:
                raise HTTPException(400, f"{k} must be a positive finite number.")
            updates[k] = v
    for k in ("take_profit_pct", "min_score"):
        if k in payload and payload[k] is None:
            updates[k] = None
    mode = payload.get("mode")
    if mode is not None and mode not in ("EARLY_LAUNCH", "CONFIRMED_OPPORTUNITY"):
        raise HTTPException(400, "Invalid mode.")
    exit_signal = payload.get("sell_on_exit_signal")
    if exit_signal is not None and not isinstance(exit_signal, bool):
        raise HTTPException(400, "sell_on_exit_signal must be true or false.")
    with Session(engine) as db:
        if exit_signal is not None:
            row = db.get(ExitSignalOptIn, identity["id"])
            if exit_signal and not row:
                db.add(ExitSignalOptIn(user_id=identity["id"]))
            elif not exit_signal and row:
                db.delete(row)
            updates_log = {"sell_on_exit_signal": exit_signal}
            _audit(identity["id"], "AUTO_EXIT_SIGNAL_SETTING", updates_log)
        a = db.get(TradingAuthorization, identity["id"])
        if not a:
            a = TradingAuthorization(user_id=identity["id"])
            db.add(a)
        for k, v in updates.items():
            setattr(a, k, v)
        if mode:
            a.mode = mode
        db.commit()
    _audit(identity["id"], "AUTO_CONFIG_UPDATED", updates)
    return {"ok": True}


@router.put("/me/auto-trading/wallet")
def auto_link_wallet(payload: dict = Body(...), identity: dict = Depends(current_user)):
    """Allowlisted accounts only. The wallet and its signing policy are created in the Turnkey dashboard."""
    ext._require_premium(identity["id"])
    if not _auto_permitted(identity["id"]):
        raise HTTPException(503, "Delegated signing is not enabled for this account.")
    organization = str(payload.get("organization_id") or "").strip()
    wallet = str(payload.get("wallet_address") or "").strip()
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", organization) or not ADDR.fullmatch(wallet):
        raise HTTPException(400, "Provide the Turnkey organization ID and the public Solana address. Never send a private key.")
    if _bound_wallet(identity["id"]) != (organization, wallet):
        raise HTTPException(403, "This wallet is not the one assigned to your account.")
    with Session(engine) as db:
        if db.query(AutoWallet).filter(AutoWallet.wallet_address == wallet, AutoWallet.user_id != identity["id"]).first():
            raise HTTPException(409, "This wallet is linked to another account.")
        a = db.get(TradingAuthorization, identity["id"])
        changed = bool(a and a.session_wallet and a.session_wallet != wallet)
        if changed and _open_positions(db, identity["id"], a.session_wallet):
            raise HTTPException(409, "Close the open positions of the current wallet before linking another one.")
        row = db.get(AutoWallet, identity["id"]) or AutoWallet(user_id=identity["id"])
        row.organization_id, row.wallet_address, row.updated_at = organization, wallet, datetime.now(timezone.utc)
        db.add(row)
        if changed:
            a.status, a.session_wallet = policy.INACTIVE, None  # a new wallet needs a new activation
        db.commit()
    _audit(identity["id"], "AUTO_WALLET_LINKED", {"wallet": wallet})
    return {"ok": True, "linked_wallet": wallet}


@router.post("/me/auto-trading/activate")
def auto_activate(payload: dict = Body(...), identity: dict = Depends(current_user)):
    ext._require_premium(identity["id"])
    if not _auto_enabled(identity["id"]):
        raise HTTPException(503, "Automated real-money trading is disabled on this deployment until its signing and execution flow has passed safe testing.")
    wallet = str(payload.get("session_wallet") or "")
    if not ADDR.fullmatch(wallet):
        raise HTTPException(400, "Provide the public address of your dedicated trading wallet. Never send a private key or seed phrase.")
    if payload.get("acknowledge_risk") is not True:
        raise HTTPException(400, "You must explicitly acknowledge the risks to activate.")
    with Session(engine) as db:
        linked = db.get(AutoWallet, identity["id"])
        if not linked or linked.wallet_address != wallet:
            raise HTTPException(409, "Link this wallet for delegated signing before activating it.")
        a = db.get(TradingAuthorization, identity["id"])
        if not a or any(getattr(a, k) is None for k in ("max_trade_usd", "daily_spend_limit_usd", "max_open_positions", "max_slippage_bps", "min_liquidity_usd", "stop_loss_pct")):
            raise HTTPException(409, "Set every risk limit yourself before activating.")
        a.status, a.session_wallet = "ACTIVE", wallet
        a.expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        db.commit()
    _audit(identity["id"], "AUTO_ACTIVATED", {"session_wallet": wallet})
    return {"ok": True, "status": "ACTIVE", "expires_in_days": 7}


def _transition(uid, event, audit, confirm_unprotected=None):
    with Session(engine) as db:
        a = db.query(TradingAuthorization).filter_by(user_id=uid).with_for_update().first()
        state = _effective(a)
        new = policy.next_state(state, event) if a else None
        if not new:
            raise HTTPException(409, f"Cannot {event.replace('_', ' ')} from the current state.")
        if event == "resume" and new == policy.ACTIVE and _expired(a):
            raise HTTPException(409, "The authorisation expired. Activate again.")
        if event == "revoke":
            held = _open_positions(db, uid, a.session_wallet)
            if held and confirm_unprotected is not True:
                raise HTTPException(409, f"{held} open position(s) would lose stop-loss protection. Confirm to revoke anyway, or stop new buys instead.")
            a.session_wallet = None
            linked = db.get(AutoWallet, uid)
            if linked:
                db.delete(linked)
            db.query(AutoJob).filter_by(user_id=uid, status="QUEUED").update({"status": "FAILED", "detail": "Access revoked."})
        a.status = new
        db.commit()
    _audit(uid, audit, {"from": state, "to": new})
    return {"ok": True, "status": new}


@router.post("/me/auto-trading/pause")
def auto_pause(identity: dict = Depends(current_user)):
    """Stop new entries. Protective exits keep running."""
    return _transition(identity["id"], "stop_entries", "AUTO_PAUSED")


@router.post("/me/auto-trading/resume")
def auto_resume(identity: dict = Depends(current_user)):
    return _transition(identity["id"], "resume", "AUTO_RESUMED")


@router.post("/me/auto-trading/halt")
def auto_halt(identity: dict = Depends(current_user)):
    """Emergency shutdown: nothing further is signed, including stop-loss sales."""
    return _transition(identity["id"], "halt", "AUTO_HALTED")


@router.post("/me/auto-trading/revoke")
def auto_revoke(payload: dict = Body(default={}), identity: dict = Depends(current_user)):
    confirm = payload.get("confirm_unprotected") if isinstance(payload, dict) else None
    return _transition(identity["id"], "revoke", "AUTO_REVOKED", confirm)
