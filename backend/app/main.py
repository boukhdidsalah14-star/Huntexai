from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse
import hashlib
import hmac
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import FastAPI, HTTPException, Header, Depends, Body, Query
from fastapi.middleware.cors import CORSMiddleware
from app.crawler import router as crawler_router
from app.wallet import router as wallet_router
from app.trend_intelligence import router as trend_intelligence_router
from app.trend_memecoin import router as trend_memecoin_router
from sqlalchemy import create_engine, String, DateTime, Boolean, Integer, Float, Numeric, UniqueConstraint, and_, or_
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
class DeletedAccount(Base):
    """Left behind after account deletion: a hash of the id and the trial dates, nothing else."""
    __tablename__="deleted_accounts"
    uid_hash=mapped_column(String,primary_key=True)
    trial_started_at=mapped_column(DateTime(timezone=True),nullable=True)
    trial_disabled=mapped_column(Boolean,default=False)
    deleted_at=mapped_column(DateTime(timezone=True),nullable=False,default=lambda:datetime.now(timezone.utc))
def account_key(uid):
    return hashlib.sha256(str(uid).encode()).hexdigest()
class RiskPolicy(Base):
    __tablename__="risk_policies"
    user_id=mapped_column(String,primary_key=True)
    max_trade_usd=mapped_column(Float,nullable=False)
    max_open_positions=mapped_column(Integer,nullable=False)
    daily_loss_limit_usd=mapped_column(Float,nullable=False)
    daily_profit_target_usd=mapped_column(Float,nullable=False)
    # True only once the user saved these values; older auto-created default rows are ignored.
    user_configured=mapped_column(Boolean,nullable=True,default=False)
    updated_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class ChainRiskSetting(Base):
    """Optional per-chain limits. No row, or an empty value, means only the global limits apply."""
    __tablename__="chain_risk_settings"
    user_id=mapped_column(String,primary_key=True)
    chain=mapped_column(String,primary_key=True)
    enabled=mapped_column(Boolean,nullable=False,default=True)
    max_trade_usd=mapped_column(Float,nullable=True)
    max_slippage_bps=mapped_column(Integer,nullable=True)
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
    entry_price=mapped_column(Float,nullable=True)
    stop_loss_price=mapped_column(Float,nullable=True)
    take_profit_price=mapped_column(Float,nullable=True)
    risk_reward_ratio=mapped_column(Float,nullable=True)
    atr14=mapped_column(Float,nullable=True)
    confidence_score=mapped_column(Integer,nullable=True)
    confidence_label=mapped_column(String,nullable=True)
    invalidation=mapped_column(String,nullable=True)
    risk_flags_json=mapped_column(String,nullable=True)
    market_risk_level=mapped_column(String,nullable=True)
    data_state=mapped_column(String,nullable=True)
    source=mapped_column(String,nullable=True)
    candle_time=mapped_column(String,nullable=True)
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
class TrialSignalPreference(Base):
    __tablename__="trial_signal_preferences"
    user_id=mapped_column(String,primary_key=True)
    timezone_name=mapped_column(String,nullable=False)
    updated_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))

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
    native_asset=mapped_column(String,nullable=True)
    fee_amount_atomic=mapped_column(String,nullable=True)
    fee_basis_atomic=mapped_column(String,nullable=True)
    network_fee_atomic=mapped_column(String,nullable=True)
    fee_recipient=mapped_column(String,nullable=True)
    finality=mapped_column(String,nullable=True)
    collected_at=mapped_column(DateTime(timezone=True),nullable=True)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class WatchlistItem(Base):
    """Account-scoped persistent watchlist entries; never store private wallet material."""
    __tablename__="watchlist_items"
    __table_args__=(UniqueConstraint("user_id","chain_id","token_address",name="uq_watchlist_user_chain_token"),)
    id=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id=mapped_column(String,index=True,nullable=False)
    chain_id=mapped_column(String,nullable=False)
    token_address=mapped_column(String,nullable=False)
    symbol=mapped_column(String,nullable=True)
    name=mapped_column(String,nullable=True)
    logo=mapped_column(String,nullable=True)
    created_at=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class TradeSignalLink(Base):
    """Which saved signal the user acted on. A trade exists only once TradeRecord confirms it."""
    __tablename__="trade_signal_links"
    request_id=mapped_column(String,primary_key=True)
    user_id=mapped_column(String,index=True,nullable=False)
    signal_id=mapped_column(String,index=True,nullable=False)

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
def _verify_signal(db,user_id,signal_id,chain,token):
    """A trade may only be linked to this user's own saved signal for the same chain and token."""
    row=db.query(SignalHistory).filter_by(user_id=user_id,signal_id=str(signal_id)).first()
    same=lambda a,b:a==b if chain=="solana" else str(a).lower()==str(b).lower()
    if not row or str(row.chain_id).lower()!=chain or not same(row.token_address,token):
        raise HTTPException(400,"That signal does not match this chain and token.")
def _notify_failure(user_id,text):
    try:
        from app.ext_routes import notify_user
        notify_user(user_id,"trade_failures","HUNTX trade not completed",text,{"event":"trade_failure"})
    except Exception:
        pass
def _emergency_stop_active(db,user_id):
    row=db.get(EmergencyStop,user_id)
    return bool(row and row.active)
