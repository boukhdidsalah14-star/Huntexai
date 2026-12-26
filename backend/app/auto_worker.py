"""Unattended execution worker. Run as its own always-on process: `python -m app.auto_worker`.

It decides nothing about safety itself beyond the user's own limits: every order goes through the same
prepare -> sign -> verify -> broadcast -> finalized-confirmation path as a manual trade, so premium
access, risk limits, the emergency stop and the atomic fee are all enforced there.
Entries: the user's saved live LONG setups. Exits: the user's stop-loss / take-profit, and only for
positions opened by the linked wallet.
"""
import logging
import os
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import auto_policy as policy
from app import ext_routes as ext
from app import token_risk
from app import main as m
from app import solana_routes as sol
from app import trading_engine as te
from app import trading_routes as tr
from app import turnkey
from app.launch.scoring import evaluate

log = logging.getLogger("huntx.auto")
SIGNAL_MAX_AGE = timedelta(minutes=20)
STUCK_AFTER = timedelta(minutes=5)
BUY_JOB_MAX_AGE = timedelta(minutes=5)
MAX_RETRY_WAIT = timedelta(minutes=15)


def _now():
    return datetime.now(timezone.utc)


def beat():
    with Session(m.engine) as db:
        row = db.get(tr.WorkerHeartbeat, "auto-trading") or tr.WorkerHeartbeat(name="auto-trading")
        row.seen_at = _now()
        db.add(row)
        db.commit()


def _state_of(user_id):
    """The account's effective state if the operator's switches and wallet binding still hold, else None."""
    with Session(m.engine) as db:
        a, wallet = db.get(tr.TradingAuthorization, user_id), db.get(tr.AutoWallet, user_id)
        if not (a and wallet and tr._auto_permitted(user_id) and wallet.wallet_address == a.session_wallet
                and tr._bound_wallet(user_id) == (wallet.organization_id, wallet.wallet_address)):
            return None
        return tr._effective(a)


def _may(user_id, side):
    return policy.allows(_state_of(user_id), side)


def _active_users():
    """Accounts for which at least protective exits may run."""
    with Session(m.engine) as db:
        ids = [a.user_id for a in db.query(tr.TradingAuthorization).all()]
    return [u for u in ids if _may(u, "SELL")]


def expire_sessions():
    """Expiry ends new entries only. Say so once; protective exits keep running."""
    with Session(m.engine) as db:
        ended = [a for a in db.query(tr.TradingAuthorization).filter(tr.TradingAuthorization.status.in_([policy.ACTIVE, policy.PAUSED])).all()
                 if tr._expired(a)]
        users = [a.user_id for a in ended]
        for a in ended:
            a.status = policy.next_state(a.status, "expire")
        db.commit()
    for user_id in users:
        m._audit(user_id, "AUTO_EXPIRED", {})
        m._notify_failure(user_id, "Automatic buying has expired. Stop-loss and take-profit stay on for open positions.")


def _pair(mint):
    """The deepest pool that prices this token itself. In a pool where it is the quote side, the price is the other token's."""
    pair = m._dex_pair(mint) or {}
    return pair if (pair.get("baseToken") or {}).get("address") == mint else {}


def _price_and_liquidity(mint):
    pair = _pair(mint)
    return float(pair.get("priceUsd") or 0), float((pair.get("liquidity") or {}).get("usd") or 0)


def _safety_block(mint, mode, min_score):
    """Why an automatic buy is refused, or None. Sellability, transfer tax and liquidity history
    have no data source yet, so this cannot rule out a honeypot."""
    pair = _pair(mint)
    facts = ext._facts_for(mint, {"liquidityUsd": (pair.get("liquidity") or {}).get("usd"),
                                  "volume24h": (pair.get("volume") or {}).get("h24"),
                                  "change1h": (pair.get("priceChange") or {}).get("h1"),
                                  "buys24h": ((pair.get("txns") or {}).get("h24") or {}).get("buys"),
                                  "sells24h": ((pair.get("txns") or {}).get("h24") or {}).get("sells")})
    report = evaluate(facts, mode)
    if report["critical"]:
        return report["critical"][0]
    missing = [name for key, name in (("mint_authority_active", "mint authority"), ("freeze_authority_active", "freeze authority"),
                                      ("top10_holder_percent", "holder concentration")) if facts.get(key) is None]
    if missing:
        return "Could not verify " + ", ".join(missing) + "."
    if min_score is not None and report["score"] < min_score:
        return f"Safety score {report['score']:g} is below your minimum of {min_score:g}."
    return None


