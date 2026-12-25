"""HUNTX Spider Wallet background executor.

Runs as a single Render background worker. Wallet keys remain in Privy's managed
wallet infrastructure; this process only holds server API credentials.
"""
import base64
import hashlib
import json
import logging
import math
import os
import time
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN
from urllib.request import Request, urlopen
from urllib.parse import urlencode

from sqlalchemy.orm import Session

from app.crawler import live_technical_signals
from app.main import (
    SpiderAutomation, SpiderExecution, SpiderWallet, PushDevice, SignalPushDelivery, PnlNotificationState,
    TrialSignalDelivery, TradeRecord, User, WorkerHeartbeat, PlatformFee, Session as DbSession, engine, entitlement,
    _risk_guard, _sol_usd_price, _solana_rpc, _json_request, _privy_request, _high_priority_trial_signals,
    _trial_due_slots, SOL_MINT, JUPITER_SWAP_V2, _build_unsigned_spider_transfer, _get_or_create_pending_fee,
)
from app.fees import (
    FeeNotConfigured, FeeVerificationError, calculate_fee_usd, require_chain_fee_config,
    sol_tx_fee_lamports, solana_fee_tx_received_lamports,
)
from zoneinfo import ZoneInfo

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log=logging.getLogger("huntx.spider")
POLL_SECONDS=max(20,int(os.getenv("SPIDER_POLL_SECONDS","60")))
MIN_LIQUIDITY_USD=float(os.getenv("SPIDER_MIN_LIQUIDITY_USD","50000"))
MIN_VOLUME_24H=float(os.getenv("SPIDER_MIN_VOLUME_24H","50000"))
RESERVE_LAMPORTS=20_000_000
SOLANA_CAIP2="solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp"


def _send_push(user_id, title, body, data=None):
    with DbSession(engine) as db:
        tokens=[x.token for x in db.query(PushDevice).filter_by(user_id=user_id).all()]
    if not tokens:
        return 0
    messages=[{"to":token,"title":title,"body":body,"sound":"default","priority":"high","data":data or {}} for token in tokens]
    headers={"Content-Type":"application/json","Accept":"application/json"}
    access=os.getenv("EXPO_ACCESS_TOKEN","").strip()
    if access: headers["Authorization"]="Bearer "+access
    req=Request("https://exp.host/--/api/v2/push/send",data=json.dumps(messages).encode(),headers=headers,method="POST")
    with urlopen(req,timeout=20) as response:
        result=json.loads(response.read().decode("utf-8"))
    receipts=result.get("data") or []
    invalid=[]
    for index,receipt in enumerate(receipts):
        details=receipt.get("details") or {}
        if receipt.get("status")=="error" and details.get("error")=="DeviceNotRegistered" and index<len(tokens):
            invalid.append(tokens[index])
    if invalid:
        with DbSession(engine) as db:
            db.query(PushDevice).filter(PushDevice.token.in_(invalid)).delete(synchronize_session=False)
            db.commit()
    return sum(1 for x in receipts if x.get("status")=="ok")


def _send_pnl_notifications(user_id):
    with DbSession(engine) as db:
        trades=db.query(TradeRecord).filter_by(user_id=user_id,status="OPEN").all()
        snapshots=[(x.id,x.token_address,x.symbol,float(x.entry_price or 0)) for x in trades]
    for trade_id,mint,symbol,entry in snapshots:
        if not mint or entry<=0:
            continue
        try:
            pairs=_json_request("https://api.dexscreener.com/tokens/v1/solana/"+mint,timeout=12)
            pair=max(pairs if isinstance(pairs,list) else [],key=lambda p:float((p.get("liquidity") or {}).get("usd") or 0),default=None)
            price=float((pair or {}).get("priceUsd") or 0)
            if not price or not math.isfinite(price):
                continue
            pnl_percent=((price-entry)/entry)*100
            with DbSession(engine) as db:
                state=db.query(PnlNotificationState).filter_by(user_id=user_id,trade_id=trade_id).first()
                last=state.last_notified_at if state else None
                if last and last.tzinfo is None: last=last.replace(tzinfo=timezone.utc)
                due=(state is None or state.last_pnl_percent is None or
                     abs(pnl_percent-float(state.last_pnl_percent))>=5.0 or
                     (last is not None and (datetime.now(timezone.utc)-last).total_seconds()>=4*3600))
                if not due:
                    continue
                sent=_send_push(user_id,"HUNTX · Estimated position P/L",
                    str(symbol or "TOKEN")+" · "+("+" if pnl_percent>=0 else "")+f"{pnl_percent:.2f}% vs entry",
                    {"type":"position_pnl","trade_id":trade_id,"pnl_percent":round(pnl_percent,2),"estimated":True})
                if sent:
                    if not state:
                        state=PnlNotificationState(user_id=user_id,trade_id=trade_id)
                        db.add(state)
                    state.last_pnl_percent=pnl_percent
                    state.last_notified_at=datetime.now(timezone.utc)
                    db.commit()
        except Exception as exc:
            log.debug("P&L notification skipped for trade %s: %s",trade_id,str(exc)[:120])


