"""Stop-loss / take-profit alerts for confirmed open positions. Notifies only; it never trades.

Thresholds are the user's own stop_loss_pct / take_profit_pct. To alert while the app is closed, a free
scheduler calls POST /internal/alerts/run with the X-Cron-Secret header.
"""
import hmac
import os

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import Integer, String
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, mapped_column

from app import main as m
from app import trading_engine as te
from app import trading_routes as tr
from app.ext_routes import notify_user
from app.market import providers as mp

router = APIRouter(tags=["alerts"])
_dex = mp.DexScreenerProvider()


class PositionAlert(m.Base):
    __tablename__ = "position_alerts"
    trade_id = mapped_column(Integer, primary_key=True)
    kind = mapped_column(String, primary_key=True)


def _price(chain, token):
    pairs = m._json_request(f"https://api.dexscreener.com/tokens/v1/{chain}/{token}", timeout=10)
    own = [p for p in (pairs if isinstance(pairs, list) else [])
           if str((p.get("baseToken") or {}).get("address", "")).lower() == token.lower()]
    best = max(own, key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0), default=None)
    return float((best or {}).get("priceUsd") or 0)


def check_user(user_id):
    with Session(m.engine) as db:
        limits = db.get(tr.TradingAuthorization, user_id)
        if not limits or not (limits.stop_loss_pct or limits.take_profit_pct):
            return []
        stop, take = limits.stop_loss_pct, limits.take_profit_pct
        positions = [(r.id, r.symbol, r.chain_id, r.token_address, r.entry_price) for r in
                     db.query(m.TradeRecord).filter_by(user_id=user_id, side="BUY", status="OPEN").limit(100).all()]
    triggered = []
    for trade_id, symbol, chain, token, entry in positions:
        try:
            price = _price(chain, token)
        except Exception:
            continue  # No verified price, no alert.
        kind = te.exit_reason(float(entry or 0), price, stop, take)
        if not kind:
            continue
        with Session(m.engine) as db:
            db.add(PositionAlert(trade_id=trade_id, kind=kind))
            try:
                db.commit()
            except IntegrityError:
                continue  # Already alerted once.
        change = (price / entry - 1) * 100
        notify_user(user_id, kind.lower(), "HUNTX " + kind.replace("_", "-").lower() + " level reached",
                    f"{symbol}: {change:+.1f}% from entry. Nothing was sold; open HUNTX to decide.",
                    {"event": kind.lower(), "trade_id": trade_id})
        triggered.append({"trade_id": trade_id, "symbol": symbol, "kind": kind, "change_percent": round(change, 2)})
    return triggered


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
        users = [row[0] for row in db.query(m.TradeRecord.user_id).filter_by(side="BUY", status="OPEN").distinct().limit(200).all()]
    return {"ok": True, "users": len(users), "alerts": sum(len(check_user(u)) for u in users)}
