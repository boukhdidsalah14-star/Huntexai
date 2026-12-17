from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, HTTPException, Header, Depends, Body
from fastapi.middleware.cors import CORSMiddleware
from app.crawler import router as crawler_router
from app.wallet import router as wallet_router
from sqlalchemy import create_engine, String, DateTime, Boolean, Integer, Float, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session
import os
import jwt
from jwt import PyJWKClient
import math
from decimal import Decimal, InvalidOperation, ROUND_DOWN
from urllib.request import Request, urlopen
from urllib.parse import urlencode
import json, re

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
    logo=mapped_column(String,nullable=True)
    detected_at=mapped_column(DateTime(timezone=True),nullable=True)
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
Base.metadata.create_all(engine)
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
    paid=bool(user.paid_until and user.paid_until>now)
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
    policy=db.get(RiskPolicy,user_id)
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
                "max_trade_usd":policy.max_trade_usd,"realised_pnl_today_usd":round(realised_today,8),
                "daily_loss_limit_usd":policy.daily_loss_limit_usd,"daily_profit_target_usd":policy.daily_profit_target_usd,
                "notice":"Pre-trade risk check only. The execution service must call this check immediately before every order; this endpoint does not execute trades."}

@app.get("/me/signals/history")
def my_signal_history(limit:int=100, identity:dict=Depends(current_user)):
    limit=max(1,min(int(limit),200))
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if not user or not entitlement(user)["premium_access"]: raise HTTPException(403,"Signal history requires an active premium subscription.")
        rows=db.query(SignalHistory).filter(SignalHistory.user_id==identity["id"]).order_by(SignalHistory.created_at.desc()).limit(limit).all()
        return {"ok":True,"count":len(rows),"items":[{"id":r.id,"signal_id":r.signal_id,"symbol":r.symbol,"chain_id":r.chain_id,"token_address":r.token_address,"pool_address":r.pool_address,"setup":r.setup,"timeframe":r.timeframe,"strategy":r.strategy,"reference_price":r.reference_price,"logo":r.logo,"detected_at":r.detected_at.isoformat() if r.detected_at else None,"created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]}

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
        return {"ok":True,"count":len(rows),"items":[{"id":r.id,"external_id":r.external_id,"symbol":r.symbol,"name":r.name,"logo":r.logo,"chain_id":r.chain_id,"token_address":r.token_address,"pool_address":r.pool_address,"side":r.side,"status":r.status,"entry_price":r.entry_price,"exit_price":r.exit_price,"quantity":r.quantity,"pnl_usd":r.pnl_usd,"tx_signature":r.tx_signature,"opened_at":r.opened_at.isoformat() if r.opened_at else None,"closed_at":r.closed_at.isoformat() if r.closed_at else None,"created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]}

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