def run_notifications_once():
    now=datetime.now(timezone.utc)
    with DbSession(engine) as db:
        devices=db.query(PushDevice).order_by(PushDevice.updated_at.desc()).all()
        user_ids=sorted(set(x.user_id for x in devices))
        zone_by_user={}
        for device in devices:
            zone_by_user.setdefault(device.user_id,device.timezone_name or "UTC")
        eligible=[]
        for user_id in user_ids:
            user=db.get(User,user_id)
            if user and (entitlement(user)["paid"] or entitlement(user)["trial_active"]):
                eligible.append(user_id)
    if not eligible:
        return
    scanned=live_technical_signals(limit=30,timeframe=os.getenv("PUSH_SIGNAL_TIMEFRAME","1h"),
        min_liquidity_usd=MIN_LIQUIDITY_USD,min_volume_24h=MIN_VOLUME_24H,premium_user="push-worker")
    signals=scanned.get("signals") or []
    trial_picks=_high_priority_trial_signals(scanned)
    for user_id in eligible:
        try:
            with DbSession(engine) as db:
                user=db.get(User,user_id)
                if not user: continue
                access=entitlement(user)
                zone_name=zone_by_user.get(user_id,"UTC")
                local_now=now.astimezone(ZoneInfo(zone_name))
                if access["trial_active"] and not access["paid"]:
                    due=_trial_due_slots(local_now)
                    for slot_index,slot in enumerate(due):
                        delivery=db.query(TrialSignalDelivery).filter_by(
                            user_id=user_id,local_date=local_now.date().isoformat(),slot=slot
                        ).first()
                        if not delivery and slot_index<len(trial_picks):
                            delivery=TrialSignalDelivery(
                                user_id=user_id,local_date=local_now.date().isoformat(),slot=slot,
                                timezone_name=zone_name,signal_json=json.dumps(trial_picks[slot_index]),push_sent=False
                            )
                            db.add(delivery)
                            try: db.commit()
                            except Exception:
                                db.rollback()
                                delivery=db.query(TrialSignalDelivery).filter_by(
                                    user_id=user_id,local_date=local_now.date().isoformat(),slot=slot
                                ).first()
                        if delivery and not delivery.push_sent:
                            signal=json.loads(delivery.signal_json)
                            sent=_send_push(user_id,"HUNTX · "+slot+" trial signal",
                                str(signal.get("symbol") or "Token")+" · "+str(signal.get("setup") or "LONG_SETUP").replace("_"," "),
                                {"type":"trial_signal","slot":slot,"token_mint":signal.get("tokenAddress")})
                            if sent:
                                delivery.push_sent=True
                                db.commit()
                elif access["paid"]:
                    _send_pnl_notifications(user_id)
                    for signal in signals:
                        signal_id=":".join([str(signal.get("id")),str(signal.get("timeframe")),str(signal.get("candleTime")),str(signal.get("setup"))])
                        delivery=db.query(SignalPushDelivery).filter_by(user_id=user_id,signal_id=signal_id).first()
                        if not delivery:
                            delivery=SignalPushDelivery(user_id=user_id,signal_id=signal_id,push_sent=False)
                            db.add(delivery)
                            try: db.commit()
                            except Exception:
                                db.rollback()
                                delivery=db.query(SignalPushDelivery).filter_by(user_id=user_id,signal_id=signal_id).first()
                        if delivery and not delivery.push_sent:
                            sent=_send_push(user_id,"HUNTX · "+str(signal.get("setup") or "Market")+" signal",
                                str(signal.get("symbol") or "Token")+" · "+str(signal.get("timeframe") or "1h")+" · Liquidity $"+str(int(float(signal.get("liquidityUsd") or 0))),
                                {"type":"market_signal","signal_id":signal_id,"token_mint":signal.get("tokenAddress")})
                            if sent:
                                delivery.push_sent=True
                                db.commit()
        except Exception as exc:
            log.warning("Push delivery failed for %s: %s",user_id,str(exc)[:180])


