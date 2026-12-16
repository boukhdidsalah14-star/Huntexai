from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.crawler import router as crawler_router\nfrom app.wallet import router as wallet_router
from sqlalchemy import create_engine, String, DateTime, Boolean
from sqlalchemy.orm import DeclarativeBase, mapped_column, Session
import os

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
app=FastAPI(title="HUNTX AI API",version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["GET","POST","OPTIONS"], allow_headers=["*"])
app.include_router(crawler_router)\napp.include_router(wallet_router)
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
@app.post("/users")
def create_user(payload: dict):
    uid=str(payload.get("id","")).strip(); email=str(payload.get("email","")).strip().lower()
    if not uid or not email: raise HTTPException(400,"id and email required")
    with Session(engine) as db:
        if db.get(User,uid): raise HTTPException(409,"user already exists")
        u=User(id=uid,email=email); db.add(u); db.commit(); db.refresh(u)
        return {"id":u.id,"email":u.email,**entitlement(u)}
@app.get("/users/{user_id}/entitlements")
def get_entitlements(user_id:str):
    with Session(engine) as db:
        u=db.get(User,user_id)
        if not u: raise HTTPException(404,"user not found")
        return entitlement(u)
@app.get("/users/{user_id}/feature/{feature}")
def check_feature(user_id:str,feature:str):
    with Session(engine) as db:
        u=db.get(User,user_id)
        if not u: raise HTTPException(404,"user not found")
        e=entitlement(u)
        if feature in PREMIUM: allowed=e["premium_access"]
        elif feature in STANDARD: allowed=e["standard_access"]
        else: raise HTTPException(404,"unknown feature")
        return {"feature":feature,"allowed":allowed,"reason":"active_subscription" if e["paid"] else ("trial" if e["trial_active"] else "trial_expired")}