def _add_job(db, **values):
    db.add(tr.AutoJob(**values))
    try:
        db.commit()
        return True
    except IntegrityError:
        db.rollback()
        return False


def _exit_signalled(db, user_id, mint, opened_at):
    """The user opted in and a fresh sell signal appeared after this position was opened."""
    if not db.get(tr.ExitSignalOptIn, user_id):
        return False
    since = _now() - SIGNAL_MAX_AGE
    if opened_at:
        since = max(since, tr._utc(opened_at))
    return db.query(m.SignalHistory).filter(
        m.SignalHistory.user_id == user_id, m.SignalHistory.setup == "EXIT_SETUP",
        m.SignalHistory.chain_id == "solana", m.SignalHistory.token_address == mint,
        m.SignalHistory.created_at >= since).first() is not None


def enqueue_exits(user_id, opened_before=None):
    with Session(m.engine) as db:
        auth = db.get(tr.TradingAuthorization, user_id)
        rows = (db.query(m.TradeRecord, m.TradeIntent).join(m.TradeIntent, m.TradeIntent.request_id == m.TradeRecord.external_id)
                .filter(m.TradeRecord.user_id == user_id, m.TradeRecord.side == "BUY", m.TradeRecord.status == "OPEN",
                        m.TradeRecord.chain_id == "solana", m.TradeIntent.wallet_address == auth.session_wallet).all())
        # A buy confirmed during this cycle is not eligible for a sale until the next one.
        positions = [(r.id, r.token_address, float(r.entry_price or 0), float(r.quantity or 0),
                      _exit_signalled(db, user_id, r.token_address, r.opened_at)) for r, _ in rows
                     if not opened_before or not r.opened_at or tr._utc(r.opened_at) < opened_before]
        stop, take = auth.stop_loss_pct, auth.take_profit_pct
    for trade_id, mint, entry, quantity, signalled in positions:
        try:
            price, _ = _price_and_liquidity(mint)
        except Exception:
            continue  # No verified price, no order.
        if price <= 0 or entry <= 0 or quantity <= 0 or not (signalled or te.exit_reason(entry, price, stop, take)):
            continue
        key = f"{user_id}:SELL:{trade_id}"
        with Session(m.engine) as db:
            job = db.query(tr.AutoJob).filter_by(job_key=key).first()
            if job:
                # The position is still open. Retry with a growing wait, or sell what a partial fill left;
                # a sale that may be in flight is never repeated.
                wait = min(timedelta(seconds=30 * 2 ** min(job.attempts, 10)), MAX_RETRY_WAIT)
                if job.status in ("DONE", "SKIPPED") or (job.status == "FAILED" and _now() - tr._utc(job.updated_at) >= wait):
                    job.status, job.token_amount, job.updated_at = "QUEUED", quantity, _now()
                    db.commit()
                continue
            _add_job(db, job_key=key, user_id=user_id, side="SELL", mint=mint, token_amount=quantity)


def _route_block(user_id, mint, amount_usd, user_floor):
    """Independent buy and sell quotes plus mint restrictions. Any failure to read blocks the buy."""
    try:
        fee = m._solana_rpc("getAccountInfo", [sol.fee_token_account(), {"encoding": "base64", "commitment": "confirmed"}])
        if not (fee or {}).get("value"):  # without it every stop-loss sale is refused
            return "Selling through HUNTX is not set up, so nothing is bought."
        with Session(m.engine) as db:
            wallet, cap = db.get(tr.AutoWallet, user_id).wallet_address, db.get(tr.TradingAuthorization, user_id).max_slippage_bps
        facts = token_risk.gather(mint, amount_usd, wallet, cap, rpc=m._solana_rpc, build=sol._jupiter_build, sol_price=m._sol_usd_price)
        return token_risk.assess(facts, _pair(mint), user_floor)
    except Exception:
        return "The sell route and token restrictions could not be verified."