def _privy_rpc(wallet_id, transaction_b64, reference_id):
    app_id=os.getenv("PRIVY_APP_ID","").strip()
    app_secret=os.getenv("PRIVY_APP_SECRET","").strip()
    if not app_id or not app_secret:
        raise RuntimeError("Privy server wallet credentials are not configured")
    auth=base64.b64encode((app_id+":"+app_secret).encode()).decode()
    payload={
        "method":"signAndSendTransaction",
        "caip2":SOLANA_CAIP2,
        "reference_id":reference_id[:64],
        "params":{"transaction":transaction_b64,"encoding":"base64"},
    }
    req=Request(
        "https://api.privy.io/v1/wallets/"+wallet_id+"/rpc",
        data=json.dumps(payload).encode(),
        headers={"Authorization":"Basic "+auth,"privy-app-id":app_id,
                 "Content-Type":"application/json","Accept":"application/json"},
        method="POST",
    )
    with urlopen(req,timeout=40) as response:
        return json.loads(response.read().decode("utf-8"))


def _wait_for_confirmation(signature, attempts=18, delay=2):
    for _ in range(attempts):
        result=_solana_rpc("getSignatureStatuses",[[signature],{"searchTransactionHistory":True}])
        values=(result or {}).get("value") or []
        status=values[0] if values else None
        if status:
            if status.get("err") is not None:
                raise RuntimeError("Solana transaction failed on-chain: "+str(status["err"])[:160])
            if status.get("confirmationStatus") in ("confirmed","finalized"):
                return status
        time.sleep(delay)
    raise RuntimeError("Transaction was submitted but did not reach confirmed status before the worker timeout")


def _token_delta(tx, wallet_address, mint):
    meta=(tx or {}).get("meta") or {}
    def amount(rows):
        total=Decimal("0")
        for row in rows or []:
            if row.get("owner")==wallet_address and row.get("mint")==mint:
                info=row.get("uiTokenAmount") or {}
                try: total+=Decimal(str(info.get("uiAmountString") or "0"))
                except Exception: pass
        return total
    return amount(meta.get("postTokenBalances"))-amount(meta.get("preTokenBalances"))


def _wallet_sol_delta(tx, wallet_address):
    transaction=((tx or {}).get("transaction") or {})
    message=transaction.get("message") or {}
    keys=message.get("accountKeys") or []
    key_strings=[item.get("pubkey") if isinstance(item,dict) else str(item) for item in keys]
    if wallet_address not in key_strings:
        raise RuntimeError("Confirmed transaction does not contain the Spider Wallet account")
    index=key_strings.index(wallet_address)
    meta=(tx or {}).get("meta") or {}
    before=meta.get("preBalances") or []
    after=meta.get("postBalances") or []
    if index>=len(before) or index>=len(after):
        raise RuntimeError("Confirmed transaction is missing Spider Wallet SOL balance effects")
    return int(after[index])-int(before[index])


