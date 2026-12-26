from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import FastAPI, HTTPException, Header, Depends, Body, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from app.crawler import router as crawler_router
from app.wallet import router as wallet_router
from app.money import format_usd, parse_usd
from app.fees import (
    FEE_BPS, FEE_PERCENT, SUPPORTED_CHAINS, FeeError, FeeNotConfigured, FeeVerificationError,
    all_chain_fee_configs, build_unsigned_solana_transfer_v0, calculate_fee_amount, calculate_fee_usd,
    fee_preview, get_chain_fee_config, normalize_chain, require_chain_fee_config,
    sol_tx_fee_lamports, solana_fee_tx_received_lamports, verify_evm_fee_transfer,
)
from app import evm as evm_engine
from app.evm import (
    EvmAuthorizationError, EvmExecutionError, EvmNotConfigured, EvmPending, EvmQuoteError, EvmVerificationError,
)
from pathlib import Path
from sqlalchemy import create_engine, String, DateTime, Boolean, Integer, Float, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session
import os
import jwt
from jwt import PyJWKClient
import math
from decimal import Decimal, InvalidOperation, ROUND_DOWN
from urllib.request import Request, urlopen
from urllib.parse import urlencode
import json, re, time, hmac, hashlib, base64, uuid, secrets
from fastapi import Request

DATABASE_URL=os.getenv("DATABASE_URL","sqlite:///./huntx.db")
if DATABASE_URL.startswith("postgres://"): DATABASE_URL=DATABASE_URL.replace("postgres://","postgresql://",1)
engine=create_engine(DATABASE_URL,connect_args={"check_same_thread":False} if DATABASE_URL.startswith("sqlite") else {})
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__="users"
    id=mapped_column(String,primary_key=True)
    email=mapped_column(String,unique=True,index=True)
    trial_started_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    paid_until=mapped_column(DateTime(timezone=True),nullable=True)
    trial_disabled=mapped_column(Boolean,default=False)
class RiskPolicy(Base):
    __tablename__="risk_policies"
    user_id=mapped_column(String,primary_key=True)
    max_trade_usd=mapped_column(Float,nullable=False,default=200.0)
    max_open_positions=mapped_column(Integer,nullable=False,default=3)
    daily_loss_limit_usd=mapped_column(Float,nullable=False,default=10.0)
    daily_profit_target_usd=mapped_column(Float,nullable=False,default=20.0)
    updated_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class TradeIntent(Base):
    __tablename__="trade_intents"
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    request_id=mapped_column(String,unique=True,nullable=False)
    wallet_address=mapped_column(String,nullable=False)
    token_mint=mapped_column(String,nullable=False)
    side=mapped_column(String,nullable=False)
    amount_usd=mapped_column(Float,nullable=False,default=0)
    amount_atomic=mapped_column(String,nullable=False)
    token_decimals=mapped_column(Integer,nullable=False)
    sol_price_usd=mapped_column(Float,nullable=False)
    symbol=mapped_column(String,nullable=True)
    name=mapped_column(String,nullable=True)
    logo=mapped_column(String,nullable=True)
    pool_address=mapped_column(String,nullable=True)
    status=mapped_column(String,nullable=False,default="ORDERED")
    expires_at=mapped_column(DateTime(timezone=True),nullable=False)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class SignalHistory(Base):
    __tablename__="signal_history"
    __table_args__=(UniqueConstraint("user_id","signal_id",name="uq_signal_history_user_signal"),)
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    signal_id=mapped_column(String,nullable=False)
    symbol=mapped_column(String,nullable=False)
    chain_id=mapped_column(String,nullable=True)
    token_address=mapped_column(String,nullable=True)
    pool_address=mapped_column(String,nullable=True)
    setup=mapped_column(String,nullable=False)
    timeframe=mapped_column(String,nullable=False)
    strategy=mapped_column(String,nullable=True)
    reference_price=mapped_column(Float,nullable=True)
    current_price=mapped_column(Float,nullable=True)
    return_percent=mapped_column(Float,nullable=True)
    outcome_status=mapped_column(String,nullable=True)
    logo=mapped_column(String,nullable=True)
    detected_at=mapped_column(DateTime(timezone=True),nullable=True)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class TrialSignalDelivery(Base):
    __tablename__="trial_signal_deliveries"
    __table_args__=(UniqueConstraint("user_id","local_date","slot",name="uq_trial_signal_user_date_slot"),)
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    local_date=mapped_column(String,nullable=False)
    slot=mapped_column(String,nullable=False)
    timezone_name=mapped_column(String,nullable=False)
    signal_json=mapped_column(String,nullable=False)
    push_sent=mapped_column(Boolean,nullable=False,default=False)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class TradeRecord(Base):
    __tablename__="trade_records"
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    external_id=mapped_column(String,unique=True,nullable=True)
    symbol=mapped_column(String,nullable=False)
    name=mapped_column(String,nullable=True)
    logo=mapped_column(String,nullable=True)
    chain_id=mapped_column(String,nullable=True)
    token_address=mapped_column(String,nullable=True)
    pool_address=mapped_column(String,nullable=True)
    side=mapped_column(String,nullable=False,default="BUY")
    status=mapped_column(String,nullable=False,default="OPEN")
    entry_price=mapped_column(Float,nullable=True)
    exit_price=mapped_column(Float,nullable=True)
    quantity=mapped_column(Float,nullable=True)
    pnl_usd=mapped_column(Float,nullable=True)
    tx_signature=mapped_column(String,nullable=True)
    opened_at=mapped_column(DateTime(timezone=True),nullable=True)
    closed_at=mapped_column(DateTime(timezone=True),nullable=True)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class BillingSubscription(Base):
    __tablename__="billing_subscriptions"
    id=mapped_column(String,primary_key=True)  # Stripe subscription ID
    user_id=mapped_column(String,index=True,nullable=False)
    customer_id=mapped_column(String,index=True,nullable=True)
    status=mapped_column(String,nullable=False,default="pending")
    current_period_end=mapped_column(DateTime(timezone=True),nullable=True)
    cancel_at_period_end=mapped_column(Boolean,nullable=False,default=False)
    updated_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class BillingWebhookEvent(Base):
    __tablename__="billing_webhook_events"
    id=mapped_column(String,primary_key=True)  # Stripe event ID; idempotency key
    event_type=mapped_column(String,nullable=False)
    received_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class PlatformFee(Base):
    __tablename__="platform_fees"
    __table_args__=(
        UniqueConstraint("chain","trade_tx_id","side",name="uq_platform_fee_trade_tx_side"),
        UniqueConstraint("chain","fee_tx_id",name="uq_platform_fee_chain_fee_tx"),
    )
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    trade_id=mapped_column(String,index=True,nullable=False)
    trade_tx_id=mapped_column(String,nullable=False)
    fee_tx_id=mapped_column(String,nullable=True)
    chain=mapped_column(String,nullable=False)
    side=mapped_column(String,nullable=False)
    source=mapped_column(String,nullable=False,default="MANUAL_PHANTOM")
    amount_usd=mapped_column(Float,nullable=True)
    fee_amount=mapped_column(String,nullable=False)
    fee_usd=mapped_column(Float,nullable=True)
    currency=mapped_column(String,nullable=False)
    token_contract=mapped_column(String,nullable=True)
    receiving_wallet=mapped_column(String,nullable=False)
    decimals=mapped_column(Integer,nullable=False,default=9)
    status=mapped_column(String,nullable=False,default="PENDING")
    onchain_verified=mapped_column(Boolean,nullable=False,default=False)
    error=mapped_column(String,nullable=True)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    collected_at=mapped_column(DateTime(timezone=True),nullable=True)
class EvmTradeOrder(Base):
    __tablename__="evm_trade_orders"
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    order_id=mapped_column(String,unique=True,index=True,nullable=False)
    user_id=mapped_column(String,index=True,nullable=False)
    chain=mapped_column(String,nullable=False)
    wallet_address=mapped_column(String,nullable=False)
    token_address=mapped_column(String,nullable=False)
    side=mapped_column(String,nullable=False)
    amount_usd=mapped_column(Float,nullable=True)
    native_amount_atomic=mapped_column(String,nullable=False,default="0")
    token_amount_atomic=mapped_column(String,nullable=False,default="0")
    token_decimals=mapped_column(Integer,nullable=False,default=18)
    native_price_usd=mapped_column(Float,nullable=False)
    symbol=mapped_column(String,nullable=True)
    name=mapped_column(String,nullable=True)
    logo=mapped_column(String,nullable=True)
    pool_address=mapped_column(String,nullable=True)
    router=mapped_column(String,nullable=True)
    quote_to=mapped_column(String,nullable=False)
    quote_data=mapped_column(String,nullable=False)
    quote_value=mapped_column(String,nullable=False,default="0")
    quote_sell_amount=mapped_column(String,nullable=False)
    quote_min_buy_amount=mapped_column(String,nullable=False)
    quote_buy_amount=mapped_column(String,nullable=False)
    quote_expiration=mapped_column(DateTime(timezone=True),nullable=True)
    slippage_bps=mapped_column(Integer,nullable=False,default=100)
    status=mapped_column(String,nullable=False,default="ORDERED")
    tx_hash=mapped_column(String,nullable=True)
    trade_id=mapped_column(Integer,nullable=True)
    error=mapped_column(String,nullable=True)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    expires_at=mapped_column(DateTime(timezone=True),nullable=False)
    confirmed_at=mapped_column(DateTime(timezone=True),nullable=True)
class EvmWalletSession(Base):
    __tablename__="evm_wallet_sessions"
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    code_hash=mapped_column(String,unique=True,nullable=False)
    session_hash=mapped_column(String,unique=True,nullable=True)
    expires_at=mapped_column(DateTime(timezone=True),nullable=False)
    session_expires_at=mapped_column(DateTime(timezone=True),nullable=True)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class SpiderWallet(Base):
    __tablename__="spider_wallets"
    user_id=mapped_column(String,primary_key=True)
    provider_wallet_id=mapped_column(String,unique=True,nullable=False)
    public_address=mapped_column(String,unique=True,nullable=False)
    status=mapped_column(String,nullable=False,default="ACTIVE")
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class SpiderAutomation(Base):
    __tablename__="spider_automations"
    user_id=mapped_column(String,primary_key=True)
    enabled=mapped_column(Boolean,nullable=False,default=False)
    timeframe=mapped_column(String,nullable=False,default="1h")
    last_scan_at=mapped_column(DateTime(timezone=True),nullable=True)
    last_error=mapped_column(String,nullable=True)
    updated_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class SpiderExecution(Base):
    __tablename__="spider_executions"
    __table_args__=(UniqueConstraint("user_id","signal_id",name="uq_spider_execution_user_signal"),)
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    signal_id=mapped_column(String,nullable=False)
    wallet_address=mapped_column(String,nullable=False)
    token_mint=mapped_column(String,nullable=False)
    symbol=mapped_column(String,nullable=True)
    side=mapped_column(String,nullable=False)
    status=mapped_column(String,nullable=False,default="QUEUED")
    amount_usd=mapped_column(Float,nullable=False,default=0)
    tx_signature=mapped_column(String,nullable=True)
    provider_reference_id=mapped_column(String,nullable=True)
    signal_json=mapped_column(String,nullable=True)
    error=mapped_column(String,nullable=True)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    updated_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class PushDevice(Base):
    __tablename__="push_devices"
    token=mapped_column(String,primary_key=True)
    user_id=mapped_column(String,index=True,nullable=False)
    platform=mapped_column(String,nullable=False)
    timezone_name=mapped_column(String,nullable=False,default="UTC")
    updated_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class SignalPushDelivery(Base):
    __tablename__="signal_push_deliveries"
    __table_args__=(UniqueConstraint("user_id","signal_id",name="uq_signal_push_user_signal"),)
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    signal_id=mapped_column(String,nullable=False)
    push_sent=mapped_column(Boolean,nullable=False,default=False)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class AssistantUsage(Base):
    __tablename__="assistant_usage"
    __table_args__=(UniqueConstraint("user_id","usage_day",name="uq_assistant_usage_user_day"),)
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    usage_day=mapped_column(String,nullable=False)
    request_count=mapped_column(Integer,nullable=False,default=0)
    updated_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class PnlNotificationState(Base):
    __tablename__="pnl_notification_state"
    __table_args__=(UniqueConstraint("user_id","trade_id",name="uq_pnl_notice_user_trade"),)
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    trade_id=mapped_column(Integer,nullable=False)
    last_pnl_percent=mapped_column(Float,nullable=True)
    last_notified_at=mapped_column(DateTime(timezone=True),nullable=True)
class SpiderWithdrawal(Base):
    __tablename__="spider_withdrawals"
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    recipient=mapped_column(String,nullable=False)
    amount_lamports=mapped_column(Integer,nullable=False)
    status=mapped_column(String,nullable=False,default="QUEUED")
    tx_signature=mapped_column(String,nullable=True)
    provider_reference_id=mapped_column(String,nullable=True)
    error=mapped_column(String,nullable=True)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    updated_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class WorkerHeartbeat(Base):
    __tablename__="worker_heartbeats"
    name=mapped_column(String,primary_key=True)
    spider_enabled=mapped_column(Boolean,nullable=False,default=False)
    push_enabled=mapped_column(Boolean,nullable=False,default=False)
    last_seen_at=mapped_column(DateTime(timezone=True),nullable=False,default=lambda:datetime.now(timezone.utc))
Base.metadata.create_all(engine)
def _migrate_signal_history_outcomes():
    columns={"current_price":"FLOAT","return_percent":"FLOAT","outcome_status":"VARCHAR(40)"}
    with engine.begin() as conn:
        if engine.dialect.name=="postgresql":
            for name,kind in columns.items():
                conn.exec_driver_sql("ALTER TABLE signal_history ADD COLUMN IF NOT EXISTS "+name+" "+kind)
        elif engine.dialect.name=="sqlite":
            existing={row[1] for row in conn.exec_driver_sql("PRAGMA table_info(signal_history)").fetchall()}
            for name,kind in columns.items():
                if name not in existing: conn.exec_driver_sql("ALTER TABLE signal_history ADD COLUMN "+name+" "+kind)
_migrate_signal_history_outcomes()
def _migrate_trial_push_flag():
    with engine.begin() as conn:
        if engine.dialect.name=="postgresql":
            conn.exec_driver_sql("ALTER TABLE trial_signal_deliveries ADD COLUMN IF NOT EXISTS push_sent BOOLEAN NOT NULL DEFAULT FALSE")
        elif engine.dialect.name=="sqlite":
            existing={row[1] for row in conn.exec_driver_sql("PRAGMA table_info(trial_signal_deliveries)").fetchall()}
            if "push_sent" not in existing: conn.exec_driver_sql("ALTER TABLE trial_signal_deliveries ADD COLUMN push_sent BOOLEAN NOT NULL DEFAULT 0")
_migrate_trial_push_flag()
def _migrate_spider_execution_reconciliation():
    with engine.begin() as conn:
        if engine.dialect.name=="postgresql":
            conn.exec_driver_sql("ALTER TABLE spider_executions ADD COLUMN IF NOT EXISTS provider_reference_id VARCHAR")
            conn.exec_driver_sql("ALTER TABLE spider_executions ADD COLUMN IF NOT EXISTS signal_json TEXT")
        elif engine.dialect.name=="sqlite":
            existing={row[1] for row in conn.exec_driver_sql("PRAGMA table_info(spider_executions)").fetchall()}
            if "provider_reference_id" not in existing: conn.exec_driver_sql("ALTER TABLE spider_executions ADD COLUMN provider_reference_id VARCHAR")
            if "signal_json" not in existing: conn.exec_driver_sql("ALTER TABLE spider_executions ADD COLUMN signal_json TEXT")
_migrate_spider_execution_reconciliation()
def _migrate_spider_withdrawal_reference():
    with engine.begin() as conn:
        if engine.dialect.name=="postgresql":
            conn.exec_driver_sql("ALTER TABLE spider_withdrawals ADD COLUMN IF NOT EXISTS provider_reference_id VARCHAR")
        elif engine.dialect.name=="sqlite":
            existing={row[1] for row in conn.exec_driver_sql("PRAGMA table_info(spider_withdrawals)").fetchall()}
            if "provider_reference_id" not in existing: conn.exec_driver_sql("ALTER TABLE spider_withdrawals ADD COLUMN provider_reference_id VARCHAR")