def enqueue_entries(user_id):
    if not _may(user_id, "BUY"):
        return
    with Session(m.engine) as db:
        auth = db.get(tr.TradingAuthorization, user_id)
        if m._emergency_stop_active(db, user_id) or not auth.stop_loss_pct:
            return
        signals = [(r.signal_id, r.token_address) for r in
                   db.query(m.SignalHistory).filter(m.SignalHistory.user_id == user_id, m.SignalHistory.setup == "LONG_SETUP",
                                                    m.SignalHistory.chain_id == "solana",
                                                    m.SignalHistory.created_at >= _now() - SIGNAL_MAX_AGE).all()]
        size, daily, slots, floor = auth.max_trade_usd, auth.daily_spend_limit_usd, auth.max_open_positions, auth.min_liquidity_usd
        mode, min_score = auth.mode, auth.min_score
    midnight = _now().replace(hour=0, minute=0, second=0, microsecond=0)
    for signal_id, mint in signals:
        try:
            price, liquidity = _price_and_liquidity(mint)
        except Exception:
            continue
        if price <= 0 or liquidity < floor:
            continue
        try:
            if _safety_block(mint, mode, min_score) or _route_block(user_id, mint, size, floor):
                continue
        except Exception:
            log.warning("Safety check unavailable; no order planned")
            continue
        with Session(m.engine) as db:
            buys = db.query(tr.AutoJob).filter(tr.AutoJob.user_id == user_id, tr.AutoJob.side == "BUY").all()
            spent = sum(float(j.amount_usd or 0) for j in buys if j.status != "FAILED" and tr._utc(j.created_at) >= midnight)
            pending = sum(1 for j in buys if j.status in ("QUEUED", "RUNNING", "SUBMITTED"))
            open_rows = db.query(m.TradeRecord).filter_by(user_id=user_id, side="BUY", status="OPEN").all()
            if spent + size > daily or len(open_rows) + pending >= slots:
                return
            if any(r.token_address == mint for r in open_rows) or any(j.mint == mint and j.status in ("QUEUED", "RUNNING", "SUBMITTED") for j in buys):
                continue
            _add_job(db, job_key=f"{user_id}:BUY:{signal_id}", user_id=user_id, side="BUY", mint=mint, signal_id=signal_id, amount_usd=size)


def _buy_block(user_id, job_id):
    with Session(m.engine) as db:
        job, auth = db.get(tr.AutoJob, job_id), db.get(tr.TradingAuthorization, user_id)
        if _now() - tr._utc(job.created_at) > BUY_JOB_MAX_AGE:
            return "The buy signal is too old."
        midnight = _now().replace(hour=0, minute=0, second=0, microsecond=0)
        others = db.query(tr.AutoJob).filter(tr.AutoJob.user_id == user_id, tr.AutoJob.side == "BUY", tr.AutoJob.id != job_id).all()
        spent = sum(float(j.amount_usd or 0) for j in others if j.status in ("RUNNING", "SUBMITTED", "DONE") and tr._utc(j.created_at) >= midnight)
        held = db.query(m.TradeRecord).filter_by(user_id=user_id, side="BUY", status="OPEN").count()
        in_flight = sum(1 for j in others if j.status in ("RUNNING", "SUBMITTED"))
        if job.amount_usd > auth.max_trade_usd or spent + job.amount_usd > auth.daily_spend_limit_usd or held + in_flight >= auth.max_open_positions:
            return "Your current limits no longer allow this buy."
        mint, mode, min_score, floor, amount = job.mint, auth.mode, auth.min_score, auth.min_liquidity_usd, job.amount_usd
    try:
        price, liquidity = _price_and_liquidity(mint)
        if price <= 0 or liquidity < floor:
            return "Liquidity is below your minimum."
        return _safety_block(mint, mode, min_score) or _route_block(user_id, mint, amount, floor)
    except Exception:
        return "The token could not be re-verified."