def _record_confirmed_trade(user_id, wallet_address, signal, side, signature, amount_usd, tx, sol_price_usd):
    now=datetime.now(timezone.utc)
    token_delta=_token_delta(tx,wallet_address,str(signal.get("tokenAddress") or ""))
    if not math.isfinite(float(sol_price_usd)) or float(sol_price_usd)<=0:
        raise RuntimeError("A verified SOL/USD reference is required to record the trade fill")
    sol_delta=_wallet_sol_delta(tx,wallet_address)
    network_fee=int(((tx or {}).get("meta") or {}).get("fee") or 0)
    if side=="BUY":
        fill_value_usd=float(amount_usd)
        price=fill_value_usd/float(token_delta) if token_delta>0 else 0.0
        actual_fee_basis_atomic=max(0,int((-sol_delta)-network_fee))
    else:
        received_lamports=max(0,sol_delta+network_fee)
        fill_value_usd=(received_lamports/1_000_000_000)*float(sol_price_usd)
        price=fill_value_usd/float(abs(token_delta)) if token_delta<0 else 0.0
        actual_fee_basis_atomic=int(received_lamports)
    actual_fee_basis_usd=float(Decimal(actual_fee_basis_atomic)/Decimal(1_000_000_000)*Decimal(str(sol_price_usd)))
    fee_info={"trade_ids":[],"side":side,"executed_sol_atomic":actual_fee_basis_atomic,
              "executed_usd":actual_fee_basis_usd,"sol_price_usd":float(sol_price_usd),"already_recorded":False}
    delta=_token_delta(tx,wallet_address,str(signal.get("tokenAddress") or ""))
    with DbSession(engine) as db:
        existing_trade=db.query(TradeRecord).filter_by(user_id=user_id,tx_signature=signature).first()
        if existing_trade:
            fee_info["trade_ids"]=[existing_trade.id]
            fee_info["already_recorded"]=True
            return fee_info
        trade_ids=[]
        if side=="BUY":
            if delta<=0:
                raise RuntimeError("Confirmed BUY did not produce a positive token balance delta")
            buy_record=TradeRecord(
                user_id=user_id,external_id=signature,symbol=str(signal.get("symbol") or "TOKEN"),
                name=signal.get("name"),logo=signal.get("logo"),chain_id="solana",
                token_address=signal.get("tokenAddress"),pool_address=signal.get("poolAddress"),
                side="BUY",status="OPEN",entry_price=price,quantity=float(delta),
                tx_signature=signature,opened_at=now,
            )
            db.add(buy_record)
            db.flush()
            trade_ids.append(buy_record.id)
        else:
            if delta>=0:
                raise RuntimeError("Confirmed SELL did not reduce the token balance")
            open_rows=db.query(TradeRecord).filter_by(
                user_id=user_id,token_address=signal.get("tokenAddress"),status="OPEN"
            ).all()
            if not open_rows:
                raise RuntimeError("No tracked open position exists for this EXIT signal")
            remaining_sold=abs(delta)
            for row in open_rows:
                if remaining_sold<=0: break
                row_quantity=Decimal(str(row.quantity or 0))
                close_qty=min(row_quantity,remaining_sold)
                if close_qty<=0: continue
                remaining_qty=row_quantity-close_qty
                if remaining_qty>0:
                    remainder_record=TradeRecord(
                        user_id=user_id, symbol=row.symbol, name=row.name, logo=row.logo,
                        chain_id=row.chain_id, token_address=row.token_address, pool_address=row.pool_address,
                        side="BUY", status="OPEN", entry_price=row.entry_price,
                        quantity=float(remaining_qty), opened_at=row.opened_at,
                    )
                    db.add(remainder_record)
                    db.flush()
                    trade_ids.append(remainder_record.id)
                row.status="CLOSED"
                row.side="SELL"
                row.exit_price=price
                row.pnl_usd=(price-float(row.entry_price or 0))*float(close_qty)
                row.quantity=float(close_qty)
                row.tx_signature=signature
                row.closed_at=now
                trade_ids.append(row.id)
                remaining_sold-=close_qty
            if remaining_sold>Decimal("0.00000001"):
                raise RuntimeError("Sold amount exceeded HUNTX-tracked open position quantity")
        db.commit()
        fee_info["trade_ids"]=trade_ids
        return fee_info


def _submit_spider_fee_transfer(row_id):
    with DbSession(engine) as db:
        row=db.get(PlatformFee,row_id)
        if not row or row.status=="COLLECTED":
            return row
        user_id=row.user_id
        recipient=row.receiving_wallet
        trade_tx_id=row.trade_tx_id
        decimals=int(row.decimals or 9)
        lamports=int((Decimal(str(row.fee_amount))*(Decimal(10)**decimals)).to_integral_value(rounding=ROUND_DOWN))
        wallet=db.get(SpiderWallet,user_id)
        if lamports<=0 or not wallet or wallet.status!="ACTIVE":
            row.error="No active Spider Wallet or positive fee amount available for fee collection."
            db.commit()
            return row
        wallet_address=wallet.public_address
        provider_wallet_id=wallet.provider_wallet_id
    try:
        latest=_solana_rpc("getLatestBlockhash",[{"commitment":"confirmed"}])
        blockhash=latest["value"]["blockhash"]
        tx_b64=_build_unsigned_spider_transfer(wallet_address,recipient,lamports,blockhash)
        ref="huntx-fee-"+hashlib.sha256((str(user_id)+trade_tx_id+str(lamports)).encode()).hexdigest()[:32]
        result=_privy_rpc(provider_wallet_id,tx_b64,ref)
        data=result.get("data") or {}
        signature=str(data.get("signature") or data.get("hash") or data.get("transaction_hash") or "")
        if not signature:
            raise RuntimeError("Privy did not return a platform fee transaction signature")
        _wait_for_confirmation(signature)
        tx=_solana_rpc("getTransaction",[signature,{"encoding":"jsonParsed","commitment":"confirmed","maxSupportedTransactionVersion":0}])
        solana_fee_tx_received_lamports(tx,recipient,lamports)
        with DbSession(engine) as db:
            row=db.get(PlatformFee,row_id)
            if row and row.status!="COLLECTED":
                row.status="COLLECTED"
                row.onchain_verified=True
                row.fee_tx_id=signature
                row.collected_at=datetime.now(timezone.utc)
                row.error=None
                db.commit()
            return row
    except Exception as exc:
        with DbSession(engine) as db:
            row=db.get(PlatformFee,row_id)
            if row and row.status!="COLLECTED":
                row.error=str(exc)[:500]
                db.commit()
            return row