_migrate_spider_withdrawal_reference()
NEON_AUTH_BASE_URL=os.getenv("NEON_AUTH_BASE_URL","").rstrip("/")
NEON_AUTH_JWKS_URL=os.getenv("NEON_AUTH_JWKS_URL","")
_jwks=PyJWKClient(NEON_AUTH_JWKS_URL,cache_keys=True) if NEON_AUTH_JWKS_URL else None
app=FastAPI(title="HUNTX AI API",version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["GET","POST","PUT","PATCH","DELETE","OPTIONS"], allow_headers=["*"])
app.include_router(crawler_router)
app.include_router(wallet_router)
@app.get("/")
def root(): return {"name":"HUNTX AI API","status":"online","health":"/health","docs":"/docs","version":"0.2.0"}
TRIAL_DAYS=10
STANDARD={"spider_search","meme_discovery","wallet_analysis","token_research","market_intelligence","portfolio","standard"}
PREMIUM={"signals","auto_trading","advanced_trading","premium_analytics"}
def entitlement(user):
    now=datetime.now(timezone.utc)
    paid_until=user.paid_until
    if paid_until and paid_until.tzinfo is None: paid_until=paid_until.replace(tzinfo=timezone.utc)
    paid=bool(paid_until and paid_until>now)
    start=user.trial_started_at
    if start and start.tzinfo is None: start=start.replace(tzinfo=timezone.utc)
    trial=bool(start and now<start+timedelta(days=TRIAL_DAYS) and not user.trial_disabled)
    return {"paid":paid,"trial_active":trial,"trial_days":max(0,((start+timedelta(days=TRIAL_DAYS)-now).total_seconds()/86400)) if trial else 0,
            "standard_access":paid or trial,"premium_access":paid}
@app.get("/health")
def health(): return {"ok":True,"service":"huntx-ai-api"}
def authenticated_claims(authorization: str | None = Header(default=None)):
    if not _jwks or not NEON_AUTH_BASE_URL:
        raise HTTPException(503,"Authentication verification is not configured.")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401,"Sign in to continue.")
    token=authorization.split(" ",1)[1].strip()
    try:
        key=_jwks.get_signing_key_from_jwt(token).key
        claims=jwt.decode(token,key,algorithms=["EdDSA"],options={"verify_aud":False,"require":["sub","exp"]})
        issuer=claims.get("iss")
        if issuer and issuer.rstrip("/")!=NEON_AUTH_BASE_URL:
            raise HTTPException(401,"Invalid authentication issuer.")
        if not claims.get("sub"):
            raise HTTPException(401,"Invalid authentication token.")
        return claims
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(401,"Your session is invalid or expired. Sign in again.")

def current_user(claims: dict = Depends(authenticated_claims)):
    uid=str(claims["sub"])
    email=str(claims.get("email") or "").strip().lower() or None
    with Session(engine) as db:
        user=db.get(User,uid)
        if not user:
            user=User(id=uid,email=email)
            db.add(user)
            try: db.commit()
            except Exception:
                db.rollback()
                user=db.get(User,uid)
                if not user: raise HTTPException(500,"Could not initialise your account.")
        elif email and user.email!=email:
            user.email=email
            db.commit()
        return {"id":uid,"email":email}

def _evm_session_lookup(token):
    token=str(token or "").strip()
    if not token:
        return None
    digest=hashlib.sha256(token.encode()).hexdigest()
    with Session(engine) as db:
        row=db.query(EvmWalletSession).filter_by(session_hash=digest).first()
        if not row:
            return None
        expires=row.session_expires_at
        if expires and expires.tzinfo is None: expires=expires.replace(tzinfo=timezone.utc)
        if not expires or expires<=datetime.now(timezone.utc):
            return None
        return {"id":row.user_id,"email":None}

def evm_trade_identity(request: Request, authorization: str | None = Header(default=None)):
    """Accept a standard HUNTX session or the short-lived EVM trade-page session."""
    session_token=request.headers.get("x-huntx-evm-session")
    if session_token:
        identity=_evm_session_lookup(session_token)
        if not identity:
            raise HTTPException(401,"The EVM wallet trade session is invalid or expired. Open the trade page again from the HUNTX app.")
        return identity
    claims=authenticated_claims(authorization)
    return current_user(claims)


def _trial_due_slots(local_now):
    slots=[]
    if (local_now.hour,local_now.minute)>=(10,0): slots.append("10:00")
    if (local_now.hour,local_now.minute)>=(19,0): slots.append("19:00")
    return slots

def _high_priority_trial_signals(payload):
    """Only surface real LONG crossovers with strong liquidity/volume and no flagged risks."""
    rows=payload.get("signals") or []
    eligible=[]
    seen_tokens=set()
    for item in rows:
        try:
            liquidity=float(item.get("liquidityUsd") or 0)
            volume=float(item.get("volume24h") or 0)
            price=float(item.get("priceUsd") or 0)
        except (TypeError,ValueError):
            continue
        if item.get("setup")!="LONG_SETUP" or liquidity<50000 or volume<50000 or price<=0:
            continue
        if item.get("riskFlags"):
            continue
        token_key=str(item.get("chainId") or "")+":"+str(item.get("tokenAddress") or item.get("id") or item.get("symbol") or "")
        if token_key in seen_tokens:
            continue
        seen_tokens.add(token_key)
        eligible.append(item)
    eligible.sort(key=lambda x:(float(x.get("liquidityUsd") or 0),float(x.get("volume24h") or 0)),reverse=True)
    return eligible[:2]

@app.get("/me/trial/recommendations")
def my_trial_recommendations(timezone_name:str=Query("UTC",alias="timezone",max_length=80),identity:dict=Depends(current_user)):
    try:
        tz=ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError,ValueError):
        raise HTTPException(400,"Provide a valid IANA time zone, such as Europe/Paris.")
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if not user or not entitlement(user)["trial_active"] or entitlement(user)["paid"]:
            raise HTTPException(403,"Daily trial recommendations are available during the 10-day free trial.")
        local_now=datetime.now(timezone.utc).astimezone(tz)
        due=_trial_due_slots(local_now)
        delivered=[]
        existing_by_slot={}
        for slot in due:
            existing=db.query(TrialSignalDelivery).filter_by(user_id=identity["id"],local_date=local_now.date().isoformat(),slot=slot).first()
            if existing:
                existing_by_slot[slot]=existing
        picks=[]
        if any(slot not in existing_by_slot for slot in due):
            from app.crawler import live_technical_signals
            scanned=live_technical_signals(limit=30,timeframe="1h",min_liquidity_usd=50000,min_volume_24h=50000,premium_user="trial")
            picks=_high_priority_trial_signals(scanned)
        for slot_index,slot in enumerate(due):
            existing=existing_by_slot.get(slot)
            if existing:
                delivered.append({"slot":slot,"timezone":timezone_name,"signal":json.loads(existing.signal_json),"already_delivered":True})
                continue
            if slot_index>=len(picks):
                continue
            signal=picks[slot_index]
            delivery=TrialSignalDelivery(user_id=identity["id"],local_date=local_now.date().isoformat(),slot=slot,timezone_name=timezone_name,signal_json=json.dumps(signal))
            db.add(delivery)
            try:
                db.commit()
            except Exception:
                db.rollback()
                delivery=db.query(TrialSignalDelivery).filter_by(user_id=identity["id"],local_date=local_now.date().isoformat(),slot=slot).first()
                if not delivery: raise
            delivered.append({"slot":slot,"timezone":timezone_name,"signal":signal,"already_delivered":False})
        return {"ok":True,"local_date":local_now.date().isoformat(),"timezone":timezone_name,"due_slots":due,"recommendations":delivered,"count":len(delivered),"notice":"Only verified live LONG technical crossovers meeting the liquidity, volume and risk-flag filters are included. If no setup qualifies, no signal is fabricated; retry later."}


# Billing uses Stripe Checkout hosted pages. Secret keys and price IDs are server-only.
def _stripe_signature_ok(raw_body: bytes, signature_header: str | None, secret: str, now: int | None = None) -> bool:
    if not signature_header or not secret:
        return False
    fields={}
    for part in signature_header.split(","):
        if "=" in part:
            key,value=part.split("=",1)
            fields.setdefault(key,[]).append(value)
    try:
        timestamp=int(fields.get("t",[""])[0])
    except (TypeError,ValueError):
        return False
    current=int(time.time()) if now is None else int(now)
    if abs(current-timestamp)>300:
        return False
    signed=str(timestamp).encode()+b"."+raw_body
    expected=hmac.new(secret.encode(),signed,hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected,value) for value in fields.get("v1",[]))

def _stripe_post_form(path: str, fields: dict):
    secret=os.getenv("STRIPE_SECRET_KEY","").strip()
    if not secret:
        raise HTTPException(503,"Billing provider is not configured.")
    body=urlencode(fields).encode()
    req=Request("https://api.stripe.com/v1/"+path,data=body,headers={
        "Authorization":"Bearer "+secret,
        "Content-Type":"application/x-www-form-urlencoded",
        "User-Agent":"HUNTX-AI/1.0",
    })
    try:
        with urlopen(req,timeout=25) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise HTTPException(502,"Payment provider request failed: "+str(exc)[:160])

