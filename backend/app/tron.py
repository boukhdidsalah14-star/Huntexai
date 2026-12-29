"""USDT (TRC-20) payment verification. Pure functions plus one TronGrid read; nothing here moves money.

Every customer pays the same public address, so a transaction hash alone proves nothing about who paid.
Each invoice therefore gets its own exact amount, and only a transfer newer than the invoice counts.
"""
import hashlib
import json
import os
import re
from decimal import Decimal, InvalidOperation
from urllib.request import Request, urlopen

USDT_CONTRACT = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"  # Tether's TRC-20 contract on TRON mainnet
DEFAULT_RECEIVER = "TFfadk17pMvWTJzUrNpAR8b93JPve4HGzg"
TRANSFER_TOPIC = "ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
TXID = re.compile(r"[0-9a-f]{64}")
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def address_to_hex(address):
    """20-byte account hex used in event logs, or None unless the base58check address is valid."""
    number = 0
    for char in str(address or ""):
        if char not in _B58:
            return None
        number = number * 58 + _B58.index(char)
    try:
        raw = number.to_bytes(25, "big")
    except OverflowError:
        return None
    body, checksum = raw[:21], raw[21:]
    if body[0] != 0x41 or hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4] != checksum:
        return None
    return body[1:].hex()


def config():
    """Plan settings, or None (payments closed) until the owner sets a price."""
    wallet = os.getenv("TRON_PAYMENT_ADDRESS", DEFAULT_RECEIVER).strip()
    try:
        price = Decimal(os.getenv("USDT_PLAN_PRICE", "").strip())
        days = int(os.getenv("USDT_PLAN_DAYS", "30"))
    except (InvalidOperation, ValueError):
        return None
    if not price.is_finite() or price <= 0 or price != price.quantize(Decimal("0.01")) or days <= 0 or not address_to_hex(wallet):
        return None
    return {"wallet": wallet, "price": price, "days": days}


def fetch_transaction(txid, opener=urlopen):
    """Solidified (irreversible) mainnet receipt. An empty dict means unknown or not yet final."""
    base = os.getenv("TRON_API_URL", "https://api.trongrid.io").rstrip("/")
    if not base.startswith("https://"):
        raise ValueError("TRON_API_URL must use https.")
    headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "HUNTX-AI/1.0"}
    key = os.getenv("TRONGRID_API_KEY", "").strip()
    if key:
        headers["TRON-PRO-API-KEY"] = key
    request = Request(base + "/walletsolidity/gettransactioninfobyid",
                      data=json.dumps({"value": txid}).encode(), headers=headers)
    with opener(request, timeout=12) as response:
        data = json.loads(response.read(1_000_000))
    if not isinstance(data, dict):
        raise ValueError("Unexpected TRON response.")
    return data


def received_usdt(info, wallet):
    """USDT credited to wallet by this transaction, counting only the official contract's Transfer events."""
    target = address_to_hex(wallet)
    contract = address_to_hex(USDT_CONTRACT)
    total = 0
    for log in info.get("log") or []:
        topics = log.get("topics") or []
        if (str(log.get("address", "")).lower() == contract and len(topics) == 3
                and topics[0].lower() == TRANSFER_TOPIC and topics[2].lower()[-40:] == target):
            total += int(log.get("data") or "0", 16)
    return Decimal(total) / Decimal(1_000_000)


def verify(info, txid, wallet, amount, not_before_ms, not_after_ms):
    """Returns (ok, code, message)."""
    if not info or str(info.get("id", "")).lower() != txid:
        return False, "PENDING", "Transaction not found or not final yet. Wait a minute and try again."
    if info.get("result") == "FAILED" or (info.get("receipt") or {}).get("result") != "SUCCESS":
        return False, "FAILED", "This transaction failed on the TRON network."
    received = received_usdt(info, wallet)
    if received == 0:
        return False, "WRONG_DESTINATION", "No USDT (TRC-20) reached the HUNTX address in this transaction."
    if received != Decimal(str(amount)):
        return False, "WRONG_AMOUNT", f"Received {received} USDT but this invoice needs exactly {amount}. Contact support."
    when = int(info.get("blockTimeStamp") or 0)
    if not not_before_ms <= when <= not_after_ms:
        return False, "OUTSIDE_WINDOW", "This payment was not made during this invoice's 24-hour window."
    return True, "OK", "Verified."
