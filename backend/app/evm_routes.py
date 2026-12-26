"""Ethereum / BNB Smart Chain manual trading via the 0x Swap API v2, fee in the native coin.

0x takes the 1% inside the swap transaction (swapFeeToken = native). The server never signs or
broadcasts: the wallet sends the exact transaction returned here, then reports its hash. A trade is
recorded only once that transaction is in a finalized block and a call trace shows the fee arriving.
Fails closed without ZEROX_API_KEY and a trace-capable RPC per chain.
"""
import json
import math
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, mapped_column

from app import main as m
from app.chain_config import BSC_FEE_RECIPIENT, ETHEREUM_FEE_RECIPIENT
from app.fee_ledger import FEE_RATE_BPS, fee_status, native_fee_atomic

router = APIRouter(tags=["evm-trading"])
ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")
HASH = re.compile(r"0x[0-9a-fA-F]{64}")
NATIVE = "0xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
ALLOWANCE_HOLDER = "0x0000000000001ff3684f28c67538d4d072c22734"
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
ZEROX = "https://api.0x.org/swap/allowance-holder/quote"
WEI = Decimal(10) ** 18
CHAINS = {
    "ethereum": {"chain_id": 1, "asset": "ETH", "rpc_env": "ETHEREUM_RPC_URL", "fee_recipient": ETHEREUM_FEE_RECIPIENT,
                 "wrapped": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2", "explorer": "https://etherscan.io/tx/"},
    "bsc": {"chain_id": 56, "asset": "BNB", "rpc_env": "BSC_RPC_URL", "fee_recipient": BSC_FEE_RECIPIENT,
            "wrapped": "0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c", "explorer": "https://bscscan.com/tx/"},
}


class EvmOrderPlan(m.Base):
    __tablename__ = "evm_order_plans"
    request_id = mapped_column(String, primary_key=True)
    chain = mapped_column(String, nullable=False)
    tx_json = mapped_column(Text, nullable=False)
    fee_floor_wei = mapped_column(String, nullable=False)
    created_block = mapped_column(Integer, nullable=False)
    created_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


def _rpc(chain, method, params):
    url = os.getenv(CHAINS[chain]["rpc_env"], "").strip()
    result = m._json_request(url, "POST", {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=25)
    if result.get("error"):
        raise RuntimeError(str(result["error"])[:200])
    return result.get("result")


def _zerox(params):
    return m._json_request(ZEROX + "?" + urlencode(params), timeout=25,
                           headers={"0x-api-key": os.getenv("ZEROX_API_KEY", ""), "0x-version": "v2"})


def missing_config(chain):
    missing = [k for k in ("ZEROX_API_KEY", CHAINS[chain]["rpc_env"]) if not os.getenv(k, "").strip()]
    if not CHAINS[chain]["fee_recipient"]:
        missing.append("HUNTX_FEE_RECIPIENT_" + chain.upper())
    return missing


def _require_chain(chain):
    if chain not in CHAINS:
        raise HTTPException(400, "Chain must be ethereum or bsc.")
    missing = missing_config(chain)
    if missing:
        raise HTTPException(503, f"{chain} trading is unavailable. Missing server settings: {', '.join(missing)}.")
    return CHAINS[chain]


def _native_usd(chain):
    wrapped = CHAINS[chain]["wrapped"]
    pairs = m._json_request(f"https://api.dexscreener.com/tokens/v1/{chain}/{wrapped}", timeout=12)
    own = [p for p in (pairs if isinstance(pairs, list) else [])
           if str((p.get("baseToken") or {}).get("address", "")).lower() == wrapped.lower()]
    best = max(own, key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0), default=None)
    price = float((best or {}).get("priceUsd") or 0)
    if not math.isfinite(price) or price <= 0:
        raise RuntimeError("no live native price")
    return price


@router.get("/trading/chains")
def chain_capabilities():
    out = {"solana": {"configured": bool(os.getenv("JUPITER_API_KEY", "").strip()), "app_wallet_flow": True,
                      "live_verified": False}}
    for name, cfg in CHAINS.items():
        out[name] = {"chain_id": cfg["chain_id"], "configured": not missing_config(name), "missing": missing_config(name),
                     "app_wallet_flow": False, "live_verified": False}
    out["base"] = {"configured": False, "status": "not_implemented"}
    out["robinhood_chain"] = {"configured": False, "status": "not_implemented"}
    return out


@router.post("/me/trading/evm/order")
def create_evm_order(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    with Session(m.engine) as db:
        m._premium_user(db, identity["id"])
    chain = str(payload.get("chain") or "")
    cfg = _require_chain(chain)
    wallet, token = str(payload.get("wallet_address") or "").lower(), str(payload.get("token_address") or "").lower()
    side = str(payload.get("side") or "BUY").upper()
    if not ADDRESS.fullmatch(wallet) or not ADDRESS.fullmatch(token) or token == NATIVE:
        raise HTTPException(400, "Enter a valid wallet and token contract address.")
    if side not in ("BUY", "SELL"):
        raise HTTPException(400, "Side must be BUY or SELL.")
    signal_id = str(payload.get("signal_id") or "") or None
    if signal_id:
        with Session(m.engine) as db:
            m._verify_signal(db, identity["id"], signal_id, chain, token)
    recipient = cfg["fee_recipient"].lower()
    if not ADDRESS.fullmatch(recipient) or wallet == recipient:
        raise HTTPException(400, "The fee wallet cannot be used as a trading wallet.")
    try:
        amount = Decimal(str(payload.get("native_amount" if side == "BUY" else "token_amount")))
        if not amount.is_finite() or amount <= 0:
            raise InvalidOperation
    except (InvalidOperation, TypeError, ValueError):
        raise HTTPException(400, "Enter a positive amount (native_amount to buy, token_amount to sell).")
    try:
        if int(_rpc(chain, "eth_chainId", []), 16) != cfg["chain_id"]:
            raise RuntimeError("RPC is for a different chain")
        # Refuse to trade if we could not later prove the fee arrived.
        _rpc(chain, "debug_traceCall", [{"from": wallet, "to": wallet}, "latest", {"tracer": "callTracer"}])
        block = int(_rpc(chain, "eth_blockNumber", []), 16)
        decimals = int(_rpc(chain, "eth_call", [{"to": token, "data": "0x313ce567"}, "latest"]), 16)
        if not 0 <= decimals <= 36:
            raise RuntimeError("unsupported token decimals")
        price = _native_usd(chain)
    except Exception as exc:
        raise HTTPException(502, "Could not verify chain or market data: " + str(exc)[:140])
    atomic = int(amount * (WEI if side == "BUY" else Decimal(10) ** decimals))
    if atomic <= 0:
        raise HTTPException(400, "Amount is below token precision.")
    sell, buy = (NATIVE, token) if side == "BUY" else (token, NATIVE)
    if side == "BUY":
        with Session(m.engine) as db:
            _, guard = m._risk_guard(db, identity["id"], float(amount) * price, chain=chain)
        if not guard["allowed"]:
            raise HTTPException(409, {"message": "Trade blocked by your risk settings.", "risk": guard})
    with Session(m.engine) as db:
        slippage_bps = m._chain_slippage_bps(db, identity["id"], chain)
    try:
        quote = _zerox({"chainId": cfg["chain_id"], "sellToken": sell, "buyToken": buy, "sellAmount": str(atomic),
                        "taker": wallet, "slippagePpm": slippage_bps * 100, "swapFeeRecipient": recipient,
                        "swapFeeBps": FEE_RATE_BPS, "swapFeeToken": NATIVE})
        if not quote.get("liquidityAvailable"):
            raise ValueError("no liquidity")
        fee = (quote.get("fees") or {}).get("integratorFee") or {}
        fee_wei = int(fee["amount"])
        if str(fee.get("token", "")).lower() != NATIVE:
            raise ValueError("router did not price the fee in the native coin")
        issues = quote.get("issues") or {}
        if issues.get("balance"):
            raise ValueError("insufficient balance")
        native_side = atomic if side == "BUY" else int(quote["minBuyAmount"])
        # Fee must be about 1% of the native side: never more, allow router rounding below.
        ceiling = native_side * 102 // 10000 if side == "BUY" else int(quote["buyAmount"]) * 102 // 10000
        if fee_wei <= 0 or fee_wei > ceiling or fee_wei < native_fee_atomic(native_side) * 98 // 100:
            raise ValueError("router fee does not match 1%")
        raw = quote["transaction"]
        tx = {"chainId": cfg["chain_id"], "from": wallet, "to": str(raw["to"]).lower(), "data": str(raw["data"]).lower(),
              "value": str(int(raw.get("value") or 0))}
        if not ADDRESS.fullmatch(tx["to"]) or int(tx["value"]) != (atomic if side == "BUY" else 0):
            raise ValueError("unexpected transaction value or destination")
        approval = None
        allowance = issues.get("allowance")
        if side == "SELL" and allowance:
            if str(allowance.get("spender", "")).lower() != ALLOWANCE_HOLDER:
                raise ValueError("unexpected approval spender")
            approval = {"chainId": cfg["chain_id"], "from": wallet, "to": token, "value": "0",
                        "data": "0x095ea7b3" + ALLOWANCE_HOLDER[2:].rjust(64, "0") + format(atomic, "064x")}
    except Exception as exc:
        raise HTTPException(409, f"No safe executable {chain} route: {str(exc)[:160]}")
    if approval:
        return {"ok": True, "needs_approval": True, "approval_transaction": approval,
                "message": f"Approve exactly this sell amount on {chain}, wait for it to confirm, then request the order again."}
    request_id = uuid.uuid4().hex
    expires = datetime.now(timezone.utc) + timedelta(minutes=2)
    out_native = atomic if side == "BUY" else int(quote["buyAmount"])
    amount_usd = float(Decimal(out_native) / WEI * Decimal(str(price)))
    with Session(m.engine) as db:
        if side == "BUY":  # Re-check in the same transaction that reserves the slot.
            _, guard = m._risk_guard(db, identity["id"], amount_usd, chain=chain)
            if not guard["allowed"]:
                raise HTTPException(409, {"message": "Trade blocked by your risk settings.", "risk": guard})
        if signal_id:
            db.add(m.TradeSignalLink(request_id=request_id, user_id=identity["id"], signal_id=signal_id))
        db.add(m.TradeIntent(user_id=identity["id"], request_id=request_id, wallet_address=wallet, token_mint=token, side=side,
                             amount_usd=amount_usd, amount_atomic=str(atomic), token_decimals=decimals, sol_price_usd=price,
                             symbol=str(payload.get("symbol") or "TOKEN")[:32], status="ORDERED", expires_at=expires))
        db.add(EvmOrderPlan(request_id=request_id, chain=chain, tx_json=json.dumps(tx), fee_floor_wei=str(fee_wei * 98 // 100),
                            created_block=block))
        db.commit()
    m._audit(identity["id"], "ORDER_PREPARED", {"request_id": request_id, "chain": chain, "side": side, "fee_wei": str(fee_wei)})
    return {"ok": True, "needs_approval": False, "request_id": request_id, "chain": chain, "chain_id": cfg["chain_id"],
            "transaction": tx, "gas": raw.get("gas"), "huntx_fee_asset": cfg["asset"], "estimated_huntx_fee_wei": str(fee_wei),
            "huntx_fee_recipient": recipient, "buy_amount": quote.get("buyAmount"), "minimum_buy_amount": quote.get("minBuyAmount"),
            "expires_at": expires.isoformat()}


@router.post("/me/trading/evm/submitted")
def submit_evm_hash(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    request_id, tx_hash = str(payload.get("request_id") or ""), str(payload.get("tx_hash") or "").lower()
    if not HASH.fullmatch(tx_hash):
        raise HTTPException(400, "A valid transaction hash is required.")
    with Session(m.engine) as db:
        m._premium_user(db, identity["id"])
        intent = db.query(m.TradeIntent).filter_by(user_id=identity["id"], request_id=request_id).first()
        if not intent or not db.get(EvmOrderPlan, request_id):
            raise HTTPException(404, "Order not found.")
        if intent.execution_signature and intent.execution_signature != tx_hash:
            # A wallet "speed up" replaces the hash. Accept it only while the old one is unknown to the chain;
            # confirmation still requires the exact prepared transaction.
            plan = db.get(EvmOrderPlan, request_id)
            try:
                known = _rpc(plan.chain, "eth_getTransactionByHash", [intent.execution_signature])
            except Exception:
                known = True
            if known or intent.status not in ("SUBMITTED", "EXPIRED"):
                raise HTTPException(409, "A different transaction is already attached to this order.")
            intent.execution_signature, intent.status = tx_hash, "SUBMITTED"
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                raise HTTPException(409, "This transaction hash is already used by another order.")
        elif intent.status == "EXPIRED":
            intent.status = "SUBMITTED"
            db.commit()
        if not intent.execution_signature:
            # Accept a late hash for an expired order: the wallet may already have sent it.
            if intent.status != "ORDERED":
                raise HTTPException(410, "This order was cancelled or closed.")
            intent.execution_signature, intent.status = tx_hash, "SUBMITTED"
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                raise HTTPException(409, "This transaction hash is already used by another order.")
    return confirm_evm(identity["id"], request_id)


def _traced_value(frame, recipient=None, sender=None):
    """Sum native value moved in successful call frames to/from an address."""
    if not frame or frame.get("error"):
        return 0
    value = int(frame.get("value") or "0x0", 16)
    total = 0
    if str(frame.get("type", "CALL")).upper() in ("CALL", "CREATE", "CREATE2", "SELFDESTRUCT"):
        if recipient and str(frame.get("to", "")).lower() == recipient:
            total += value
        if sender and str(frame.get("from", "")).lower() == sender:
            total += value
    return total + sum(_traced_value(c, recipient, sender) for c in frame.get("calls") or [])


def confirm_evm(user_id, request_id):
    with Session(m.engine) as db:
        intent = db.query(m.TradeIntent).filter_by(user_id=user_id, request_id=request_id).first()
        plan = db.get(EvmOrderPlan, request_id)
        existing = db.query(m.TradeRecord).filter_by(external_id=request_id).first()
        if existing:
            return {"ok": True, "already_recorded": True, "trade_id": existing.id, "status": existing.status}
        if not intent or not plan or intent.status != "SUBMITTED":
            raise HTTPException(409, "Nothing to confirm for this order.")
        tx_hash, chain, expected = intent.execution_signature, plan.chain, json.loads(plan.tx_json)
    cfg = CHAINS[chain]
    pending = {"ok": False, "pending": True, "tx_signature": tx_hash, "message": "Waiting for chain finality or verification."}
    try:
        tx = _rpc(chain, "eth_getTransactionByHash", [tx_hash])
        receipt = _rpc(chain, "eth_getTransactionReceipt", [tx_hash])
        if not tx or not receipt:
            return pending
        block = int(receipt["blockNumber"], 16)
        if block > int(_rpc(chain, "eth_getBlockByNumber", ["finalized", False])["number"], 16):
            return pending
    except Exception:
        return pending
    matches = (str(tx.get("from", "")).lower() == expected["from"] and str(tx.get("to", "")).lower() == expected["to"]
               and str(tx.get("input", "")).lower() == expected["data"] and int(tx.get("value", "0x0"), 16) == int(expected["value"])
               and int(tx.get("chainId", "0x0"), 16) == cfg["chain_id"] and block > plan.created_block)
    if not matches:
        # Release the order so the right hash can still be attached.
        with Session(m.engine) as db:
            db.query(m.TradeIntent).filter_by(request_id=request_id, status="SUBMITTED") \
                .update({"status": "ORDERED", "execution_signature": None}, synchronize_session=False)
            db.commit()
        raise HTTPException(409, "That transaction is not the one HUNTX prepared for this order.")
    if int(receipt.get("status", "0x0"), 16) != 1:
        with Session(m.engine) as db:
            db.query(m.TradeIntent).filter_by(request_id=request_id).update({"status": "FAILED"}, synchronize_session=False)
            db.commit()
        m._notify_failure(user_id, "The transaction reverted on-chain. No trade and no HUNTX fee.")
        raise HTTPException(409, "The transaction reverted: no trade and no HUNTX fee.")
    try:
        trace = _rpc(chain, "debug_traceTransaction", [tx_hash, {"tracer": "callTracer"}])
    except Exception:
        return pending
    recipient, wallet = cfg["fee_recipient"].lower(), expected["from"]
    fee_wei = _traced_value(trace, recipient=recipient)
    token = intent.token_mint
    topic = "0x" + wallet[2:].rjust(64, "0")
    position = 2 if intent.side == "BUY" else 1
    token_atomic = sum(int(log["data"], 16) for log in receipt.get("logs") or []
                       if str(log.get("address", "")).lower() == token and len(log.get("topics") or []) == 3
                       and log["topics"][0].lower() == TRANSFER_TOPIC and log["topics"][position].lower() == topic)
    if intent.side == "BUY":
        notional = int(expected["value"])
    else:
        notional = _traced_value(trace, recipient=wallet) + fee_wei
    if token_atomic <= 0 or notional <= 0 or (intent.side == "SELL" and token_atomic > int(intent.amount_atomic)):
        raise HTTPException(409, "The executed amounts do not match the order; nothing was recorded.")
    gas = int(receipt.get("gasUsed", "0x0"), 16) * int(receipt.get("effectiveGasPrice", "0x0"), 16)
    price = Decimal(str(intent.sol_price_usd))  # native-coin USD price captured at order time
    usd = float(Decimal(notional) / WEI * price)
    qty = float(Decimal(token_atomic) / Decimal(10) ** intent.token_decimals)
    now = datetime.now(timezone.utc)
    with Session(m.engine) as db:
        intent = db.query(m.TradeIntent).filter_by(user_id=user_id, request_id=request_id).with_for_update().first()
        if intent.status != "SUBMITTED":
            raise HTTPException(409, "Order was already processed.")
        common = dict(user_id=user_id, external_id=request_id, symbol=intent.symbol or "TOKEN", chain_id=chain,
                      token_address=token, quantity=qty, tx_signature=tx_hash, opened_at=now)
        if intent.side == "BUY":
            record = m.TradeRecord(**common, side="BUY", status="OPEN", entry_price=usd / qty)
        else:
            lots = db.query(m.TradeRecord).filter(m.TradeRecord.user_id == user_id, m.TradeRecord.chain_id == chain,
                                                  m.TradeRecord.token_address == token, m.TradeRecord.side == "BUY",
                                                  m.TradeRecord.status == "OPEN").order_by(m.TradeRecord.opened_at.asc()).with_for_update().all()
            remaining, cost, matched = qty, 0.0, 0.0
            for lot in lots:
                take = min(remaining, float(lot.quantity or 0))
                if take <= 0:
                    continue
                cost, matched, remaining = cost + take * float(lot.entry_price or 0), matched + take, remaining - take
                lot.quantity = float(lot.quantity) - take
                if lot.quantity <= 1e-12:
                    lot.quantity, lot.status, lot.closed_at = 0.0, "CLOSED", now
                if remaining <= 1e-12:
                    break
            pnl = usd - cost * (qty / matched) if matched and remaining <= 1e-12 else None
            record = m.TradeRecord(**common, side="SELL", status="CLOSED", entry_price=cost / matched if matched else None,
                                   exit_price=usd / qty, pnl_usd=pnl, closed_at=now)
        status = fee_status(fee_wei, notional)
        fee_usd = (Decimal(fee_wei) / WEI * price).quantize(Decimal("0.00000001"))
        db.add(record)
        db.add(m.TradeFeeLedger(user_id=user_id, trade_external_id=request_id, tx_signature=tx_hash, chain_id=chain,
                                side=intent.side, fee_rate_bps=FEE_RATE_BPS, fee_base_usd=Decimal(str(usd)).quantize(Decimal("0.00000001")),
                                fee_amount_usd=fee_usd, status=status, native_asset=cfg["asset"], fee_amount_atomic=str(fee_wei),
                                fee_basis_atomic=str(notional), network_fee_atomic=str(gas), fee_recipient=recipient,
                                finality="finalized", collected_at=now if status == "COLLECTED" else None))
        intent.status = "CONFIRMED"
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "This transaction was already recorded.")
        db.refresh(record)
        out = {"ok": True, "trade_id": record.id, "side": record.side, "status": record.status, "tx_signature": tx_hash,
               "explorer_url": cfg["explorer"] + tx_hash, "pnl_usd": record.pnl_usd,
               "huntx_fee": {"status": status, "asset": cfg["asset"], "fee_amount_wei": str(fee_wei), "recipient": recipient}}
        symbol = record.symbol
    from app.ext_routes import notify_user
    notify_user(user_id, "trade_execution", "HUNTX trade confirmed", f"{out['side']} {symbol} · finalized on {chain}",
                {"event": "trade_execution", "trade_id": out["trade_id"], "chain": chain})
    return out


def reconcile_evm(user_id, limit=3):
    with Session(m.engine) as db:
        ids = [r[0] for r in db.query(EvmOrderPlan.request_id).join(m.TradeIntent, m.TradeIntent.request_id == EvmOrderPlan.request_id)
               .filter(m.TradeIntent.user_id == user_id, m.TradeIntent.status == "SUBMITTED").limit(limit).all()]
    for request_id in ids:
        try:
            if confirm_evm(user_id, request_id).get("pending"):
                _expire_if_dropped(user_id, request_id)
        except Exception:
            continue


def _expire_if_dropped(user_id, request_id):
    """After a day with no trace on-chain, stop counting the order against open positions."""
    with Session(m.engine) as db:
        intent = db.query(m.TradeIntent).filter_by(user_id=user_id, request_id=request_id, status="SUBMITTED").first()
        plan = db.get(EvmOrderPlan, request_id)
        if not intent or not plan:
            return
        created = plan.created_at.replace(tzinfo=timezone.utc) if plan.created_at.tzinfo is None else plan.created_at
        if datetime.now(timezone.utc) - created > timedelta(hours=24) and \
                _rpc(plan.chain, "eth_getTransactionByHash", [intent.execution_signature]) is None:
            intent.status = "EXPIRED"
            db.commit()