def _migrate_fee_ledger():
    """Additive only: adds native-asset collection columns; existing rows are untouched."""
    columns={"native_asset":"VARCHAR(12)","fee_amount_atomic":"VARCHAR(80)","fee_basis_atomic":"VARCHAR(80)",
             "network_fee_atomic":"VARCHAR(80)","fee_recipient":"VARCHAR(80)","finality":"VARCHAR(20)","collected_at":"TIMESTAMP"}
    with engine.begin() as conn:
        if engine.dialect.name=="postgresql":
            columns["collected_at"]="TIMESTAMPTZ"
            for name,kind in columns.items():
                conn.exec_driver_sql("ALTER TABLE trade_fee_ledger ADD COLUMN IF NOT EXISTS "+name+" "+kind)
        elif engine.dialect.name=="sqlite":
            existing={row[1] for row in conn.exec_driver_sql("PRAGMA table_info(trade_fee_ledger)").fetchall()}
            for name,kind in columns.items():
                if name not in existing: conn.exec_driver_sql("ALTER TABLE trade_fee_ledger ADD COLUMN "+name+" "+kind)
def _migrate_risk_policy():
    with engine.begin() as conn:
        if engine.dialect.name=="postgresql":
            conn.exec_driver_sql("ALTER TABLE risk_policies ADD COLUMN IF NOT EXISTS user_configured BOOLEAN")
        elif engine.dialect.name=="sqlite":
            existing={row[1] for row in conn.exec_driver_sql("PRAGMA table_info(risk_policies)").fetchall()}
            if "user_configured" not in existing: conn.exec_driver_sql("ALTER TABLE risk_policies ADD COLUMN user_configured BOOLEAN")
def _migrate_signal_history_outcomes():
    columns={
        "current_price":"FLOAT","return_percent":"FLOAT","outcome_status":"VARCHAR(40)",
        "entry_price":"FLOAT","stop_loss_price":"FLOAT","take_profit_price":"FLOAT",
        "risk_reward_ratio":"FLOAT","atr14":"FLOAT","confidence_score":"INTEGER",
        "confidence_label":"VARCHAR(16)","invalidation":"VARCHAR(500)",
        "risk_flags_json":"TEXT","market_risk_level":"VARCHAR(40)",
        "data_state":"VARCHAR(20)","source":"VARCHAR(200)","candle_time":"VARCHAR(80)",
    }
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
_migrate_fee_ledger()
_migrate_risk_policy()
NEON_AUTH_BASE_URL=os.getenv("NEON_AUTH_BASE_URL","").rstrip("/")
NEON_AUTH_JWKS_URL=os.getenv("NEON_AUTH_JWKS_URL","")
_jwks=PyJWKClient(NEON_AUTH_JWKS_URL,cache_keys=True) if NEON_AUTH_JWKS_URL else None
app=FastAPI(title="HUNTX AI API",version="0.2.0")
from app.ratelimit import RateLimitMiddleware, RequestSizeLimitMiddleware
# Rate limiting must run before request-body buffering to reject abusive callers early.
app.add_middleware(RequestSizeLimitMiddleware)
from app.trading_gate import TradingGate
app.add_middleware(TradingGate)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["GET","POST","PUT","PATCH","DELETE","OPTIONS"], allow_headers=["*"])
@app.get("/")
def root(): return {"name":"HUNTX AI API","status":"online","health":"/health","docs":"/docs","version":"0.2.0"}
TRIAL_DAYS=2  # 48 hours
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

def _probe_public_provider(url: str) -> dict:
    """Make a small unauthenticated GET probe; never expose URLs, headers, or response bodies."""
    # Three-second timeout keeps this optional diagnostics route from hanging app startup.
    try:
        request = Request(url, headers={"User-Agent": "HUNTX-AI/1.0 (+provider health check)", "Accept": "application/json"})
        with urlopen(request, timeout=3) as response:
            return {"state": "reachable", "http_status": int(getattr(response, "status", 200))}
    except Exception as exc:
        return {"state": "unreachable", "error_type": type(exc).__name__}


@app.get("/integrations/status")
def integrations_status(probe: bool = False):
    """Report credential presence separately from optional live checks of free public providers."""
    def configured(*names):
        return any(bool(os.getenv(name, "").strip()) for name in names)
    items = {
        "x_search": {"configured": configured("X_BEARER_TOKEN"), "required": True,
                     "env": ["X_BEARER_TOKEN"], "note": "Official X recent-search access; account tier and quota are controlled by X."},
        "openai_chat": {"configured": configured("OPENAI_API_KEY"), "required": True,
                        "env": ["OPENAI_API_KEY"], "model": os.getenv("OPENAI_MODEL", "gpt-6-luna")},
        "web_search": {"configured": configured("BRAVE_SEARCH_API_KEY", "SEARXNG_URL"), "required": False,
                       "env": ["BRAVE_SEARCH_API_KEY", "SEARXNG_URL"], "note": "Without either, search falls back to limited Wikipedia and Hacker News coverage."},
        "solana_rpc": {"configured": configured("SOLANA_RPC_URL"), "required": True,
                       "env": ["SOLANA_RPC_URL"],
                       "note": "Without this setting, the backend falls back to Solana shared public RPC, which is for development/testing and is rate-limited. Configure a dedicated provider endpoint before production transaction verification."},
        "jupiter": {"configured": configured("JUPITER_API_KEY"), "required": False,
                    "env": ["JUPITER_API_KEY"], "note": "Public access may be rate-limited."},
        "birdeye": {"configured": configured("BIRDEYE_API_KEY"), "required": False,
                    "env": ["BIRDEYE_API_KEY"]},
        "push": {"configured": configured("EXPO_ACCESS_TOKEN", "EXPO_PUBLIC_EAS_PROJECT_ID"),
                 "required": False, "env": ["EXPO_PUBLIC_EAS_PROJECT_ID", "FCM/APNs credentials"],
                 "note": "A project ID alone does not prove device delivery; FCM/APNs and real-device testing are required."},
    }
    # Credentials are never tested here: X/OpenAI probes can consume quota or incur charges.
    # The opt-in probes below only touch unauthenticated public market endpoints.
    market_data = {
        "dexscreener": {"access": "public", "state": "not_checked"},
        "geckoterminal": {"access": "public", "state": "not_checked"},
    }
    if probe:
        market_data["dexscreener"].update(_probe_public_provider("https://api.dexscreener.com/token-profiles/latest/v1"))
        market_data["geckoterminal"].update(_probe_public_provider("https://api.geckoterminal.com/api/v2/networks/solana"))
    return {"ok": True, "service": "huntx-ai-api", "integrations": items,
            "market_data": market_data, "probe_requested": probe,
            "warning": "configured means a credential value is present, not that it is valid. Live checks only verify public endpoint reachability; they do not prove full API coverage, quota, or data freshness."}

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
        # Neon Managed Better Auth sets iss to the Auth URL origin, not its full path.
        parsed_auth_url=urlparse(NEON_AUTH_BASE_URL)
        expected_issuer=f"{parsed_auth_url.scheme}://{parsed_auth_url.netloc}"
        if issuer != expected_issuer:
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
            gone=db.get(DeletedAccount,account_key(uid))
            if gone:
                # A token issued before the deletion must not bring the account back.
                deleted_at=gone.deleted_at if gone.deleted_at.tzinfo else gone.deleted_at.replace(tzinfo=timezone.utc)
                if int(claims.get("iat") or 0)<=int(deleted_at.timestamp()):
                    raise HTTPException(401,"This account was deleted. Sign in again.")
                user.trial_started_at=gone.trial_started_at
                user.trial_disabled=gone.trial_disabled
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
app.include_router(trend_intelligence_router, dependencies=[Depends(require_standard_access)])
app.include_router(trend_memecoin_router, dependencies=[Depends(require_standard_access)])


