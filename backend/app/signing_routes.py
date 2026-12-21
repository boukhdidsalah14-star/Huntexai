"""ETH / BNB signing handoff: the app creates a short-lived session, the user opens the signing page
inside their own wallet's browser, and the wallet signs and sends. The server never holds a key.

The session code can only prepare and report the one trade it was created for; it cannot move funds.
"""
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import DateTime, String
from sqlalchemy.orm import Session, mapped_column

from app import evm_routes as evm
from app import main as m

router = APIRouter(tags=["evm-signing"])
STATIC = Path(__file__).parent / "static"
SESSION_MINUTES = 10
CSP = ("default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; "
       "base-uri 'none'; frame-ancestors 'none'")


class EvmSigningSession(m.Base):
    __tablename__ = "evm_signing_sessions"
    code_hash = mapped_column(String, primary_key=True)
    user_id = mapped_column(String, index=True, nullable=False)
    chain = mapped_column(String, nullable=False)
    token_address = mapped_column(String, nullable=False)
    side = mapped_column(String, nullable=False)
    amount = mapped_column(String, nullable=False)
    symbol = mapped_column(String, nullable=True)
    signal_id = mapped_column(String, nullable=True)
    wallet_address = mapped_column(String, nullable=True)
    request_id = mapped_column(String, nullable=True)
    tx_hash = mapped_column(String, nullable=True)
    expires_at = mapped_column(DateTime(timezone=True), nullable=False)


def _hash(code):
    return hashlib.sha256(code.encode()).hexdigest()


@router.post("/me/trading/evm/session")
def create_session(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    with Session(m.engine) as db:
        m._premium_user(db, identity["id"])
    chain = str(payload.get("chain") or "")
    evm._require_chain(chain)
    token = str(payload.get("token_address") or "").lower()
    side = str(payload.get("side") or "BUY").upper()
    if not evm.ADDRESS.fullmatch(token) or token == evm.NATIVE:
        raise HTTPException(400, "Enter a valid token contract address.")
    if side not in ("BUY", "SELL"):
        raise HTTPException(400, "Side must be BUY or SELL.")
    try:
        amount = Decimal(str(payload.get("amount")))
        if not amount.is_finite() or amount <= 0 or amount > Decimal(10) ** 30:
            raise InvalidOperation
    except (InvalidOperation, TypeError, ValueError):
        raise HTTPException(400, "Enter a positive amount (native coin to buy, token quantity to sell).")
    signal_id = str(payload.get("signal_id") or "") or None
    code = secrets.token_urlsafe(32)
    with Session(m.engine) as db:
        if signal_id:
            m._verify_signal(db, identity["id"], signal_id, chain, token)
        db.add(EvmSigningSession(code_hash=_hash(code), user_id=identity["id"], chain=chain, token_address=token, side=side,
                                 amount=format(amount, "f"), symbol=str(payload.get("symbol") or "")[:32] or None,
                                 signal_id=signal_id,
                                 expires_at=datetime.now(timezone.utc) + timedelta(minutes=SESSION_MINUTES)))
        db.commit()
    # The code travels in the URL fragment, which browsers do not send to servers or logs.
    return {"ok": True, "code": code, "path": "/evm-sign#" + code, "expires_in_seconds": SESSION_MINUTES * 60}


def _session(db, payload, allow_expired=False):
    code = str(payload.get("code") or "")
    row = db.get(EvmSigningSession, _hash(code)) if 20 <= len(code) <= 100 else None
    if not row:
        raise HTTPException(404, "This signing link is not valid. Create a new one in the HUNTX app.")
    expires = row.expires_at.replace(tzinfo=timezone.utc) if row.expires_at.tzinfo is None else row.expires_at
    if not allow_expired and expires < datetime.now(timezone.utc):
        raise HTTPException(410, "This signing link expired. Create a new one in the HUNTX app.")
    return row


@router.post("/evm-sign/session")
def session_details(payload: dict = Body(...)):
    with Session(m.engine) as db:
        row = _session(db, payload, allow_expired=True)
        cfg = evm.CHAINS[row.chain]
        return {"ok": True, "chain": row.chain, "chain_id": cfg["chain_id"], "asset": cfg["asset"], "side": row.side,
                "amount": row.amount, "token_address": row.token_address, "symbol": row.symbol,
                "fee_recipient": cfg["fee_recipient"].lower(), "fee_rate_percent": 1.0, "tx_hash": row.tx_hash}


@router.post("/evm-sign/order")
def session_order(payload: dict = Body(...)):
    wallet = str(payload.get("wallet_address") or "").lower()
    if not evm.ADDRESS.fullmatch(wallet):
        raise HTTPException(400, "Connect a wallet first.")
    with Session(m.engine) as db:
        row = _session(db, payload)
        if row.tx_hash:
            raise HTTPException(409, "A transaction was already sent with this link.")
        if row.wallet_address and row.wallet_address != wallet:
            raise HTTPException(409, "This link is already bound to a different wallet.")
        row.wallet_address = wallet
        previous, user_id = row.request_id, row.user_id
        order = {"chain": row.chain, "wallet_address": wallet, "token_address": row.token_address, "side": row.side,
                 "symbol": row.symbol, "signal_id": row.signal_id,
                 ("native_amount" if row.side == "BUY" else "token_amount"): row.amount}
        db.commit()
    if previous:  # A re-quote replaces the unsent order so it does not hold a position slot.
        with Session(m.engine) as db:
            db.query(m.TradeIntent).filter_by(user_id=user_id, request_id=previous, status="ORDERED") \
                .update({"status": "CANCELLED"}, synchronize_session=False)
            db.commit()
    out = evm.create_evm_order(order, {"id": user_id})
    if out.get("request_id"):
        with Session(m.engine) as db:
            _session(db, payload).request_id = out["request_id"]
            db.commit()
    return out


@router.post("/evm-sign/submit")
def session_submit(payload: dict = Body(...)):
    tx_hash = str(payload.get("tx_hash") or "").lower()
    with Session(m.engine) as db:
        row = _session(db, payload, allow_expired=True)
        if not row.request_id:
            raise HTTPException(409, "No order was prepared with this link.")
        user_id, request_id = row.user_id, row.request_id
    out = evm.submit_evm_hash({"request_id": request_id, "tx_hash": tx_hash}, {"id": user_id})
    with Session(m.engine) as db:
        _session(db, payload, allow_expired=True).tx_hash = tx_hash
        db.commit()
    return out


def _asset(name, media_type):
    return Response((STATIC / name).read_text(encoding="utf-8"), media_type=media_type,
                    headers={"Content-Security-Policy": CSP, "Referrer-Policy": "no-referrer",
                             "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})


@router.get("/evm-sign")
def signing_page():
    return _asset("evm_sign.html", "text/html; charset=utf-8")


@router.get("/evm-sign.js")
def signing_script():
    return _asset("evm_sign.js", "application/javascript; charset=utf-8")
