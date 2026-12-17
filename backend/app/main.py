from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from app.crawler import router as crawler_router
from app.wallet import router as wallet_router
from sqlalchemy import create_engine, String, DateTime, Boolean
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session
import os
import jwt
from jwt import PyJWKClient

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
Base.metadata.create_all(engine)
NEON_AUTH_BASE_URL=os.getenv("NEON_AUTH_BASE_URL","").rstrip("/")
NEON_AUTH_JWKS_URL=os.getenv("NEON_AUTH_JWKS_URL","")
_jwks=PyJWKClient(NEON_AUTH_JWKS_URL,cache_keys=True) if NEON_AUTH_JWKS_URL else None
app=FastAPI(title="HUNTX AI API",version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["GET","POST","OPTIONS"], allow_headers=["*"])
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
