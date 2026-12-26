"""Manual, wallet-approved Solana trading with the 1% SOL fee collected atomically.

Flow: /order composes swap + fee transfer (Jupiter /build) -> wallet signs -> /execute verifies the
signed bytes and broadcasts -> /confirm records only a *finalized* transaction.
Imported at the bottom of app.main.
"""
import base64
import json
import math
import os
import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_DOWN
from urllib.parse import urlencode

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import DateTime, String, Text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, mapped_column

from app import auto_policy
from app import main as m
from app import solana_tx as stx
from app.chain_config import SOLANA_FEE_RECIPIENT
from app.fee_ledger import FEE_RATE_BPS, fee_status, native_fee_atomic

router = APIRouter(tags=["solana-trading"])
ADDRESS = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")
LAMPORTS = Decimal(1_000_000_000)


class SolanaOrderPlan(m.Base):
    """The exact message the user was asked to sign, plus the fee it carries."""
    __tablename__ = "solana_order_plans"
    request_id = mapped_column(String, primary_key=True)
    message_b64 = mapped_column(Text, nullable=False)
    lookup_tables_json = mapped_column(Text, nullable=False)
    fee_lamports = mapped_column(String, nullable=False)
    fee_basis_lamports = mapped_column(String, nullable=False)
    fee_recipient = mapped_column(String, nullable=False)
    last_valid_block_height = mapped_column(String, nullable=False)
    created_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