def _finish(job_id, status, detail=None, request_id=None):
    with Session(m.engine) as db:
        job = db.get(tr.AutoJob, job_id)
        job.status, job.detail, job.updated_at = status, (detail or "")[:300] or None, _now()
        job.request_id = request_id or job.request_id
        db.commit()


def _exit_recheck(user_id, job_id):
    """(quantity, None, why) if this exit is still wanted right now, else (None, reason, None)."""
    with Session(m.engine) as db:
        job, auth = db.get(tr.AutoJob, job_id), db.get(tr.TradingAuthorization, user_id)
        row = db.get(m.TradeRecord, int(job.job_key.rsplit(":", 1)[1]))
        if not row or row.user_id != user_id or row.status != "OPEN" or row.token_address != job.mint or not row.quantity:
            return None, "The position is no longer open.", None
        intent = db.query(m.TradeIntent).filter_by(user_id=user_id, request_id=row.external_id).first()
        if not intent or intent.wallet_address != auth.session_wallet:
            return None, "The position belongs to another wallet.", None
        mint, entry, quantity = job.mint, float(row.entry_price or 0), float(row.quantity)
        signalled = _exit_signalled(db, user_id, mint, row.opened_at)
        stop, take = auth.stop_loss_pct, auth.take_profit_pct
    try:
        price, _ = _price_and_liquidity(mint)
    except Exception:
        price = 0
    why = te.exit_reason(entry, price, stop, take)
    if not (signalled and price > 0) and not why:
        return None, "The exit price is not currently met or could not be verified.", None
    return quantity, None, why or "EXIT_SIGNAL"


EXIT_NOTICES = {"STOP_LOSS": ("stop_loss", "HUNTX stop-loss sale"),
                "TAKE_PROFIT": ("take_profit", "HUNTX take-profit sale"),
                "EXIT_SIGNAL": ("signals", "HUNTX exit-signal sale")}


def _notify_exit(user_id, why, pending):
    category, title = EXIT_NOTICES[why]
    state = "Sent to Solana; waiting for confirmation." if pending else "Confirmed on Solana."
    ext.notify_user(user_id, category, title, state + " Open HUNTX for the details.", {"event": category})


def run_job(job_id):
    with Session(m.engine) as db:
        # Compare-and-set: only one worker process can take a job.
        claimed = db.query(tr.AutoJob).filter_by(id=job_id, status="QUEUED").update(
            {"status": "RUNNING", "attempts": tr.AutoJob.attempts + 1, "updated_at": _now()}, synchronize_session=False)
        db.commit()
        if claimed != 1:
            return
        job = db.get(tr.AutoJob, job_id)
        user_id, side, mint, attempts = job.user_id, job.side, job.mint, job.attempts
        payload = {"token_mint": mint, "side": side}
        payload.update({"amount_usd": job.amount_usd, "signal_id": job.signal_id} if side == "BUY" else {"token_amount": job.token_amount})
    if not _may(user_id, side):
        return _finish(job_id, "FAILED", "Automation was stopped before the order.")
    if side == "SELL":
        quantity, skip, why = _exit_recheck(user_id, job_id)
        if skip:
            return _finish(job_id, "SKIPPED", skip)
        payload["token_amount"] = quantity
    with Session(m.engine) as db:
        wallet = db.get(tr.AutoWallet, user_id)
        organization, address = wallet.organization_id, wallet.wallet_address
        if side == "SELL" and db.query(m.TradeIntent).filter_by(user_id=user_id, token_mint=mint, side="SELL", status="SUBMITTED").first():
            return _finish(job_id, "FAILED", "An earlier sale of this token is still awaiting finality.")
    blocked = _buy_block(user_id, job_id) if side == "BUY" else None
    if blocked:
        return _finish(job_id, "FAILED", blocked)
    with Session(m.engine) as db:
        cap = db.get(tr.TradingAuthorization, user_id).max_slippage_bps
    payload["max_slippage_bps"] = cap
    identity = {"id": user_id}
    request_id = None
    token = policy.protective_exit.set(side == "SELL")
    try:
        order = sol.create_trading_order({**payload, "wallet_address": address}, identity)
        request_id = order["request_id"]
        _finish(job_id, "RUNNING", request_id=request_id)
        signed = turnkey.sign_solana_transaction(organization, address, order["transaction"])
        if not _may(user_id, side):  # a stop arrived while signing
            sol.cancel_trading_order({"request_id": request_id}, identity)
            return _finish(job_id, "FAILED", "Automation was stopped before broadcast.")
        result = sol.execute_trading_order({"request_id": request_id, "signed_transaction": signed}, identity)
    except Exception as exc:
        detail = str(getattr(exc, "detail", exc))
        with Session(m.engine) as db:
            intent = db.query(m.TradeIntent).filter_by(user_id=user_id, request_id=request_id).first() if request_id else None
            state = intent.status if intent else None
        if state == "SUBMITTED":  # may be on chain: confirmation decides, never resend
            return _finish(job_id, "SUBMITTED", detail)
        if state == "CONFIRMED":  # recorded from a finalized transaction before the error
            return _finish(job_id, "DONE")
        if state == "ORDERED":
            sol._set_status(user_id, request_id, "ORDERED", "CANCELLED")
        _finish(job_id, "FAILED", detail)
        m._audit(user_id, "AUTO_ORDER_FAILED", {"job": job_id, "side": side, "error": detail[:200]})
        if attempts in (1, 3) or attempts % 12 == 0:  # do not send one alert per retry
            m._notify_failure(user_id, f"Automatic {side.lower()} was not completed. Open HUNTX to review.")
        return
    finally:
        policy.protective_exit.reset(token)
    pending = bool((result.get("record") or {}).get("pending"))
    _finish(job_id, "SUBMITTED" if pending else "DONE")
    if side == "SELL":
        _notify_exit(user_id, why, pending)
    m._audit(user_id, "AUTO_ORDER_SENT", {"job": job_id, "side": side, "request_id": request_id, "finalized": not pending})


