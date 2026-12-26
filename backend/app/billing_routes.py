"""Subscription lifecycle: status, cancellation, refunds and the payment webhook.

Payments are one-off USDC transfers, so nothing is ever charged automatically: renewing means paying a
new invoice, and cancelling stops renewal prompts. The server holds no key, so a refund is sent by the
owner from their own wallet and marked REFUNDED only after that transfer is verified on-chain.
"""
import hmac
import os
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Body, Depends, Header, HTTPException
from sqlalchemy import DateTime, String
from sqlalchemy.orm import Session, mapped_column

from app import ext_routes as ext
from app import main as m
from app import payments

router = APIRouter(tags=["billing"])
SIGNATURE = re.compile(r"[1-9A-HJ-NP-Za-km-z]{64,90}")


class SubscriptionState(m.Base):
    __tablename__ = "subscription_states"
    user_id = mapped_column(String, primary_key=True)
    cancelled_at = mapped_column(DateTime(timezone=True), nullable=True)


class RefundRequest(m.Base):
    __tablename__ = "refund_requests"
    reference = mapped_column(String, primary_key=True)
    user_id = mapped_column(String, index=True, nullable=False)
    status = mapped_column(String, nullable=False, default="REQUESTED")  # REQUESTED REFUNDED REJECTED
    reason = mapped_column(String, nullable=True)
    refund_signature = mapped_column(String, unique=True, nullable=True)
    created_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    resolved_at = mapped_column(DateTime(timezone=True), nullable=True)


