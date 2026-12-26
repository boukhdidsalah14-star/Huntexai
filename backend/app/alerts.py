"""Price alerts for confirmed open positions. Notifies only; it never trades.

Each position uses its own stop-loss / take-profit if set, else the account alert levels, else the
auto-trading config. An optional P/L step sends one update per step level reached.
To alert while the app is closed, a scheduler calls POST /internal/alerts/run with the X-Cron-Secret header.
"""
import hmac
import math
import os

from fastapi import APIRouter, Body, Depends, Header, HTTPException
from sqlalchemy import Float, Integer, String
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, mapped_column

from app import main as m
from app import trading_engine as te
from app import trading_routes as tr
from app.ext_routes import notify_user

router = APIRouter(tags=["alerts"])


class PositionAlert(m.Base):
    __tablename__ = "position_alerts"
    trade_id = mapped_column(Integer, primary_key=True)
    kind = mapped_column(String, primary_key=True)


class AlertSetting(m.Base):
    __tablename__ = "alert_settings"
    user_id = mapped_column(String, primary_key=True)
    stop_loss_pct = mapped_column(Float, nullable=True)
    take_profit_pct = mapped_column(Float, nullable=True)
    pnl_step_pct = mapped_column(Float, nullable=True)


class PositionTarget(m.Base):
    __tablename__ = "position_targets"
    trade_id = mapped_column(Integer, primary_key=True)
    user_id = mapped_column(String, index=True, nullable=False)
    stop_loss_pct = mapped_column(Float, nullable=True)
    take_profit_pct = mapped_column(Float, nullable=True)


m.Base.metadata.create_all(m.engine)


def _price(chain, token):
    pairs = m._json_request(f"https://api.dexscreener.com/tokens/v1/{chain}/{token}", timeout=10)
    own = [p for p in (pairs if isinstance(pairs, list) else [])
           if str((p.get("baseToken") or {}).get("address", "")).lower() == token.lower()]
    best = max(own, key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0), default=None)
    value = float((best or {}).get("priceUsd") or 0)
    return value if math.isfinite(value) else 0.0


def _levels(db, user_id):
    own = db.get(AlertSetting, user_id)
    auto = db.get(tr.TradingAuthorization, user_id)
    pick = lambda name: getattr(own, name, None) or getattr(auto, name, None)
    return pick("stop_loss_pct"), pick("take_profit_pct"), getattr(own, "pnl_step_pct", None)


def _once(trade_id, kind):
    with Session(m.engine) as db:
        db.add(PositionAlert(trade_id=trade_id, kind=kind))
        try:
            db.commit()
        except IntegrityError:
            return False
    return True


