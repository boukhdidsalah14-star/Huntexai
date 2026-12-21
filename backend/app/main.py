from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import FastAPI, HTTPException, Header, Depends, Body, Query
from fastapi.middleware.cors import CORSMiddleware
from app.crawler import router as crawler_router
from app.wallet import router as wallet_router
from sqlalchemy import create_engine, String, DateTime, Boolean, Integer, Float, Numeric, UniqueConstraint
from sqlalchemy.exc import IntegrityError
from app.fee_ledger import calculate_execution_fee
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session
import os
import jwt
from jwt import PyJWKClient
import math
from decimal import Decimal, InvalidOperation, ROUND_DOWN
from urllib.request import Request, urlopen
from urllib.parse import urlencode
import json, re, time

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
    max_trade_usd=mapped_column(Float,nullable=False,default=2.0)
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
    execution_signature=mapped_column(String,nullable=True,unique=True)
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
class TradeFeeLedger(Base):
    """One idempotent 1% fee accrual per verified successful trade.

    ACCRUED_NOT_COLLECTED is intentionally explicit: this ledger is not proof
    that a fee transfer occurred. Collection requires a separately verified,
    user-visible on-chain fee-transfer flow.
    """
    __tablename__="trade_fee_ledger"
    __table_args__=(UniqueConstraint("trade_external_id",name="uq_trade_fee_external_id"),
                    UniqueConstraint("tx_signature",name="uq_trade_fee_tx_signature"))
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    trade_external_id=mapped_column(String,nullable=False)
    tx_signature=mapped_column(String,nullable=False)
    chain_id=mapped_column(String,nullable=False,default="solana")
    side=mapped_column(String,nullable=False)
    fee_rate_bps=mapped_column(Integer,nullable=False,default=100)
    fee_base_usd=mapped_column(Numeric(20,8),nullable=False)
    fee_amount_usd=mapped_column(Numeric(20,8),nullable=False)
    status=mapped_column(String,nullable=False,default="ACCRUED_NOT_COLLECTED")
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class EmergencyStop(Base):
    __tablename__="emergency_stops"
    user_id=mapped_column(String,primary_key=True)
    active=mapped_column(Boolean,nullable=False,default=False)
    reason=mapped_column(String,nullable=True)
    updated_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class AuditLog(Base):
    __tablename__="audit_logs"
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    event=mapped_column(String,index=True,nullable=False)
    detail=mapped_column(String,nullable=True)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
Base.metadata.create_all(engine)
_SECRET_PATTERN=re.compile(r"(secret|private|seed|mnemonic|password|otp|signed_transaction|authorization|api_?key|access_token|jwt)",re.I)
def _audit(user_id,event,detail=None):
    """Append-only trading/security audit record. Never pass keys, passwords, OTPs or signed transactions."""
    text=None
    if detail is not None:
        if isinstance(detail,dict):
            detail={k:("[redacted]" if _SECRET_PATTERN.search(str(k)) and str(k)!="token_mint" else v) for k,v in detail.items()}
        text=json.dumps(detail,default=str,sort_keys=True)[:2000]
    try:
        with Session(engine) as db:
            db.add(AuditLog(user_id=str(user_id),event=str(event)[:80],detail=text))
            db.commit()
    except Exception:
        pass
def _emergency_stop_active(db,user_id):
    row=db.get(EmergencyStop,user_id)
    return bool(row and row.active)
def _migrate_signal_history_outcomes():
    columns={"current_price":"FLOAT","return_percent":"FLOAT","outcome_status":"VARCHAR(40)"}
    with engine.begin() as conn:
        if engine.dialect.name=="postgresql":
            for name,kind in columns.items():
                conn.exec_driver_sql("ALTER TABLE signal_history ADD COLUMN IF NOT EXISTS "+name+" "+kind)
            conn.exec_driver_sql("ALTER TABLE trade_intents ADD COLUMN IF NOT EXISTS execution_signature VARCHAR(100)")
            conn.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS uq_trade_intents_execution_signature ON trade_intents (execution_signature) WHERE execution_signature IS NOT NULL")
        elif engine.dialect.name=="sqlite":
            existing={row[1] for row in conn.exec_driver_sql("PRAGMA table_info(signal_history)").fetchall()}
            for name,kind in columns.items():
                if name not in existing: conn.exec_driver_sql("ALTER TABLE signal_history ADD COLUMN "+name+" "+kind)
            intent_columns={row[1] for row in conn.exec_driver_sql("PRAGMA table_info(trade_intents)").fetchall()}
            if "execution_signature" not in intent_columns: conn.exec_driver_sql("ALTER TABLE trade_intents ADD COLUMN execution_signature VARCHAR(100)")
            conn.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS uq_trade_intents_execution_signature ON trade_intents (execution_signature) WHERE execution_signature IS NOT NULL")