def settle():
    """Resolve submitted jobs from finalized chain results, and release jobs a crash left running."""
    with Session(m.engine) as db:
        open_jobs = [(j.id, j.user_id, j.request_id, j.status, tr._utc(j.updated_at)) for j in
                     db.query(tr.AutoJob).filter(tr.AutoJob.status.in_(["RUNNING", "SUBMITTED"])).all()]
    for user_id in {j[1] for j in open_jobs}:
        sol.reconcile_submitted(user_id, limit=20)
    for job_id, user_id, request_id, status, updated in open_jobs:
        if status == "RUNNING" and _now() - updated < STUCK_AFTER:
            continue
        with Session(m.engine) as db:
            intent = db.query(m.TradeIntent).filter_by(user_id=user_id, request_id=request_id).first() if request_id else None
            state = intent.status if intent else None
        if state == "CONFIRMED":
            _finish(job_id, "DONE")
        elif state == "SUBMITTED":
            _finish(job_id, "SUBMITTED")
        else:
            if state == "ORDERED":  # a slow or restarted worker must not broadcast it later
                sol._set_status(user_id, request_id, "ORDERED", "CANCELLED")
            _finish(job_id, "FAILED", "The order did not reach the chain.")


def run_once():
    cycle_start = _now()
    beat()
    settle()
    expire_sessions()
    for user_id in _active_users():
        try:
            enqueue_exits(user_id, cycle_start)
            enqueue_entries(user_id)
        except Exception:
            log.exception("Could not plan orders for one account")
    with Session(m.engine) as db:
        queued = [j.id for j in db.query(tr.AutoJob).filter_by(status="QUEUED").order_by(tr.AutoJob.side.desc(), tr.AutoJob.id).all()]
    for job_id in queued:
        beat()
        try:
            run_job(job_id)
        except Exception:
            log.exception("Job %s stopped unexpectedly", job_id)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    interval = max(10, int(os.getenv("AUTO_WORKER_INTERVAL_SEC", "30")))
    log.info("HUNTX auto worker started (interval %ss, trading switch %s)", interval,
             "ON" if os.getenv("AUTO_TRADING_ENABLED", "").lower() == "true" else "OFF")
    while True:
        try:
            run_once()
        except Exception:
            log.exception("Worker cycle failed")
        time.sleep(interval)


if __name__ == "__main__":
    main()
