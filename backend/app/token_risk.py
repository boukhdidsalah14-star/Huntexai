"""Pre-buy token risk checks for unattended trading. Anything that cannot be read blocks the buy.

These checks lower risk. They cannot prove a token can be sold later: an issuer or liquidity provider can
act after the check, a quote is not an executed sale, and LP locks and LP ownership are not inspected.
"""
import os
import time

SOL_MINT = "So11111111111111111111111111111111111111112"
TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
# Allow-list: an extension HUNTX does not recognise is treated as a transfer restriction.
HARMLESS_EXTENSIONS = {"metadataPointer", "tokenMetadata", "groupPointer", "groupMemberPointer",
                       "tokenGroup", "tokenGroupMember", "transferFeeConfig"}


def _env(name, default):
    try:
        value = float(os.getenv(name, ""))
    except ValueError:
        return default
    return value if 0 < value < 1e12 else default


def limits():
    return {"min_age_minutes": _env("AUTO_MIN_TOKEN_AGE_MINUTES", 60),
            "min_liquidity_usd": _env("AUTO_MIN_LIQUIDITY_USD", 10000),
            "max_round_trip_loss_pct": _env("AUTO_MAX_ROUND_TRIP_LOSS_PCT", 8)}


def mint_block(account):
    """Reason to refuse based on the mint account itself, or None."""
    value = (account or {}).get("value") or {}
    parsed = (value.get("data") or {}).get("parsed") if isinstance(value.get("data"), dict) else None
    info = (parsed or {}).get("info")
    if not info or parsed.get("type") != "mint" or value.get("owner") not in (TOKEN_PROGRAM, TOKEN_2022):
        return "Could not read the token mint."
    for key in ("mintAuthority", "freezeAuthority"):
        if key not in info:
            return "Could not verify the token authorities."
        if info[key] is not None:
            return f"The token still has a {key[:-9]} authority."
    for item in info.get("extensions") or []:
        name = item.get("extension")
        if name not in HARMLESS_EXTENSIONS:
            return f"Token extension '{name}' can restrict or seize transfers."
        if name == "transferFeeConfig":
            state = item.get("state") or {}
            fees = [(state.get(k) or {}).get("transferFeeBasisPoints") for k in ("olderTransferFee", "newerTransferFee")]
            if state.get("transferFeeConfigAuthority") is not None or any(f != 0 for f in fees):
                return "The token has, or can add, a transfer tax."
    return None


def gather(mint, amount_usd, wallet, slippage_bps, *, rpc, build, sol_price):
    """Read the mint, then quote a buy of this size and the immediate sale of what it would return."""
    account = rpc("getAccountInfo", [mint, {"encoding": "jsonParsed", "commitment": "confirmed"}])
    lamports = int(amount_usd / sol_price() * 1_000_000_000)

    def quote(source, target, amount):
        out = build({"inputMint": source, "outputMint": target, "amount": str(amount), "taker": wallet,
                     "slippageBps": slippage_bps, "maxAccounts": 56})
        if str(out.get("inputMint")) != source or str(out.get("outputMint")) != target or str(out.get("inAmount")) != str(amount):
            raise ValueError("quote does not match the request")
        return int(out["outAmount"])

    tokens = quote(SOL_MINT, mint, lamports)
    returned = quote(mint, SOL_MINT, tokens) if tokens > 0 else 0
    return {"account": account, "spent": lamports, "returned": returned}


def assess(facts, pair, user_min_liquidity, now=None):
    """Reason to refuse the buy, or None."""
    cap = limits()
    reason = mint_block(facts.get("account"))
    if reason:
        return reason
    liquidity = float(((pair or {}).get("liquidity") or {}).get("usd") or 0)
    floor = max(cap["min_liquidity_usd"], user_min_liquidity or 0)
    if liquidity < floor:
        return f"Liquidity is below ${floor:,.0f}."
    created = (pair or {}).get("pairCreatedAt")
    if not created:
        return "Token age could not be verified."
    age = ((now or time.time()) - float(created) / 1000) / 60
    if age < cap["min_age_minutes"]:
        return "The trading pool is too new."
    spent, returned = facts.get("spent") or 0, facts.get("returned") or 0
    if spent <= 0 or returned <= 0:
        return "No route to sell this token was found."
    loss = (1 - returned / spent) * 100
    if loss > cap["max_round_trip_loss_pct"]:
        return f"Buying and immediately selling would lose {loss:.1f}% (price impact, fees or tax)."
    return None