_migrate_signal_history_outcomes()
NEON_AUTH_BASE_URL=os.getenv("NEON_AUTH_BASE_URL","").rstrip("/")
NEON_AUTH_JWKS_URL=os.getenv("NEON_AUTH_JWKS_URL","")
_jwks=PyJWKClient(NEON_AUTH_JWKS_URL,cache_keys=True) if NEON_AUTH_JWKS_URL else None
app=FastAPI(title="HUNTX AI API",version="0.2.0")
from app.ratelimit import RateLimitMiddleware, RequestSizeLimitMiddleware
# Rate limiting must run before request-body buffering to reject abusive callers early.
app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["GET","POST","PUT","PATCH","DELETE","OPTIONS"], allow_headers=["*"])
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


def require_standard_access(identity: dict = Depends(current_user)):
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if not user or not entitlement(user)["standard_access"]:
            raise HTTPException(403,"Your trial has ended. Subscribe to keep using HUNTX AI.")
    return identity

# Public-source intelligence endpoints require a signed-in account and active standard entitlement.
app.include_router(crawler_router, dependencies=[Depends(require_standard_access)])
app.include_router(wallet_router, dependencies=[Depends(require_standard_access)])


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

@app.get("/me/entitlements")
def my_entitlements(identity: dict = Depends(current_user)):
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        return {"id":user.id,"email":user.email,**entitlement(user)}