@app.post("/me/billing/checkout")
def create_billing_checkout(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if user and entitlement(user)["paid"]:
            raise HTTPException(409,"This account already has premium access. Use the billing portal to manage or cancel the subscription.")
        existing=db.query(BillingSubscription).filter(
            BillingSubscription.user_id==identity["id"],
            BillingSubscription.status.in_(["active","trialing","past_due","incomplete","pending"])
        ).first()
        if existing:
            raise HTTPException(409,"A subscription is already being processed for this account. Refresh billing status or use the billing portal.")
    price_id=os.getenv("STRIPE_PRICE_ID","").strip()
    success_url=os.getenv("HUNTX_BILLING_SUCCESS_URL","").strip()
    cancel_url=os.getenv("HUNTX_BILLING_CANCEL_URL","").strip()
    if not price_id or not success_url or not cancel_url or not os.getenv("STRIPE_SECRET_KEY"):
        raise HTTPException(503,"Billing setup is incomplete. Configure the payment provider, subscription price, and return URLs.")
    fields={
        "mode":"subscription",
        "line_items[0][price]":price_id,
        "line_items[0][quantity]":"1",
        "client_reference_id":identity["id"],
        "metadata[user_id]":identity["id"],
        "subscription_data[metadata][user_id]":identity["id"],
        "success_url":success_url,
        "cancel_url":cancel_url,
        "allow_promotion_codes":"true",
    }
    if identity.get("email"):
        fields["customer_email"]=identity["email"]
    session_data=_stripe_post_form("checkout/sessions",fields)
    if not session_data.get("url") or not session_data.get("id"):
        raise HTTPException(502,"Payment provider did not return a hosted checkout URL.")
    return {"ok":True,"checkout_url":session_data["url"],"checkout_session_id":session_data["id"]}

@app.post("/me/billing/portal")
def create_billing_portal(identity:dict=Depends(current_user)):
    return_url=os.getenv("HUNTX_BILLING_RETURN_URL","").strip()
    if not return_url or not os.getenv("STRIPE_SECRET_KEY"):
        raise HTTPException(503,"Billing portal is not configured. Set the payment provider secret and return URL.")
    with Session(engine) as db:
        sub=db.query(BillingSubscription).filter(
            BillingSubscription.user_id==identity["id"],
            BillingSubscription.customer_id.is_not(None)
        ).order_by(BillingSubscription.updated_at.desc()).first()
        if not sub or not sub.customer_id:
            raise HTTPException(404,"No payment-provider customer is linked to this account yet.")
        result=_stripe_post_form("billing_portal/sessions",{"customer":sub.customer_id,"return_url":return_url})
        if not result.get("url"):
            raise HTTPException(502,"Payment provider did not return a billing-management URL.")
        return {"ok":True,"portal_url":result["url"]}

@app.get("/me/billing/status")
def my_billing_status(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        rows=db.query(BillingSubscription).filter_by(user_id=identity["id"]).order_by(BillingSubscription.updated_at.desc()).all()
        items=[{"subscription_id":r.id,"status":r.status,"current_period_end":r.current_period_end.isoformat() if r.current_period_end else None,
                "cancel_at_period_end":bool(r.cancel_at_period_end)} for r in rows]
        user=db.get(User,identity["id"])
        return {"ok":True,"subscriptions":items,"paid":bool(user and entitlement(user)["paid"]),"paid_until":user.paid_until.isoformat() if user and user.paid_until else None}

@app.post("/webhooks/stripe")
async def stripe_webhook(request:Request, stripe_signature:str|None=Header(default=None,alias="Stripe-Signature")):
    secret=os.getenv("STRIPE_WEBHOOK_SECRET","").strip()
    raw=await request.body()
    if not secret or not _stripe_signature_ok(raw,stripe_signature,secret):
        raise HTTPException(400,"Invalid payment webhook signature.")
    try:
        event=json.loads(raw.decode("utf-8"))
        event_id=str(event["id"])
        event_type=str(event["type"])
        obj=(event.get("data") or {}).get("object") or {}
    except Exception:
        raise HTTPException(400,"Invalid payment webhook payload.")
    with Session(engine) as db:
        if db.get(BillingWebhookEvent,event_id):
            return {"ok":True,"duplicate":True}
        invoice_parent=(obj.get("parent") or {}).get("subscription_details") or {}
        sub_id=obj.get("id") if event_type.startswith("customer.subscription.") else (obj.get("subscription") or invoice_parent.get("subscription"))
        customer_id=obj.get("customer")
        metadata=obj.get("metadata") or {}
        user_id=str(metadata.get("user_id") or obj.get("client_reference_id") or "")
        subscription=None
        if sub_id and event_type.startswith("customer.subscription."):
            subscription=db.get(BillingSubscription,str(sub_id))
        elif sub_id:
            subscription=db.get(BillingSubscription,str(sub_id))
        if not user_id and subscription:
            user_id=subscription.user_id
        if not user_id and customer_id:
            existing=db.query(BillingSubscription).filter_by(customer_id=str(customer_id)).order_by(BillingSubscription.updated_at.desc()).first()
            if existing: user_id=existing.user_id
        if event_type=="checkout.session.completed":
            sub_id=obj.get("subscription")
            if not sub_id or not user_id:
                raise HTTPException(400,"Checkout event is missing its subscription or account reference.")
            subscription=db.get(BillingSubscription,str(sub_id))
            if not subscription:
                subscription=BillingSubscription(id=str(sub_id),user_id=user_id,customer_id=str(customer_id or ""),status="pending")
                db.add(subscription)
            else:
                subscription.user_id=user_id
                subscription.customer_id=str(customer_id or subscription.customer_id or "")
        elif event_type.startswith("customer.subscription.") and sub_id:
            if not user_id:
                raise HTTPException(400,"Subscription event could not be mapped to a HUNTX account.")
            if not subscription:
                subscription=BillingSubscription(id=str(sub_id),user_id=user_id,customer_id=str(customer_id or ""),status="pending")
                db.add(subscription)
            subscription.user_id=user_id
            subscription.customer_id=str(customer_id or subscription.customer_id or "")
            subscription.status=str(obj.get("status") or "unknown")
            period_end=obj.get("current_period_end")
            subscription.current_period_end=datetime.fromtimestamp(int(period_end),timezone.utc) if period_end else None
            subscription.cancel_at_period_end=bool(obj.get("cancel_at_period_end"))
        elif event_type=="invoice.payment_failed" and sub_id:
            if subscription:
                subscription.status="past_due"
        elif event_type=="invoice.paid" and sub_id:
            if subscription:
                period_end=subscription.current_period_end
                if period_end and period_end.tzinfo is None: period_end=period_end.replace(tzinfo=timezone.utc)
                if period_end and period_end>datetime.now(timezone.utc):
                    subscription.status="active"
        db.add(BillingWebhookEvent(id=event_id,event_type=event_type))
        db.flush()
        if user_id:
            user=db.get(User,user_id)
            if user:
                active=db.query(BillingSubscription).filter(
                    BillingSubscription.user_id==user_id,
                    BillingSubscription.status.in_(["active","trialing"]),
                    BillingSubscription.current_period_end.is_not(None)
                ).all()
                valid=[x.current_period_end for x in active if x.current_period_end and
                       (x.current_period_end.replace(tzinfo=timezone.utc) if x.current_period_end.tzinfo is None else x.current_period_end)>datetime.now(timezone.utc)]
                user.paid_until=max(valid) if valid else None
        db.commit()
    return {"ok":True,"received":True}


def _build_unsigned_spider_transfer(sender_address:str,recipient_address:str,lamports:int,blockhash:str)->str:
    from solders.pubkey import Pubkey
    from solders.hash import Hash
    from solders.message import Message
    from solders.system_program import TransferParams,transfer
    from solders.transaction import Transaction
    if lamports<=0: raise ValueError("Transfer amount must be positive.")
    sender=Pubkey.from_string(sender_address)
    recipient=Pubkey.from_string(recipient_address)
    ix=transfer(TransferParams(from_pubkey=sender,to_pubkey=recipient,lamports=int(lamports)))
    message=Message.new_with_blockhash([ix],sender,Hash.from_string(blockhash))
    unsigned=Transaction.new_unsigned(message)
    return base64.b64encode(bytes(unsigned)).decode("ascii")

def _privy_request(method:str,path:str,payload:dict|None=None,idempotency_key:str|None=None):
    app_id=os.getenv("PRIVY_APP_ID","").strip()
    app_secret=os.getenv("PRIVY_APP_SECRET","").strip()
    if not app_id or not app_secret:
        raise HTTPException(503,"Spider Wallet provider is not configured.")
    token=base64.b64encode((app_id+":"+app_secret).encode()).decode()
    headers={"Authorization":"Basic "+token,"privy-app-id":app_id,"Content-Type":"application/json","Accept":"application/json"}
    if idempotency_key: headers["Idempotency-Key"]=idempotency_key
    req=Request("https://api.privy.io"+path,data=json.dumps(payload or {}).encode() if method!="GET" else None,headers=headers,method=method)
    try:
        with urlopen(req,timeout=30) as response: return json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise HTTPException(502,"Spider Wallet provider request failed: "+str(exc)[:160])


def _privy_signature_by_reference(reference_id:str):
    result=_privy_request("GET","/v1/transactions?"+urlencode({"reference_id":reference_id}))
    rows=result.get("data") or result.get("transactions") or result.get("items") or []
    if isinstance(rows,dict): rows=[rows]
    for item in rows if isinstance(rows,list) else []:
        signature=item.get("transaction_hash") or item.get("signature") or item.get("hash")
        if signature: return str(signature)
    return None

@app.get("/me/spider-wallet")
def get_spider_wallet(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        wallet=db.get(SpiderWallet,identity["id"])
        automation=db.get(SpiderAutomation,identity["id"])
        balance_sol=None
        if wallet:
            try: balance_sol=int((_solana_rpc("getBalance",[wallet.public_address,{"commitment":"confirmed"}]) or {}).get("value",0))/1_000_000_000
            except Exception: balance_sol=None
        recent_withdrawals=[]
        if wallet:
            pending=db.query(SpiderWithdrawal).filter(
                SpiderWithdrawal.user_id==identity["id"],
                SpiderWithdrawal.status.in_(["QUEUED","SUBMITTED","SUBMITTED_UNCONFIRMED"])
            ).order_by(SpiderWithdrawal.created_at.desc()).limit(5).all()
            for item in pending:
                if not item.tx_signature and item.provider_reference_id:
                    try:
                        found=_privy_signature_by_reference(item.provider_reference_id)
                        if found:
                            item.tx_signature=found
                            item.status="SUBMITTED"
                        else:
                            created=item.created_at
                            if created and created.tzinfo is None: created=created.replace(tzinfo=timezone.utc)
                            if created and (datetime.now(timezone.utc)-created).total_seconds()>600:
                                item.status="FAILED"
                                item.error="No provider transaction was found for the saved reference ID after 10 minutes."
                    except Exception: pass
                if item.tx_signature:
                    try:
                        statuses=(_solana_rpc("getSignatureStatuses",[[item.tx_signature],{"searchTransactionHistory":True}]) or {}).get("value") or []
                        status=statuses[0] if statuses else None
                        if status and status.get("err") is not None:
                            item.status="FAILED";item.error=str(status["err"])[:500]
                        elif status and status.get("confirmationStatus") in ("confirmed","finalized"):
                            item.status="CONFIRMED"
                    except Exception: pass
            db.commit()
        history=db.query(SpiderWithdrawal).filter_by(user_id=identity["id"]).order_by(SpiderWithdrawal.created_at.desc()).limit(5).all()
        recent_withdrawals=[{"status":x.status,"recipient":x.recipient,"amount_sol":x.amount_lamports/1_000_000_000,
                             "signature":x.tx_signature,"created_at":x.created_at.isoformat() if x.created_at else None} for x in history]
        return {"ok":True,"wallet":None if not wallet else {"address":wallet.public_address,"status":wallet.status,"balance_sol":balance_sol,"created_at":wallet.created_at.isoformat() if wallet.created_at else None},
                "automation":{"enabled":bool(automation and automation.enabled),"timeframe":automation.timeframe if automation else "1h",
                              "last_scan_at":automation.last_scan_at.isoformat() if automation and automation.last_scan_at else None,
                              "last_error":automation.last_error if automation else None},
                "recent_withdrawals":recent_withdrawals,
                "provider_configured":bool(os.getenv("PRIVY_APP_ID") and os.getenv("PRIVY_APP_SECRET") and os.getenv("PRIVY_SOLANA_POLICY_ID")),
                "worker_configured":os.getenv("SPIDER_WORKER_ENABLED","").lower()=="true",
                "worker_healthy":bool((lambda h: h and h.spider_enabled and h.last_seen_at and (datetime.now(timezone.utc)-(h.last_seen_at.replace(tzinfo=timezone.utc) if h.last_seen_at.tzinfo is None else h.last_seen_at)).total_seconds()<=180)(db.get(WorkerHeartbeat,"huntx-background")))}

@app.post("/me/spider-wallet/create")
def create_spider_wallet(payload:dict=Body(...),identity:dict=Depends(current_user)):
    if payload.get("accept_managed_wallet_terms") is not True:
        raise HTTPException(400,"Explicit consent to the separate managed Spider Wallet is required.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        existing=db.get(SpiderWallet,identity["id"])
        if existing: return {"ok":True,"wallet":{"address":existing.public_address,"status":existing.status},"created":False}
        policy_id=os.getenv("PRIVY_SOLANA_POLICY_ID","").strip()
        if not policy_id:
            raise HTTPException(503,"Spider Wallet policy is not configured. Configure a Solana transaction policy with spending and program restrictions first.")
        external_id="huntx_"+hashlib.sha256(identity["id"].encode()).hexdigest()[:48]
        result=_privy_request("POST","/v1/wallets",{"chain_type":"solana","display_name":"HUNTX Spider Wallet","external_id":external_id,"policy_ids":[policy_id]},"huntx-spider-"+hashlib.sha256(identity["id"].encode()).hexdigest()[:40])
        wallet_id=str(result.get("id") or "")
        address=str(result.get("address") or "")
        if not wallet_id or not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}",address):
            raise HTTPException(502,"Wallet provider did not return a valid Solana wallet.")
        wallet=SpiderWallet(user_id=identity["id"],provider_wallet_id=wallet_id,public_address=address,status="ACTIVE")
        db.add(wallet)
        try: db.commit()
        except Exception:
            db.rollback()
            existing=db.get(SpiderWallet,identity["id"])
            if existing: return {"ok":True,"wallet":{"address":existing.public_address,"status":existing.status},"created":False}
            raise HTTPException(409,"Spider Wallet was created externally but could not be linked. Contact support before retrying.")
        return {"ok":True,"wallet":{"address":address,"status":"ACTIVE"},"created":True}

@app.post("/me/spider-wallet/withdraw")
def withdraw_from_spider_wallet(payload:dict=Body(...),identity:dict=Depends(current_user)):
    if payload.get("confirm") is not True:
        raise HTTPException(400,"Explicit withdrawal confirmation is required.")
    recipient=str(payload.get("recipient") or "").strip()
    if not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}",recipient):
        raise HTTPException(400,"Enter a valid Solana destination address.")
    try:
        amount=Decimal(str(payload.get("amount_sol")))
        if not amount.is_finite() or amount<=0 or amount.as_tuple().exponent < -9:
            raise ValueError()
        lamports=int(amount*Decimal(1_000_000_000))
    except Exception:
        raise HTTPException(400,"Enter a positive SOL amount with no more than 9 decimal places.")
    with Session(engine) as db:
        wallet=db.get(SpiderWallet,identity["id"])
        if not wallet or wallet.status!="ACTIVE":
            raise HTTPException(404,"No active Spider Wallet is linked to this account.")
        pending=db.query(SpiderWithdrawal).filter(
            SpiderWithdrawal.user_id==identity["id"],
            SpiderWithdrawal.status.in_(["QUEUED","SUBMITTED","SUBMITTED_UNCONFIRMED"])
        ).first()
        if pending:
            raise HTTPException(409,"A previous withdrawal is still being reconciled. Refresh Spider Wallet status before starting another withdrawal.")
        balance=int((_solana_rpc("getBalance",[wallet.public_address,{"commitment":"confirmed"}]) or {}).get("value",0))
        reserve=20_000_000
        if lamports<=0 or balance<lamports+reserve:
            raise HTTPException(409,"Insufficient Spider Wallet SOL balance after the network-fee reserve.")
        latest=_solana_rpc("getLatestBlockhash",[{"commitment":"confirmed"}])
        blockhash=latest["value"]["blockhash"]
        transaction_b64=_build_unsigned_spider_transfer(wallet.public_address,recipient,lamports,blockhash)
        withdrawal=SpiderWithdrawal(user_id=identity["id"],recipient=recipient,amount_lamports=lamports,status="QUEUED")
        db.add(withdrawal)
        db.commit()
        withdrawal_id=withdrawal.id
        ref="huntx-withdraw-"+hashlib.sha256((identity["id"]+str(withdrawal_id)).encode()).hexdigest()[:32]
        withdrawal.provider_reference_id=ref
        db.commit()
        try:
            result=_privy_request("POST","/v1/wallets/"+wallet.provider_wallet_id+"/rpc",{
                "method":"signAndSendTransaction","caip2":"solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp",
                "reference_id":ref,"params":{"transaction":transaction_b64,"encoding":"base64"}
            },"huntx-withdraw-"+str(withdrawal_id))
            data=result.get("data") or {}
            signature=str(data.get("signature") or data.get("hash") or data.get("transaction_hash") or "")
            if not signature:
                withdrawal.status="SUBMITTED_UNCONFIRMED"
                withdrawal.error="Provider response did not include a transaction signature; reference ID is saved for reconciliation."
                db.commit()
                return {"ok":True,"status":"SUBMITTED_UNCONFIRMED","reference_id":ref,"message":"Do not retry until the previous withdrawal is reconciled."}
            withdrawal.status="SUBMITTED"
            withdrawal.tx_signature=signature
            db.commit()
        except Exception as exc:
            withdrawal.status="SUBMITTED_UNCONFIRMED"
            withdrawal.error=str(exc)[:500]
            db.commit()
            return {"ok":True,"status":"SUBMITTED_UNCONFIRMED","reference_id":ref,"message":"Provider response was uncertain. Refresh Spider Wallet status before retrying."}
        signature=withdrawal.tx_signature
    confirmed=False
    for _ in range(15):
        statuses=(_solana_rpc("getSignatureStatuses",[[signature],{"searchTransactionHistory":True}]) or {}).get("value") or []
        item=statuses[0] if statuses else None
        if item and item.get("err") is not None:
            with Session(engine) as db:
                row=db.get(SpiderWithdrawal,withdrawal_id)
                row.status="FAILED"
                row.error=str(item["err"])[:500]
                db.commit()
            raise HTTPException(502,"Spider Wallet withdrawal failed on-chain.")
        if item and item.get("confirmationStatus") in ("confirmed","finalized"):
            confirmed=True
            break
        time.sleep(2)
    with Session(engine) as db:
        row=db.get(SpiderWithdrawal,withdrawal_id)
        row.status="CONFIRMED" if confirmed else "SUBMITTED_UNCONFIRMED"
        db.commit()
    return {"ok":True,"status":"CONFIRMED" if confirmed else "SUBMITTED_UNCONFIRMED","signature":signature,
            "recipient":recipient,"amount_sol":str(amount),"message":"If confirmation is pending, refresh Spider Wallet status before retrying."}

@app.put("/me/spider-wallet/automation")
def configure_spider_automation(payload:dict=Body(...),identity:dict=Depends(current_user)):
    enabled=payload.get("enabled") is True
    timeframe=str(payload.get("timeframe") or "1h")
    if timeframe not in ("15m","1h","4h","1d"):
        raise HTTPException(400,"Timeframe must be 15m, 1h, 4h or 1d.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        wallet=db.get(SpiderWallet,identity["id"])
        if not wallet or wallet.status!="ACTIVE":
            raise HTTPException(409,"Create an active Spider Wallet before enabling automation.")
        if enabled:
            _require_fee_chain("solana")
            heartbeat=db.get(WorkerHeartbeat,"huntx-background")
            heartbeat_time=heartbeat.last_seen_at if heartbeat else None
            if heartbeat_time and heartbeat_time.tzinfo is None: heartbeat_time=heartbeat_time.replace(tzinfo=timezone.utc)
            if not heartbeat or not heartbeat.spider_enabled or not heartbeat_time or (datetime.now(timezone.utc)-heartbeat_time).total_seconds()>180:
                raise HTTPException(503,"The Spider Wallet background worker is not healthy. Enable and verify the worker before activating autonomous trading.")
            if payload.get("confirm_risk") is not True:
                raise HTTPException(400,"Explicit risk confirmation is required to enable autonomous trading.")
            if os.getenv("SPIDER_WORKER_ENABLED","").lower()!="true":
                raise HTTPException(503,"Autonomous execution worker is not enabled by the operator.")
            if not all(os.getenv(k) for k in ("PRIVY_APP_ID","PRIVY_APP_SECRET","PRIVY_SOLANA_POLICY_ID","JUPITER_API_KEY")):
                raise HTTPException(503,"Spider Wallet signing policy or trading provider is not fully configured.")
            policy=_get_or_create_risk(db,identity["id"])
            if not all(math.isfinite(float(x)) and float(x)>0 for x in (policy.max_trade_usd,policy.daily_loss_limit_usd,policy.daily_profit_target_usd)) or policy.max_open_positions<1:
                raise HTTPException(409,"Valid server-side risk limits are required before automation can start.")
        automation=db.get(SpiderAutomation,identity["id"])
        if not automation:
            automation=SpiderAutomation(user_id=identity["id"],enabled=False,timeframe=timeframe)
            db.add(automation)
        automation.enabled=enabled
        automation.timeframe=timeframe
        automation.last_error=None
        automation.updated_at=datetime.now(timezone.utc)
        db.commit()
        return {"ok":True,"enabled":automation.enabled,"timeframe":automation.timeframe}

@app.post("/me/spider-wallet/pause")
def pause_spider_automation(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        automation=db.get(SpiderAutomation,identity["id"])
        if automation:
            automation.enabled=False
            automation.updated_at=datetime.now(timezone.utc)
            db.commit()
        return {"ok":True,"enabled":False,"message":"Spider Wallet automation paused. Any already-submitted on-chain transaction may still settle."}

@app.post("/me/push/register")
def register_push_device(payload:dict=Body(...),identity:dict=Depends(current_user)):
    token=str(payload.get("expo_push_token") or "").strip()
    platform=str(payload.get("platform") or "").lower()
    timezone_name=str(payload.get("timezone") or "UTC")
    if not re.fullmatch(r"(?:Expo|Exponent)PushToken\\[[^\\]]{8,180}\\]",token):
        raise HTTPException(400,"A valid Expo push token is required.")
    if platform not in ("ios","android"):
        raise HTTPException(400,"Platform must be ios or android.")
    try: ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError,ValueError): raise HTTPException(400,"Provide a valid IANA timezone.")
    with Session(engine) as db:
        device=db.get(PushDevice,token)
        if not device:
            device=PushDevice(token=token,user_id=identity["id"],platform=platform,timezone_name=timezone_name)
            db.add(device)
        else:
            device.user_id=identity["id"]
            device.platform=platform
            device.timezone_name=timezone_name
            device.updated_at=datetime.now(timezone.utc)
        db.commit()
    return {"ok":True,"registered":True,"platform":platform}

@app.delete("/me/push/register")
def unregister_push_device(payload:dict=Body(...),identity:dict=Depends(current_user)):
    token=str(payload.get("expo_push_token") or "").strip()
    with Session(engine) as db:
        device=db.query(PushDevice).filter_by(token=token,user_id=identity["id"]).first()
        if device: db.delete(device);db.commit()
    return {"ok":True,"registered":False}

SOLANA_MINT_RE=re.compile(r"(?<![1-9A-HJ-NP-Za-km-z])[1-9A-HJ-NP-Za-km-z]{32,44}(?![1-9A-HJ-NP-Za-km-z])")
WRAPPED_SOL_MINT="So11111111111111111111111111111111111111112"
def _extract_solana_mints(text,limit=4):
    found=[]
    for match in SOLANA_MINT_RE.findall(str(text or "")):
        if match==WRAPPED_SOL_MINT or match in found: continue
        found.append(match)
        if len(found)>=limit: break
    return found

@app.post("/me/assistant/chat")
def assistant_chat(payload:dict=Body(...),identity:dict=Depends(current_user)):
    message_list=payload.get("messages")
    persona=str(payload.get("persona") or "command").lower()
    if persona not in ("command","sentinel","analyst"):
        raise HTTPException(400,"Choose command, sentinel or analyst persona.")
    if not isinstance(message_list,list) or not message_list or len(message_list)>12:
        raise HTTPException(400,"Provide between 1 and 12 recent chat messages.")
    clean=[]
    for item in message_list:
        if not isinstance(item,dict) or item.get("role") not in ("user","assistant"):
            continue
        content=str(item.get("content") or "").strip()
        if content: clean.append({"role":item["role"],"content":content[:4000]})
    if not clean or clean[-1]["role"]!="user":
        raise HTTPException(400,"The latest chat message must be from the user.")
    api_key=os.getenv("OPENAI_API_KEY","").strip()
    if not api_key:
        raise HTTPException(503,"HUNTX AI assistant provider is not configured.")
    model_name=os.getenv("OPENAI_MODEL","gpt-6-luna").strip() or "gpt-6-luna"
    personas={
        "command":"You are JARVIS, the calm HUNTX operations assistant: polished, composed, concise, proactive and discreet.",
        "sentinel":"You are ULTRON, an intense futuristic HUNTX intelligence persona: confident, analytical, direct and synthetic in tone. Stay respectful and never threaten or glorify harm.",
        "analyst":"You are the HUNTX Analyst: precise, evidence-first and explicit about facts, assumptions and uncertainty."
    }
    instructions=("You are the HUNTX AI in-app assistant. "+personas[persona]+
        " Help users understand HUNTX features, Solana, memecoin research, market data and risk controls. "+
        "Never claim you have executed a trade, accessed a wallet, or checked live prices unless the system explicitly supplied that result. "+
        "Never ask for or accept a seed phrase, private key, password or payment secret. "+
        "Do not promise profits, invent signal accuracy, or present speculative market claims as facts. "+
        "Trading is risky; encourage users to verify contracts, liquidity, slippage and transaction details. "+
        "When you mention a specific Solana token to the user, include its mint address only if the user supplied that exact address in the conversation; never invent or guess an address. "+
        "Do not provide individualized financial advice.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        day=datetime.now(timezone.utc).date().isoformat()
        usage=db.query(AssistantUsage).filter_by(user_id=identity["id"],usage_day=day).first()
        if not usage:
            usage=AssistantUsage(user_id=identity["id"],usage_day=day,request_count=0)
            db.add(usage)
        if usage.request_count>=60:
            raise HTTPException(429,"Daily HUNTX assistant message limit reached.")
        usage.request_count+=1
        db.commit()
        remaining=max(0,60-usage.request_count)
    try:
        result=_json_request("https://api.openai.com/v1/responses","POST",{
            "model":model_name,"instructions":instructions,"input":clean,
            "store":False,"max_output_tokens":650
        },headers={"Authorization":"Bearer "+api_key},timeout=45)
    except Exception as exc:
        raise HTTPException(502,"HUNTX assistant provider request failed: "+str(exc)[:180])
    reply=str(result.get("output_text") or "").strip()
    if not reply:
        fragments=[]
        for output in result.get("output") or []:
            for content in output.get("content") or []:
                if content.get("type")=="output_text" and content.get("text"):
                    fragments.append(content["text"])
        reply="\n".join(fragments).strip()
    if not reply:
        raise HTTPException(502,"HUNTX assistant returned an empty response.")
    return {"ok":True,"reply":reply,"persona":persona,"model":model_name,"remaining_daily_messages":remaining,"token_mints":_extract_solana_mints(reply)}

@app.get("/me/entitlements")
def my_entitlements(identity: dict = Depends(current_user)):
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        return {"id":user.id,"email":user.email,**entitlement(user)}

def _risk_payload(policy):
    return {"max_trade_usd":policy.max_trade_usd,"max_open_positions":policy.max_open_positions,
            "daily_loss_limit_usd":policy.daily_loss_limit_usd,"daily_profit_target_usd":policy.daily_profit_target_usd,
            "unit":"USD",
            "display":{"max_trade":format_usd(policy.max_trade_usd),"daily_loss_limit":format_usd(policy.daily_loss_limit_usd),"daily_profit_target":format_usd(policy.daily_profit_target_usd)},
            "updated_at":policy.updated_at.isoformat() if policy.updated_at else None}

def _premium_user(db, user_id):
    user=db.get(User,user_id)
    if not user or not entitlement(user)["premium_access"]:
        raise HTTPException(403,"An active premium subscription is required for trading controls.")
    return user

def _get_or_create_risk(db,user_id):
    policy=db.query(RiskPolicy).filter_by(user_id=user_id).with_for_update().first()
    if not policy:
        policy=RiskPolicy(user_id=user_id)
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return policy

@app.get("/me/risk-settings")
def get_my_risk_settings(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        policy=db.get(RiskPolicy,identity["id"])
        if not policy:
            return {"ok":True,"configured":False,"unit":"USD","settings":{"max_trade_usd":200.0,"max_open_positions":3,"daily_loss_limit_usd":10.0,"daily_profit_target_usd":20.0,"unit":"USD","display":{"max_trade":format_usd(200.0),"daily_loss_limit":format_usd(10.0),"daily_profit_target":format_usd(20.0)}}}
        return {"ok":True,"configured":True,"settings":_risk_payload(policy)}

@app.put("/me/risk-settings")
def update_my_risk_settings(payload:dict=Body(...),identity:dict=Depends(current_user)):
    try:
        max_trade=parse_usd(payload.get("max_trade_usd"))
        max_positions=int(payload.get("max_open_positions"))
        loss_limit=parse_usd(payload.get("daily_loss_limit_usd"))
        profit_target=parse_usd(payload.get("daily_profit_target_usd"))
    except (TypeError,ValueError,OverflowError):
        raise HTTPException(400,"All four risk settings must be valid positive numbers.")
    if not all(math.isfinite(x) and x>0 for x in (max_trade,loss_limit,profit_target)) or max_positions<1 or str(payload.get("max_open_positions")) not in (str(max_positions),str(max_positions)+".0"):
        raise HTTPException(400,"Risk settings must be finite positive values and open positions must be a positive integer.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        policy=_get_or_create_risk(db,identity["id"])
        policy.max_trade_usd=max_trade
        policy.max_open_positions=max_positions
        policy.daily_loss_limit_usd=loss_limit
        policy.daily_profit_target_usd=profit_target
        policy.updated_at=datetime.now(timezone.utc)
        db.commit()
        db.refresh(policy)
        return {"ok":True,"unit":"USD","settings":_risk_payload(policy)}

@app.get("/me/trading/check")
def check_trade_risk(amount_usd:float=0,identity:dict=Depends(current_user)):
    if not math.isfinite(amount_usd) or amount_usd<=0:
        raise HTTPException(400,"Trade amount must be a positive finite USD value.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        policy,guard=_risk_guard(db,identity["id"],amount_usd)
        return {"ok":True,"allowed":guard["allowed"],"reasons":guard["reasons"],
                "open_positions":guard["open_positions"],"pending_orders":guard["pending_orders"],
                "max_open_positions":guard["max_open_positions"],"amount_usd":amount_usd,
                "max_trade_usd":guard["max_trade_usd"],"realised_pnl_today_usd":guard["realised_pnl_today_usd"],
                "daily_loss_limit_usd":guard["daily_loss_limit_usd"],"daily_profit_target_usd":guard["daily_profit_target_usd"],
                "unit":"USD","display":{"amount":format_usd(amount_usd),"max_trade":format_usd(guard["max_trade_usd"]),
                "daily_loss_limit":format_usd(guard["daily_loss_limit_usd"]),"daily_profit_target":format_usd(guard["daily_profit_target_usd"])},
                "notice":"Pre-trade risk check only. Pending BUY orders count toward the open-position limit. The execution service must call this check immediately before every order; this endpoint does not execute trades."}


SOL_MINT="So11111111111111111111111111111111111111112"
JUPITER_SWAP_V2="https://api.jup.ag/swap/v2"
SOLANA_RPC=os.getenv("SOLANA_RPC_URL","https://api.mainnet-beta.solana.com")

def _json_request(url,method="GET",payload=None,headers=None,timeout=18):
    data=json.dumps(payload).encode() if payload is not None else None
    h={"Accept":"application/json","User-Agent":"HUNTX-AI/1.0"}
    if data is not None: h["Content-Type"]="application/json"
    h.update(headers or {})
    req=Request(url,data=data,headers=h,method=method)
    with urlopen(req,timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))

def _solana_rpc(method,params):
    result=_json_request(SOLANA_RPC,"POST",{"jsonrpc":"2.0","id":1,"method":method,"params":params},timeout=20)
    if result.get("error"): raise RuntimeError(str(result["error"])[:220])
    return result.get("result")

def _dex_pair(mint):
    data=_json_request("https://api.dexscreener.com/tokens/v1/solana/"+mint,timeout=12)
    pairs=data if isinstance(data,list) else []
    return max(pairs,key=lambda p:float((p.get("liquidity") or {}).get("usd") or 0),default=None)

def _sol_usd_price():
    pair=_dex_pair(SOL_MINT)
    price=float((pair or {}).get("priceUsd") or 0)
    if not math.isfinite(price) or price<=0: raise RuntimeError("Could not verify live SOL/USD price.")
    return price

def _risk_guard(db,user_id,amount_usd,exclude_request_id=None,exclude_spider_execution_id=None,exclude_evm_order_id=None):
    policy=_get_or_create_risk(db,user_id)
    now=datetime.now(timezone.utc)
    open_count=db.query(TradeRecord).filter(TradeRecord.user_id==user_id,TradeRecord.status=="OPEN").count()
    pending_manual_query=db.query(TradeIntent).filter(TradeIntent.user_id==user_id,TradeIntent.side=="BUY",TradeIntent.status=="ORDERED",TradeIntent.expires_at>now)
    if exclude_request_id:
        pending_manual_query=pending_manual_query.filter(TradeIntent.request_id!=exclude_request_id)
    pending_auto_query=db.query(SpiderExecution).filter(
        SpiderExecution.user_id==user_id,
        SpiderExecution.side=="BUY",
        SpiderExecution.status.in_(("QUEUED","ORDERED","SUBMITTED","SUBMITTED_UNCONFIRMED")),
    )
    if exclude_spider_execution_id:
        pending_auto_query=pending_auto_query.filter(SpiderExecution.id!=exclude_spider_execution_id)
    pending_evm_query=db.query(EvmTradeOrder).filter(
        EvmTradeOrder.user_id==user_id,
        EvmTradeOrder.side=="BUY",
        EvmTradeOrder.status=="ORDERED",
        EvmTradeOrder.expires_at>now,
    )
    if exclude_evm_order_id:
        pending_evm_query=pending_evm_query.filter(EvmTradeOrder.id!=exclude_evm_order_id)
    pending=pending_manual_query.count()+pending_auto_query.count()+pending_evm_query.count()
    closed=db.query(TradeRecord).filter(TradeRecord.user_id==user_id,TradeRecord.side=="SELL",TradeRecord.closed_at.is_not(None)).all()
    realised=0.0
    for row in closed:
        stamp=row.closed_at
        if stamp and (stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp.astimezone(timezone.utc)).date()==now.date():
            realised+=float(row.pnl_usd or 0)
    reasons=[]
    if amount_usd>policy.max_trade_usd: reasons.append("TRADE_AMOUNT_EXCEEDS_USER_LIMIT")
    if open_count+pending>=policy.max_open_positions: reasons.append("MAX_OPEN_POSITIONS_REACHED")
    if realised<=-policy.daily_loss_limit_usd: reasons.append("DAILY_LOSS_LIMIT_REACHED")
    if realised>=policy.daily_profit_target_usd: reasons.append("DAILY_PROFIT_TARGET_REACHED")
    return policy,{"allowed":not reasons,"reasons":reasons,"open_positions":open_count,"pending_orders":pending,
        "max_open_positions":policy.max_open_positions,"max_trade_usd":float(policy.max_trade_usd),
        "realised_pnl_today_usd":round(realised,8),"daily_loss_limit_usd":policy.daily_loss_limit_usd,
        "daily_profit_target_usd":policy.daily_profit_target_usd}

def _require_fee_chain(chain="solana"):
    try:
        return require_chain_fee_config(chain)
    except FeeNotConfigured as exc:
        raise HTTPException(503,str(exc))
    except ValueError as exc:
        raise HTTPException(400,str(exc))

def _iso(value):
    return value.isoformat() if value else None

def _platform_fee_row_payload(row):
    config = get_chain_fee_config(row.chain)
    return {
        "id": row.id, "trade_id": row.trade_id, "trade_tx_id": row.trade_tx_id, "fee_tx_id": row.fee_tx_id,
        "chain": row.chain, "side": row.side, "source": row.source,
        "fee_bps": FEE_BPS, "fee_percent": FEE_PERCENT,
        "amount_usd": row.amount_usd, "fee_usd": row.fee_usd, "fee_amount": row.fee_amount,
        "currency": row.currency, "token_contract": row.token_contract,
        "receiving_wallet": row.receiving_wallet, "decimals": row.decimals,
        "status": row.status, "collected": row.status=="COLLECTED",
        "onchain_verified": bool(row.onchain_verified), "error": row.error,
        "created_at": _iso(row.created_at), "collected_at": _iso(row.collected_at),
        "display": {"fee_usd": format_usd(row.fee_usd) if row.fee_usd is not None else None},
        "configured": config["configured"],
        "notice": "1% HUNTX platform fee calculated from actual confirmed on-chain execution values. Failed, reverted or cancelled trades are never charged.",
    }

def _pending_solana_fee_transaction(row, payer):
    if row.chain!="solana" or row.status!="PENDING" or not payer:
        return None
    try:
        lamports=int((Decimal(row.fee_amount)*Decimal(10)**int(row.decimals)).to_integral_value(rounding=ROUND_DOWN))
        if lamports<=0:
            return None
        latest=_solana_rpc("getLatestBlockhash",[{"commitment":"confirmed"}])
        blockhash=latest["value"]["blockhash"]
        return build_unsigned_solana_transfer_v0(payer,row.receiving_wallet,lamports,blockhash)
    except Exception:
        return None

def _pending_evm_fee_transaction(row, payer):
    if row.chain not in ("ethereum","bsc") or row.status!="PENDING" or not payer:
        return None
    try:
        fee_atomic=int((Decimal(row.fee_amount)*Decimal(10)**int(row.decimals)).to_integral_value(rounding=ROUND_DOWN))
        if fee_atomic<=0:
            return None
        return evm_engine.build_fee_transfer_transaction(row.chain,fee_atomic,row.receiving_wallet,row.token_contract,payer)
    except Exception:
        return None

def _fee_row_with_transaction(row, payer=None):
    payload=_platform_fee_row_payload(row)
    payload["fee_lamports"]=None
    payload["fee_atomic"]=None
    payload["fee_transaction"]=None
    if row.chain=="solana":
        try:
            payload["fee_lamports"]=int((Decimal(row.fee_amount)*Decimal(10)**int(row.decimals)).to_integral_value(rounding=ROUND_DOWN))
        except Exception:
            payload["fee_lamports"]=None
    elif row.chain in ("ethereum","bsc"):
        try:
            payload["fee_atomic"]=int((Decimal(row.fee_amount)*Decimal(10)**int(row.decimals)).to_integral_value(rounding=ROUND_DOWN))
        except Exception:
            payload["fee_atomic"]=None
    if row.status=="PENDING":
        if row.chain=="solana":
            tx=_pending_solana_fee_transaction(row,payer)
            payload["fee_transaction"]=tx
            if tx is None:
                payload["fee_transaction_error"]="Fee payment transaction could not be prepared. Refresh fees or contact support; no fee is marked collected until it is verified on-chain."
            payload["collection"]="Sign the separate 1% platform fee transaction in Phantom to send the confirmed fee to the configured HUNTX fee wallet."
        elif row.chain in ("ethereum","bsc"):
            tx=_pending_evm_fee_transaction(row,payer)
            payload["fee_transaction"]=tx
            if tx is None:
                payload["fee_transaction_error"]="Fee payment transaction could not be prepared. Refresh fees or contact support; no fee is marked collected until it is verified on-chain."
            payload["collection"]="Sign the separate 1% platform fee transfer in your EVM wallet to send the confirmed fee to the configured HUNTX fee wallet."
    return payload

def _get_or_create_pending_fee(db, user_id, trade_id, trade_tx_id, chain, side, source, amount_usd, fee_amount, fee_usd, config):
    existing=db.query(PlatformFee).filter_by(chain=chain,trade_tx_id=trade_tx_id,side=side).first()
    if existing:
        return existing
    row=PlatformFee(
        user_id=user_id,trade_id=str(trade_id),trade_tx_id=trade_tx_id,chain=chain,side=side,source=source,
        amount_usd=float(amount_usd) if amount_usd is not None else None,
        fee_amount=str(fee_amount),fee_usd=float(fee_usd) if fee_usd is not None else None,
        currency=config["currency"],token_contract=config["token_contract"],
        receiving_wallet=config["receiving_wallet"],decimals=int(config["decimals"]),
        status="PENDING",onchain_verified=False,
    )
    db.add(row)
    db.flush()
    return row

def _manual_fee_for_trade(db, user_id, trade_id, wallet=None, source="MANUAL_PHANTOM"):
    row=db.query(PlatformFee).filter_by(user_id=user_id,trade_id=str(trade_id),source=source).order_by(PlatformFee.id.desc()).first()
    return _fee_row_with_transaction(row,wallet) if row else None

def _fee_configs_by_chain():
    return {item["chain"]:item for item in all_chain_fee_configs()}

def _fee_summary(db, user_id=None):
    query=db.query(PlatformFee)
    if user_id is not None:
        query=query.filter(PlatformFee.user_id==user_id)
    all_rows=query.all()
    collected=[row for row in all_rows if row.status=="COLLECTED"]
    pending=[row for row in all_rows if row.status=="PENDING"]
    by_chain={}
    by_currency={}
    for row in collected:
        entry=by_chain.setdefault(row.chain,{"chain":row.chain,"count":0,"total_fee_usd":0.0,"currencies":{}})
        entry["count"]+=1
        entry["total_fee_usd"]+=float(row.fee_usd or 0)
        currency=entry["currencies"].setdefault(row.currency,{"currency":row.currency,"count":0,"total_fee_amount":"0","total_fee_usd":0.0})
        currency["count"]+=1
        currency["total_fee_amount"]=str(Decimal(currency["total_fee_amount"])+Decimal(str(row.fee_amount)))
        currency["total_fee_usd"]+=float(row.fee_usd or 0)
        top=by_currency.setdefault(row.currency,{"currency":row.currency,"count":0,"total_fee_amount":"0","total_fee_usd":0.0})
        top["count"]+=1
        top["total_fee_amount"]=str(Decimal(top["total_fee_amount"])+Decimal(str(row.fee_amount)))
        top["total_fee_usd"]+=float(row.fee_usd or 0)
    for group in list(by_chain.values())+list(by_currency.values()):
        group["total_fee_usd"]=round(group["total_fee_usd"],2)
        if "currencies" in group:
            for item in group["currencies"].values():
                item["total_fee_usd"]=round(item["total_fee_usd"],2)
    return {
        "ok":True,"fee_bps":FEE_BPS,"fee_percent":FEE_PERCENT,"unit":"USD",
        "total_collected_usd":round(sum(float(row.fee_usd or 0) for row in collected),2),
        "total_collected_count":len(collected),
        "pending_count":len(pending),
        "total_collected_by_chain":[{**v,"currencies":list(v["currencies"].values())} for v in by_chain.values()],
        "total_collected_by_currency":list(by_currency.values()),
        "chains":_fee_configs_by_chain(),
    }

@app.get("/fees/status")
def platform_fee_status():
    return {
        "ok":True,"fee_bps":FEE_BPS,"fee_percent":FEE_PERCENT,
        "rule":"1% of the actual confirmed BUY amount and 1% of the actual confirmed SELL proceeds. Failed, reverted or cancelled trades are never charged. Each trade is charged once.",
        "chains":_fee_configs_by_chain(),
        "notice":"A chain is CONFIGURED only when the project owner supplies its public receiving wallet (and any required fee-token settings) in environment variables. Missing configuration is reported as NOT_CONFIGURED; no fee is claimed as collected.",
    }

@app.get("/me/fees")
def my_platform_fees(limit:int=100, identity:dict=Depends(current_user)):
    limit=max(1,min(int(limit),200))
    with Session(engine) as db:
        rows=db.query(PlatformFee).filter(PlatformFee.user_id==identity["id"]).order_by(PlatformFee.created_at.desc()).limit(limit).all()
        summary=_fee_summary(db, identity["id"])
        return {"ok":True,"count":len(rows),"items":[_platform_fee_row_payload(row) for row in rows],**summary}

@app.get("/admin/fees")
def admin_platform_fees(limit:int=100, identity:dict=Depends(current_user)):
    admin_ids={x.strip() for x in os.getenv("ADMIN_USER_IDS","").split(",") if x.strip()}
    admin_emails={x.strip().lower() for x in os.getenv("ADMIN_EMAILS","").split(",") if x.strip()}
    if not admin_ids and not admin_emails:
        raise HTTPException(503,"Admin fee reporting is NOT CONFIGURED. Set ADMIN_USER_IDS or ADMIN_EMAILS.")
    email=str(identity.get("email") or "").strip().lower()
    if identity["id"] not in admin_ids and (not email or email not in admin_emails):
        raise HTTPException(403,"Admin fee reporting requires an authorized admin account.")
    limit=max(1,min(int(limit),200))
    with Session(engine) as db:
        rows=db.query(PlatformFee).order_by(PlatformFee.created_at.desc()).limit(limit).all()
        return {"ok":True,"count":len(rows),"items":[_platform_fee_row_payload(row) for row in rows],**_fee_summary(db)}

@app.post("/me/trading/fees/collect")
def collect_manual_platform_fee(payload:dict=Body(...), identity:dict=Depends(current_user)):
    trade_id=str(payload.get("trade_id") or "").strip()
    signed_transaction=str(payload.get("signed_transaction") or "").strip()
    if not trade_id:
        raise HTTPException(400,"A trade ID is required to collect the platform fee.")
    with Session(engine) as db:
        row=db.query(PlatformFee).filter_by(user_id=identity["id"],trade_id=trade_id,source="MANUAL_PHANTOM").order_by(PlatformFee.id.desc()).first()
        if not row:
            raise HTTPException(404,"No platform fee record exists for this trade.")
        if row.status=="COLLECTED":
            return {"ok":True,"already_collected":True,"platform_fee":_fee_row_with_transaction(row)}
        if row.chain!="solana":
            raise HTTPException(400,"Only Solana fee collection uses the signed-transaction flow.")
        fee_lamports=int((Decimal(row.fee_amount)*Decimal(10)**int(row.decimals)).to_integral_value(rounding=ROUND_DOWN))
        if fee_lamports<=0:
            raise HTTPException(409,"This trade has no positive platform fee to collect.")
        if len(signed_transaction)<80 or len(signed_transaction)>20000:
            raise HTTPException(400,"The signed 1% platform fee transaction is required.")
        row_id=row.id
        fee_wallet=row.receiving_wallet
    try:
        signature=_solana_rpc("sendTransaction",[signed_transaction,{"encoding":"base64","preflightCommitment":"confirmed"}])
    except Exception as exc:
        raise HTTPException(502,"Could not submit the platform fee transaction: "+str(exc)[:160])
    if not signature:
        raise HTTPException(502,"Solana RPC did not return a fee transaction signature.")
    tx=None
    last_error=None
    for attempt in range(6):
        try:
            tx=_solana_rpc("getTransaction",[signature,{"encoding":"jsonParsed","commitment":"confirmed","maxSupportedTransactionVersion":0}])
            if tx: break
        except Exception as exc:
            last_error=exc
        if attempt<5: time.sleep(1)
    with Session(engine) as db:
        row=db.get(PlatformFee,row_id)
        if not row:
            raise HTTPException(404,"Platform fee record not found.")
        if not tx:
            row.error="Fee transaction was submitted but is not indexed yet. Retry collection shortly."
            db.commit()
            raise HTTPException(409,"The fee transaction was submitted but is not confirmed yet. Retry collection shortly.")
        try:
            received=solana_fee_tx_received_lamports(tx,fee_wallet,fee_lamports)
        except FeeVerificationError as exc:
            row.error=str(exc)[:500]
            db.commit()
            raise HTTPException(409,str(exc))
        existing=db.query(PlatformFee).filter(PlatformFee.chain==row.chain,PlatformFee.fee_tx_id==signature,PlatformFee.id!=row.id).first()
        if existing:
            raise HTTPException(409,"This fee transaction is already recorded for another trade.")
        row.status="COLLECTED"
        row.onchain_verified=True
        row.fee_tx_id=signature
        row.collected_at=datetime.now(timezone.utc)
        row.error=None
        db.commit()
        db.refresh(row)
        return {"ok":True,"already_collected":False,"verified_received_lamports":received,"platform_fee":_fee_row_with_transaction(row)}

@app.post("/me/fees/evm/collect")
def collect_evm_platform_fee(payload:dict=Body(...), identity:dict=Depends(evm_trade_identity)):
    try:
        chain=normalize_chain(payload.get("chain"))
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    if chain not in ("ethereum","bsc"):
        raise HTTPException(400,"Use the Solana fee flow for Solana trades. This endpoint verifies Ethereum and BNB Chain fee payments.")
    side=str(payload.get("side") or "").upper()
    if side not in ("BUY","SELL"):
        raise HTTPException(400,"Side must be BUY or SELL.")
    config=_require_fee_chain(chain)
    trade_tx_id=str(payload.get("trade_tx_id") or "").strip()
    fee_tx_hash=str(payload.get("fee_tx_hash") or "").strip()
    if not trade_tx_id:
        raise HTTPException(400,"The confirmed trade transaction hash is required.")
    if not fee_tx_hash or not evm_engine.is_tx_hash(fee_tx_hash):
        raise HTTPException(400,"A valid 0x-prefixed 32-byte fee transaction hash is required.")
    if fee_tx_hash.lower()==trade_tx_id.lower():
        raise HTTPException(400,"The fee transaction must be separate from the trade transaction.")
    with Session(engine) as db:
        existing=db.query(PlatformFee).filter_by(chain=chain,trade_tx_id=trade_tx_id,side=side).first()
        if existing:
            if existing.source=="EVM_BUYER_WALLET":
                if existing.user_id!=identity["id"]:
                    raise HTTPException(403,"You cannot collect another account's platform fee.")
                if existing.status=="COLLECTED":
                    return {"ok":True,"already_recorded":True,"platform_fee":_platform_fee_row_payload(existing)}
                expected_atomic=int((Decimal(existing.fee_amount)*Decimal(10)**int(existing.decimals)).to_integral_value(rounding=ROUND_DOWN))
                if expected_atomic<=0:
                    raise HTTPException(409,"This trade has no positive platform fee to collect.")
                try:
                    verified=verify_evm_fee_transfer(chain,fee_tx_hash,expected_atomic)
                except FeeNotConfigured as exc:
                    raise HTTPException(503,str(exc))
                except (FeeVerificationError,ValueError) as exc:
                    existing.error=str(exc)[:500]
                    db.commit()
                    raise HTTPException(409,str(exc))
                duplicate_tx=db.query(PlatformFee).filter(PlatformFee.chain==chain,PlatformFee.fee_tx_id==fee_tx_hash,PlatformFee.id!=existing.id).first()
                if duplicate_tx:
                    raise HTTPException(409,"This fee transaction is already recorded for another trade.")
                existing.status="COLLECTED"
                existing.onchain_verified=True
                existing.fee_tx_id=fee_tx_hash
                existing.collected_at=datetime.now(timezone.utc)
                existing.error=None
                db.commit()
                db.refresh(existing)
                return {"ok":True,"already_recorded":False,"verified":verified,"platform_fee":_platform_fee_row_payload(existing)}
            return {"ok":True,"already_recorded":True,"platform_fee":_platform_fee_row_payload(existing)}
        trade_id=str(payload.get("trade_id") or "").strip()
        if not trade_id:
            raise HTTPException(400,"trade_id and the confirmed trade transaction hash are required.")
        try:
            executed_amount=Decimal(str(payload.get("executed_amount")))
            if not executed_amount.is_finite() or executed_amount<=0:
                raise ValueError()
        except Exception:
            raise HTTPException(400,"executed_amount must be the actual confirmed BUY amount or SELL proceeds in the configured fee currency.")
        try:
            fee_amount=calculate_fee_amount(executed_amount,chain)
        except (FeeError,ValueError) as exc:
            raise HTTPException(503 if isinstance(exc,FeeNotConfigured) else 400,str(exc))
        fee_atomic=int((fee_amount*Decimal(10)**int(config["decimals"])).to_integral_value(rounding=ROUND_DOWN))
        if fee_atomic<=0:
            raise HTTPException(400,"The executed amount is below the minimum fee unit.")
        price_usd=None
        if payload.get("price_usd") is not None:
            try:
                price=Decimal(str(payload.get("price_usd")))
                if not price.is_finite() or price<=0: raise ValueError()
                price_usd=price
            except Exception:
                raise HTTPException(400,"price_usd must be a positive number when supplied.")
        fee_usd=calculate_fee_usd(fee_amount,price_usd) if price_usd is not None else None
        amount_usd=float(executed_amount*price_usd) if price_usd is not None else None
    try:
        verified=verify_evm_fee_transfer(chain,fee_tx_hash,fee_atomic)
    except FeeNotConfigured as exc:
        raise HTTPException(503,str(exc))
    except (FeeVerificationError,ValueError) as exc:
        raise HTTPException(409,str(exc))
    with Session(engine) as db:
        existing=db.query(PlatformFee).filter_by(chain=chain,trade_tx_id=trade_tx_id,side=side).first()
        if existing:
            return {"ok":True,"already_recorded":True,"platform_fee":_platform_fee_row_payload(existing)}
        duplicate_tx=db.query(PlatformFee).filter_by(chain=chain,fee_tx_id=fee_tx_hash).first()
        if duplicate_tx:
            raise HTTPException(409,"This fee transaction is already recorded for another trade.")
        row=PlatformFee(
            user_id=identity["id"],trade_id=trade_id,trade_tx_id=trade_tx_id,fee_tx_id=fee_tx_hash,
            chain=chain,side=side,source="EVM_TRADE",
            amount_usd=amount_usd,fee_amount=str(fee_amount),fee_usd=fee_usd,
            currency=config["currency"],token_contract=config["token_contract"],
            receiving_wallet=config["receiving_wallet"],decimals=int(config["decimals"]),
            status="COLLECTED",onchain_verified=True,collected_at=datetime.now(timezone.utc),
        )
        db.add(row)
        try:
            db.commit()
        except Exception:
            db.rollback()
            existing=db.query(PlatformFee).filter_by(chain=chain,trade_tx_id=trade_tx_id,side=side).first()
            if existing:
                return {"ok":True,"already_recorded":True,"platform_fee":_platform_fee_row_payload(existing)}
            raise HTTPException(409,"Platform fee could not be recorded; it may already exist.")
        db.refresh(row)
        return {"ok":True,"already_recorded":False,"verified":verified,"platform_fee":_platform_fee_row_payload(row)}

@app.get("/trading/evm/status")
def evm_trading_status():
    chains={chain:evm_engine.get_evm_trade_status(chain) for chain in evm_engine.EVM_CHAIN_KEYS}
    return {
        "ok":True,
        "chains":chains,
        "wallet_authorization":"Every Ethereum and BNB Chain transaction is signed and broadcast only by the buyer's own EVM wallet (EIP-1193). HUNTX never receives a private key or seed phrase. The backend verifies the confirmed receipt, sender wallet, transaction target, calldata, value and token transfer logs before it records a trade or calculates the 1% fee.",
        "router":"0x AllowanceHolder Swap API v2",
        "trade_page":"/evm-trade.html",
        "fee_rule":"1% of the actual confirmed BUY amount or SELL proceeds. Failed, reverted or cancelled transactions are never charged. Each trade is charged once.",
        "notice":"A chain reports NOT_CONFIGURED until its owner-supplied fee wallet, RPC URL and the 0x quote API key are valid. No trade or fee is faked when configuration is missing.",
    }

@app.get("/evm-trade.html", include_in_schema=False)
def evm_trade_page():
    page_path=Path(__file__).with_name("evm_trade.html")
    if not page_path.exists():
        raise HTTPException(404,"EVM trade page is not available in this deployment.")
    return HTMLResponse(page_path.read_text(encoding="utf-8"),headers={"Cache-Control":"no-store"})

@app.post("/me/trading/evm/handoff")
def create_evm_trade_handoff(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        code=secrets.token_urlsafe(32)
        expires=datetime.now(timezone.utc)+timedelta(minutes=5)
        row=EvmWalletSession(user_id=identity["id"],code_hash=hashlib.sha256(code.encode()).hexdigest(),expires_at=expires)
        db.add(row)
        db.commit()
    return {"ok":True,"code":code,"expires_at":expires.isoformat(),"trade_page_path":"/evm-trade.html",
            "notice":"Open the HUNTX EVM trade page in your own wallet browser. The handoff code is single-use and expires in 5 minutes."}

@app.post("/trading/evm/handoff/exchange")
def exchange_evm_trade_handoff(payload:dict=Body(...)):
    code=str(payload.get("code") or "").strip()
    if len(code)<20 or len(code)>200:
        raise HTTPException(400,"A valid handoff code is required.")
    digest=hashlib.sha256(code.encode()).hexdigest()
    now=datetime.now(timezone.utc)
    with Session(engine) as db:
        row=db.query(EvmWalletSession).filter_by(code_hash=digest).with_for_update().first()
        if not row:
            raise HTTPException(404,"This EVM trade handoff is unknown. Start again from the HUNTX app.")
        expires=row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)
        if expires<=now:
            raise HTTPException(410,"This EVM trade handoff has expired. Start again from the HUNTX app.")
        if row.session_hash:
            raise HTTPException(409,"This EVM trade handoff was already used. Start again from the HUNTX app.")
        token=secrets.token_urlsafe(32)
        row.session_hash=hashlib.sha256(token.encode()).hexdigest()
        row.session_expires_at=now+timedelta(minutes=30)
        db.commit()
        return {"ok":True,"session_token":token,"expires_at":row.session_expires_at.isoformat()}

def _evm_platform_fee_preview(chain, side, native_atomic, native_price_usd, wallet, fee_config, slippage_bps):
    if int(native_atomic)<=0:
        raise HTTPException(400,"Trade amount is below the minimum platform fee unit.")
    try:
        basis_amount,basis_price,conversion=evm_engine.fee_currency_basis_from_native(chain,native_atomic,wallet,fee_config,slippage_bps,native_price_usd)
    except (EvmNotConfigured,FeeNotConfigured) as exc:
        raise HTTPException(503,str(exc))
    except Exception as exc:
        raise HTTPException(502,"Could not price the 1% platform fee: "+str(exc)[:160])
    preview=fee_preview(chain,side,basis_amount,basis_price,estimated=True)
    preview["receiving_wallet"]=fee_config["receiving_wallet"]
    preview["configured"]=True
    preview["status"]="CONFIGURED"
    preview["fee_currency_basis_amount"]=format(basis_amount,"f")
    preview["calculation_basis"]="1% of the actual confirmed "+("BUY amount" if side=="BUY" else "SELL proceeds")+" in "+str(fee_config["currency"])+", excluding network gas; the final amount is fixed on-chain confirmation"
    if conversion.get("converted"):
        preview["conversion"]=conversion
    return preview,conversion

@app.post("/me/trading/evm/order")
def create_evm_trading_order(payload:dict=Body(...), identity:dict=Depends(evm_trade_identity)):
    try:
        chain=evm_engine.evm_chain(payload.get("chain"))
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    execution=evm_engine.get_evm_trade_status(chain)
    fee_config=_require_fee_chain(chain)
    if not execution["configured"]:
        raise HTTPException(503,"EVM trade execution for "+chain+" is NOT CONFIGURED"+(": "+execution["reason"] if execution.get("reason") else "."))
    wallet=str(payload.get("wallet_address") or "").strip()
    token=str(payload.get("token_address") or "").strip()
    if not evm_engine.is_address(wallet):
        raise HTTPException(400,"Connect a valid Ethereum or BNB Chain wallet address.")
    if not evm_engine.is_address(token):
        raise HTTPException(400,"Enter a valid ERC-20 or BEP-20 token contract address.")
    chain_flags=evm_engine.chain_config(chain)
    if token.lower() in (evm_engine.NATIVE_PSEUDO.lower(),chain_flags["wrapped_native"].lower()):
        raise HTTPException(400,"Choose a token contract other than the native or wrapped native asset.")
    side=str(payload.get("side") or "BUY").upper()
    if side not in ("BUY","SELL"):
        raise HTTPException(400,"Side must be BUY or SELL.")
    try:
        slippage=evm_engine.slippage_bps(payload.get("slippage_bps"))
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    with Session(engine) as db:
        _premium_user(db,identity["id"])
    buy_amount=None
    if side=="BUY":
        try:
            buy_amount=Decimal(str(payload.get("amount_usd")))
        except (InvalidOperation,TypeError):
            raise HTTPException(400,"Enter a valid USD buy amount.")
        if not buy_amount.is_finite() or buy_amount<=0:
            raise HTTPException(400,"Buy amount must be positive.")
        with Session(engine) as db:
            _,guard=_risk_guard(db,identity["id"],float(buy_amount))
            if not guard["allowed"]:
                raise HTTPException(409,{"message":"Trade blocked by your risk settings.","risk":guard})
    try:
        if not evm_engine.has_code(chain,token):
            raise HTTPException(400,"No ERC-20 or BEP-20 token contract exists at this address on "+execution["name"]+".")
        decimals=evm_engine.erc20_decimals(chain,token)
    except HTTPException:
        raise
    except EvmNotConfigured as exc:
        raise HTTPException(503,str(exc))
    except Exception as exc:
        raise HTTPException(502,"Could not verify the token contract on-chain: "+str(exc)[:160])
    try:
        native_price=evm_engine.fetch_native_usd_price(chain)
    except Exception as exc:
        raise HTTPException(502,"Could not verify live "+execution["native_currency"]+"/USD price: "+str(exc)[:160])
    metadata=evm_engine.fetch_token_metadata(chain,token)
    symbol=str(metadata.get("symbol") or "TOKEN")[:40]
    name=str(metadata.get("name") or symbol)[:120]
    logo=metadata.get("logo")
    pool=metadata.get("pool_address")
    if side=="BUY":
        amount=buy_amount
        native_atomic=int((amount/Decimal(str(native_price))*Decimal(10**18)).to_integral_value(rounding=ROUND_DOWN))
        if native_atomic<=0:
            raise HTTPException(400,"Buy amount is below the minimum transaction size.")
        amount_usd=float(amount)
        token_amount_atomic="0"
        sell_token,buy_token,sell_amount=evm_engine.NATIVE_PSEUDO,token,str(native_atomic)
    else:
        try:
            token_amount=Decimal(str(payload.get("token_amount")))
        except (InvalidOperation,TypeError):
            raise HTTPException(400,"Enter a valid token amount to sell.")
        if not token_amount.is_finite() or token_amount<=0:
            raise HTTPException(400,"Token amount must be positive.")
        token_atomic=int((token_amount*(Decimal(10)**decimals)).to_integral_value(rounding=ROUND_DOWN))
        if token_atomic<=0:
            raise HTTPException(400,"Sell amount is below token precision.")
        try:
            balance=evm_engine.erc20_balance_of(chain,token,wallet)
        except Exception as exc:
            raise HTTPException(502,"Could not verify wallet token balance: "+str(exc)[:160])
        if token_atomic>balance:
            raise HTTPException(400,"The connected wallet does not hold enough of this token.")
        token_amount_atomic=str(token_atomic)
        amount_usd=0.0
        native_atomic=0
        sell_token,buy_token,sell_amount=token,evm_engine.NATIVE_PSEUDO,str(token_atomic)
    try:
        quote=evm_engine.get_swap_quote(chain,sell_token,buy_token,sell_amount,wallet,slippage)
    except EvmNotConfigured as exc:
        raise HTTPException(503,str(exc))
    except Exception as exc:
        raise HTTPException(409,"No executable 0x swap route is available for this token right now: "+str(exc)[:180])
    quote_tx=quote["transaction"]
    quote_value=evm_engine.to_int(quote_tx.get("value"),0)
    if side=="BUY":
        if int(quote["sell_amount"])!=native_atomic or quote_value!=native_atomic:
            raise HTTPException(409,"The 0x quote transaction does not match the requested buy amount.")
    else:
        if int(quote["sell_amount"])!=int(token_amount_atomic) or quote_value!=0:
            raise HTTPException(409,"The 0x quote transaction does not match the requested sell amount.")
    if side=="SELL" and quote.get("allowance_issue"):
        spender=quote["allowance_issue"].get("spender")
        if not evm_engine.is_address(spender):
            raise HTTPException(502,"The 0x quote returned an invalid token allowance target.")
        approval_tx=evm_engine.build_approval_transaction(chain,token,spender,int(token_amount_atomic),wallet)
        preview,_=_evm_platform_fee_preview(chain,"SELL",int(quote["buy_amount"]),native_price,wallet,fee_config,slippage)
        return {"ok":True,"status":"APPROVAL_REQUIRED","chain":chain,"chain_id":evm_engine.chain_config(chain)["chain_id"],
            "wallet_address":wallet,"token_address":token,"token_symbol":symbol,"token_name":name,"token_decimals":decimals,
            "side":"SELL","native_currency":execution["native_currency"],"native_price_usd":native_price,
            "approval_transaction":approval_tx,
            "approval":{"token_address":token,"spender":spender,"amount_atomic":str(token_amount_atomic),
                "notice":"Approve exactly this token amount in your own wallet, wait for the approval transaction to be confirmed, then request a fresh SELL order."},
            "platform_fee":preview,
            "platform_fee_notice":"A 1% HUNTX platform fee applies to this confirmed trade. No swap transaction is ready until the buyer wallet approves this exact token amount."}
    if side=="BUY":
        preview,_=_evm_platform_fee_preview(chain,"BUY",native_atomic,native_price,wallet,fee_config,slippage)
        estimated_native_out=int(quote["buy_amount"])
    else:
        estimated_native_out=int(quote["buy_amount"])
        preview,_=_evm_platform_fee_preview(chain,"SELL",estimated_native_out,native_price,wallet,fee_config,slippage)
        amount_usd=float((Decimal(estimated_native_out)/Decimal(10**18))*Decimal(str(native_price)))
    now=datetime.now(timezone.utc)
    expires=now+timedelta(minutes=3)
    quote_expiration=quote.get("expiration")
    if quote_expiration:
        if quote_expiration.tzinfo is None: quote_expiration=quote_expiration.replace(tzinfo=timezone.utc)
        if quote_expiration<=now+timedelta(seconds=5):
            raise HTTPException(409,"The 0x quote has expired. Request a fresh EVM order.")
        expires=min(expires,quote_expiration)
    order_id=str(uuid.uuid4())
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        if side=="BUY":
            _,guard=_risk_guard(db,identity["id"],amount_usd)
            if not guard["allowed"]:
                raise HTTPException(409,{"message":"Trade blocked by your risk settings.","risk":guard})
        order=EvmTradeOrder(order_id=order_id,user_id=identity["id"],chain=chain,wallet_address=wallet,token_address=token,
            side=side,amount_usd=amount_usd,native_amount_atomic=str(native_atomic),token_amount_atomic=str(token_amount_atomic),
            token_decimals=decimals,native_price_usd=native_price,symbol=symbol,name=name,logo=logo,pool_address=pool,
            router=quote["router"],quote_to=quote_tx["to"],quote_data=quote_tx["data"],quote_value=str(quote_value),
            quote_sell_amount=quote["sell_amount"],quote_min_buy_amount=quote["min_buy_amount"],quote_buy_amount=quote["buy_amount"],
            quote_expiration=quote_expiration,slippage_bps=slippage,status="ORDERED",expires_at=expires)
        db.add(order)
        db.commit()
    return {"ok":True,"order_id":order_id,"status":"ORDERED","expires_at":expires.isoformat(),"chain":chain,
        "chain_id":evm_engine.chain_config(chain)["chain_id"],"router":quote["router"],"wallet_address":wallet,
        "token_address":token,"side":side,"token_symbol":symbol,"token_name":name,"token_logo":logo,
        "token_decimals":decimals,"native_currency":execution["native_currency"],"native_price_usd":native_price,
        "amount_usd":amount_usd,"token_amount_atomic":str(token_amount_atomic),"native_amount_atomic":str(native_atomic),
        "quote":{"sell_token":sell_token,"buy_token":buy_token,"sell_amount":quote["sell_amount"],
            "buy_amount":quote["buy_amount"],"min_buy_amount":quote["min_buy_amount"],"slippage_bps":slippage,
            "expires_at":quote_expiration.isoformat() if quote_expiration else None},
        "swap_transaction":evm_engine.unsigned_swap_transaction(chain,quote,wallet),
        "wallet_authorization":"Sign and send this transaction with your own EVM wallet. HUNTX never receives your private key.",
        "platform_fee":preview,
        "platform_fee_notice":"A 1% HUNTX platform fee applies to this confirmed trade. It is shown here before you approve the swap. The final fee is calculated from actual confirmed on-chain execution values and collected in a separate verified transfer after confirmation; network gas is separate."}

@app.post("/me/trading/evm/cancel")
def cancel_evm_trading_order(payload:dict=Body(...), identity:dict=Depends(evm_trade_identity)):
    order_id=str(payload.get("order_id") or "").strip()
    if not order_id:
        raise HTTPException(400,"Order ID is required.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        order=db.query(EvmTradeOrder).filter_by(order_id=order_id,user_id=identity["id"]).with_for_update().first()
        if not order:
            raise HTTPException(404,"EVM trading order not found.")
        if order.status=="ORDERED":
            order.status="CANCELLED"
            db.commit()
        return {"ok":True,"order_id":order_id,"status":order.status}

@app.post("/me/trading/evm/confirm")
def confirm_evm_trading_order(payload:dict=Body(...), identity:dict=Depends(evm_trade_identity)):
    order_id=str(payload.get("order_id") or "").strip()
    tx_hash=str(payload.get("tx_hash") or "").strip()
    if not order_id or not evm_engine.is_tx_hash(tx_hash):
        raise HTTPException(400,"A valid EVM order ID and 0x-prefixed 32-byte transaction hash are required.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        order=db.query(EvmTradeOrder).filter_by(order_id=order_id,user_id=identity["id"]).first()
        if not order:
            raise HTTPException(404,"EVM trading order not found for this account.")
        existing=db.query(TradeRecord).filter_by(external_id=order_id).first()
        if existing:
            return {"ok":True,"already_recorded":True,"trade_id":existing.id,"status":existing.status,
                "chain":order.chain,"tx_hash":existing.tx_signature,
                "platform_fee":_manual_fee_for_trade(db,identity["id"],existing.id,order.wallet_address,"EVM_BUYER_WALLET")}
        if order.status!="ORDERED":
            raise HTTPException(410,"This EVM order is not active ("+str(order.status)+").")
        expires=order.expires_at if order.expires_at.tzinfo else order.expires_at.replace(tzinfo=timezone.utc)
        if expires<datetime.now(timezone.utc):
            raise HTTPException(410,"This EVM order has expired. Request a fresh order.")
        chain=order.chain
        _require_fee_chain(chain)
        snapshot={"user_id":order.user_id,"wallet":order.wallet_address,"token":order.token_address,"side":order.side,
            "token_amount_atomic":int(order.token_amount_atomic),"token_decimals":int(order.token_decimals),
            "native_price_usd":float(order.native_price_usd),"slippage_bps":int(order.slippage_bps),
            "symbol":order.symbol,"name":order.name,"logo":order.logo,"pool_address":order.pool_address,
            "quote":{"to":order.quote_to,"data":order.quote_data,"value":order.quote_value,"min_buy_amount":order.quote_min_buy_amount}}
    try:
        trace=evm_engine.verify_confirmed_swap(chain,snapshot["quote"],snapshot["wallet"],snapshot["token"],
            snapshot["side"],snapshot["token_amount_atomic"],snapshot["token_decimals"],tx_hash)
    except EvmPending as exc:
        raise HTTPException(409,str(exc))
    except EvmAuthorizationError as exc:
        raise HTTPException(403,str(exc))
    except EvmNotConfigured as exc:
        raise HTTPException(503,str(exc))
    except EvmVerificationError as exc:
        raise HTTPException(409,str(exc))
    except Exception as exc:
        raise HTTPException(502,"Could not verify the confirmed transaction: "+str(exc)[:160])
    actual_token_atomic=int(trace["token_amount_atomic"])
    qty=float(Decimal(actual_token_atomic)/Decimal(10)**snapshot["token_decimals"])
    if not math.isfinite(qty) or qty<=0:
        raise HTTPException(409,"Could not verify the executed token quantity.")
    native_basis_atomic=int(trace["native_basis_atomic"])
    native_basis=Decimal(native_basis_atomic)/Decimal(10**18)
    usd_value=float(native_basis*Decimal(str(snapshot["native_price_usd"])))
    if not math.isfinite(usd_value) or usd_value<=0:
        raise HTTPException(409,"Could not verify the executed trade value.")
    price=usd_value/qty
    try:
        fee_config=require_chain_fee_config(chain)
        fee_basis_amount,fee_currency_price_usd,conversion=evm_engine.fee_currency_basis_from_native(
            chain,native_basis_atomic,snapshot["wallet"],fee_config,snapshot["slippage_bps"],snapshot["native_price_usd"])
        fee_amount=calculate_fee_amount(fee_basis_amount,chain)
    except FeeNotConfigured as exc:
        raise HTTPException(503,str(exc))
    except Exception as exc:
        raise HTTPException(502,"Could not calculate the platform fee from the configured fee currency; no trade was recorded yet. Retry confirmation: "+str(exc)[:160])
    fee_atomic=int((fee_amount*Decimal(10)**int(fee_config["decimals"])).to_integral_value(rounding=ROUND_DOWN))
    fee_usd=calculate_fee_usd(fee_amount,fee_currency_price_usd)
    fee_amount_text=format(fee_amount,"f")
    with Session(engine) as db:
        order=db.query(EvmTradeOrder).filter_by(order_id=order_id,user_id=identity["id"]).with_for_update().first()
        if not order:
            raise HTTPException(404,"EVM trading order not found for this account.")
        existing=db.query(TradeRecord).filter_by(external_id=order_id).first()
        if existing:
            return {"ok":True,"already_recorded":True,"trade_id":existing.id,"status":existing.status,
                "chain":order.chain,"tx_hash":existing.tx_signature,
                "platform_fee":_manual_fee_for_trade(db,identity["id"],existing.id,snapshot["wallet"],"EVM_BUYER_WALLET")}
        if order.status!="ORDERED":
            raise HTTPException(409,"EVM order intent was already processed.")
        duplicate_trade=db.query(TradeRecord).filter(TradeRecord.chain_id==chain,TradeRecord.tx_signature==tx_hash.lower()).first()
        duplicate_order=db.query(EvmTradeOrder).filter(EvmTradeOrder.tx_hash==tx_hash.lower(),EvmTradeOrder.id!=order.id).first()
        if duplicate_trade or duplicate_order:
            raise HTTPException(409,"This transaction hash is already recorded for another trade.")
        now=datetime.now(timezone.utc)
        if snapshot["side"]=="BUY":
            record=TradeRecord(user_id=identity["id"],external_id=order_id,symbol=snapshot["symbol"] or "TOKEN",name=snapshot["name"],
                logo=snapshot["logo"],chain_id=chain,token_address=snapshot["token"],pool_address=snapshot["pool_address"],
                side="BUY",status="OPEN",entry_price=price,quantity=qty,pnl_usd=None,tx_signature=tx_hash.lower(),opened_at=now)
        else:
            buys=db.query(TradeRecord).filter(TradeRecord.user_id==identity["id"],TradeRecord.chain_id==chain,
                TradeRecord.token_address==snapshot["token"],TradeRecord.side=="BUY",TradeRecord.status=="OPEN",
                TradeRecord.quantity>0).order_by(TradeRecord.opened_at.asc()).with_for_update().all()
            remaining=qty
            cost=0.0
            matched=0.0
            for buy in buys:
                available=float(buy.quantity or 0)
                take=min(remaining,available)
                if take<=0: continue
                cost+=take*float(buy.entry_price or 0)
                matched+=take
                remaining-=take
                buy.quantity=max(0.0,available-take)
                if buy.quantity<=1e-12:
                    buy.quantity=0.0
                    buy.status="CLOSED"
                    buy.closed_at=now
                if remaining<=1e-12: break
            pnl=(usd_value-cost*(qty/matched)) if matched>0 and remaining<=1e-12 else None
            record=TradeRecord(user_id=identity["id"],external_id=order_id,symbol=snapshot["symbol"] or "TOKEN",name=snapshot["name"],
                logo=snapshot["logo"],chain_id=chain,token_address=snapshot["token"],pool_address=snapshot["pool_address"],
                side="SELL",status="CLOSED",entry_price=(cost/matched if matched>0 else None),exit_price=price,
                quantity=qty,pnl_usd=pnl,tx_signature=tx_hash.lower(),opened_at=now,closed_at=now)
        db.add(record)
        db.flush()
        platform_fee_row=None
        if fee_atomic>0:
            platform_fee_row=_get_or_create_pending_fee(db,identity["id"],str(record.id),tx_hash.lower(),chain,
                snapshot["side"],"EVM_BUYER_WALLET",usd_value,fee_amount_text,fee_usd,fee_config)
        order.status="CONFIRMED"
        order.tx_hash=tx_hash.lower()
        order.trade_id=record.id
        order.confirmed_at=now
        order.error=None
        db.commit()
        db.refresh(record)
        if platform_fee_row: db.refresh(platform_fee_row)
        response={"ok":True,"already_recorded":False,"trade_id":record.id,"side":snapshot["side"],"status":record.status,
            "quantity":qty,"entry_price":record.entry_price,"exit_price":record.exit_price,"pnl_usd":record.pnl_usd,
            "tx_hash":tx_hash.lower(),"chain":chain,"chain_id":evm_engine.chain_config(chain)["chain_id"],
            "explorer_url":evm_engine.explorer_tx_url(chain,tx_hash.lower()),
            "token_symbol":snapshot["symbol"] or "TOKEN","token_address":snapshot["token"],
            "verified_execution":{"token_amount_atomic":trace["token_amount_atomic"],"token_decimals":snapshot["token_decimals"],
                "native_basis_atomic":trace["native_basis_atomic"],"native_currency":trace["native_currency"],
                "native_usd_value":usd_value,"sender":trace["sender"],"block_number":trace["block_number"],
                "confirmations":trace["confirmations"],"token_transfer_count":trace["token_transfer_count"]},
            "fee_conversion":conversion,
            "platform_fee":_fee_row_with_transaction(platform_fee_row,snapshot["wallet"]) if platform_fee_row else None}
        _send_push_to_user(identity["id"],"HUNTX · EVM trade confirmed",
            snapshot["side"]+" "+str(snapshot["symbol"] or "TOKEN")+" · confirmed on "+evm_engine.chain_config(chain)["name"],
            {"type":"evm_trade","chain":chain,"tx_hash":tx_hash.lower(),"token_address":snapshot["token"]})
        return response

@app.get("/me/trading/status")
def trading_status(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        wallet=db.get(SpiderWallet,identity["id"])
        automation=db.get(SpiderAutomation,identity["id"])
        heartbeat=db.get(WorkerHeartbeat,"huntx-background")
        heartbeat_time=heartbeat.last_seen_at if heartbeat else None
        if heartbeat_time and heartbeat_time.tzinfo is None:
            heartbeat_time=heartbeat_time.replace(tzinfo=timezone.utc)
        worker_healthy=bool(
            heartbeat and heartbeat.spider_enabled and heartbeat_time and
            (datetime.now(timezone.utc)-heartbeat_time).total_seconds()<=180
        )
        provider_configured=all(os.getenv(k,"").strip() for k in (
            "PRIVY_APP_ID","PRIVY_APP_SECRET","PRIVY_SOLANA_POLICY_ID","JUPITER_API_KEY","SOLANA_RPC_URL"
        ))
        worker_enabled=os.getenv("SPIDER_WORKER_ENABLED","").lower()=="true"
        wallet_ready=bool(wallet and wallet.status=="ACTIVE")
        auto_ready=bool(provider_configured and worker_enabled and worker_healthy and wallet_ready)
        return {
            "ok":True,"chain":"solana-mainnet","router":"Jupiter Swap API v2",
            "manual_wallet_signing":"PHANTOM_USER_APPROVAL_REQUIRED",
            "manual_execution":"available_when_phantom_sdk_and_provider_access_are_configured",
            "automatic_background_execution":bool(automation and automation.enabled and auto_ready),
            "automatic_trading_enabled":bool(automation and automation.enabled),
            "automatic_execution_ready":auto_ready,
            "spider_wallet_ready":wallet_ready,
            "provider_configured":provider_configured,
            "worker_configured":worker_enabled,
            "worker_healthy":worker_healthy,
            "automation_enabled":bool(automation and automation.enabled),
            "notice":"Manual Phantom swaps require explicit wallet approval. Spider Wallet automation is available only when its managed wallet, signing policy, provider credentials and healthy background worker are all verified. No trade is reported as confirmed until Solana on-chain effects are checked."
        }

@app.post("/me/trading/order")
def create_trading_order(payload:dict=Body(...),identity:dict=Depends(current_user)):
    wallet=str(payload.get("wallet_address") or "")
    mint=str(payload.get("token_mint") or "")
    side=str(payload.get("side") or "BUY").upper()
    if not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}",wallet) or not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}",mint):
        raise HTTPException(400,"Enter a valid Solana wallet address and token mint.")
    if mint==SOL_MINT: raise HTTPException(400,"Choose a token mint other than wrapped SOL.")
    if side not in ("BUY","SELL"): raise HTTPException(400,"Side must be BUY or SELL.")
    fee_config=_require_fee_chain("solana")
    try:
        supply=_solana_rpc("getTokenSupply",[mint,{"commitment":"confirmed"}])
        decimals=int(supply["value"]["decimals"])
        if decimals<0 or decimals>18: raise ValueError("unsupported decimals")
        sol_price=_sol_usd_price()
    except Exception as exc:
        raise HTTPException(502,"Could not verify current SOL/USD market data: "+str(exc)[:160])
    try:
        pair=_dex_pair(mint)
    except Exception:
        pair=None
    symbol=((pair or {}).get("baseToken") or {}).get("symbol") or "TOKEN"
    name=((pair or {}).get("baseToken") or {}).get("name") or symbol
    logo=((pair or {}).get("info") or {}).get("imageUrl")
    pool=(pair or {}).get("pairAddress")
    if side=="BUY":
        try: amount=Decimal(str(payload.get("amount_usd")))
        except (InvalidOperation,TypeError): raise HTTPException(400,"Enter a valid USD buy amount.")
        if not amount.is_finite() or amount<=0: raise HTTPException(400,"Buy amount must be positive.")
        with Session(engine) as db:
            _premium_user(db,identity["id"])
            _,guard=_risk_guard(db,identity["id"],float(amount))
            if not guard["allowed"]: raise HTTPException(409,{"message":"Trade blocked by your risk settings.","risk":guard})
        lamports=int((amount/Decimal(str(sol_price))*Decimal(1000000000)).to_integral_value(rounding=ROUND_DOWN))
        if lamports<10000: raise HTTPException(400,"Buy amount is below the minimum transaction size.")
        input_mint,output_mint,atomic=SOL_MINT,mint,str(lamports)
        amount_usd=float(amount)
    else:
        try: token_amount=Decimal(str(payload.get("token_amount")))
        except (InvalidOperation,TypeError): raise HTTPException(400,"Enter a valid token amount to sell.")
        if not token_amount.is_finite() or token_amount<=0: raise HTTPException(400,"Token amount must be positive.")
        atomic=str(int((token_amount*(Decimal(10)**decimals)).to_integral_value(rounding=ROUND_DOWN)))
        if int(atomic)<=0: raise HTTPException(400,"Sell amount is below token precision.")
        try:
            accounts=_solana_rpc("getTokenAccountsByOwner",[wallet,{"mint":mint},{"encoding":"jsonParsed","commitment":"confirmed"}])
            owned=sum(Decimal(str(x["account"]["data"]["parsed"]["info"]["tokenAmount"].get("amount") or "0")) for x in accounts.get("value",[]))
        except Exception as exc:
            raise HTTPException(502,"Could not verify wallet token balance: "+str(exc)[:120])
        if Decimal(atomic)>owned: raise HTTPException(400,"The connected wallet does not hold enough of this token.")
        input_mint,output_mint=mint,SOL_MINT
        amount_usd=0.0
    params={"inputMint":input_mint,"outputMint":output_mint,"amount":atomic,"taker":wallet}
    headers={}
    if os.getenv("JUPITER_API_KEY"): headers["x-api-key"]=os.getenv("JUPITER_API_KEY")
    try:
        order=_json_request(JUPITER_SWAP_V2+"/order?"+urlencode(params),headers=headers,timeout=25)
    except Exception as exc:
        raise HTTPException(502,"Jupiter could not prepare this swap: "+str(exc)[:180])
    if not order.get("transaction") or not order.get("requestId"):
        raise HTTPException(409,"No executable Jupiter route is available for this token right now. This can happen with tokens still on an unsupported launch curve.")
    if side=="BUY":
        platform_fee=fee_preview("solana","BUY",Decimal(lamports)/Decimal(1_000_000_000),sol_price,estimated=True)
        platform_fee["calculation_basis"]="1% of the actual confirmed SOL spent on the BUY, excluding network gas"
    else:
        try:
            expected_sell_sol=Decimal(str(order.get("outAmount") or "0"))/Decimal(1_000_000_000)
        except (InvalidOperation,TypeError,ValueError):
            expected_sell_sol=None
        platform_fee=fee_preview("solana","SELL",expected_sell_sol if expected_sell_sol and expected_sell_sol>0 else None,sol_price,estimated=True)
        platform_fee["calculation_basis"]="1% of the actual confirmed SOL sell proceeds, excluding network gas; final amount is fixed on-chain confirmation"
    platform_fee["receiving_wallet"]=fee_config["receiving_wallet"]
    platform_fee["configured"]=True
    platform_fee["status"]="CONFIGURED"
    expires=datetime.now(timezone.utc)+timedelta(minutes=3)
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        if side=="BUY":
            _,guard=_risk_guard(db,identity["id"],amount_usd)
            if not guard["allowed"]: raise HTTPException(409,{"message":"Trade blocked by your risk settings.","risk":guard})
        intent=TradeIntent(user_id=identity["id"],request_id=str(order["requestId"]),wallet_address=wallet,token_mint=mint,side=side,
            amount_usd=amount_usd,amount_atomic=atomic,token_decimals=decimals,sol_price_usd=sol_price,symbol=symbol,name=name,logo=logo,pool_address=pool,
            status="ORDERED",expires_at=expires)
        db.add(intent)
        try: db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(409,"This Jupiter order has already been used. Request a fresh order.")
    return {"ok":True,"request_id":order["requestId"],"transaction":order["transaction"],"router":order.get("router"),
        "input_mint":input_mint,"output_mint":output_mint,"input_amount":order.get("inAmount"),"output_amount":order.get("outAmount"),
        "fee_bps":order.get("feeBps"),"token_symbol":symbol,"token_name":name,"token_logo":logo,"token_mint":mint,
        "side":side,"expires_at":expires.isoformat(),"signing":"Sign this transaction in your own wallet. HUNTX never receives your private key.",
        "platform_fee":platform_fee,
        "platform_fee_notice":"A 1% HUNTX platform fee applies to this confirmed trade. It is shown here before you approve the swap. The final fee is calculated from actual confirmed on-chain execution values and collected in a separate verified SOL transfer; network gas is separate."}



@app.post("/me/trading/cancel")
def cancel_trading_order(payload:dict=Body(...),identity:dict=Depends(current_user)):
    request_id=str(payload.get("request_id") or "")
    if not request_id: raise HTTPException(400,"Order ID is required.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        intent=db.query(TradeIntent).filter_by(user_id=identity["id"],request_id=request_id).with_for_update().first()
        if not intent: raise HTTPException(404,"Trading order not found.")
        if intent.status=="ORDERED":
            intent.status="CANCELLED"
            db.commit()
        return {"ok":True,"status":intent.status}

@app.post("/me/trading/execute")
def execute_trading_order(payload:dict=Body(...),identity:dict=Depends(current_user)):
    request_id=str(payload.get("request_id") or "")
    signed_transaction=str(payload.get("signed_transaction") or "")
    if not request_id or len(signed_transaction)<80 or len(signed_transaction)>20000:
        raise HTTPException(400,"A valid order ID and signed transaction are required.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        intent=db.query(TradeIntent).filter_by(user_id=identity["id"],request_id=request_id).first()
        if not intent: raise HTTPException(404,"Trading order not found for this account.")
        if intent.status!="ORDERED" or intent.expires_at<datetime.now(timezone.utc):
            raise HTTPException(410,"This order has expired or was already processed.")
        _require_fee_chain("solana")
        if intent.side=="BUY":
            _,guard=_risk_guard(db,identity["id"],float(intent.amount_usd),exclude_request_id=request_id)
            if not guard["allowed"]:
                raise HTTPException(409,{"message":"Trade blocked by your current risk settings. No order was submitted.","risk":guard})
    headers={}
    if os.getenv("JUPITER_API_KEY"): headers["x-api-key"]=os.getenv("JUPITER_API_KEY")
    try:
        result=_json_request(JUPITER_SWAP_V2+"/execute","POST",{"signedTransaction":signed_transaction,"requestId":request_id},headers=headers,timeout=35)
    except Exception as exc:
        raise HTTPException(502,"Jupiter execution service could not be reached: "+str(exc)[:160])
    if str(result.get("status") or "").lower()!="success" or not result.get("signature"):
        with Session(engine) as db:
            intent=db.query(TradeIntent).filter_by(user_id=identity["id"],request_id=request_id).first()
            if intent and intent.status=="ORDERED": intent.status="FAILED";db.commit()
        raise HTTPException(409,{"message":"Jupiter did not confirm a successful swap. No trade was recorded.","execution":result})
    recorded=confirm_trading_order({"request_id":request_id,"signature":result["signature"]},identity)
    return {"ok":True,"execution":result,"record":recorded}

def _send_push_to_user(user_id:str,title:str,body:str,data:dict|None=None):
    try:
        with Session(engine) as db:
            tokens=[x.token for x in db.query(PushDevice).filter_by(user_id=user_id).all()]
        if not tokens: return
        messages=[{"to":token,"title":title,"body":body,"sound":"default","priority":"high","data":data or {}} for token in tokens]
        headers={"Content-Type":"application/json","Accept":"application/json"}
        access=os.getenv("EXPO_ACCESS_TOKEN","").strip()
        if access: headers["Authorization"]="Bearer "+access
        req=Request("https://exp.host/--/api/v2/push/send",data=json.dumps(messages).encode(),headers=headers,method="POST")
        with urlopen(req,timeout=12): pass
    except Exception:
        return

@app.post("/me/trading/confirm")
def confirm_trading_order(payload:dict=Body(...),identity:dict=Depends(current_user)):
    request_id=str(payload.get("request_id") or "")
    signature=str(payload.get("signature") or "")
    if not request_id or not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{64,90}",signature):
        raise HTTPException(400,"A valid Jupiter request ID and Solana transaction signature are required.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        intent=db.query(TradeIntent).filter_by(user_id=identity["id"],request_id=request_id).first()
        if not intent: raise HTTPException(404,"Trading order not found for this account.")
        existing=db.query(TradeRecord).filter_by(external_id=request_id).first()
        if existing: return {"ok":True,"already_recorded":True,"trade_id":existing.id,"status":existing.status,"platform_fee":_manual_fee_for_trade(db,identity["id"],existing.id,intent.wallet_address)}
        if intent.status!="ORDERED" or intent.expires_at<datetime.now(timezone.utc):
            raise HTTPException(410,"This order has expired or was already processed.")
        wallet=intent.wallet_address
        mint=intent.token_mint
        side=intent.side
    tx=None
    last_rpc_error=None
    for attempt in range(6):
        try:
            tx=_solana_rpc("getTransaction",[signature,{"encoding":"jsonParsed","commitment":"confirmed","maxSupportedTransactionVersion":0}])
            if tx: break
        except Exception as exc:
            last_rpc_error=exc
        if attempt<5: time.sleep(1)
    if not tx:
        if last_rpc_error: raise HTTPException(502,"Could not verify the on-chain transaction: "+str(last_rpc_error)[:140])
        raise HTTPException(409,"Jupiter completed the swap, but the Solana RPC has not indexed it yet. Retry verification shortly.")
    meta=tx.get("meta") or {}
    if meta.get("err") is not None:
        raise HTTPException(409,"The Solana transaction failed on-chain; no trade was recorded.")
    transaction=tx.get("transaction") or {}
    if signature not in (transaction.get("signatures") or []):
        raise HTTPException(400,"The supplied signature does not match the fetched transaction.")
    message=transaction.get("message") or {}
    keys=message.get("accountKeys") or []
    key_strings=[k.get("pubkey") if isinstance(k,dict) else str(k) for k in keys]
    if wallet not in key_strings: raise HTTPException(403,"The confirmed transaction does not involve the wallet used for this order.")
    wallet_index=key_strings.index(wallet)
    if isinstance(keys[wallet_index],dict) and not keys[wallet_index].get("signer"):
        raise HTTPException(403,"The connected wallet did not sign this transaction.")
    pre=meta.get("preBalances") or []
    post=meta.get("postBalances") or []
    if wallet_index>=len(pre) or wallet_index>=len(post): raise HTTPException(409,"Transaction balance data is incomplete.")
    sol_delta=int(post[wallet_index])-int(pre[wallet_index])
    def token_balance(rows):
        total=Decimal(0)
        for row in rows or []:
            if row.get("mint")==mint and row.get("owner")==wallet:
                amount=(row.get("uiTokenAmount") or {}).get("amount")
                if amount is not None: total+=Decimal(str(amount))
        return total
    token_delta=token_balance(meta.get("postTokenBalances"))-token_balance(meta.get("preTokenBalances"))
    if side=="BUY" and not (token_delta>0 and sol_delta<0):
        raise HTTPException(409,"The confirmed transaction does not match the expected token purchase.")
    if side=="SELL" and not (token_delta<0 and sol_delta>0):
        raise HTTPException(409,"The confirmed transaction does not match the expected token sale.")
    with Session(engine) as db:
        intent=db.query(TradeIntent).filter_by(user_id=identity["id"],request_id=request_id).with_for_update().first()
        if not intent: raise HTTPException(404,"Trading order not found.")
        existing=db.query(TradeRecord).filter_by(external_id=request_id).first()
        if existing: return {"ok":True,"already_recorded":True,"trade_id":existing.id,"status":existing.status,"platform_fee":_manual_fee_for_trade(db,identity["id"],existing.id,wallet)}
        if intent.status!="ORDERED": raise HTTPException(409,"Order intent was already processed.")
        qty=float(abs(token_delta)/(Decimal(10)**int(intent.token_decimals)))
        if not math.isfinite(qty) or qty<=0: raise HTTPException(409,"Could not verify the executed token quantity.")
        fee=int(meta.get("fee") or 0)
        sol_amount=abs(sol_delta)/1_000_000_000
        if side=="SELL": sol_amount=max(0.0,(sol_delta+fee)/1_000_000_000)
        usd_value=sol_amount*float(intent.sol_price_usd)
        if usd_value<=0: raise HTTPException(409,"Could not verify the executed SOL value.")
        price=usd_value/qty
        now=datetime.now(timezone.utc)
        if side=="BUY":
            record=TradeRecord(user_id=identity["id"],external_id=request_id,symbol=intent.symbol or "TOKEN",name=intent.name,logo=intent.logo,
                chain_id="solana",token_address=mint,pool_address=intent.pool_address,side="BUY",status="OPEN",entry_price=price,
                quantity=qty,pnl_usd=None,tx_signature=signature,opened_at=now)
        else:
            buys=db.query(TradeRecord).filter(TradeRecord.user_id==identity["id"],TradeRecord.token_address==mint,
                TradeRecord.side=="BUY",TradeRecord.status=="OPEN",TradeRecord.quantity>0).order_by(TradeRecord.opened_at.asc()).with_for_update().all()
            remaining=qty
            cost=0.0
            matched=0.0
            for buy in buys:
                available=float(buy.quantity or 0)
                take=min(remaining,available)
                if take<=0: continue
                cost+=take*float(buy.entry_price or 0)
                matched+=take
                remaining-=take
                buy.quantity=max(0.0,available-take)
                if buy.quantity<=1e-12:
                    buy.quantity=0.0
                    buy.status="CLOSED"
                    buy.closed_at=now
                if remaining<=1e-12: break
            pnl=(usd_value-cost*(qty/matched)) if matched>0 and remaining<=1e-12 else None
            record=TradeRecord(user_id=identity["id"],external_id=request_id,symbol=intent.symbol or "TOKEN",name=intent.name,logo=intent.logo,
                chain_id="solana",token_address=mint,pool_address=intent.pool_address,side="SELL",status="CLOSED",
                entry_price=(cost/matched if matched>0 else None),exit_price=price,quantity=qty,pnl_usd=pnl,
                tx_signature=signature,opened_at=now,closed_at=now)
        db.add(record)
        db.flush()
        network_fee=int(meta.get("fee") or 0)
        if side=="BUY":
            actual_fee_basis_atomic=max(0,(-sol_delta)-network_fee)
        else:
            actual_fee_basis_atomic=max(0,sol_delta+network_fee)
        fee_lamports=sol_tx_fee_lamports(actual_fee_basis_atomic)
        fee_sol=Decimal(fee_lamports)/Decimal(1_000_000_000)
        fee_usd=calculate_fee_usd(fee_sol,intent.sol_price_usd)
        actual_fee_basis_usd=float(Decimal(actual_fee_basis_atomic)/Decimal(1_000_000_000)*Decimal(str(intent.sol_price_usd)))
        platform_fee_row=None
        if fee_lamports>0:
            try:
                fee_config=require_chain_fee_config("solana")
            except FeeNotConfigured as exc:
                db.rollback()
                raise HTTPException(503,str(exc))
            platform_fee_row=_get_or_create_pending_fee(db,identity["id"],str(record.id),signature,"solana",side,"MANUAL_PHANTOM",actual_fee_basis_usd,fee_sol,fee_usd,fee_config)
        intent.status="CONFIRMED"
        db.commit()
        db.refresh(record)
        if platform_fee_row: db.refresh(platform_fee_row)
        response={"ok":True,"trade_id":record.id,"side":side,"status":record.status,"quantity":qty,
            "entry_price":record.entry_price,"exit_price":record.exit_price,"pnl_usd":record.pnl_usd,
            "tx_signature":signature,"explorer_url":"https://solscan.io/tx/"+signature,
            "platform_fee":_fee_row_with_transaction(platform_fee_row,wallet) if platform_fee_row else None}
        _send_push_to_user(identity["id"],"HUNTX · Phantom trade confirmed",
            side+" "+str(record.symbol or "TOKEN")+" · confirmed on Solana",
            {"type":"phantom_trade","signature":signature,"token_mint":mint})
        return response

@app.get("/me/signals/history")
def my_signal_history(limit:int=100, identity:dict=Depends(current_user)):
    limit=max(1,min(int(limit),200))
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if not user or not entitlement(user)["premium_access"]: raise HTTPException(403,"Signal history requires an active premium subscription.")
        rows=db.query(SignalHistory).filter(SignalHistory.user_id==identity["id"]).order_by(SignalHistory.created_at.desc()).limit(limit).all()
        groups={}
        for row in rows:
            if row.token_address and row.chain_id:
                groups.setdefault(str(row.chain_id),set()).add(str(row.token_address))
        prices={}
        for chain,mints in groups.items():
            values=list(mints)
            for offset in range(0,len(values),30):
                batch=values[offset:offset+30]
                try:
                    pairs=_json_request("https://api.dexscreener.com/tokens/v1/"+chain+"/"+",".join(batch),timeout=12)
                    for pair in pairs if isinstance(pairs,list) else []:
                        base=pair.get("baseToken") or {}
                        mint=str(base.get("address") or "")
                        price=float(pair.get("priceUsd") or 0)
                        key=(chain,mint)
                        old=prices.get(key)
                        liquidity=float((pair.get("liquidity") or {}).get("usd") or 0)
                        if mint and price>0 and (not old or liquidity>old[1]): prices[key]=(price,liquidity)
                except Exception:
                    continue
        changed=False
        for row in rows:
            market=prices.get((str(row.chain_id),str(row.token_address)))
            row.current_price=market[0] if market else None
            if row.setup=="LONG_SETUP" and market and row.reference_price and row.reference_price>0:
                row.return_percent=(market[0]-row.reference_price)/row.reference_price*100
                row.outcome_status="ABOVE ENTRY" if row.return_percent>=0 else "BELOW ENTRY"
            elif row.setup=="EXIT_SETUP":
                row.return_percent=None
                row.outcome_status="EXIT REVIEW"
            else:
                row.return_percent=None
                row.outcome_status="PRICE UNAVAILABLE" if not market else "TRACKING"
            changed=True
        if changed: db.commit()
        return {"ok":True,"count":len(rows),"items":[{"id":r.id,"signal_id":r.signal_id,"symbol":r.symbol,"chain_id":r.chain_id,"token_address":r.token_address,"pool_address":r.pool_address,"setup":r.setup,"timeframe":r.timeframe,"strategy":r.strategy,"reference_price":r.reference_price,"current_price":r.current_price,"return_percent":r.return_percent,"outcome_status":r.outcome_status,"logo":r.logo,"detected_at":r.detected_at.isoformat() if r.detected_at else None,"created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]}

@app.post("/me/signals/history")
def save_signal_history(payload:dict=Body(...), identity:dict=Depends(current_user)):
    items=payload.get("items") or []
    if not isinstance(items,list) or len(items)>50: raise HTTPException(400,"Send at most 50 signal records.")
    saved=0
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if not user or not entitlement(user)["premium_access"]: raise HTTPException(403,"Saving signal history requires an active premium subscription.")
        for item in items:
            if not isinstance(item,dict): continue
            signal_id=str(item.get("id") or "")
            setup=str(item.get("setup") or "")
            if not signal_id or setup not in ("LONG_SETUP","EXIT_SETUP"): continue
            if db.query(SignalHistory).filter_by(user_id=identity["id"],signal_id=signal_id).first(): continue
            try: price=float(item.get("referencePrice")) if item.get("referencePrice") is not None else None
            except (TypeError,ValueError): price=None
            detected=None
            try:
                if item.get("detectedAt"): detected=datetime.fromisoformat(str(item["detectedAt"]).replace("Z","+00:00"))
            except ValueError: pass
            db.add(SignalHistory(user_id=identity["id"],signal_id=signal_id,symbol=str(item.get("symbol") or item.get("name") or "Unknown")[:100],chain_id=str(item.get("chainId") or "")[:80],token_address=str(item.get("tokenAddress") or "")[:200],pool_address=str(item.get("poolAddress") or "")[:200],setup=setup,timeframe=str(item.get("timeframe") or "")[:12],strategy=str(item.get("strategy") or "")[:100],reference_price=price,logo=str(item.get("logo") or "")[:1000] or None,detected_at=detected))
            saved+=1
        db.commit()
    return {"ok":True,"saved":saved}

@app.get("/me/trades")
def my_trade_history(limit:int=100, identity:dict=Depends(current_user)):
    limit=max(1,min(int(limit),200))
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if not user or not entitlement(user)["premium_access"]: raise HTTPException(403,"Trade history requires an active premium subscription.")
        rows=db.query(TradeRecord).filter(TradeRecord.user_id==identity["id"]).order_by(TradeRecord.created_at.desc()).limit(limit).all()
        # Mark open positions to market using the highest-liquidity live DexScreener pair.
        # If market data is unavailable, return null values rather than inventing a price or P/L.
        live_prices={}
        open_keys={(str(r.chain_id or "solana").lower(),str(r.token_address)) for r in rows if r.status=="OPEN" and r.side=="BUY" and r.token_address}
        for chain_key,token_key in open_keys:
            try:
                if chain_key in ("ethereum","bsc"):
                    pair=evm_engine.best_dex_pair(chain_key,token_key)
                else:
                    pair=_dex_pair(token_key)
                price=float((pair or {}).get("priceUsd") or 0)
                if math.isfinite(price) and price>0:
                    live_prices[(chain_key,token_key)]={"price":price,"liquidity_usd":float((pair.get("liquidity") or {}).get("usd") or 0)}
            except Exception:
                pass
        items=[]
        for r in rows:
            current_price=None
            unrealised_pnl=None
            unrealised_pct=None
            market_status="NOT_APPLICABLE"
            if r.status=="OPEN" and r.side=="BUY":
                market_status="UNAVAILABLE"
                quote=live_prices.get((str(r.chain_id or "solana").lower(),r.token_address))
                if quote and r.entry_price and r.entry_price>0 and r.quantity is not None:
                    current_price=quote["price"]
                    unrealised_pnl=(current_price-float(r.entry_price))*float(r.quantity)
                    unrealised_pct=((current_price-float(r.entry_price))/float(r.entry_price))*100
                    market_status="LIVE"
            items.append({"id":r.id,"external_id":r.external_id,"symbol":r.symbol,"name":r.name,"logo":r.logo,
                "chain_id":r.chain_id,"token_address":r.token_address,"pool_address":r.pool_address,"side":r.side,
                "status":r.status,"entry_price":r.entry_price,"exit_price":r.exit_price,"quantity":r.quantity,
                "pnl_usd":r.pnl_usd,"current_price":current_price,"unrealized_pnl_usd":unrealised_pnl,
                "unrealized_pnl_percent":unrealised_pct,"market_data_status":market_status,
                "tx_signature":r.tx_signature,"opened_at":r.opened_at.isoformat() if r.opened_at else None,
                "closed_at":r.closed_at.isoformat() if r.closed_at else None,
                "created_at":r.created_at.isoformat() if r.created_at else None})
        return {"ok":True,"count":len(items),"items":items}

@app.get("/users/{user_id}/entitlements")
def get_entitlements(user_id:str, identity: dict = Depends(current_user)):
    if user_id!=identity["id"]: raise HTTPException(403,"You cannot access another user's account.")
    with Session(engine) as db:
        user=db.get(User,user_id)
        return entitlement(user)

@app.get("/users/{user_id}/feature/{feature}")
def check_feature(user_id:str,feature:str, identity: dict = Depends(current_user)):
    if user_id!=identity["id"]: raise HTTPException(403,"You cannot access another user's account.")
    with Session(engine) as db:
        user=db.get(User,user_id)
        e=entitlement(user)
        if feature in PREMIUM: allowed=e["premium_access"]
        elif feature in STANDARD: allowed=e["standard_access"]
        else: raise HTTPException(404,"unknown feature")
        return {"feature":feature,"allowed":allowed,"reason":"active_subscription" if e["paid"] else ("trial" if e["trial_active"] else "trial_expired")}