def _utc(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


def _owner(identity):
    owners = {x.strip() for x in os.getenv("HUNTX_OWNER_USER_IDS", "").split(",") if x.strip()}
    if identity["id"] not in owners:
        raise HTTPException(403, "Owner access only.")


@router.get("/billing/subscription")
def subscription(identity: dict = Depends(m.current_user)):
    with Session(m.engine) as db:
        user = db.get(m.User, identity["id"])
        state = db.get(SubscriptionState, identity["id"])
        now = datetime.now(timezone.utc)
        until = _utc(user.paid_until)
        active = bool(until and until > now)
        days_left = round((until - now).total_seconds() / 86400, 2) if active else 0
        cancelled = bool(state and state.cancelled_at)
        return {"active": active, "paid_until": until.isoformat() if until else None, "days_left": days_left,
                "cancelled": cancelled, "auto_renew": False, "renewal_due": active and not cancelled and days_left <= 3}


@router.post("/billing/cancel")
def cancel(identity: dict = Depends(m.current_user)):
    with Session(m.engine) as db:
        state = db.get(SubscriptionState, identity["id"]) or SubscriptionState(user_id=identity["id"])
        state.cancelled_at = datetime.now(timezone.utc)
        db.add(state)
        db.query(ext.PaymentInvoice).filter_by(user_id=identity["id"], status="PENDING") \
            .update({"status": "CANCELLED"}, synchronize_session=False)
        db.commit()
    m._audit(identity["id"], "SUBSCRIPTION_CANCELLED")
    return {"ok": True, "message": "Cancelled. Nothing will be charged; access stays until the paid period ends."}


@router.post("/billing/refund/request")
def refund_request(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    reference = str(payload.get("reference") or "")
    with Session(m.engine) as db:
        invoice = db.query(ext.PaymentInvoice).filter_by(reference=reference, user_id=identity["id"]).first()
        if not invoice or invoice.status != "PAID":
            raise HTTPException(409, "Only your own paid invoices can be refunded.")
        row = db.get(RefundRequest, reference)
        if not row:
            row = RefundRequest(reference=reference, user_id=identity["id"], reason=str(payload.get("reason") or "")[:300] or None)
            db.add(row)
            db.commit()
        status = row.status
    m._audit(identity["id"], "REFUND_REQUESTED", {"reference": reference})
    return {"ok": True, "status": status, "message": "Refund requests are reviewed by the owner. No money has moved yet."}


@router.get("/admin/refunds")
def refunds(identity: dict = Depends(m.current_user)):
    _owner(identity)
    with Session(m.engine) as db:
        rows = db.query(RefundRequest, ext.PaymentInvoice).join(ext.PaymentInvoice, ext.PaymentInvoice.reference == RefundRequest.reference) \
            .order_by(RefundRequest.created_at.desc()).limit(100).all()
        return {"items": [{"reference": r.reference, "status": r.status, "reason": r.reason, "amount": i.amount, "mint": i.mint,
                           "send_to": payments.payer_of(db, r.reference), "refund_signature": r.refund_signature} for r, i in rows]}


@router.post("/admin/refunds/reject")
def reject_refund(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    _owner(identity)
    with Session(m.engine) as db:
        row = db.get(RefundRequest, str(payload.get("reference") or ""))
        if not row or row.status != "REQUESTED":
            raise HTTPException(409, "No open refund request for that reference.")
        row.status, row.resolved_at = "REJECTED", datetime.now(timezone.utc)
        db.commit()
    return {"ok": True, "status": "REJECTED"}


@router.post("/admin/refunds/complete")
def complete_refund(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    _owner(identity)
    reference, signature = str(payload.get("reference") or ""), str(payload.get("tx_signature") or "")
    if not SIGNATURE.fullmatch(signature):
        raise HTTPException(400, "Provide the signature of the refund transfer you sent.")
    with Session(m.engine) as db:
        row = db.query(RefundRequest).filter_by(reference=reference).with_for_update().first()
        invoice = db.query(ext.PaymentInvoice).filter_by(reference=reference).with_for_update().first()
        if not row or not invoice or row.status != "REQUESTED" or invoice.status != "PAID":
            raise HTTPException(409, "No open refund request for that reference.")
        if (db.query(RefundRequest).filter_by(refund_signature=signature).first()
                or db.query(ext.PaymentInvoice).filter_by(tx_signature=signature).first()):
            raise HTTPException(409, "That transaction was already used.")
        payer = payments.payer_of(db, reference)
        if not payer:
            raise HTTPException(409, "The paying wallet is unknown for this invoice; handle this refund manually.")
        try:
            tx = m._solana_rpc("getTransaction", [signature, {"encoding": "jsonParsed", "commitment": "finalized",
                                                             "maxSupportedTransactionVersion": 0}])
        except Exception as exc:
            raise HTTPException(502, "Could not query the Solana network: " + str(exc)[:120])
        if not tx or (tx.get("meta") or {}).get("err") is not None:
            raise HTTPException(409, "The refund transaction is not finalized and successful.")
        if int(tx.get("blockTime") or 0) < int(_utc(invoice.paid_at).timestamp()) - 120:
            raise HTTPException(409, "That transfer is older than the payment being refunded.")
        amount = Decimal(invoice.amount)
        if (payments.owner_delta(tx, payer, invoice.mint) < amount
                or payments.owner_delta(tx, invoice.wallet, invoice.mint) > -amount):
            raise HTTPException(409, "That transaction does not return the full amount from the merchant wallet to the payer.")
        user = db.query(m.User).filter_by(id=invoice.user_id).with_for_update().first()
        now = datetime.now(timezone.utc)
        if user.paid_until:
            user.paid_until = max(now, _utc(user.paid_until) - timedelta(days=invoice.days))
        invoice.status = "REFUNDED"
        row.status, row.refund_signature, row.resolved_at = "REFUNDED", signature, now
        db.commit()
        owner_of_invoice = invoice.user_id
    m._audit(owner_of_invoice, "REFUND_VERIFIED", {"reference": reference, "signature": signature})
    return {"ok": True, "status": "REFUNDED"}


@router.post("/billing/webhook")
def payment_webhook(payload: list = Body(...), authorization: str | None = Header(default=None)):
    """For a Solana webhook provider (e.g. Helius). The body is only a hint: every payment is re-read
    from our own RPC at finalized commitment before anything is activated."""
    secret = os.getenv("PAYMENT_WEBHOOK_SECRET", "")
    if len(secret) < 16:
        raise HTTPException(503, "The payment webhook is not configured.")
    if not hmac.compare_digest((authorization or "").encode(), secret.encode()):
        raise HTTPException(401, "Invalid webhook credential.")
    signatures = []
    for item in payload[:50]:
        if not isinstance(item, dict):
            continue
        value = item.get("signature") or next(iter((item.get("transaction") or {}).get("signatures") or []), "")
        if SIGNATURE.fullmatch(str(value)):
            signatures.append(str(value))
    activated, pending = 0, False
    for signature in signatures:
        try:
            tx = m._solana_rpc("getTransaction", [signature, {"encoding": "jsonParsed", "commitment": "finalized",
                                                             "maxSupportedTransactionVersion": 0}])
        except Exception:
            tx = None
        if not tx:
            pending = True
            continue
        keys = [k.get("pubkey") if isinstance(k, dict) else k
                for k in ((tx.get("transaction") or {}).get("message") or {}).get("accountKeys", [])]
        with Session(m.engine) as db:
            for invoice in db.query(ext.PaymentInvoice).filter(ext.PaymentInvoice.reference.in_(keys),
                                                               ext.PaymentInvoice.status.in_(("PENDING", "CANCELLED"))).with_for_update().all():
                if ext.settle_invoice(db, invoice, signature, tx):
                    activated += 1
    if pending:  # Ask the provider to retry once the transaction is finalized.
        raise HTTPException(503, "Not finalized yet; retry.")
    return {"ok": True, "activated": activated}