def _trial_due_slots(local_now):
    # Two daily opportunities, available at any time when fresh evidence qualifies.
    return ["1", "2"]

def _trial_background_due_slots(local_now):
    # The 15-minute scheduler checks throughout the day, not at fixed clock windows.
    return ["1", "2"]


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
        # Live crawler records always carry these evidence fields. Keep older
        # persisted/test payloads readable, but reject any supplied weak, stale,
        # incomplete or poorly risk/reward-balanced evidence.
        if item.get("confidenceScore") is not None:
            try:
                score=float(item.get("confidenceScore"))
                if not math.isfinite(score) or score<70:
                    continue
            except (TypeError,ValueError,OverflowError):
                continue
        if item.get("riskRewardRatio") is not None:
            try:
                reward_risk=float(item.get("riskRewardRatio"))
                if not math.isfinite(reward_risk) or reward_risk<1.5:
                    continue
            except (TypeError,ValueError,OverflowError):
                continue
        if item.get("dataState") is not None and str(item.get("dataState")).upper() != "LIVE":
            continue
        levels=("entryPrice","stopLossPrice","takeProfitPrice")
        if any(field in item for field in levels) and not all(item.get(field) for field in levels):
            continue
        token_key=_trial_token_key(item)
        if token_key in seen_tokens:
            continue
        seen_tokens.add(token_key)
        eligible.append(item)
    eligible.sort(key=lambda x:(float(x.get("liquidityUsd") or 0),float(x.get("volume24h") or 0)),reverse=True)
    return eligible


TRIAL_REPEAT_WINDOW_DAYS=3


def _trial_token_key(item):
    return str(item.get("chainId") or "")+":"+str(item.get("tokenAddress") or item.get("id") or item.get("symbol") or "")


def _trial_recommendations_for_user(user_id, timezone_name, scanned=None, now=None, allowed_slots=None):
    tz=ZoneInfo(timezone_name)
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now=now.replace(tzinfo=timezone.utc)
    local_now=now.astimezone(tz)
    with Session(engine) as db:
        user=db.get(User,user_id)
        if not user or not entitlement(user)["trial_active"] or entitlement(user)["paid"]:
            raise HTTPException(403,"Daily trial recommendations are available during the 48-hour free trial.")
        pref=db.get(TrialSignalPreference,user_id)
        if pref:
            pref.timezone_name=timezone_name
            pref.updated_at=datetime.now(timezone.utc)
        else:
            db.add(TrialSignalPreference(user_id=user_id,timezone_name=timezone_name))
        db.commit()

        today_rows=db.query(TrialSignalDelivery).filter_by(user_id=user_id,local_date=local_now.date().isoformat()).all()
        # Count all same-day deliveries, including legacy 10:00/19:00 rows, so rollout cannot exceed two.
        due=[str(slot) for slot in range(len(today_rows)+1,3)]
        if allowed_slots is not None:
            due=[slot for slot in due if slot in allowed_slots]
        delivered=[]
        existing_by_slot={row.slot:row for row in today_rows if row.slot in due}
        # Keep already-delivered signals visible during app polling without sending them again.
        for row in today_rows:
            stored=json.loads(row.signal_json)
            prior_notification=stored.pop("_notification",None)
            delivered.append({"slot":row.slot,"timezone":timezone_name,"signal":stored,"already_delivered":True,"notification":prior_notification})
        picks=[]
        if any(slot not in existing_by_slot for slot in due):
            if scanned is None:
                from app.crawler import live_technical_signals
                scanned=live_technical_signals(limit=30,timeframe="1h",min_liquidity_usd=50000,min_volume_24h=50000,premium_user="trial")
            since=(local_now.date()-timedelta(days=TRIAL_REPEAT_WINDOW_DAYS-1)).isoformat()
            recent=db.query(TrialSignalDelivery).filter(TrialSignalDelivery.user_id==user_id,TrialSignalDelivery.local_date>=since).all()
            already={_trial_token_key(json.loads(row.signal_json)) for row in recent}
            picks=[item for item in _high_priority_trial_signals(scanned) if _trial_token_key(item) not in already]
        for slot in due:
            existing=existing_by_slot.get(slot)
            if existing:
                stored=json.loads(existing.signal_json)
                prior_notification=stored.pop("_notification",None)
                delivered.append({"slot":slot,"timezone":timezone_name,"signal":stored,"already_delivered":True,"notification":prior_notification})
                continue
            if not picks:
                continue
            signal=picks.pop(0)
            delivery=TrialSignalDelivery(user_id=user_id,local_date=local_now.date().isoformat(),slot=slot,timezone_name=timezone_name,signal_json=json.dumps(signal))
            db.add(delivery)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                delivery=db.query(TrialSignalDelivery).filter_by(user_id=user_id,local_date=local_now.date().isoformat(),slot=slot).first()
                if not delivery:
                    raise
                stored=json.loads(delivery.signal_json)
                prior_notification=stored.pop("_notification",None)
                delivered.append({"slot":slot,"timezone":timezone_name,"signal":stored,"already_delivered":True,"notification":prior_notification})
                continue
            notification={"attempted":0,"accepted":0,"errors":["not_attempted"],"invalid_tokens":[]}
            try:
                from app.ext_routes import notify_user
                notification=notify_user(user_id,"signals","HUNTX trial signal",
                    f'{signal.get("symbol") or "Token"} · {str(signal.get("setup") or "LONG_SETUP").replace("_"," ")} · {signal.get("timeframe") or "1h"}',
                    {"event":"trial_signal","slot":slot,"local_date":local_now.date().isoformat()})
            except Exception as exc:
                notification={"attempted":0,"accepted":0,"errors":[str(exc)[:120]],"invalid_tokens":[]}
            try:
                delivery.signal_json=json.dumps({**signal,"_notification":{"attempted":int(notification.get("attempted") or 0),"accepted":int(notification.get("accepted") or 0)}})
                db.commit()
            except Exception:
                db.rollback()
            delivered.append({"slot":slot,"timezone":timezone_name,"signal":signal,"already_delivered":False,"notification":notification})
        return {"ok":True,"local_date":local_now.date().isoformat(),"timezone":timezone_name,"due_slots":due,"recommendations":delivered,"count":len(delivered),
                "daily_limit":2,"notice":"Up to two verified live LONG technical crossovers may be delivered per local calendar day whenever fresh market evidence qualifies. No fixed delivery times and no fabricated signals."}


