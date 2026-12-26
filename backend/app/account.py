"""Account and data deletion.

Personal data is deleted. Payment, fee and refund records are kept for accounting and to stop a
payment being reused, with the user id replaced by a random label. A hashed marker keeps the
original trial start date, so deleting an account cannot be used to get a new free trial.
"""
import hashlib
import json
import logging
import os
import secrets
from datetime import datetime, timezone
from urllib.parse import quote
from urllib.request import Request, urlopen

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Session, mapped_column

import app.main as m
import app.ai_chat as chat
import app.alerts as alerts
import app.billing_routes as billing
import app.evm_routes as evm
import app.ext_routes as ext
import app.reminders as reminders
import app.signing_routes as signing
import app.solana_routes as sol
import app.trading_routes as tr

router = APIRouter(tags=["account"])

# Every table with a user_id column must appear in one of these two lists (enforced by a test).
DELETE = (
    m.RiskPolicy, m.ChainRiskSetting, m.TradeIntent, m.SignalHistory, m.TrialSignalDelivery,
    m.TrialSignalPreference, m.TradeRecord, m.WatchlistItem, m.TradeSignalLink, m.EmergencyStop,
    m.AuditLog, alerts.AlertSetting, alerts.PositionTarget, alerts.WatchedWallet, chat.ChatMessage, chat.ChatSession,
    chat.AiUsage, billing.SubscriptionState, reminders.LifecycleNotice, ext.PushToken,
    ext.AssistantPref, ext.PortfolioHolding, signing.EvmSigningSession, tr.PaperPosition,
    tr.TradingAuthorization, tr.AutoWallet, tr.AutoJob, tr.SpiderWallet, tr.ExitSignalOptIn,
)
ANONYMIZE = (m.TradeFeeLedger, ext.PaymentInvoice, billing.RefundRequest)


def delete_user_data(db, user_id):
    """Remove one user's data inside the caller's transaction."""
    requests = [r[0] for r in db.query(m.TradeIntent.request_id).filter_by(user_id=user_id)]
    trades = [r[0] for r in db.query(m.TradeRecord.id).filter_by(user_id=user_id)]
    tokens = [r[0] for r in db.query(ext.PushToken.token).filter_by(user_id=user_id)]
    references = [r[0] for r in db.query(ext.PaymentInvoice.reference).filter_by(user_id=user_id)]
    # Child rows that have no user_id of their own.
    for model, column, keys in (
        (sol.SolanaOrderPlan, sol.SolanaOrderPlan.request_id, requests),
        (evm.EvmOrderPlan, evm.EvmOrderPlan.request_id, requests),
        (alerts.PositionAlert, alerts.PositionAlert.trade_id, trades),
        (alerts.LiquidityWatch, alerts.LiquidityWatch.trade_id, trades),
        (reminders.PushTicket, reminders.PushTicket.token, tokens),
        (ext.PaymentPayer, ext.PaymentPayer.reference, references),
    ):
        if keys:
            db.query(model).filter(column.in_(keys)).delete(synchronize_session=False)
    label = "deleted-" + secrets.token_hex(12)
    db.query(billing.RefundRequest).filter_by(user_id=user_id).update({"reason": None}, synchronize_session=False)
    for model in ANONYMIZE:
        db.query(model).filter_by(user_id=user_id).update({"user_id": label}, synchronize_session=False)
    for model in DELETE:
        db.query(model).filter_by(user_id=user_id).delete(synchronize_session=False)


def remove_sign_in(user_id):
    """Delete the Neon Auth record. Returns False when not configured or when Neon refuses."""
    key, project, branch = (os.getenv(n, "").strip() for n in ("NEON_API_KEY", "NEON_PROJECT_ID", "NEON_BRANCH_ID"))
    if not (key and project and branch):
        return False
    url = (f"https://console.neon.tech/api/v2/projects/{quote(project, safe='')}/branches/"
           f"{quote(branch, safe='')}/auth/users/{quote(user_id, safe='')}")
    request = Request(url, method="DELETE", headers={"Authorization": "Bearer " + key, "Accept": "application/json"})
    try:
        with urlopen(request, timeout=20) as response:
            return 200 <= response.status < 300
    except Exception:
        logging.getLogger("huntx").warning("Neon Auth user removal failed")
        return False


@router.post("/me/account/delete")
def delete_account(payload: dict = Body(default={}), identity: dict = Depends(m.current_user)):
    if payload.get("confirm") != "DELETE":
        raise HTTPException(422, "Type DELETE to confirm account deletion.")
    uid = identity["id"]
    # Record anything that already finished on-chain before judging what is still pending.
    for reconcile in (sol.reconcile_submitted, evm.reconcile_evm):
        try:
            reconcile(uid)
        except Exception:
            logging.getLogger("huntx").warning("Reconcile before account deletion failed")
    with Session(m.engine) as db:
        authorization = db.query(tr.TradingAuthorization).filter_by(user_id=uid).with_for_update().first()
        if (db.query(m.TradeIntent).filter_by(user_id=uid, status="SUBMITTED").first()
                or db.query(tr.AutoJob).filter(tr.AutoJob.user_id == uid,
                                               tr.AutoJob.status.in_(["RUNNING", "SUBMITTED"])).first()):
            raise HTTPException(409, "A trade is still being confirmed. Try again in a few minutes.")
        if db.query(billing.RefundRequest).filter_by(user_id=uid, status="REQUESTED").first():
            raise HTTPException(409, "A refund is still open. Delete the account after it is resolved.")
        if authorization and authorization.session_wallet:
            held = tr._open_positions(db, uid, authorization.session_wallet)
            if held and payload.get("accept_unprotected_positions") is not True:
                raise HTTPException(409, f"{held} open position(s) would lose stop-loss protection. Confirm to delete anyway.")
        user = db.get(m.User, uid)
        marker = db.get(m.DeletedAccount, m.account_key(uid))
        if not marker:
            marker = m.DeletedAccount(uid_hash=m.account_key(uid))
            db.add(marker)
        marker.trial_started_at = user.trial_started_at
        marker.trial_disabled = user.trial_disabled
        marker.deleted_at = datetime.now(timezone.utc)
        delete_user_data(db, uid)
        db.delete(user)
        db.commit()
    return {"ok": True, "data_deleted": True, "sign_in_removed": remove_sign_in(uid)}