def _collect_spider_platform_fee(user_id, wallet_address, side, trade_signature, fee_info):
    try:
        config=require_chain_fee_config("solana")
    except Exception as exc:
        log.warning("Spider platform fee NOT CONFIGURED for %s: %s",str(trade_signature)[:12],str(exc)[:160])
        return None
    if not isinstance(fee_info,dict):
        return None
    basis=int(fee_info.get("executed_sol_atomic") or 0)
    if basis<=0:
        return None
    lamports=sol_tx_fee_lamports(basis)
    if lamports<=0:
        return None
    fee_sol=Decimal(lamports)/Decimal(1_000_000_000)
    fee_usd=calculate_fee_usd(fee_sol,fee_info.get("sol_price_usd") or 0)
    trade_ids=fee_info.get("trade_ids") or []
    trade_id=str(trade_ids[0]) if trade_ids else ""
    with DbSession(engine) as db:
        row=_get_or_create_pending_fee(db,user_id,trade_id,trade_signature,"solana",side,"SPIDER_WALLET",
            fee_info.get("executed_usd"),fee_sol,fee_usd,config)
        db.commit()
        row_id=row.id
        status=row.status
    if status=="COLLECTED":
        return row
    return _submit_spider_fee_transfer(row_id)

def reconcile_pending_fees():
    with DbSession(engine) as db:
        rows=db.query(PlatformFee).filter_by(chain="solana",source="SPIDER_WALLET",status="PENDING").all()
        ids=[row.id for row in rows]
    for row_id in ids:
        try:
            _submit_spider_fee_transfer(row_id)
        except Exception as exc:
            log.warning("Spider platform fee reconciliation failed for %s: %s",row_id,str(exc)[:180])