@app.get("/me/trial/recommendations")
def my_trial_recommendations(timezone_name:str=Query("UTC",alias="timezone",max_length=80),identity:dict=Depends(current_user)):
    try:
        ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError,ValueError):
        raise HTTPException(400,"Provide a valid IANA time zone, such as Europe/Paris.")
    return _trial_recommendations_for_user(identity["id"],timezone_name)


@app.post("/internal/trial-signals/run")
@app.post("/internal/signals/run")
def run_trial_signal_scheduler(x_cron_secret:str|None=Header(default=None)):
    secret=os.getenv("CRON_SECRET","")
    if len(secret)<16:
        raise HTTPException(503,"Scheduled signal notifications are not configured.")
    if not hmac.compare_digest((x_cron_secret or "").encode(),secret.encode()):
        raise HTTPException(401,"Invalid scheduler credential.")
    now=datetime.now(timezone.utc)
    due_users=[]
    premium_user_ids=[]
    with Session(engine) as db:
        users=db.query(User).all()
        premium_user_ids=[user.id for user in users if entitlement(user)["premium_access"]]
        preferences=db.query(TrialSignalPreference).all()
        for pref in preferences:
            user=db.get(User,pref.user_id)
            if not user or not entitlement(user)["trial_active"] or entitlement(user)["paid"]:
                continue
            try:
                local_now=now.astimezone(ZoneInfo(pref.timezone_name))
            except (ZoneInfoNotFoundError,ValueError):
                continue
            due=_trial_background_due_slots(local_now)
            if not due:
                continue
            existing={row.slot for row in db.query(TrialSignalDelivery).filter_by(user_id=pref.user_id,local_date=local_now.date().isoformat()).all()}
            if len(existing)<2:
                due_users.append((pref.user_id,pref.timezone_name,due))
    if not due_users and not premium_user_ids:
        return {"ok":True,"users_checked":0,"signals_sent":0,"premium_users_checked":0,"premium_signals_saved":0,"notice":"No trial slots or premium signal accounts need checking."}
    from app.crawler import live_technical_signals
    scanned=live_technical_signals(limit=30,timeframe="1h",min_liquidity_usd=50000,min_volume_24h=50000,premium_user="scheduler")
    sent=0
    errors=[]
    for user_id,timezone_name,allowed_slots in due_users:
        try:
            result=_trial_recommendations_for_user(user_id,timezone_name,scanned=scanned,now=now,allowed_slots=allowed_slots)
            sent+=sum(1 for item in result["recommendations"] if not item.get("already_delivered"))
        except Exception as exc:
            errors.append(str(exc)[:120])

    premium_saved=0
    premium_push_accepted=0
    scan_time=scanned.get("scannedAt") or now.isoformat()
    signal_items=[]
    for item in scanned.get("signals") or []:
        setup=str(item.get("setup") or "")
        if setup not in ("LONG_SETUP","EXIT_SETUP"):
            continue
        chain_id=str(item.get("chainId") or "")
        token_address=str(item.get("tokenAddress") or "")
        base_id=str(item.get("id") or (chain_id+":"+token_address))
        signal_id=base_id+":"+setup+":"+str(item.get("candleTime") or scan_time)
        signal_items.append({"id":signal_id,"symbol":item.get("symbol") or item.get("name") or "Unknown",
            "chainId":chain_id,"tokenAddress":token_address,"poolAddress":item.get("poolAddress") or item.get("pairAddress"),
            "setup":setup,"timeframe":item.get("timeframe") or "1h","strategy":item.get("strategy") or "SMA 9/21",
            "referencePrice":item.get("priceUsd"),"logo":item.get("logo"),"detectedAt":scan_time})
    for user_id in premium_user_ids:
        try:
            result=save_signal_history({"items":signal_items},{"id":user_id})
            premium_saved+=int(result.get("saved") or 0)
            premium_push_accepted+=int((result.get("notifications") or {}).get("accepted") or 0)
        except Exception as exc:
            errors.append(str(exc)[:120])
    return {"ok":True,"users_checked":len(due_users),"signals_sent":sent,
            "premium_users_checked":len(premium_user_ids),"premium_signals_saved":premium_saved,
            "premium_push_accepted":premium_push_accepted,"errors":errors[:10]}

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