def _risk_payload(policy):
    return {"max_trade_usd":policy.max_trade_usd,"max_open_positions":policy.max_open_positions,
            "daily_loss_limit_usd":policy.daily_loss_limit_usd,"daily_profit_target_usd":policy.daily_profit_target_usd,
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
            return {"ok":True,"configured":False,"settings":{"max_trade_usd":2.0,"max_open_positions":3,"daily_loss_limit_usd":10.0,"daily_profit_target_usd":20.0}}
        return {"ok":True,"configured":True,"settings":_risk_payload(policy)}

@app.put("/me/risk-settings")
def update_my_risk_settings(payload:dict=Body(...),identity:dict=Depends(current_user)):
    try:
        max_trade=float(payload.get("max_trade_usd"))
        max_positions=int(payload.get("max_open_positions"))
        loss_limit=float(payload.get("daily_loss_limit_usd"))
        profit_target=float(payload.get("daily_profit_target_usd"))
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
        return {"ok":True,"settings":_risk_payload(policy)}

@app.get("/me/trading/check")
def check_trade_risk(amount_usd:float=0,identity:dict=Depends(current_user)):
    if not math.isfinite(amount_usd) or amount_usd<=0:
        raise HTTPException(400,"Trade amount must be a positive finite USD value.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        policy=_get_or_create_risk(db,identity["id"])
        open_count=db.query(TradeRecord).filter(TradeRecord.user_id==identity["id"],TradeRecord.status=="OPEN").count()
        today=datetime.now(timezone.utc).date()
        closed=db.query(TradeRecord).filter(TradeRecord.user_id==identity["id"],TradeRecord.status!="OPEN",TradeRecord.closed_at.is_not(None)).all()
        realised_today=0.0
        for trade in closed:
            closed_at=trade.closed_at
            if closed_at and (closed_at.replace(tzinfo=timezone.utc) if closed_at.tzinfo is None else closed_at.astimezone(timezone.utc)).date()==today:
                realised_today+=float(trade.pnl_usd or 0)
        reasons=[]
        if amount_usd>policy.max_trade_usd: reasons.append("TRADE_AMOUNT_EXCEEDS_USER_LIMIT")
        if open_count>=policy.max_open_positions: reasons.append("MAX_OPEN_POSITIONS_REACHED")
        if realised_today<=-policy.daily_loss_limit_usd: reasons.append("DAILY_LOSS_LIMIT_REACHED")
        if realised_today>=policy.daily_profit_target_usd: reasons.append("DAILY_PROFIT_TARGET_REACHED")
        return {"ok":True,"allowed":not reasons,"reasons":reasons,"open_positions":open_count,
                "max_open_positions":policy.max_open_positions,"amount_usd":amount_usd,
                "max_trade_usd":float(policy.max_trade_usd),"realised_pnl_today_usd":round(realised_today,8),
                "daily_loss_limit_usd":policy.daily_loss_limit_usd,"daily_profit_target_usd":policy.daily_profit_target_usd,
                "notice":"Pre-trade risk check only. The execution service must call this check immediately before every order; this endpoint does not execute trades."}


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

def _risk_guard(db,user_id,amount_usd,exclude_request_id=None):
    policy=_get_or_create_risk(db,user_id)
    now=datetime.now(timezone.utc)
    open_count=db.query(TradeRecord).filter(TradeRecord.user_id==user_id,TradeRecord.status=="OPEN").count()
    pending_query=db.query(TradeIntent).filter(TradeIntent.user_id==user_id,TradeIntent.side=="BUY",TradeIntent.status=="ORDERED",TradeIntent.expires_at>now)
    if exclude_request_id:
        pending_query=pending_query.filter(TradeIntent.request_id!=exclude_request_id)
    pending=pending_query.count()
    closed=db.query(TradeRecord).filter(TradeRecord.user_id==user_id,TradeRecord.side=="SELL",TradeRecord.closed_at.is_not(None)).all()
    realised=0.0
    for row in closed:
        stamp=row.closed_at
        if stamp and (stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp.astimezone(timezone.utc)).date()==now.date():
            realised+=float(row.pnl_usd or 0)
    reasons=[]
    if _emergency_stop_active(db,user_id): reasons.append("EMERGENCY_STOP_ACTIVE")
    if amount_usd>policy.max_trade_usd: reasons.append("TRADE_AMOUNT_EXCEEDS_USER_LIMIT")
    if open_count+pending>=policy.max_open_positions: reasons.append("MAX_OPEN_POSITIONS_REACHED")
    if realised<=-policy.daily_loss_limit_usd: reasons.append("DAILY_LOSS_LIMIT_REACHED")
    if realised>=policy.daily_profit_target_usd: reasons.append("DAILY_PROFIT_TARGET_REACHED")
    return policy,{"allowed":not reasons,"reasons":reasons,"open_positions":open_count,"pending_orders":pending,
        "max_open_positions":policy.max_open_positions,"max_trade_usd":float(policy.max_trade_usd),
        "realised_pnl_today_usd":round(realised,8),"daily_loss_limit_usd":policy.daily_loss_limit_usd,
        "daily_profit_target_usd":policy.daily_profit_target_usd}

@app.get("/me/trading/emergency-stop")
def get_emergency_stop(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        row=db.get(EmergencyStop,identity["id"])
        return {"active":bool(row and row.active),"reason":row.reason if row else None,
            "updated_at":row.updated_at.isoformat() if row and row.updated_at else None,
            "effect":"While active, all new BUY orders are blocked. SELL orders remain allowed so you can reduce exposure."}

@app.post("/me/trading/emergency-stop")
def set_emergency_stop(payload:dict=Body(...),identity:dict=Depends(current_user)):
    active=payload.get("active")
    if not isinstance(active,bool): raise HTTPException(400,"'active' must be true or false.")
    reason=str(payload.get("reason") or "")[:200] or None
    with Session(engine) as db:
        row=db.get(EmergencyStop,identity["id"])
        if not row:
            row=EmergencyStop(user_id=identity["id"],active=active,reason=reason)
            db.add(row)
        else:
            row.active=active
            row.reason=reason
        db.commit()
    _audit(identity["id"],"EMERGENCY_STOP_ON" if active else "EMERGENCY_STOP_OFF",{"reason":reason})
    return {"ok":True,"active":active}

@app.get("/me/audit-log")
def my_audit_log(limit:int=Query(50,ge=1,le=200),identity:dict=Depends(current_user)):
    with Session(engine) as db:
        rows=db.query(AuditLog).filter_by(user_id=identity["id"]).order_by(AuditLog.id.desc()).limit(limit).all()
        return {"items":[{"id":r.id,"event":r.event,"detail":r.detail,"created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]}

@app.get("/me/trading/status")
def trading_status(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        return {"ok":True,"chain":"solana-mainnet","router":"Jupiter Swap API v2","wallet_signing":"USER_APPROVAL_REQUIRED",
            "automatic_background_execution":False,"execution_ready":True,
            "notice":"HUNTX never stores wallet recovery phrases or private keys. Each swap must be approved and signed by the user's wallet. Unattended background trading is not enabled."}

@app.post("/me/trading/order")
def create_trading_order(payload:dict=Body(...),identity:dict=Depends(current_user)):
    wallet=str(payload.get("wallet_address") or "")
    mint=str(payload.get("token_mint") or "")
    side=str(payload.get("side") or "BUY").upper()
    if not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}",wallet) or not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}",mint):
        raise HTTPException(400,"Enter a valid Solana wallet address and token mint.")
    if mint==SOL_MINT: raise HTTPException(400,"Choose a token mint other than wrapped SOL.")
    if side not in ("BUY","SELL"): raise HTTPException(400,"Side must be BUY or SELL.")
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
    if side=="SELL":
        try:
            quoted_sol=Decimal(str(order.get("outAmount")))/Decimal(1000000000)
            amount_usd=float(quoted_sol*Decimal(str(sol_price)))
        except (InvalidOperation,TypeError,ValueError):
            raise HTTPException(409,"Jupiter returned an invalid SOL output quote.")
        if not math.isfinite(amount_usd) or amount_usd<=0:
            raise HTTPException(409,"Jupiter returned no valid USD sell estimate.")
    try:
        _, estimated_huntx_fee=calculate_execution_fee(amount_usd)
    except ValueError:
        raise HTTPException(409,"The quoted trade value is too small to calculate the HUNTX fee.")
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
    _audit(identity["id"],"ORDER_PREPARED",{"request_id":str(order["requestId"]),"side":side,"token_mint":mint,"amount_usd":amount_usd,"mode":"MANUAL_APPROVAL"})
    return {"ok":True,"request_id":order["requestId"],"transaction":order["transaction"],"router":order.get("router"),
        "input_mint":input_mint,"output_mint":output_mint,"input_amount":order.get("inAmount"),"output_amount":order.get("outAmount"),
        "fee_bps":order.get("feeBps"),"token_symbol":symbol,"token_name":name,"token_logo":logo,"token_mint":mint,
        "side":side,"estimated_trade_value_usd":round(amount_usd,8),"huntx_fee_rate_percent":1.0,
        "estimated_huntx_fee_usd":str(estimated_huntx_fee),"huntx_fee_status":"ESTIMATE_ONLY_NOT_COLLECTED",
        "expires_at":expires.isoformat(),"signing":"Review the estimated 1% HUNTX fee and third-party/network costs before signing. The fee is not currently transferred or collected. Sign this transaction in your own wallet; HUNTX never receives your private key."}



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
        if intent.status!="ORDERED" or not intent.expires_at or (intent.expires_at.replace(tzinfo=timezone.utc) if intent.expires_at.tzinfo is None else intent.expires_at.astimezone(timezone.utc))<datetime.now(timezone.utc):
            raise HTTPException(410,"This order has expired or was already processed.")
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
        _audit(identity["id"],"EXECUTION_FAILED",{"request_id":request_id,"jupiter_status":str(result.get("status"))})
        raise HTTPException(409,{"message":"Jupiter did not confirm a successful swap. No trade was recorded.","execution":result})
    with Session(engine) as db:
        intent=db.query(TradeIntent).filter_by(user_id=identity["id"],request_id=request_id).with_for_update().first()
        if not intent or intent.status!="ORDERED":
            raise HTTPException(409,"Order state changed before execution could be recorded.")
        intent.execution_signature=str(result["signature"])
        try: db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409,"This execution signature is already bound to another order.")
    _audit(identity["id"],"EXECUTION_SUBMITTED",{"request_id":request_id,"signature":result.get("signature")})
    recorded=confirm_trading_order({"request_id":request_id,"signature":result["signature"]},identity)
    return {"ok":True,"execution":result,"record":recorded}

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
        if existing: return {"ok":True,"already_recorded":True,"trade_id":existing.id,"status":existing.status}
        if intent.status!="ORDERED" or not intent.expires_at or (intent.expires_at.replace(tzinfo=timezone.utc) if intent.expires_at.tzinfo is None else intent.expires_at.astimezone(timezone.utc))<datetime.now(timezone.utc):
            raise HTTPException(410,"This order has expired or was already processed.")
        wallet=intent.wallet_address
        mint=intent.token_mint
        side=intent.side
        expected_signature=intent.execution_signature
        if not expected_signature or signature!=expected_signature:
            raise HTTPException(403,"This signature was not returned by the execution flow for this exact order.")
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
    # jsonParsed account keys must explicitly identify the connected wallet as
    # a signer. Missing signer metadata is not proof of wallet authorization.
    if not isinstance(keys[wallet_index],dict) or keys[wallet_index].get("signer") is not True:
        raise HTTPException(403,"The connected wallet is not verified as a signer of this transaction.")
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
    # Reject transactions whose verified wallet-side input exceeds the amount
    # committed to this order. A router quote/request ID alone is not sufficient
    # evidence that the signed transaction respected the user's order limits.
    try:
        requested_atomic=Decimal(str(intent.amount_atomic))
        network_fee_lamports=Decimal(str(meta.get("fee") or 0))
    except (InvalidOperation, TypeError, ValueError):
        raise HTTPException(409,"The confirmed transaction amount or network fee is invalid.")
    if not requested_atomic.is_finite() or requested_atomic<=0 or not network_fee_lamports.is_finite() or network_fee_lamports<0:
        raise HTTPException(409,"The confirmed transaction amount or network fee is invalid.")
    if side=="BUY":
        wallet_paid_fee=wallet_index==0
        actual_sol_input=Decimal(max(0,-sol_delta))-(network_fee_lamports if wallet_paid_fee else Decimal(0))
        if actual_sol_input<=0 or actual_sol_input>requested_atomic:
            raise HTTPException(409,"The confirmed SOL input exceeds or does not match the authorized order amount.")
        if token_delta<=0:
            raise HTTPException(409,"The confirmed transaction does not match the expected token purchase.")
    elif side=="SELL":
        if token_delta>=0 or Decimal(abs(token_delta))>requested_atomic:
            raise HTTPException(409,"The confirmed token input exceeds or does not match the authorized sell amount.")
        if sol_delta<=0:
            raise HTTPException(409,"The confirmed transaction does not match the expected token sale.")
    with Session(engine) as db:
        intent=db.query(TradeIntent).filter_by(user_id=identity["id"],request_id=request_id).with_for_update().first()
        if not intent: raise HTTPException(404,"Trading order not found.")
        existing=db.query(TradeRecord).filter_by(external_id=request_id).first()
        if existing: return {"ok":True,"already_recorded":True,"trade_id":existing.id,"status":existing.status}
        if intent.status!="ORDERED": raise HTTPException(409,"Order intent was already processed.")
        qty=float(abs(token_delta)/(Decimal(10)**int(intent.token_decimals)))
        if not math.isfinite(qty) or qty<=0: raise HTTPException(409,"Could not verify the executed token quantity.")
        try:
            fee=int(meta.get("fee") or 0)
        except (TypeError,ValueError):
            raise HTTPException(409,"On-chain network fee data is invalid.")
        if fee<0:
            raise HTTPException(409,"On-chain network fee data is invalid.")
        # Only adjust for the network fee when this wallet is the transaction
        # fee payer (the first account key). Another payer's fee is not part of
        # this wallet's SOL delta and must not distort the trade notional.
        wallet_network_fee=fee if wallet_index==0 else 0
        if side=="BUY":
            sol_amount=max(0.0,(abs(sol_delta)-wallet_network_fee)/1_000_000_000)
        else:
            sol_amount=max(0.0,(sol_delta+wallet_network_fee)/1_000_000_000)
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
        fee_base, fee_amount = calculate_execution_fee(usd_value)
        fee_row = TradeFeeLedger(
            user_id=identity["id"], trade_external_id=request_id, tx_signature=signature,
            chain_id="solana", side=side, fee_rate_bps=100,
            fee_base_usd=fee_base, fee_amount_usd=fee_amount,
            status="ACCRUED_NOT_COLLECTED",
        )
        db.add(record)
        db.add(fee_row)
        intent.status="CONFIRMED"
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing=db.query(TradeRecord).filter_by(external_id=request_id).first()
            if existing:
                return {"ok":True,"already_recorded":True,"trade_id":existing.id,"status":existing.status}
            raise HTTPException(409,"This transaction signature has already been recorded. No duplicate fee was created.")
        db.refresh(record)
        db.refresh(fee_row)
        try:
            from app.ext_routes import notify_user
            notify_user(identity["id"], "trade_execution", "HUNTX trade confirmed",
                        f"{side} {record.symbol} · confirmed on Solana",
                        {"event": "trade_execution", "trade_id": record.id, "chain": "solana"})
            if side == "SELL" and record.pnl_usd is not None:
                notify_user(identity["id"], "portfolio_pnl", "HUNTX realized P/L",
                            f"{record.symbol}: {record.pnl_usd:+.2f} USD realized",
                            {"event": "portfolio_pnl", "trade_id": record.id, "chain": "solana"})
        except Exception:
            pass
        return {"ok":True,"trade_id":record.id,"side":side,"status":record.status,"quantity":qty,
            "entry_price":record.entry_price,"exit_price":record.exit_price,"pnl_usd":record.pnl_usd,
            "tx_signature":signature,"explorer_url":"https://solscan.io/tx/"+signature,
            "huntx_fee":{"rate_percent":1.0,"fee_base_usd":str(fee_base),"fee_amount_usd":str(fee_amount),
                         "status":"ACCRUED_NOT_COLLECTED","notice":"Fee calculated and recorded; no fee transfer has been made."}}

@app.get("/me/trading/fees")
def my_trading_fees(limit:int=Query(100,ge=1,le=200),identity:dict=Depends(current_user)):
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        rows=db.query(TradeFeeLedger).filter_by(user_id=identity["id"]).order_by(TradeFeeLedger.created_at.desc()).limit(limit).all()
        items=[{"id":r.id,"trade_external_id":r.trade_external_id,"tx_signature":r.tx_signature,
                "chain_id":r.chain_id,"side":r.side,"fee_rate_percent":float(r.fee_rate_bps)/100,
                "fee_base_usd":str(r.fee_base_usd),"fee_amount_usd":str(r.fee_amount_usd),
                "status":r.status,"created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]
        return {"ok":True,"count":len(items),"items":items,
                "notice":"ACCRUED_NOT_COLLECTED means the fee is calculated and recorded but has not been transferred. This endpoint never initiates a payment."}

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
    new_signals=[]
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
            symbol=str(item.get("symbol") or item.get("name") or "Unknown")[:100]
            timeframe=str(item.get("timeframe") or "")[:12]
            db.add(SignalHistory(user_id=identity["id"],signal_id=signal_id,symbol=symbol,chain_id=str(item.get("chainId") or "")[:80],token_address=str(item.get("tokenAddress") or "")[:200],pool_address=str(item.get("poolAddress") or "")[:200],setup=setup,timeframe=timeframe,strategy=str(item.get("strategy") or "")[:100],reference_price=price,logo=str(item.get("logo") or "")[:1000] or None,detected_at=detected))
            new_signals.append({"symbol":symbol,"setup":setup,"timeframe":timeframe,"signal_id":signal_id})
            saved+=1
        db.commit()
    if new_signals:
        try:
            from app.ext_routes import notify_user
            for signal in new_signals:
                notify_user(identity["id"], "signals", "HUNTX new trading signal",
                            f'{signal["symbol"]} · {signal["setup"].replace("_", " ")} · {signal["timeframe"]}',
                            {"event":"signal","signal_id":signal["signal_id"]})
        except Exception:
            pass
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
        for mint in {r.token_address for r in rows if r.status=="OPEN" and r.side=="BUY" and r.token_address}:
            try:
                pair=_dex_pair(mint)
                price=float((pair or {}).get("priceUsd") or 0)
                if math.isfinite(price) and price>0:
                    live_prices[mint]={"price":price,"liquidity_usd":float((pair.get("liquidity") or {}).get("usd") or 0)}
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
                quote=live_prices.get(r.token_address)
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

# Extended routes (market, launch radar, billing, push, assistant prefs). Must stay at the end of this module.
from app.ext_routes import router as ext_router
app.include_router(ext_router)
from app.trading_routes import router as trading_router
app.include_router(trading_router)
from app.assistant_routes import router as assistant_router
app.include_router(assistant_router)
Base.metadata.create_all(engine)