def _execute_signal(user_id, wallet, signal, policy):
    mint=str(signal.get("tokenAddress") or "")
    if not mint or signal.get("chainId")!="solana" or signal.get("riskFlags"):
        return "SKIPPED"
    require_chain_fee_config("solana")
    side="BUY" if signal.get("setup")=="LONG_SETUP" else "SELL"
    signal_id=":".join([str(signal.get("id")),str(signal.get("timeframe")),str(signal.get("candleTime")),side])
    with DbSession(engine) as db:
        existing=db.query(SpiderExecution).filter_by(user_id=user_id,signal_id=signal_id).first()
        if existing:
            return "DUPLICATE"
        execution=SpiderExecution(
            user_id=user_id,signal_id=signal_id,wallet_address=wallet.public_address,
            token_mint=mint,symbol=str(signal.get("symbol") or "TOKEN"),side=side,
            status="QUEUED",amount_usd=float(policy.max_trade_usd if side=="BUY" else 0),
        )
        db.add(execution)
        try: db.commit()
        except Exception:
            db.rollback()
            return "DUPLICATE"
        execution_id=execution.id

    try:
        supply=_solana_rpc("getTokenSupply",[mint,{"commitment":"confirmed"}])
        decimals=int(supply["value"]["decimals"])
        if decimals<0 or decimals>18: raise RuntimeError("Unsupported token decimal precision")
        signal_price=Decimal(str(signal.get("priceUsd") or "0"))
        if not signal_price.is_finite() or signal_price<=0: raise RuntimeError("Signal price is missing or invalid")
        sol_price=Decimal(str(_sol_usd_price()))
        buy_amount_usd=Decimal("0")
        if side=="BUY":
            with DbSession(engine) as db:
                existing_position=db.query(TradeRecord).filter_by(user_id=user_id,token_address=mint,status="OPEN").first()
                if existing_position:
                    raise RuntimeError("An HUNTX-tracked position is already open for this token")
                _,guard=_risk_guard(db,user_id,float(policy.max_trade_usd),exclude_spider_execution_id=execution_id)
                if not guard["allowed"]:
                    raise RuntimeError("Risk guard blocked entry: "+",".join(guard["reasons"]))
            lamports=int((Decimal(str(policy.max_trade_usd))/sol_price*Decimal(1_000_000_000)).to_integral_value(rounding=ROUND_DOWN))
            buy_amount_usd=(Decimal(lamports)/Decimal(1_000_000_000))*sol_price
            estimated_fee_lamports=sol_tx_fee_lamports(lamports)
            balance=int((_solana_rpc("getBalance",[wallet.public_address,{"commitment":"confirmed"}]) or {}).get("value",0))
            if lamports<=0 or balance<lamports+estimated_fee_lamports+RESERVE_LAMPORTS:
                raise RuntimeError("Spider Wallet does not have enough SOL for this order, the 1% platform fee and reserve")
            params={"inputMint":SOL_MINT,"outputMint":mint,"amount":str(lamports),"taker":wallet.public_address}
        else:
            pair=_json_request("https://api.dexscreener.com/tokens/v1/solana/"+mint,timeout=12)
            accounts=_solana_rpc("getTokenAccountsByOwner",[wallet.public_address,{"mint":mint},{"encoding":"jsonParsed","commitment":"confirmed"}])
            raw=sum(int(x["account"]["data"]["parsed"]["info"]["tokenAmount"].get("amount") or "0") for x in (accounts or {}).get("value",[]))
            with DbSession(engine) as db:
                open_rows=db.query(TradeRecord).filter_by(user_id=user_id,token_address=mint,status="OPEN").all()
                tracked=sum(Decimal(str(x.quantity or 0)) for x in open_rows)
            tracked_raw=int((tracked*(Decimal(10)**decimals)).to_integral_value(rounding=ROUND_DOWN))
            sell_raw=min(raw,tracked_raw)
            if sell_raw<=0: raise RuntimeError("No HUNTX-tracked Spider Wallet position to sell")
            params={"inputMint":mint,"outputMint":SOL_MINT,"amount":str(sell_raw),"taker":wallet.public_address}

        headers={"x-api-key":os.getenv("JUPITER_API_KEY","")}
        headers={k:v for k,v in headers.items() if v}
        order=_json_request(JUPITER_SWAP_V2+"/order?"+__import__("urllib.parse").parse.urlencode(params),headers=headers,timeout=30)
        if not order.get("transaction") or not order.get("requestId"):
            raise RuntimeError("Jupiter returned no executable swap route")
        output_atomic=Decimal(str(order.get("outAmount") or "0"))
        if output_atomic<=0: raise RuntimeError("Jupiter route returned an empty output amount")
        if side=="BUY":
            output_tokens=output_atomic/(Decimal(10)**decimals)
            implied_price=buy_amount_usd/output_tokens if output_tokens>0 else Decimal("0")
            deviation=abs(implied_price/signal_price-Decimal("1")) if implied_price>0 else Decimal("999")
        else:
            input_tokens=Decimal(str(params["amount"]))/(Decimal(10)**decimals)
            routed_value=(output_atomic/Decimal(1_000_000_000))*sol_price
            expected_value=input_tokens*signal_price
            deviation=abs(routed_value/expected_value-Decimal("1")) if expected_value>0 else Decimal("999")
        if deviation>Decimal("0.05"):
            raise RuntimeError("Jupiter execution price differs from the live signal reference by more than 5%; no signature requested")
        ref="huntx-"+hashlib.sha256((user_id+signal_id).encode()).hexdigest()[:40]
        with DbSession(engine) as db:
            row=db.get(SpiderExecution,execution_id)
            row.status="ORDERED"
            row.amount_usd=float(buy_amount_usd if side=="BUY" else Decimal("0"))
            row.provider_reference_id=ref
            row.signal_json=json.dumps(signal)
            db.commit()
        signed=_privy_rpc(wallet.provider_wallet_id,order["transaction"],ref)
        data=signed.get("data") or {}
        signature=str(data.get("signature") or data.get("hash") or data.get("transaction_hash") or "")
        if not signature:
            raise RuntimeError("Privy did not return a transaction signature")
        with DbSession(engine) as db:
            row=db.get(SpiderExecution,execution_id)
            row.status="SUBMITTED"
            row.tx_signature=signature
            db.commit()
        _wait_for_confirmation(signature)
        tx=_solana_rpc("getTransaction",[signature,{"encoding":"jsonParsed","commitment":"confirmed","maxSupportedTransactionVersion":0}])
        if not tx or not tx.get("meta") or tx["meta"].get("err") is not None:
            raise RuntimeError("Confirmed transaction metadata is unavailable or reports an error")
        fee_info=_record_confirmed_trade(user_id,wallet.public_address,signal,side,signature,
                                float(buy_amount_usd if side=="BUY" else 0),tx,float(sol_price))
        try:
            _collect_spider_platform_fee(user_id,wallet.public_address,side,signature,fee_info)
        except Exception as fee_exc:
            log.warning("Spider platform fee pending for %s: %s",str(signature)[:12],str(fee_exc)[:180])
        with DbSession(engine) as db:
            row=db.get(SpiderExecution,execution_id)
            row.status="CONFIRMED"
            row.updated_at=datetime.now(timezone.utc)
            db.commit()
        _send_push(user_id,"HUNTX · Spider Wallet trade confirmed",
            side+" "+str(signal.get("symbol") or "TOKEN")+" · confirmed on Solana",
            {"type":"spider_trade","signature":signature,"token_mint":mint})
        with DbSession(engine) as db:
            automation=db.get(SpiderAutomation,user_id)
            if automation:
                automation.last_error=None
                db.commit()
        return "CONFIRMED"
    except Exception as exc:
        with DbSession(engine) as db:
            row=db.get(SpiderExecution,execution_id)
            if row:
                row.status="SUBMITTED_UNCONFIRMED" if row.tx_signature else ("ORDERED" if row.provider_reference_id else "FAILED")
                row.error=str(exc)[:500]
                row.updated_at=datetime.now(timezone.utc)
                db.commit()
        raise