def check_user(user_id):
    with Session(m.engine) as db:
        stop, take, step = _levels(db, user_id)
        targets = {t.trade_id: (t.stop_loss_pct, t.take_profit_pct)
                   for t in db.query(PositionTarget).filter_by(user_id=user_id).all()}
        if not (stop or take or step or targets):
            return []
        positions = [(r.id, r.symbol, r.chain_id, r.token_address, r.entry_price) for r in
                     db.query(m.TradeRecord).filter_by(user_id=user_id, side="BUY", status="OPEN").limit(100).all()]
    triggered = []

    def send(trade_id, symbol, category, kind, title, change):
        notify_user(user_id, category, title,
                    f"{symbol}: {change:+.1f}% from entry. Nothing was sold; open HUNTX to decide.",
                    {"event": category, "trade_id": trade_id})
        triggered.append({"trade_id": trade_id, "symbol": symbol, "kind": kind, "change_percent": round(change, 2)})

    for trade_id, symbol, chain, token, entry in positions:
        own_stop, own_take = targets.get(trade_id, (None, None))
        entry = float(entry or 0)
        if entry <= 0 or not (own_stop or stop or own_take or take or step):
            continue
        try:
            price = _price(chain, token)
        except Exception:
            continue  # No verified price, no alert.
        if price <= 0:
            continue
        change = (price / entry - 1) * 100
        kind = te.exit_reason(entry, price, own_stop or stop, own_take or take)
        if kind and _once(trade_id, kind):
            send(trade_id, symbol, kind.lower(), kind, "HUNTX " + kind.replace("_", "-").lower() + " level reached", change)
        level = int(abs(change) // step) if step else 0
        if level >= 1:
            name = f"PNL_{'UP' if change > 0 else 'DOWN'}_{level}@{step:g}"
            if _once(trade_id, name):
                send(trade_id, symbol, "portfolio_pnl", "PNL_UPDATE", "HUNTX position update", change)
    return triggered


def _percent(payload, name, ceiling):
    value = payload.get(name)
    if value is None or str(value).strip() == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise HTTPException(400, f"Invalid {name}.")
    if isinstance(value, bool) or not math.isfinite(number) or number < 0.1 or number > ceiling:
        raise HTTPException(400, f"{name} must be between 0.1 and {ceiling}.")
    return number


def _setting_payload(db, user_id):
    stop, take, step = _levels(db, user_id)
    return {"stop_loss_pct": stop, "take_profit_pct": take, "pnl_step_pct": step}


@router.get("/me/alerts/settings")
def get_alert_settings(identity: dict = Depends(m.current_user)):
    with Session(m.engine) as db:
        return {"ok": True, **_setting_payload(db, identity["id"])}


@router.put("/me/alerts/settings")
def put_alert_settings(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    values = {"stop_loss_pct": _percent(payload, "stop_loss_pct", 100),
              "take_profit_pct": _percent(payload, "take_profit_pct", 100000),
              "pnl_step_pct": _percent(payload, "pnl_step_pct", 1000)}
    with Session(m.engine) as db:
        m._premium_user(db, identity["id"])
        row = db.get(AlertSetting, identity["id"])
        if not row:
            row = AlertSetting(user_id=identity["id"])
            db.add(row)
        for name, value in values.items():
            setattr(row, name, value)
        # New levels may fire again on positions that already alerted.
        ids = [r[0] for r in db.query(m.TradeRecord.id).filter_by(user_id=identity["id"], status="OPEN").all()]
        if ids:
            db.query(PositionAlert).filter(PositionAlert.trade_id.in_(ids),
                                           PositionAlert.kind.in_(["STOP_LOSS", "TAKE_PROFIT"])).delete()
        db.commit()
        return {"ok": True, **_setting_payload(db, identity["id"])}


@router.put("/me/alerts/positions/{trade_id}")
def put_position_target(trade_id: int, payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    stop = _percent(payload, "stop_loss_pct", 100)
    take = _percent(payload, "take_profit_pct", 100000)
    with Session(m.engine) as db:
        m._premium_user(db, identity["id"])
        trade = db.get(m.TradeRecord, trade_id)
        if not trade or trade.user_id != identity["id"] or trade.side != "BUY" or trade.status != "OPEN":
            raise HTTPException(404, "Open position not found.")
        row = db.get(PositionTarget, trade_id)
        if stop is None and take is None:
            if row:
                db.delete(row)
        else:
            if not row:
                row = PositionTarget(trade_id=trade_id, user_id=identity["id"])
                db.add(row)
            row.stop_loss_pct, row.take_profit_pct = stop, take
        db.query(PositionAlert).filter(PositionAlert.trade_id == trade_id,
                                       PositionAlert.kind.in_(["STOP_LOSS", "TAKE_PROFIT"])).delete()
        db.commit()
    return {"ok": True, "trade_id": trade_id, "stop_loss_pct": stop, "take_profit_pct": take}


@router.post("/me/alerts/check")
def check_mine(identity: dict = Depends(m.current_user)):
    with Session(m.engine) as db:
        m._premium_user(db, identity["id"])
    return {"ok": True, "triggered": check_user(identity["id"])}


@router.post("/internal/alerts/run")
def run_all(x_cron_secret: str | None = Header(default=None)):
    secret = os.getenv("CRON_SECRET", "")
    if len(secret) < 16:
        raise HTTPException(503, "Scheduled alerts are not configured.")
    if not hmac.compare_digest((x_cron_secret or "").encode(), secret.encode()):
        raise HTTPException(401, "Invalid scheduler credential.")
    with Session(m.engine) as db:
        users = [row[0] for row in db.query(m.TradeRecord.user_id).filter_by(side="BUY", status="OPEN").distinct().all()]
    alerts = sum(len(check_user(u)) for u in users)
    from app import reminders
    extra = {}
    for name, task in (("lifecycle_notices", reminders.send_lifecycle_notices), ("push_receipts", reminders.check_receipts)):
        try:
            extra[name] = task()
        except Exception:
            extra[name] = "failed"
    return {"ok": True, "users": len(users), "alerts": alerts, **extra}
