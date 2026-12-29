"""Subscription by USDT on TRON. Premium is switched on only after the chain confirms the transfer."""
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import DateTime, String
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, mapped_column

from app import main as m
from app import ext_routes as ext
from app import tron

router = APIRouter(tags=["billing"])
WINDOW = timedelta(hours=24)


class TronAmountClaim(m.Base):
    """Reserves one exact amount for one open invoice, so two buyers can never be confused."""
    __tablename__ = "tron_amount_claims"
    amount = mapped_column(String, primary_key=True)
    reference = mapped_column(String, nullable=False)
    expires_at = mapped_column(DateTime(timezone=True), nullable=False)


m.Base.metadata.create_all(m.engine)


def _utc(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


def _config():
    cfg = tron.config()
    if not cfg:
        raise HTTPException(503, "Payments are not open yet: the plan price has not been set.")
    return cfg


def _view(invoice):
    return {"reference": invoice.reference, "pay_to": invoice.wallet, "amount": invoice.amount, "days": invoice.days,
            "currency": "USDT", "network": "TRON (TRC-20)", "token_contract": tron.USDT_CONTRACT,
            "expires_at": (_utc(invoice.created_at) + WINDOW).isoformat(),
            "instructions": f"Send exactly {invoice.amount} USDT on the TRC-20 network. The address must receive this exact "
                            "amount, so add any exchange withdrawal fee on top. Then paste the transaction hash."}


@router.get("/billing/tron/plan")
def plan(identity: dict = Depends(m.current_user)):
    cfg = tron.config()
    if not cfg:
        return {"configured": False, "message": "Payments are not open yet."}
    return {"configured": True, "price": str(cfg["price"]), "days": cfg["days"], "currency": "USDT",
            "network": "TRON (TRC-20)", "pay_to": cfg["wallet"]}


@router.post("/billing/tron/invoice")
def invoice(identity: dict = Depends(m.current_user)):
    cfg = _config()
    now = datetime.now(timezone.utc)
    with Session(m.engine) as db:
        db.query(TronAmountClaim).filter(TronAmountClaim.expires_at < now).delete(synchronize_session=False)
        db.commit()
        for row in db.query(ext.PaymentInvoice).filter_by(user_id=identity["id"], status="PENDING",
                                                           mint=tron.USDT_CONTRACT).all():
            if _utc(row.created_at) + WINDOW > now and row.wallet == cfg["wallet"]:
                return _view(row)
        for _ in range(40):
            amount = str((cfg["price"] + Decimal(secrets.randbelow(999) + 1) / 10000).quantize(Decimal("0.0001")))
            reference = "tron-" + secrets.token_hex(16)
            row = ext.PaymentInvoice(user_id=identity["id"], reference=reference, amount=amount, mint=tron.USDT_CONTRACT,
                                     wallet=cfg["wallet"], days=cfg["days"], created_at=now)
            db.add_all([TronAmountClaim(amount=amount, reference=reference, expires_at=now + WINDOW), row])
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                continue
            view = _view(row)
            m._audit(identity["id"], "INVOICE_CREATED", {"reference": reference, "amount": amount})
            return view
    raise HTTPException(503, "Too many open invoices. Try again shortly.")


@router.post("/billing/tron/submit")
def submit(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    reference = str(payload.get("reference") or "")
    txid = str(payload.get("tx_hash") or "").strip().lower().removeprefix("0x")
    if not tron.TXID.fullmatch(txid):
        raise HTTPException(400, "A TRON transaction hash is 64 letters and numbers.")
    with Session(m.engine) as db:
        row = db.query(ext.PaymentInvoice).filter_by(reference=reference, user_id=identity["id"],
                                                     mint=tron.USDT_CONTRACT).with_for_update().first()
        if not row:
            raise HTTPException(404, "Invoice not found for this account.")
        if row.status in ("PAID", "REFUNDED"):
            return {"ok": True, "status": row.status, "already_processed": True}
        if db.query(ext.PaymentInvoice).filter_by(tx_signature=txid).first():
            raise HTTPException(409, "That transaction has already been used.")
        try:
            info = tron.fetch_transaction(txid)
        except Exception:
            raise HTTPException(502, "Could not reach the TRON network. Your payment is safe; try again shortly.")
        start = _utc(row.created_at)
        ok, code, message = tron.verify(info, txid, row.wallet, row.amount,
                                        int(start.timestamp() * 1000) - 60_000,
                                        int((start + WINDOW).timestamp() * 1000))
        if not ok:
            m._audit(identity["id"], "PAYMENT_NOT_ACCEPTED", {"reference": reference, "tx": txid, "code": code})
            return {"ok": False, "status": code, "message": message}
        user = db.query(m.User).filter_by(id=identity["id"]).with_for_update().first()
        now = datetime.now(timezone.utc)
        until = _utc(user.paid_until)
        user.paid_until = (until if until and until > now else now) + timedelta(days=row.days)
        row.status, row.tx_signature, row.paid_at = "PAID", txid, now
        paid_until = user.paid_until.isoformat()
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "That transaction has already been used.")
    m._audit(identity["id"], "PAYMENT_VERIFIED", {"reference": reference, "tx": txid})
    ext.notify_user(identity["id"], "system", "HUNTX Premium active", "Your USDT payment was verified.",
                    {"event": "subscription_activated"})
    return {"ok": True, "status": "PAID", "paid_until": paid_until}