def _find_privy_signature(reference_id):
    result=_privy_request("GET","/v1/transactions?"+urlencode({"reference_id":reference_id}))
    rows=result.get("data") or result.get("transactions") or result.get("items") or []
    if isinstance(rows,dict): rows=[rows]
    for item in rows if isinstance(rows,list) else []:
        signature=item.get("transaction_hash") or item.get("signature") or item.get("hash")
        if signature: return str(signature)
    return None


def reconcile_pending_executions():
    with DbSession(engine) as db:
        pending=db.query(SpiderExecution).filter(
            SpiderExecution.status.in_(["ORDERED","SUBMITTED","SUBMITTED_UNCONFIRMED"])
        ).all()
        snapshots=[{
            "id":x.id,"user_id":x.user_id,"wallet_address":x.wallet_address,"token_mint":x.token_mint,
            "symbol":x.symbol,"side":x.side,"amount_usd":x.amount_usd,"signature":x.tx_signature,
            "reference_id":x.provider_reference_id,"signal_json":x.signal_json,"created_at":x.created_at,
        } for x in pending]
    for item in snapshots:
        try:
            signature=item["signature"]
            if not signature and item["reference_id"]:
                signature=_find_privy_signature(item["reference_id"])
                if signature:
                    with DbSession(engine) as db:
                        row=db.get(SpiderExecution,item["id"])
                        row.tx_signature=signature
                        row.status="SUBMITTED"
                        db.commit()
            if not signature:
                created=item["created_at"]
                if created and created.tzinfo is None: created=created.replace(tzinfo=timezone.utc)
                if created and (datetime.now(timezone.utc)-created).total_seconds()>600:
                    with DbSession(engine) as db:
                        row=db.get(SpiderExecution,item["id"])
                        row.status="FAILED"
                        row.error="No provider transaction was found for the stored reference ID after 10 minutes; manual review required."
                        db.commit()
                continue
            statuses=(_solana_rpc("getSignatureStatuses",[[signature],{"searchTransactionHistory":True}]) or {}).get("value") or []
            status=statuses[0] if statuses else None
            if not status:
                continue
            if status.get("err") is not None:
                with DbSession(engine) as db:
                    row=db.get(SpiderExecution,item["id"])
                    row.status="FAILED"
                    row.error=str(status["err"])[:500]
                    db.commit()
                _send_push(item["user_id"],"HUNTX · Spider Wallet trade failed","A submitted transaction failed on-chain.",{"type":"system_alert","signature":signature})
                continue
            if status.get("confirmationStatus") not in ("confirmed","finalized"):
                continue
            tx=_solana_rpc("getTransaction",[signature,{"encoding":"jsonParsed","commitment":"confirmed","maxSupportedTransactionVersion":0}])
            if not tx or not tx.get("meta") or tx["meta"].get("err") is not None:
                continue
            signal=json.loads(item["signal_json"] or "{}")
            fee_info=_record_confirmed_trade(item["user_id"],item["wallet_address"],signal,item["side"],signature,item["amount_usd"],tx,_sol_usd_price())
            try:
                _collect_spider_platform_fee(item["user_id"],item["wallet_address"],item["side"],signature,fee_info)
            except Exception as fee_exc:
                log.warning("Spider platform fee pending for %s: %s",str(signature)[:12],str(fee_exc)[:180])
            with DbSession(engine) as db:
                row=db.get(SpiderExecution,item["id"])
                row.status="CONFIRMED"
                row.error=None
                row.updated_at=datetime.now(timezone.utc)
                db.commit()
            _send_push(item["user_id"],"HUNTX · Spider Wallet trade confirmed",
                item["side"]+" "+str(item["symbol"] or "TOKEN")+" · confirmed on Solana",
                {"type":"spider_trade","signature":signature,"token_mint":item["token_mint"]})
        except Exception as exc:
            log.warning("Spider execution reconciliation failed for %s: %s",item["id"],str(exc)[:180])


