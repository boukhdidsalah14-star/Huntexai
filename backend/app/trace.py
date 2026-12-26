"""Connection tracing: who sent what to whom in recent confirmed Solana transactions.

Accepts a wallet, a token mint or a transaction signature. Only transfers read from the chain are reported.
A transfer shows that funds moved, not who controls an address.
"""
import re
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, HTTPException

from app.wallet import ADDR, _rpc

router = APIRouter(tags=["trace"])
SIGNATURE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{80,90}$")
RECENT = 20


def transfers(tx):
    """Every SOL and SPL-token transfer in one parsed transaction, between owner wallets."""
    meta, message = tx.get("meta") or {}, (tx.get("transaction") or {}).get("message") or {}
    if meta.get("err") is not None:
        return []
    keys = [k.get("pubkey") if isinstance(k, dict) else k for k in message.get("accountKeys") or []]
    owners, mints, decimals = {}, {}, {}
    for row in (meta.get("preTokenBalances") or []) + (meta.get("postTokenBalances") or []):
        if row.get("accountIndex", len(keys)) < len(keys):
            account = keys[row["accountIndex"]]
            owners[account], mints[account] = row.get("owner"), row.get("mint")
            decimals[row.get("mint")] = (row.get("uiTokenAmount") or {}).get("decimals")
    instructions = list(message.get("instructions") or [])
    for inner in meta.get("innerInstructions") or []:
        instructions += inner.get("instructions") or []
    found = []
    for ix in instructions:
        parsed = ix.get("parsed")
        if not isinstance(parsed, dict) or parsed.get("type") not in ("transfer", "transferChecked"):
            continue
        info = parsed.get("info") or {}
        source, destination = info.get("source"), info.get("destination")
        if ix.get("program") == "system":
            found.append((source, destination, "SOL", int(info.get("lamports") or 0) / 1e9))
        elif ix.get("program") in ("spl-token", "spl-token-2022"):
            mint = info.get("mint") or mints.get(source) or mints.get(destination)
            checked = info.get("tokenAmount") or {}
            raw, places = checked.get("amount", info.get("amount")), checked.get("decimals", decimals.get(mint))
            if mint and raw is not None and places is not None:
                found.append((owners.get(source) or info.get("authority") or source,
                              owners.get(destination) or destination, mint, int(raw) / 10 ** places))
    return [f for f in found if f[0] and f[1] and f[0] != f[1] and f[3] > 0]


def _read(signature):
    try:
        return signature, _rpc("getTransaction", [signature, {"encoding": "jsonParsed", "commitment": "confirmed",
                                                              "maxSupportedTransactionVersion": 0}])
    except Exception:
        return signature, None


def build(value, kind, loaded):
    """Aggregate transfers into one link per sender, receiver and asset."""
    links, unreadable = {}, 0
    for signature, tx in loaded:
        if not tx:
            unreadable += 1
            continue
        for source, destination, asset, amount in transfers(tx):
            if kind == "wallet" and value not in (source, destination):
                continue
            if kind == "token" and asset != value:
                continue
            link = links.setdefault((source, destination, asset), {
                "from": source, "to": destination, "asset": asset, "amount": 0.0, "count": 0,
                "signature": signature, "time": tx.get("blockTime")})
            link["amount"] += amount
            link["count"] += 1
    ordered = sorted(links.values(), key=lambda x: (x["count"], x["time"] or 0), reverse=True)
    return {"ok": True, "query": value, "type": kind, "transactionsChecked": len(loaded) - unreadable,
            "unreadable": unreadable, "links": ordered[:50], "truncated": len(ordered) > 50,
            "notice": "Recent confirmed transactions only. A transfer does not prove who owns an address."}


@router.get("/trace/{value}")
def trace(value: str):
    try:
        if SIGNATURE.fullmatch(value):
            found = _read(value)
            if not found[1]:
                raise HTTPException(404, "That transaction could not be read.")
            return build(value, "transaction", [found])
        if not ADDR.fullmatch(value):
            raise HTTPException(400, "Enter a Solana wallet, token mint or transaction signature.")
        account = (_rpc("getAccountInfo", [value, {"encoding": "jsonParsed", "commitment": "confirmed"}]) or {}).get("value")
        parsed = (account or {}).get("data")
        is_mint = isinstance(parsed, dict) and (parsed.get("parsed") or {}).get("type") == "mint"
        rows = _rpc("getSignaturesForAddress", [value, {"limit": RECENT}]) or []
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Solana data is temporarily unavailable.")
    with ThreadPoolExecutor(max_workers=4) as pool:
        loaded = list(pool.map(_read, [r["signature"] for r in rows if not r.get("err")]))
    return build(value, "token" if is_mint else "wallet", loaded)