# Sanity bounds that reject typos and overflow; they are not product trade caps.
MAX_RISK_USD=1_000_000_000_000
MAX_OPEN_POSITIONS_LIMIT=1000

def _configured_risk(db,user_id,lock=False):
    query=db.query(RiskPolicy).filter_by(user_id=user_id)
    if lock: query=query.with_for_update()
    policy=query.first()
    return policy if policy and policy.user_configured else None

@app.get("/me/risk-settings")
def get_my_risk_settings(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        policy=_configured_risk(db,identity["id"])
        if not policy:
            return {"ok":True,"configured":False,"settings":None}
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
    if not all(math.isfinite(x) and 0<x<=MAX_RISK_USD for x in (max_trade,loss_limit,profit_target)) or not 1<=max_positions<=MAX_OPEN_POSITIONS_LIMIT or str(payload.get("max_open_positions")) not in (str(max_positions),str(max_positions)+".0"):
        raise HTTPException(400,"Risk settings must be finite positive values and open positions must be a positive integer.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        policy=db.query(RiskPolicy).filter_by(user_id=identity["id"]).with_for_update().first()
        if not policy:
            policy=RiskPolicy(user_id=identity["id"])
            db.add(policy)
        policy.user_configured=True
        policy.max_trade_usd=max_trade
        policy.max_open_positions=max_positions
        policy.daily_loss_limit_usd=loss_limit
        policy.daily_profit_target_usd=profit_target
        policy.updated_at=datetime.now(timezone.utc)
        db.commit()
        db.refresh(policy)
        return {"ok":True,"settings":_risk_payload(policy)}

TRADING_CHAINS=("solana","ethereum","bsc")
DEFAULT_SLIPPAGE_BPS=100
MIN_SLIPPAGE_BPS,MAX_SLIPPAGE_BPS=1,5000

def _chain_payload(chain,row):
    return {"chain":chain,"enabled":row.enabled if row else True,"max_trade_usd":row.max_trade_usd if row else None,
            "max_slippage_bps":row.max_slippage_bps if row else None,"default_slippage_bps":DEFAULT_SLIPPAGE_BPS}

def _chain_slippage_bps(db,user_id,chain):
    row=db.get(ChainRiskSetting,(user_id,chain))
    return row.max_slippage_bps if row and row.max_slippage_bps else DEFAULT_SLIPPAGE_BPS

@app.get("/me/risk-settings/chains")
def get_chain_settings(identity:dict=Depends(current_user)):
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        return {"ok":True,"chains":[_chain_payload(c,db.get(ChainRiskSetting,(identity["id"],c))) for c in TRADING_CHAINS]}

@app.put("/me/risk-settings/chains/{chain}")
def update_chain_settings(chain:str,payload:dict=Body(...),identity:dict=Depends(current_user)):
    """Replaces this chain's settings. A missing or empty limit clears it."""
    if chain not in TRADING_CHAINS:
        raise HTTPException(400,"Chain must be solana, ethereum or bsc.")
    enabled=payload.get("enabled",True)
    if not isinstance(enabled,bool):
        raise HTTPException(400,"'enabled' must be true or false.")
    max_trade,slippage=payload.get("max_trade_usd"),payload.get("max_slippage_bps")
    try:
        if max_trade not in (None,""):
            max_trade=float(max_trade)
            if not math.isfinite(max_trade) or not 0<max_trade<=MAX_RISK_USD: raise ValueError
        else: max_trade=None
        if slippage not in (None,""):
            number=float(slippage)
            if not number.is_integer() or not MIN_SLIPPAGE_BPS<=number<=MAX_SLIPPAGE_BPS: raise ValueError
            slippage=int(number)
        else: slippage=None
    except (TypeError,ValueError,OverflowError):
        raise HTTPException(400,f"Use a positive USD maximum and whole slippage basis points from {MIN_SLIPPAGE_BPS} to {MAX_SLIPPAGE_BPS}.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        row=db.get(ChainRiskSetting,(identity["id"],chain))
        if not row:
            row=ChainRiskSetting(user_id=identity["id"],chain=chain)
            db.add(row)
        row.enabled,row.max_trade_usd,row.max_slippage_bps=enabled,max_trade,slippage
        db.commit()
        result=_chain_payload(chain,row)
    _audit(identity["id"],"CHAIN_SETTINGS_UPDATED",result)
    return {"ok":True,"settings":result}

@app.get("/me/trading/check")
def check_trade_risk(amount_usd:float=0,identity:dict=Depends(current_user)):
    if not math.isfinite(amount_usd) or amount_usd<=0:
        raise HTTPException(400,"Trade amount must be a positive finite USD value.")
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        policy=_configured_risk(db,identity["id"])
        if not policy:
            return {"ok":True,"allowed":False,"reasons":["RISK_LIMITS_NOT_CONFIGURED"],"amount_usd":amount_usd}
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
    pairs=[p for p in pairs if (p.get("baseToken") or {}).get("address")==mint]  # priceUsd is the base token's
    return max(pairs,key=lambda p:float((p.get("liquidity") or {}).get("usd") or 0),default=None)

def _sol_usd_price():
    pair=_dex_pair(SOL_MINT)
    price=float((pair or {}).get("priceUsd") or 0)
    if not math.isfinite(price) or price<=0: raise RuntimeError("Could not verify live SOL/USD price.")
    return price

def _risk_guard(db,user_id,amount_usd,exclude_request_id=None,chain=None):
    policy=_configured_risk(db,user_id,lock=True)
    if not policy:
        reasons=["RISK_LIMITS_NOT_CONFIGURED"]+(["EMERGENCY_STOP_ACTIVE"] if _emergency_stop_active(db,user_id) else [])
        return None,{"allowed":False,"reasons":reasons}
    now=datetime.now(timezone.utc)
    open_count=db.query(TradeRecord).filter(TradeRecord.user_id==user_id,TradeRecord.status=="OPEN").count()
    pending_query=db.query(TradeIntent).filter(TradeIntent.user_id==user_id,TradeIntent.side=="BUY",
        or_(TradeIntent.status=="SUBMITTED",and_(TradeIntent.status=="ORDERED",TradeIntent.expires_at>now)))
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
    setting=db.get(ChainRiskSetting,(user_id,chain)) if chain else None
    if setting and not setting.enabled: reasons.append("CHAIN_TRADING_DISABLED")
    if setting and setting.max_trade_usd and amount_usd>setting.max_trade_usd: reasons.append("TRADE_AMOUNT_EXCEEDS_CHAIN_LIMIT")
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

def _explorer_url(chain,tx):
    base={"solana":"https://solscan.io/tx/","ethereum":"https://etherscan.io/tx/","bsc":"https://bscscan.com/tx/"}.get(str(chain))
    return base+tx if base and tx else None

@app.get("/me/trading/fees")
def my_trading_fees(limit:int=Query(100,ge=1,le=200),identity:dict=Depends(current_user)):
    with Session(engine) as db:
        _premium_user(db,identity["id"])
        rows=db.query(TradeFeeLedger).filter_by(user_id=identity["id"]).order_by(TradeFeeLedger.created_at.desc()).limit(limit).all()
        items=[{"id":r.id,"trade_external_id":r.trade_external_id,"tx_signature":r.tx_signature,
                "chain_id":r.chain_id,"side":r.side,"fee_rate_percent":float(r.fee_rate_bps)/100,
                "fee_base_usd":str(r.fee_base_usd),"fee_amount_usd":str(r.fee_amount_usd),
                "asset":r.native_asset,"fee_amount_atomic":r.fee_amount_atomic,"recipient":r.fee_recipient,"finality":r.finality,
                "network_fee_atomic":r.network_fee_atomic,
                "explorer_url":_explorer_url(r.chain_id,r.tx_signature),
                "status":r.status,"created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]
        return {"ok":True,"count":len(items),"items":items,
                "notice":"COLLECTED means the native-asset transfer was verified in a finalized transaction. Older ACCRUED_NOT_COLLECTED rows were never transferred."}

@app.get("/me/signals/history")
def my_signal_history(limit:int=100, identity:dict=Depends(current_user)):
    limit=max(1,min(int(limit),200))
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if not user or not entitlement(user)["premium_access"]: raise HTTPException(403,"Signal history requires an active premium subscription.")
        rows=db.query(SignalHistory).filter(SignalHistory.user_id==identity["id"]).order_by(SignalHistory.created_at.desc()).limit(limit).all()
        linked={}
        for link,record in db.query(TradeSignalLink,TradeRecord).join(TradeRecord,TradeRecord.external_id==TradeSignalLink.request_id).filter(TradeSignalLink.user_id==identity["id"],TradeRecord.user_id==identity["id"]).all():
            linked.setdefault(link.signal_id,[]).append({"trade_id":record.id,"side":record.side,"status":record.status,"pnl_usd":record.pnl_usd,"tx_signature":record.tx_signature,"explorer_url":_explorer_url(record.chain_id,record.tx_signature)})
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
        return {"ok":True,"count":len(rows),"items":[{"id":r.id,"signal_id":r.signal_id,"symbol":r.symbol,"chain_id":r.chain_id,"token_address":r.token_address,"pool_address":r.pool_address,"setup":r.setup,"timeframe":r.timeframe,"strategy":r.strategy,"reference_price":r.reference_price,"entry_price":r.entry_price,"stop_loss_price":r.stop_loss_price,"take_profit_price":r.take_profit_price,"risk_reward_ratio":r.risk_reward_ratio,"atr14":r.atr14,"confidence_score":r.confidence_score,"confidence_label":r.confidence_label,"invalidation":r.invalidation,"risk_flags":json.loads(r.risk_flags_json or "[]") if r.risk_flags_json else [],"market_risk_level":r.market_risk_level,"data_state":r.data_state,"source":r.source,"candle_time":r.candle_time,"current_price":r.current_price,"return_percent":r.return_percent,"outcome_status":r.outcome_status,"logo":r.logo,"trades":linked.get(r.signal_id,[]),"detected_at":r.detected_at.isoformat() if r.detected_at else None,"created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]}

def _safe_signal_float(value):
    try:
        number=float(value)
    except (TypeError,ValueError):
        return None
    if number!=number or abs(number)==float("inf"):
        return None
    return number


def _signal_history_snapshot(item):
    """Persist only bounded, numeric or short text fields from a detected signal."""
    entry=_safe_signal_float(item.get("entryPrice"))
    flags=item.get("riskFlags") or []
    if not isinstance(flags,list):
        flags=[]
    flags=[str(flag)[:100] for flag in flags[:10]]
    try:
        confidence=int(float(item.get("confidenceScore"))) if item.get("confidenceScore") is not None else None
    except (TypeError,ValueError,OverflowError):
        confidence=None
    if confidence is not None and not 0<=confidence<=100:
        confidence=None
    label=str(item.get("confidenceLabel") or "").upper()
    if label not in ("LOW","MEDIUM","HIGH"):
        label=None
    state=str(item.get("dataState") or "").upper()
    if state not in ("LIVE","CACHED","DELAYED","UNAVAILABLE"):
        state=None
    return {
        "reference_price":entry if entry is not None else _safe_signal_float(item.get("referencePrice")),
        "entry_price":entry,
        "stop_loss_price":_safe_signal_float(item.get("stopLossPrice")),
        "take_profit_price":_safe_signal_float(item.get("takeProfitPrice")),
        "risk_reward_ratio":_safe_signal_float(item.get("riskRewardRatio")),
        "atr14":_safe_signal_float(item.get("atr14")),
        "confidence_score":confidence,
        "confidence_label":label,
        "invalidation":str(item.get("invalidation") or "")[:500] or None,
        "risk_flags_json":json.dumps(flags,separators=(",",":")),
        "market_risk_level":str(item.get("marketRiskLevel") or "")[:40] or None,
        "data_state":state,
        "source":str(item.get("source") or "")[:200] or None,
        "candle_time":str(item.get("candleTime") or "")[:80] or None,
    }


@app.post("/me/signals/history")
def save_signal_history(payload:dict=Body(...), identity:dict=Depends(current_user)):
    items=payload.get("items") or []
    if not isinstance(items,list) or len(items)>50: raise HTTPException(400,"Send at most 50 signal records.")
    saved=0
    new_signals=[]
    daily_limit=20
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if not user or not entitlement(user)["premium_access"]: raise HTTPException(403,"Saving signal history requires an active premium subscription.")
        # Count against the user's saved local timezone when available; otherwise use UTC.
        now=datetime.now(timezone.utc)
        pref=db.get(TrialSignalPreference,identity["id"])
        try:
            local_now=now.astimezone(ZoneInfo(pref.timezone_name)) if pref else now
        except (ZoneInfoNotFoundError,ValueError):
            local_now=now
        local_start=local_now.replace(hour=0,minute=0,second=0,microsecond=0)
        day_start=local_start.astimezone(timezone.utc)
        daily_count=db.query(SignalHistory).filter(
            SignalHistory.user_id==identity["id"], SignalHistory.created_at>=day_start
        ).count()
        remaining=max(0,daily_limit-daily_count)
        for item in items:
            if saved>=remaining: break
            if not isinstance(item,dict): continue
            signal_id=str(item.get("id") or "")
            setup=str(item.get("setup") or "")
            if not signal_id or setup not in ("LONG_SETUP","EXIT_SETUP"): continue
            if db.query(SignalHistory).filter_by(user_id=identity["id"],signal_id=signal_id).first(): continue
            snapshot=_signal_history_snapshot(item)
            price=snapshot["reference_price"]
            detected=None
            try:
                if item.get("detectedAt"): detected=datetime.fromisoformat(str(item["detectedAt"]).replace("Z","+00:00"))
            except ValueError: pass
            symbol=str(item.get("symbol") or item.get("name") or "Unknown")[:100]
            timeframe=str(item.get("timeframe") or "")[:12]
            db.add(SignalHistory(user_id=identity["id"],signal_id=signal_id,symbol=symbol,chain_id=str(item.get("chainId") or "")[:80],token_address=str(item.get("tokenAddress") or "")[:200],pool_address=str(item.get("poolAddress") or "")[:200],setup=setup,timeframe=timeframe,strategy=str(item.get("strategy") or "")[:100],logo=str(item.get("logo") or "")[:1000] or None,detected_at=detected,**snapshot))
            new_signals.append({"symbol":symbol,"setup":setup,"timeframe":timeframe,"signal_id":signal_id})
            saved+=1
        db.commit()
    notification_results=[]
    if new_signals:
        try:
            from app.ext_routes import notify_user
            for signal in new_signals:
                notification_results.append(notify_user(identity["id"], "signals", "HUNTX new trading signal",
                            f'{signal["symbol"]} · {signal["setup"].replace("_", " ")} · {signal["timeframe"]}',
                            {"event":"signal","signal_id":signal["signal_id"]}))
        except Exception as exc:
            notification_results.append({"attempted":0,"accepted":0,"errors":[str(exc)[:120]],"invalid_tokens":[]})
    notifications={"attempted":sum(int(x.get("attempted") or 0) for x in notification_results),
                   "accepted":sum(int(x.get("accepted") or 0) for x in notification_results),
                   "errors":[e for x in notification_results for e in (x.get("errors") or [])][:10]}
    return {"ok":True,"saved":saved,"daily_limit":daily_limit,"notifications":notifications}

@app.get("/me/trades")
def my_trade_history(limit:int=100, identity:dict=Depends(current_user)):
    limit=max(1,min(int(limit),200))
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if not user or not entitlement(user)["premium_access"]: raise HTTPException(403,"Trade history requires an active premium subscription.")
        reconcile_submitted(identity["id"])
        reconcile_evm(identity["id"])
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
        links={l.request_id:l.signal_id for l in db.query(TradeSignalLink).filter_by(user_id=identity["id"]).all()}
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
            items.append({"id":r.id,"external_id":r.external_id,"signal_id":links.get(r.external_id),"symbol":r.symbol,"name":r.name,"logo":r.logo,
                "chain_id":r.chain_id,"token_address":r.token_address,"pool_address":r.pool_address,"side":r.side,
                "status":r.status,"entry_price":r.entry_price,"exit_price":r.exit_price,"quantity":r.quantity,
                "pnl_usd":r.pnl_usd,"current_price":current_price,"unrealized_pnl_usd":unrealised_pnl,
                "unrealized_pnl_percent":unrealised_pct,"market_data_status":market_status,
                "tx_signature":r.tx_signature,"explorer_url":_explorer_url(r.chain_id,r.tx_signature),"opened_at":r.opened_at.isoformat() if r.opened_at else None,
                "closed_at":r.closed_at.isoformat() if r.closed_at else None,
                "created_at":r.created_at.isoformat() if r.created_at else None})
        return {"ok":True,"count":len(items),"items":items}


@app.get("/me/trades/summary")
def my_trade_summary(identity:dict=Depends(current_user)):
    """Realised results from confirmed HUNTX executions only, over the whole history."""
    with Session(engine) as db:
        user=db.get(User,identity["id"])
        if not user or not entitlement(user)["premium_access"]: raise HTTPException(403,"Trade performance requires an active premium subscription.")
        rows=db.query(TradeRecord).filter(TradeRecord.user_id==identity["id"]).all()
    today=datetime.now(timezone.utc).date()
    sells=[r for r in rows if r.side=="SELL"]
    priced=[r for r in sells if r.pnl_usd is not None]
    realised_today=0.0
    for r in priced:
        stamp=r.closed_at
        if stamp and (stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp.astimezone(timezone.utc)).date()==today:
            realised_today+=float(r.pnl_usd)
    return {"ok":True,"realized_pnl_usd":round(sum(float(r.pnl_usd) for r in priced),8),
        "realized_today_usd":round(realised_today,8),"sells":len(sells),
        "winning_sells":sum(1 for r in priced if r.pnl_usd>0),"losing_sells":sum(1 for r in priced if r.pnl_usd<0),
        "sells_without_cost_basis":len(sells)-len(priced),
        "open_positions":sum(1 for r in rows if r.side=="BUY" and r.status=="OPEN"),
        "notice":"Calculated from confirmed HUNTX trades. Tokens bought elsewhere have no recorded cost and are excluded from P/L."}


@app.get("/me/watchlist")
def get_my_watchlist(identity:dict=Depends(require_standard_access)):
    with Session(engine) as db:
        rows=(db.query(WatchlistItem).filter_by(user_id=identity["id"])
              .order_by(WatchlistItem.created_at.desc()).limit(100).all())
        return {"ok":True,"count":len(rows),"items":[
            {"id":r.id,"chain_id":r.chain_id,"token_address":r.token_address,
             "symbol":r.symbol,"name":r.name,"logo":r.logo,
             "created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]}

@app.post("/me/watchlist")
def add_my_watchlist_item(payload:dict=Body(...),identity:dict=Depends(require_standard_access)):
    chain=str(payload.get("chain_id") or "").strip().lower()
    token=str(payload.get("token_address") or "").strip()
    if chain not in {"solana","ethereum","bsc"}:
        raise HTTPException(400,"chain_id must be solana, ethereum or bsc.")
    if chain=="solana":
        if not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}",token):
            raise HTTPException(400,"Enter a valid Solana token address.")
    elif not re.fullmatch(r"0x[a-fA-F0-9]{40}",token):
        raise HTTPException(400,"Enter a valid EVM token address.")
    symbol=str(payload.get("symbol") or "").strip()[:32] or None
    name=str(payload.get("name") or "").strip()[:100] or None
    logo=str(payload.get("logo") or "").strip()[:1000] or None
    if logo and not logo.startswith(("https://","http://")):
        raise HTTPException(400,"logo must be an HTTP(S) URL.")
    with Session(engine) as db:
        existing=db.query(WatchlistItem).filter_by(user_id=identity["id"],chain_id=chain,token_address=token).first()
        if existing:
            return {"ok":True,"created":False,"item":{"id":existing.id,"chain_id":existing.chain_id,"token_address":existing.token_address,"symbol":existing.symbol,"name":existing.name,"logo":existing.logo}}
        count=db.query(WatchlistItem).filter_by(user_id=identity["id"]).count()
        if count>=100: raise HTTPException(409,"Watchlist limit is 100 tokens.")
        row=WatchlistItem(user_id=identity["id"],chain_id=chain,token_address=token,symbol=symbol,name=name,logo=logo)
        db.add(row)
        try: db.commit()
        except IntegrityError:
            db.rollback()
            row=db.query(WatchlistItem).filter_by(user_id=identity["id"],chain_id=chain,token_address=token).first()
            if not row: raise HTTPException(409,"Could not save this watchlist item.")
        else: db.refresh(row)
        return {"ok":True,"created":True,"item":{"id":row.id,"chain_id":row.chain_id,"token_address":row.token_address,"symbol":row.symbol,"name":row.name,"logo":row.logo}}

@app.delete("/me/watchlist/{item_id}")
def remove_my_watchlist_item(item_id:int,identity:dict=Depends(require_standard_access)):
    with Session(engine) as db:
        row=db.query(WatchlistItem).filter_by(id=item_id,user_id=identity["id"]).first()
        if not row: raise HTTPException(404,"Watchlist item not found.")
        db.delete(row); db.commit()
    return {"ok":True,"deleted":True,"id":item_id}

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
from app.solana_routes import router as solana_router, reconcile_submitted
app.include_router(solana_router)
from app.evm_routes import router as evm_router, reconcile_evm
app.include_router(evm_router)
from app.signing_routes import router as signing_router
app.include_router(signing_router)
from app.billing_routes import router as billing_router
app.include_router(billing_router)
from app.alerts import router as alerts_router
from app import reminders  # noqa: F401  registers its tables at startup
app.include_router(alerts_router)
from app.web_search import router as web_search_router
app.include_router(web_search_router, dependencies=[Depends(require_standard_access)])
from app.assistant_routes import router as assistant_router
app.include_router(assistant_router)
from app.ai_chat import router as ai_chat_router
app.include_router(ai_chat_router)
from app.account import router as account_router
app.include_router(account_router)
from app.tron_routes import router as tron_router
app.include_router(tron_router)
Base.metadata.create_all(engine)
