"""On-chain (Solana Pay style) payment verification. No payment is ever marked successful without a
finalized transaction that credits the merchant wallet with at least the invoice amount of the configured mint.
"""
import os
import secrets
import re
from decimal import Decimal, InvalidOperation

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
USDC_MINT_MAINNET = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"


def new_reference():
    """Random 32-byte value, base58-encoded: a Solana Pay 'reference' public key the payer adds to the transfer."""
    n = int.from_bytes(secrets.token_bytes(32), "big") | (1 << 255)
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    return out


def config():
    """Returns plan config from env, or None if payments are not configured (fail closed)."""
    wallet = os.getenv("PAYMENT_WALLET_ADDRESS", "").strip()
    price = os.getenv("PLAN_PRICE_USDC", "").strip()
    if not wallet or not price:
        return None
    mint = os.getenv("PAYMENT_MINT", USDC_MINT_MAINNET).strip()
    try:
        amount = Decimal(price)
        days = int(os.getenv("PLAN_DAYS", "30"))
    except (InvalidOperation, TypeError, ValueError):
        return None
    # Solana public addresses must be valid base58 strings; reject malformed
    # merchant destinations and token mints before creating payment invoices.
    address_pattern = r"[1-9A-HJ-NP-Za-km-z]{32,44}"
    if (not amount.is_finite() or amount <= 0 or days <= 0
            or not re.fullmatch(address_pattern, wallet)
            or not re.fullmatch(address_pattern, mint)):
        return None
    return {"wallet": wallet, "amount": amount, "days": days, "mint": mint}


def _ui(balance):
    amt = (balance or {}).get("uiTokenAmount") or {}
    try:
        return Decimal(str(amt.get("uiAmountString") if amt.get("uiAmountString") is not None else amt.get("uiAmount") or "0"))
    except Exception:
        return Decimal(0)


def verify_payment(tx, merchant, mint, min_amount, reference):
    """tx: result of getTransaction(jsonParsed, finalized). Returns (ok, reason, received_amount)."""
    if not tx:
        return False, "Transaction not found or not finalized yet.", Decimal(0)
    meta = tx.get("meta") or {}
    if meta.get("err") is not None:
        return False, "Transaction failed on-chain.", Decimal(0)
    keys = [k.get("pubkey") if isinstance(k, dict) else k for k in ((tx.get("transaction") or {}).get("message") or {}).get("accountKeys", [])]
    if reference not in keys:
        return False, "Transaction does not include this invoice's reference.", Decimal(0)

    def total(rows):
        return sum((_ui(b) for b in rows or [] if b.get("owner") == merchant and b.get("mint") == mint), Decimal(0))
    received = total(meta.get("postTokenBalances")) - total(meta.get("preTokenBalances"))
    if received < Decimal(str(min_amount)):
        return False, f"Received {received} but the invoice requires {min_amount}.", received
    return True, "ok", received


def owner_delta(tx, owner, mint):
    """Change in one wallet's holdings of a mint across a parsed transaction."""
    meta = (tx or {}).get("meta") or {}

    def total(rows):
        return sum((_ui(b) for b in rows or [] if b.get("owner") == owner and b.get("mint") == mint), Decimal(0))
    return total(meta.get("postTokenBalances")) - total(meta.get("preTokenBalances"))


def paying_wallet(tx, mint):
    """The wallet whose balance of the payment mint fell the most."""
    meta = (tx or {}).get("meta") or {}
    owners = {b.get("owner") for b in meta.get("preTokenBalances") or [] if b.get("mint") == mint and b.get("owner")}
    worst = min(owners, key=lambda o: owner_delta(tx, o, mint), default=None)
    return worst if worst and owner_delta(tx, worst, mint) < 0 else None


def payer_of(db, reference):
    from app.ext_routes import PaymentPayer
    row = db.get(PaymentPayer, reference)
    return row.wallet if row else None