def run_once():
    reconcile_pending_executions()
    reconcile_pending_fees()
    with DbSession(engine) as db:
        rows=db.query(SpiderAutomation,SpiderWallet).join(
            SpiderWallet,SpiderWallet.user_id==SpiderAutomation.user_id
        ).filter(SpiderAutomation.enabled.is_(True),SpiderWallet.status=="ACTIVE").all()
        targets=[(a.user_id,a.timeframe) for a,w in rows]
    if not targets:
        return
    by_timeframe={}
    for _,timeframe in targets:
        if timeframe not in by_timeframe:
            by_timeframe[timeframe]=live_technical_signals(
                limit=30,timeframe=timeframe,min_liquidity_usd=MIN_LIQUIDITY_USD,
                min_volume_24h=MIN_VOLUME_24H,premium_user="spider-worker"
            )
    for user_id,timeframe in targets:
        with DbSession(engine) as db:
            user=db.get(User,user_id)
            automation=db.get(SpiderAutomation,user_id)
            wallet=db.get(SpiderWallet,user_id)
            if not user or not automation or not automation.enabled or not wallet:
                continue
            if not entitlement(user)["premium_access"]:
                automation.enabled=False
                automation.last_error="Premium subscription inactive; automation paused."
                db.commit()
                _send_push(user_id,"HUNTX · Spider Wallet paused","Premium subscription inactive. Automated trading has been paused.",{"type":"system_alert"})
                continue
            policy=db.get(__import__("app.main",fromlist=["RiskPolicy"]).RiskPolicy,user_id)
            if not policy:
                message="Risk settings are not configured."
                notify=automation.last_error!=message
                automation.last_error=message
                db.commit()
                if notify: _send_push(user_id,"HUNTX · Spider Wallet paused","Risk settings are missing. Automation remains disabled until they are restored.",{"type":"system_alert"})
                continue
            automation.last_scan_at=datetime.now(timezone.utc)
            db.commit()
            detached_wallet=wallet
            detached_policy=policy
        signals=(by_timeframe.get(timeframe) or {}).get("signals") or []
        for signal in signals:
            if signal.get("setup") not in ("LONG_SETUP","EXIT_SETUP"):
                continue
            if float(signal.get("liquidityUsd") or 0)<MIN_LIQUIDITY_USD or float(signal.get("volume24h") or 0)<MIN_VOLUME_24H:
                continue
            try:
                _execute_signal(user_id,detached_wallet,signal,detached_policy)
            except Exception as exc:
                log.warning("Spider execution blocked for %s: %s",user_id,str(exc)[:220])
                with DbSession(engine) as db:
                    automation=db.get(SpiderAutomation,user_id)
                    previous=automation.last_error if automation else None
                    if automation:
                        automation.last_error=str(exc)[:500]
                        db.commit()
                if not previous or previous!=str(exc)[:500]:
                    _send_push(user_id,"HUNTX · Spider Wallet system alert",str(exc)[:180],{"type":"system_alert"})


def _update_worker_heartbeat():
    with DbSession(engine) as db:
        row=db.get(WorkerHeartbeat,"huntx-background")
        if not row:
            row=WorkerHeartbeat(name="huntx-background")
            db.add(row)
        row.spider_enabled=(
            os.getenv("SPIDER_WORKER_ENABLED","").lower()=="true" and
            all(os.getenv(k) for k in ("PRIVY_APP_ID","PRIVY_APP_SECRET","PRIVY_SOLANA_POLICY_ID","JUPITER_API_KEY","SOLANA_RPC_URL"))
        )
        row.push_enabled=os.getenv("PUSH_WORKER_ENABLED","").lower()=="true"
        row.last_seen_at=datetime.now(timezone.utc)
        db.commit()


def main():
    if os.getenv("SPIDER_WORKER_ENABLED","").lower()!="true" and os.getenv("PUSH_WORKER_ENABLED","").lower()!="true":
        log.warning("Both Spider Wallet execution and push delivery are disabled; worker will remain idle.")
    while True:
        try:
            _update_worker_heartbeat()
            if os.getenv("SPIDER_WORKER_ENABLED","").lower()=="true":
                run_once()
            if os.getenv("PUSH_WORKER_ENABLED","").lower()=="true":
                run_notifications_once()
            _update_worker_heartbeat()
        except Exception:
            log.exception("Spider worker iteration failed")
        time.sleep(POLL_SECONDS)


if __name__=="__main__":
    main()