def _utc(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


def _set_status(user_id, request_id, expected, new):
    """Atomic compare-and-set; returns True when this caller made the transition."""
    with Session(m.engine) as db:
        changed = db.query(m.TradeIntent).filter_by(user_id=user_id, request_id=request_id, status=expected) \
            .update({"status": new}, synchronize_session=False)
        db.commit()
        return changed == 1


def _require_trading(db, user_id, side):
    """Premium is required, except for the worker's own protective sale."""
    if not (side == "SELL" and auto_policy.protective_exit.get()):
        m._premium_user(db, user_id)


def _jupiter_build(params):
    key = os.getenv("JUPITER_API_KEY", "").strip()
    if not key:
        raise HTTPException(503, "Trading is unavailable: the server has no JUPITER_API_KEY configured.")
    return m._json_request(m.JUPITER_SWAP_V2 + "/build?" + urlencode(params), headers={"x-api-key": key}, timeout=25)


def fee_token_account():
    """The fee wallet's wrapped-SOL account, where the router pays the exact 1% of a SELL."""
    return stx.associated_token_address(SOLANA_FEE_RECIPIENT, m.SOL_MINT)


def _token_amount(account):
    """Raw amount of an SPL token account returned with base64 encoding."""
    data = base64.b64decode(account["data"][0])
    if len(data) < 72:
        raise ValueError("fee account data unavailable")
    return int.from_bytes(data[64:72], "little")


def _check_simulated_fee(tx_b64, fee_account, expected):
    """Before the user signs, confirm the router's swap really pays about 1% to the fee account."""
    before = _token_amount(m._solana_rpc("getAccountInfo", [fee_account, {"encoding": "base64", "commitment": "confirmed"}])["value"])
    result = m._solana_rpc("simulateTransaction", [tx_b64, {"encoding": "base64", "sigVerify": False, "replaceRecentBlockhash": True,
                           "commitment": "confirmed", "accounts": {"encoding": "base64", "addresses": [fee_account]}}])
    value = (result or {}).get("value") or {}
    if value.get("err") is not None or not value.get("accounts"):
        raise HTTPException(409, "Could not simulate the 1% fee for this swap. Nothing to sign.")
    paid = _token_amount(value["accounts"][0]) - before
    # Price can move by the 1% slippage allowance between quote and simulation.
    if not expected * 98 // 100 <= paid <= expected * 102 // 100:
        raise HTTPException(409, "The simulated fee does not match 1% of this sale, so HUNTX will not ask you to sign. Try again.")


def _simulate(tx_b64):
    result = m._solana_rpc("simulateTransaction", [tx_b64, {"encoding": "base64", "sigVerify": False,
                                                          "replaceRecentBlockhash": True, "commitment": "confirmed"}])
    return (result or {}).get("value") or {}


@router.get("/me/trading/status")
def trading_status(identity: dict = Depends(m.current_user)):
    with Session(m.engine) as db:
        m._premium_user(db, identity["id"])
    ready = bool(os.getenv("JUPITER_API_KEY", "").strip() and SOLANA_FEE_RECIPIENT)
    return {"ok": True, "chain": "solana-mainnet", "router": "Jupiter Swap API v2 (build)",
            "wallet_signing": "USER_APPROVAL_REQUIRED", "automatic_background_execution": False,
            "execution_ready": ready, "huntx_fee": {"rate_percent": 1.0, "asset": "SOL", "recipient": SOLANA_FEE_RECIPIENT},
            "notice": "Every swap is approved and signed in your own wallet. The 1% SOL fee is part of that same transaction."
                      if ready else "Trading is disabled until the server's Jupiter API key and fee wallet are configured."}


@router.post("/me/trading/order")
def create_trading_order(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    wallet = str(payload.get("wallet_address") or "")
    mint = str(payload.get("token_mint") or "")
    side = str(payload.get("side") or "BUY").upper()
    if not ADDRESS.fullmatch(wallet) or not ADDRESS.fullmatch(mint):
        raise HTTPException(400, "Enter a valid Solana wallet address and token mint.")
    if mint == m.SOL_MINT:
        raise HTTPException(400, "Choose a token mint other than wrapped SOL.")
    if side not in ("BUY", "SELL"):
        raise HTTPException(400, "Side must be BUY or SELL.")
    if not SOLANA_FEE_RECIPIENT:
        raise HTTPException(503, "Trading is unavailable: HUNTX_FEE_RECIPIENT_SOLANA is not set on the server.")
    if wallet == SOLANA_FEE_RECIPIENT:
        raise HTTPException(400, "The HUNTX fee wallet cannot be used as a trading wallet.")
    signal_id = str(payload.get("signal_id") or "") or None
    with Session(m.engine) as db:
        _require_trading(db, identity["id"], side)
        if signal_id:
            m._verify_signal(db, identity["id"], signal_id, "solana", mint)
    try:
        supply = m._solana_rpc("getTokenSupply", [mint, {"commitment": "confirmed"}])
        decimals = int(supply["value"]["decimals"])
        if decimals < 0 or decimals > 18:
            raise ValueError("unsupported decimals")
        sol_price = m._sol_usd_price()
    except Exception as exc:
        raise HTTPException(502, "Could not verify current SOL/USD market data: " + str(exc)[:160])
    try:
        pair = m._dex_pair(mint)
    except Exception:
        pair = None
    symbol = ((pair or {}).get("baseToken") or {}).get("symbol") or "TOKEN"
    name = ((pair or {}).get("baseToken") or {}).get("name") or symbol
    logo = ((pair or {}).get("info") or {}).get("imageUrl")
    pool = (pair or {}).get("pairAddress")

    if side == "BUY":
        try:
            amount = Decimal(str(payload.get("amount_usd")))
        except (InvalidOperation, TypeError):
            raise HTTPException(400, "Enter a valid USD buy amount.")
        if not amount.is_finite() or amount <= 0:
            raise HTTPException(400, "Buy amount must be positive.")
        with Session(m.engine) as db:
            _, guard = m._risk_guard(db, identity["id"], float(amount), chain="solana")
            if not guard["allowed"]:
                raise HTTPException(409, {"message": "Trade blocked by your risk settings.", "risk": guard})
        lamports = int((amount / Decimal(str(sol_price)) * LAMPORTS).to_integral_value(rounding=ROUND_DOWN))
        if lamports < 10000:
            raise HTTPException(400, "Buy amount is below the minimum transaction size.")
        input_mint, output_mint, atomic, amount_usd = m.SOL_MINT, mint, str(lamports), float(amount)
    else:
        try:
            token_amount = Decimal(str(payload.get("token_amount")))
        except (InvalidOperation, TypeError):
            raise HTTPException(400, "Enter a valid token amount to sell.")
        if not token_amount.is_finite() or token_amount <= 0:
            raise HTTPException(400, "Token amount must be positive.")
        atomic = str(int((token_amount * (Decimal(10) ** decimals)).to_integral_value(rounding=ROUND_DOWN)))
        if int(atomic) <= 0:
            raise HTTPException(400, "Sell amount is below token precision.")
        try:
            accounts = m._solana_rpc("getTokenAccountsByOwner", [wallet, {"mint": mint}, {"encoding": "jsonParsed", "commitment": "confirmed"}])
            owned = sum(Decimal(str(x["account"]["data"]["parsed"]["info"]["tokenAmount"].get("amount") or "0")) for x in accounts.get("value", []))
        except Exception as exc:
            raise HTTPException(502, "Could not verify wallet token balance: " + str(exc)[:120])
        if auto_policy.protective_exit.get() and owned > 0:
            atomic = str(min(int(atomic), int(owned)))  # float rounding must not block a stop-loss
        if Decimal(atomic) > owned:
            raise HTTPException(400, "The connected wallet does not hold enough of this token.")
        input_mint, output_mint, amount_usd = mint, m.SOL_MINT, 0.0

    with Session(m.engine) as db:
        slippage_bps = m._chain_slippage_bps(db, identity["id"], "solana")
    cap = payload.get("max_slippage_bps")
    if isinstance(cap, int) and not isinstance(cap, bool) and cap > 0:
        slippage_bps = min(slippage_bps, cap)  # a caller may only tighten the account's setting
    params = {"inputMint": input_mint, "outputMint": output_mint, "amount": atomic, "taker": wallet,
              "slippageBps": slippage_bps, "maxAccounts": 56}
    fee_account = SOLANA_FEE_RECIPIENT
    if side == "SELL":
        fee_account = fee_token_account()
        try:
            info = m._solana_rpc("getAccountInfo", [fee_account, {"encoding": "base64", "commitment": "confirmed"}])
        except Exception as exc:
            raise HTTPException(502, "Could not verify the fee account: " + str(exc)[:120])
        if not (info or {}).get("value"):
            raise HTTPException(503, "Selling through HUNTX is not available yet: the fee wallet's wrapped-SOL "
                                     "account has not been created. You can still sell from your wallet.")
        params.update({"platformFeeBps": FEE_RATE_BPS, "feeAccount": fee_account})
    try:
        build = _jupiter_build(params)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, "Jupiter could not prepare this swap: " + str(exc)[:180])
    try:
        if (str(build["inputMint"]) != input_mint or str(build["outputMint"]) != output_mint
                or str(build["inAmount"]) != atomic or str(build.get("swapMode") or "ExactIn") != "ExactIn"):
            raise HTTPException(409, "Jupiter's route does not match the requested order.")
        out_amount, min_out = int(build["outAmount"]), int(build["otherAmountThreshold"])
        # BUY: the SOL spent is exact, so a plain transfer is exact. SELL: the output is only
        # known on-chain, so the swap program takes 1% of it (outAmount is net of that fee).
        if side == "BUY":
            basis = int(atomic)
            fee_lamports = native_fee_atomic(basis)
            transfer_lamports = fee_lamports
        else:
            basis = out_amount * 10000 // (10000 - FEE_RATE_BPS)
            fee_lamports = native_fee_atomic(basis)
            transfer_lamports = None
        first, tables = stx.compose(build, wallet, fee_account, transfer_lamports)
        sim = _simulate(stx.unsigned_transaction(first))
        if sim.get("err") is not None:
            raise HTTPException(409, "This swap plus the 1% SOL fee would fail on-chain (check your SOL balance for the "
                                     "trade, fee, network cost and token account rent): " + json.dumps(sim.get("err"))[:120])
        units = int(sim.get("unitsConsumed") or 0)
        limit = min(stx.MAX_COMPUTE_UNITS, units * 6 // 5 + 5000) if units else stx.MAX_COMPUTE_UNITS
        message, tables = stx.compose(build, wallet, fee_account, transfer_lamports, limit)
        transaction = stx.unsigned_transaction(message)
        if side == "SELL":
            _check_simulated_fee(transaction, fee_account, fee_lamports)
        last_valid = int(build["blockhashWithMetadata"]["lastValidBlockHeight"])
    except HTTPException:
        raise
    except (stx.CompositionError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(409, "No safe executable route is available right now: " + str(exc)[:160])
    except Exception as exc:
        raise HTTPException(502, "Could not simulate the transaction: " + str(exc)[:140])

    if side == "SELL":
        amount_usd = float(Decimal(out_amount) / LAMPORTS * Decimal(str(sol_price)))
        if not math.isfinite(amount_usd) or amount_usd <= 0:
            raise HTTPException(409, "Jupiter returned no valid USD sell estimate.")
    fee_usd = (Decimal(fee_lamports) / LAMPORTS * Decimal(str(sol_price))).quantize(Decimal("0.00000001"))
    request_id = uuid.uuid4().hex
    expires = datetime.now(timezone.utc) + timedelta(minutes=2)
    with Session(m.engine) as db:
        if side == "BUY":
            _, guard = m._risk_guard(db, identity["id"], amount_usd, chain="solana")
            if not guard["allowed"]:
                raise HTTPException(409, {"message": "Trade blocked by your risk settings.", "risk": guard})
        db.add(m.TradeIntent(user_id=identity["id"], request_id=request_id, wallet_address=wallet, token_mint=mint, side=side,
                             amount_usd=amount_usd, amount_atomic=atomic, token_decimals=decimals, sol_price_usd=sol_price,
                             symbol=symbol, name=name, logo=logo, pool_address=pool, status="ORDERED", expires_at=expires))
        db.add(SolanaOrderPlan(request_id=request_id, message_b64=stx.message_b64(message), lookup_tables_json=json.dumps(tables),
                               fee_lamports=str(fee_lamports), fee_basis_lamports=str(basis),
                               fee_recipient=fee_account, last_valid_block_height=str(last_valid)))
        if signal_id:
            db.add(m.TradeSignalLink(request_id=request_id, user_id=identity["id"], signal_id=signal_id))
        db.commit()
    m._audit(identity["id"], "ORDER_PREPARED", {"request_id": request_id, "side": side, "token_mint": mint,
                                                "amount_usd": amount_usd, "fee_lamports": fee_lamports, "mode": "MANUAL_APPROVAL"})
    fee_sol = str(Decimal(fee_lamports) / LAMPORTS)
    return {"ok": True, "request_id": request_id, "transaction": transaction, "router": "jupiter-build",
            "input_mint": input_mint, "output_mint": output_mint, "input_amount": atomic, "output_amount": str(out_amount),
            "minimum_output_amount": str(min_out), "token_symbol": symbol, "token_name": name, "token_logo": logo,
            "token_mint": mint, "side": side, "wallet_address": wallet, "network": "solana-mainnet",
            "estimated_trade_value_usd": round(amount_usd, 8), "huntx_fee_rate_percent": 1.0,
            "huntx_fee_lamports": str(fee_lamports), "huntx_fee_sol": fee_sol, "huntx_fee_recipient": fee_account,
            "estimated_huntx_fee_usd": str(fee_usd), "huntx_fee_status": "INCLUDED_IN_TRANSACTION",
            "fee_basis": "SOL_SPENT" if side == "BUY" else "ACTUAL_SOL_OUTPUT", "fee_is_estimate": side == "SELL",
            "fee_asset": "SOL" if side == "BUY" else "WSOL",
            "expires_at": expires.isoformat(),
            "signing": f"This one transaction swaps and pays the 1% HUNTX fee ({fee_sol} SOL). Network fees are separate."}


@router.post("/me/trading/cancel")
def cancel_trading_order(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    request_id = str(payload.get("request_id") or "")
    if not request_id:
        raise HTTPException(400, "Order ID is required.")
    with Session(m.engine) as db:
        m._premium_user(db, identity["id"])
    _set_status(identity["id"], request_id, "ORDERED", "CANCELLED")
    with Session(m.engine) as db:
        intent = db.query(m.TradeIntent).filter_by(user_id=identity["id"], request_id=request_id).first()
        if not intent:
            raise HTTPException(404, "Trading order not found.")
        return {"ok": True, "status": intent.status}


@router.post("/me/trading/execute")
def execute_trading_order(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    request_id = str(payload.get("request_id") or "")
    signed = str(payload.get("signed_transaction") or "")
    if not request_id or len(signed) < 80 or len(signed) > 4000:
        raise HTTPException(400, "A valid order ID and signed transaction are required.")
    with Session(m.engine) as db:
        intent = db.query(m.TradeIntent).filter_by(user_id=identity["id"], request_id=request_id).first()
        _require_trading(db, identity["id"], intent.side if intent else None)
        plan = db.get(SolanaOrderPlan, request_id)
        if not intent or not plan:
            raise HTTPException(404, "Trading order not found for this account.")
        if intent.status != "ORDERED" or _utc(intent.expires_at) < datetime.now(timezone.utc):
            raise HTTPException(410, "This order has expired or was already submitted.")
        if intent.side == "BUY":
            _, guard = m._risk_guard(db, identity["id"], float(intent.amount_usd), exclude_request_id=request_id, chain="solana")
            if not guard["allowed"]:
                raise HTTPException(409, {"message": "Trade blocked by your current risk settings. Nothing was submitted.", "risk": guard})
        try:
            signature = stx.verify_signed(signed, plan.message_b64, intent.wallet_address, json.loads(plan.lookup_tables_json))
        except stx.CompositionError as exc:
            raise HTTPException(403, str(exc))
    # Claim the order before broadcasting so it can only ever be sent once.
    with Session(m.engine) as db:
        try:
            changed = db.query(m.TradeIntent).filter_by(user_id=identity["id"], request_id=request_id, status="ORDERED") \
                .update({"status": "SUBMITTED", "execution_signature": signature}, synchronize_session=False)
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "This signature is already bound to another order.")
        if changed != 1:
            raise HTTPException(409, "This order was already submitted or cancelled.")
    try:
        m._solana_rpc("sendTransaction", [signed, {"encoding": "base64", "preflightCommitment": "confirmed", "maxRetries": 5}])
    except RuntimeError as exc:
        # The RPC answered with a rejection: nothing was broadcast.
        _set_status(identity["id"], request_id, "SUBMITTED", "FAILED")
        m._audit(identity["id"], "EXECUTION_FAILED", {"request_id": request_id, "rpc_error": str(exc)[:200]})
        m._notify_failure(identity["id"], "Solana rejected the transaction. No trade and no HUNTX fee.")
        raise HTTPException(409, "Solana rejected the transaction. No trade was recorded and no fee was charged.")
    except Exception:
        pass  # Timeout: it may have been broadcast. Confirmation decides.
    m._audit(identity["id"], "EXECUTION_SUBMITTED", {"request_id": request_id, "signature": signature})
    record = confirm_trading_order({"request_id": request_id, "signature": signature}, identity)
    return {"ok": True, "execution": {"signature": signature}, "record": record}


@router.post("/me/trading/confirm")
def confirm_trading_order(payload: dict = Body(...), identity: dict = Depends(m.current_user)):
    request_id = str(payload.get("request_id") or "")
    signature = str(payload.get("signature") or "")
    if not request_id or not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{64,90}", signature):
        raise HTTPException(400, "A valid order ID and Solana transaction signature are required.")
    with Session(m.engine) as db:
        intent = db.query(m.TradeIntent).filter_by(user_id=identity["id"], request_id=request_id).first()
        plan = db.get(SolanaOrderPlan, request_id)
        if not intent or not plan:
            raise HTTPException(404, "Trading order not found for this account.")
        if not intent.execution_signature or signature != intent.execution_signature:
            raise HTTPException(403, "This signature was not submitted for this exact order.")
        existing = db.query(m.TradeRecord).filter_by(external_id=request_id).first()
        if existing:
            return {"ok": True, "already_recorded": True, "trade_id": existing.id, "status": existing.status}
        if intent.status != "SUBMITTED":
            raise HTTPException(410, f"This order is {intent.status.lower()}; nothing to record.")
    pending = {"ok": False, "pending": True, "status": "PENDING_FINALITY", "tx_signature": signature,
               "message": "Submitted. Waiting for Solana finality; no trade or fee is recorded yet."}
    query = [signature, {"encoding": "jsonParsed", "commitment": "finalized", "maxSupportedTransactionVersion": 0}]
    tx = None
    for attempt in range(8):
        try:
            tx = m._solana_rpc("getTransaction", query)
        except Exception:
            tx = None
        if tx:
            break
        if attempt < 7:
            time.sleep(2)
    if not tx:
        try:
            height = int(m._solana_rpc("getBlockHeight", [{"commitment": "finalized"}]))
            expired = height > int(plan.last_valid_block_height) and not m._solana_rpc("getTransaction", query)
        except Exception:
            expired = False
        if expired:
            _set_status(identity["id"], request_id, "SUBMITTED", "EXPIRED")
            raise HTTPException(410, "The transaction expired without landing. No trade and no fee.")
        return pending
    return _record(identity["id"], request_id, signature, tx)


def _record(user_id, request_id, signature, tx):
    meta = tx.get("meta") or {}
    if meta.get("err") is not None:
        if _set_status(user_id, request_id, "SUBMITTED", "FAILED"):
            m._notify_failure(user_id, "The Solana transaction failed on-chain. No trade and no HUNTX fee.")
        raise HTTPException(409, "The Solana transaction failed on-chain; no trade and no HUNTX fee.")
    transaction = tx.get("transaction") or {}
    if signature not in (transaction.get("signatures") or []):
        raise HTTPException(400, "The fetched transaction does not match the signature.")
    keys = (transaction.get("message") or {}).get("accountKeys") or []
    names = [k.get("pubkey") if isinstance(k, dict) else str(k) for k in keys]
    with Session(m.engine) as db:
        intent = db.query(m.TradeIntent).filter_by(user_id=user_id, request_id=request_id).with_for_update().first()
        plan = db.get(SolanaOrderPlan, request_id)
        existing = db.query(m.TradeRecord).filter_by(external_id=request_id).first()
        if existing:
            return {"ok": True, "already_recorded": True, "trade_id": existing.id, "status": existing.status}
        if intent.status != "SUBMITTED":
            raise HTTPException(409, "Order was already processed.")
        wallet, mint, side, recipient = intent.wallet_address, intent.token_mint, intent.side, plan.fee_recipient
        if wallet not in names:
            raise HTTPException(409, "The transaction does not involve your wallet.")
        w = names.index(wallet)
        if not isinstance(keys[w], dict) or keys[w].get("signer") is not True:
            raise HTTPException(403, "The connected wallet is not a signer of this transaction.")
        pre = [int(x) for x in meta.get("preBalances") or []]
        post = [int(x) for x in meta.get("postBalances") or []]
        if len(pre) != len(names) or len(post) != len(names):
            raise HTTPException(409, "Transaction balance data is incomplete.")
        r = names.index(recipient) if recipient in names else None
        network_fee = int(meta.get("fee") or 0) if w == 0 else 0
        others = [i for i in range(len(names)) if i not in (w, r)]
        rent_paid = sum(post[i] for i in others if pre[i] == 0 and post[i] > 0 and _owned(meta, i, wallet))
        rent_back = sum(pre[i] for i in others if pre[i] > 0 and post[i] == 0 and _owned(meta, i, wallet))

        def balance(rows, token=mint, owner=wallet, index=None):
            return sum((Decimal(str((x.get("uiTokenAmount") or {}).get("amount") or 0)) for x in rows or []
                        if x.get("mint") == token and x.get("owner") == owner
                        and (index is None or x.get("accountIndex") == index)), Decimal(0))
        token_delta = balance(meta.get("postTokenBalances")) - balance(meta.get("preTokenBalances"))
        requested = Decimal(intent.amount_atomic)
        sol_delta = post[w] - pre[w]
        # What actually arrived for HUNTX, read from the finalized balances (never from the quote).
        if r is None:
            collected = 0
        elif side == "BUY":
            collected = post[r] - pre[r]
        else:
            collected = int(balance(meta.get("postTokenBalances"), m.SOL_MINT, SOLANA_FEE_RECIPIENT, r)
                            - balance(meta.get("preTokenBalances"), m.SOL_MINT, SOLANA_FEE_RECIPIENT, r))
        if side == "BUY":
            spent = -sol_delta - network_fee - max(collected, 0) - rent_paid
            if token_delta <= 0 or spent <= 0 or spent > requested:
                raise HTTPException(409, "The finalized transaction does not match the authorized purchase.")
            notional = int(requested)
        else:
            notional = sol_delta + network_fee + rent_paid - rent_back + max(collected, 0)
            if token_delta >= 0 or -token_delta > requested or notional <= 0:
                raise HTTPException(409, "The finalized transaction does not match the authorized sale.")
        status = fee_status(collected, notional)
        collected = max(collected, 0)
        asset = "SOL" if side == "BUY" else "WSOL"
        qty = float(abs(token_delta) / (Decimal(10) ** int(intent.token_decimals)))
        sol_price = Decimal(str(intent.sol_price_usd))
        usd_value = float(Decimal(notional) / LAMPORTS * sol_price)
        if qty <= 0 or usd_value <= 0:
            raise HTTPException(409, "Could not verify the executed quantity or value.")
        price = usd_value / qty
        now = datetime.now(timezone.utc)
        common = dict(user_id=user_id, external_id=request_id, symbol=intent.symbol or "TOKEN", name=intent.name,
                      logo=intent.logo, chain_id="solana", token_address=mint, pool_address=intent.pool_address,
                      quantity=qty, tx_signature=signature, opened_at=now)
        if side == "BUY":
            record = m.TradeRecord(**common, side="BUY", status="OPEN", entry_price=price)
        else:
            buys = db.query(m.TradeRecord).join(m.TradeIntent, m.TradeIntent.request_id == m.TradeRecord.external_id) \
                .filter(m.TradeIntent.wallet_address == wallet, m.TradeRecord.user_id == user_id, m.TradeRecord.token_address == mint,
                                                  m.TradeRecord.side == "BUY", m.TradeRecord.status == "OPEN", m.TradeRecord.quantity > 0) \
                .order_by(m.TradeRecord.opened_at.asc()).with_for_update().all()
            remaining, cost, matched = qty, 0.0, 0.0
            for buy in buys:
                take = min(remaining, float(buy.quantity or 0))
                if take <= 0:
                    continue
                cost += take * float(buy.entry_price or 0)
                matched += take
                remaining -= take
                buy.quantity = max(0.0, float(buy.quantity) - take)
                if buy.quantity <= 1e-12:
                    buy.quantity, buy.status, buy.closed_at = 0.0, "CLOSED", now
                if remaining <= 1e-12:
                    break
            pnl = (usd_value - cost * (qty / matched)) if matched > 0 and remaining <= 1e-12 else None
            record = m.TradeRecord(**common, side="SELL", status="CLOSED", entry_price=(cost / matched if matched > 0 else None),
                                   exit_price=price, pnl_usd=pnl, closed_at=now)
        fee_base = Decimal(str(usd_value)).quantize(Decimal("0.00000001"))
        fee_usd = (Decimal(collected) / LAMPORTS * sol_price).quantize(Decimal("0.00000001"))
        row = m.TradeFeeLedger(user_id=user_id, trade_external_id=request_id, tx_signature=signature, chain_id="solana",
                               side=side, fee_rate_bps=FEE_RATE_BPS, fee_base_usd=fee_base, fee_amount_usd=fee_usd,
                               status=status, native_asset=asset, fee_amount_atomic=str(collected),
                               fee_basis_atomic=str(notional), network_fee_atomic=str(network_fee), fee_recipient=recipient,
                               finality="finalized", collected_at=now if collected else None)
        db.add(record)
        db.add(row)
        intent.status = "CONFIRMED"
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "This transaction was already recorded. No duplicate fee was created.")
        db.refresh(record)
        symbol = record.symbol
        out = {"ok": True, "trade_id": record.id, "side": side, "status": record.status, "quantity": qty,
               "entry_price": record.entry_price, "exit_price": record.exit_price, "pnl_usd": record.pnl_usd,
               "tx_signature": signature, "explorer_url": "https://solscan.io/tx/" + signature,
               "network_fee_sol": str(Decimal(network_fee) / LAMPORTS),
               "huntx_fee": {"rate_percent": 1.0, "asset": asset, "fee_amount_native": str(Decimal(collected) / LAMPORTS),
                             "fee_base_usd": str(fee_base), "fee_amount_usd": str(fee_usd), "recipient": recipient,
                             "status": status, "finality": "finalized"}}
    try:
        from app.ext_routes import notify_user
        notify_user(user_id, "trade_execution", "HUNTX trade confirmed", f"{side} {symbol} · finalized on Solana",
                    {"event": "trade_execution", "trade_id": out["trade_id"], "chain": "solana"})
        if side == "SELL" and out["pnl_usd"] is not None:
            notify_user(user_id, "portfolio_pnl", "HUNTX realized P/L", f"{symbol}: {out['pnl_usd']:+.2f} USD realized",
                        {"event": "portfolio_pnl", "trade_id": out["trade_id"], "chain": "solana"})
    except Exception:
        pass
    return out


def _owned(meta, index, wallet):
    """True for token accounts belonging to this wallet (their rent is the wallet's money)."""
    rows = list(meta.get("preTokenBalances") or []) + list(meta.get("postTokenBalances") or [])
    return any(x.get("accountIndex") == index and x.get("owner") == wallet for x in rows)


def reconcile_submitted(user_id, limit=3):
    """Record trades whose app session ended before finality. Best effort."""
    with Session(m.engine) as db:
        rows = [(i.request_id, i.execution_signature) for i in
                db.query(m.TradeIntent).join(SolanaOrderPlan, SolanaOrderPlan.request_id == m.TradeIntent.request_id)
                .filter(m.TradeIntent.user_id == user_id, m.TradeIntent.status == "SUBMITTED").limit(limit).all()]
    query = {"encoding": "jsonParsed", "commitment": "finalized", "maxSupportedTransactionVersion": 0}
    for request_id, signature in rows:
        try:
            tx = m._solana_rpc("getTransaction", [signature, query])
            if tx:
                _record(user_id, request_id, signature, tx)
                continue
            with Session(m.engine) as db:
                plan = db.get(SolanaOrderPlan, request_id)
                last_valid = int(plan.last_valid_block_height)
            # Past its blockhash and still unknown: it can never land, so release the position slot.
            if (int(m._solana_rpc("getBlockHeight", [{"commitment": "finalized"}])) > last_valid
                    and not m._solana_rpc("getTransaction", [signature, query])):
                _set_status(user_id, request_id, "SUBMITTED", "EXPIRED")
        except Exception:
            continue


@router.get("/admin/revenue")
def revenue_report(identity: dict = Depends(m.current_user), days: int = Query(30, ge=1, le=366)):
    """Owner-only: trading-fee and subscription revenue, reported separately."""
    owners = {x.strip() for x in os.getenv("HUNTX_OWNER_USER_IDS", "").split(",") if x.strip()}
    if identity["id"] not in owners:
        raise HTTPException(403, "Owner access only.")
    from app.ext_routes import PaymentInvoice
    since = datetime.now(timezone.utc) - timedelta(days=days)
    with Session(m.engine) as db:
        fees = {}
        for row in db.query(m.TradeFeeLedger).filter(m.TradeFeeLedger.created_at >= since).all():
            asset = row.native_asset or "UNCOLLECTED_LEGACY"
            item = fees.setdefault(f"{row.chain_id}:{asset}:{row.status}", {"chain": row.chain_id, "asset": row.native_asset,
                                   "status": row.status, "count": 0, "amount_atomic": 0, "amount_usd": Decimal(0)})
            item["count"] += 1
            item["amount_atomic"] += int(row.fee_amount_atomic or 0)
            item["amount_usd"] += Decimal(row.fee_amount_usd)
        subscriptions = {}
        for inv in db.query(PaymentInvoice).filter(PaymentInvoice.status == "PAID", PaymentInvoice.paid_at >= since).all():
            item = subscriptions.setdefault(inv.mint, {"mint": inv.mint, "count": 0, "amount": Decimal(0)})
            item["count"] += 1
            item["amount"] += Decimal(inv.amount)
    return {"days": days,
            "trading_fees": [{**v, "amount_atomic": str(v["amount_atomic"]), "amount_usd": str(v["amount_usd"])} for v in fees.values()],
            "subscriptions": [{**v, "amount": str(v["amount"])} for v in subscriptions.values()]}
