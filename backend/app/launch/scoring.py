"""HUNTX safety gate and explainable intelligence score.

Weights are initial hypotheses, not proven profitable settings. Any critical finding rejects a token
regardless of its score. Missing or malformed inputs never earn score credit.
"""
import math

WEIGHTS = {
    "liquidity_quality": 20, "buyer_activity": 15, "volume_momentum": 15, "holder_distribution": 15,
    "contract_safety": 15, "smart_wallet": 10, "social_traction": 5, "liquidity_stability": 5,
}
assert sum(WEIGHTS.values()) == 100
MODES = ("EARLY_LAUNCH", "CONFIRMED_OPPORTUNITY")


def _number(value):
    """Return a finite float or None; never let NaN/Infinity contaminate a risk score."""
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _clamp(x):
    return max(0.0, min(1.0, x))


def safety_gate(t):
    """t: dict of observed facts; None/invalid means 'not verified'."""
    if not isinstance(t, dict):
        t = {}
    critical, warnings, unverified = [], [], []
    for field, label, message in (
        ("mint_authority_active", "Mint authority", "Mint authority is still active: new supply can be created."),
        ("freeze_authority_active", "Freeze authority", "Freeze authority is active: your tokens could be frozen."),
    ):
        value = t.get(field)
        if value is True:
            critical.append(message)
        elif value is not False:
            unverified.append(label)

    sellable = t.get("sellable")
    if sellable is False:
        critical.append("Sell route/simulation failed: possible honeypot.")
    elif sellable is not True:
        unverified.append("Sellability")

    tax = _number(t.get("tax_percent"))
    if tax is None or not 0 <= tax <= 100:
        unverified.append("Transfer tax")
    elif tax >= 25:
        critical.append(f"Suspicious transfer tax ({tax:.0f}%).")
    elif tax >= 10:
        warnings.append(f"High transfer tax ({tax:.0f}%).")
    malicious = t.get("known_malicious_association")
    if malicious is True:
        critical.append("Linked to a wallet on a reliable malicious list.")
    elif malicious is not False:
        unverified.append("Malicious-wallet association")

    top10 = _number(t.get("top10_holder_percent"))
    if top10 is None or not 0 <= top10 <= 100:
        unverified.append("Holder concentration")
    elif top10 >= 80:
        critical.append(f"Top 10 largest token accounts represent {top10:.0f}% of supply.")
    elif top10 >= 50:
        warnings.append(f"Top 10 largest token accounts represent {top10:.0f}% of supply.")

    deployer = _number(t.get("deployer_percent"))
    if deployer is not None and 0 <= deployer <= 100 and deployer >= 20:
        warnings.append(f"Deployer holds {deployer:.0f}% of supply.")

    liquidity = _number(t.get("liquidity_usd"))
    if liquidity is None or liquidity < 0:
        unverified.append("Liquidity")
    elif liquidity < 2000:
        critical.append(f"Liquidity is only ${liquidity:,.0f}.")

    drop = _number(t.get("liquidity_drop_percent_1h"))
    if drop is None or not 0 <= drop <= 100:
        unverified.append("Liquidity history")
    elif drop >= 40:
        critical.append(f"Liquidity fell {drop:.0f}% in the last hour.")
    return critical, warnings, unverified


def _components(t):
    c, why = {}, {}
    liq = _number(t.get("liquidity_usd"))
    c["liquidity_quality"] = _clamp(liq / 100000) if liq is not None and liq >= 0 else 0
    why["liquidity_quality"] = "Liquidity not verified" if liq is None or liq < 0 else f"${liq:,.0f} liquidity (full credit at $100k)"

    buys, sells = _number(t.get("buys")), _number(t.get("sells"))
    unique = _number(t.get("unique_buyers"))
    if buys is None or sells is None or buys < 0 or sells < 0 or buys + sells < 20:
        c["buyer_activity"], why["buyer_activity"] = 0, "Too few verified transactions"
    else:
        ratio = buys / (buys + sells)
        base = _clamp((ratio - 0.4) / 0.3)
        c["buyer_activity"] = base * (_clamp(unique / 50) if unique is not None and unique >= 0 else 0.5)
        why["buyer_activity"] = f"{buys:g} buys vs {sells:g} sells" + (f", {unique:g} unique buyers" if unique is not None and unique >= 0 else ", unique buyers unverified")

    volume, change = _number(t.get("volume_24h")), _number(t.get("change_1h"))
    if volume is None or volume < 0 or liq is None or liq <= 0:
        c["volume_momentum"], why["volume_momentum"] = 0, "Volume/liquidity not verified"
    else:
        turnover = _clamp((volume / liq) / 3)
        trend = 0.5 if change is None else _clamp((change + 5) / 20)
        c["volume_momentum"] = 0.6 * turnover + 0.4 * trend
        why["volume_momentum"] = f"24h volume {volume / liq:.1f}x liquidity" + ("" if change is None else f", 1h change {change:+.1f}%")

    top10 = _number(t.get("top10_holder_percent"))
    valid_top10 = top10 is not None and 0 <= top10 <= 100
    c["holder_distribution"] = _clamp((80 - top10) / 60) if valid_top10 else 0
    why["holder_distribution"] = "Holder data not verified" if not valid_top10 else f"Top 10 largest token accounts represent {top10:.0f}%"

    flags = [t.get("mint_authority_active"), t.get("freeze_authority_active"), t.get("sellable")]
    c["contract_safety"] = sum(flag is False for flag in flags) / 3
    why["contract_safety"] = f"{sum(flag is not None for flag in flags)}/3 contract checks verified"

    smart = _number(t.get("smart_wallet_buyers"))
    c["smart_wallet"] = _clamp(smart / 3) if smart is not None and smart >= 0 else 0
    why["smart_wallet"] = "Smart-wallet data not verified" if smart is None or smart < 0 else f"{smart:g} tracked wallets bought"

    social = _number(t.get("social_mentions"))
    c["social_traction"] = _clamp(social / 20) if social is not None and social >= 0 else 0
    why["social_traction"] = "No authorised social data" if social is None or social < 0 else f"{social:g} recent mentions"

    drop = _number(t.get("liquidity_drop_percent_1h"))
    valid_drop = drop is not None and 0 <= drop <= 100
    c["liquidity_stability"] = _clamp(1 - drop / 40) if valid_drop else 0
    why["liquidity_stability"] = "Liquidity history not verified" if not valid_drop else f"Liquidity change over 1h: -{drop:.0f}%"
    return c, why


def evaluate(t, mode="CONFIRMED_OPPORTUNITY"):
    if mode not in MODES:
        raise ValueError("unknown mode")
    if not isinstance(t, dict):
        t = {}
    critical, warnings, unverified = safety_gate(t)
    comps, why = _components(t)
    breakdown = {key: {"score": round(comps[key] * weight, 1), "max": weight, "explanation": why[key]}
                 for key, weight in WEIGHTS.items()}
    total = round(sum(item["score"] for item in breakdown.values()), 1)
    if critical:
        verdict = "REJECTED"
    elif mode == "EARLY_LAUNCH":
        verdict = "WATCH" if total >= 35 else "IGNORE"
    else:
        buys, sells = _number(t.get("buys")) or 0, _number(t.get("sells")) or 0
        drop = _number(t.get("liquidity_drop_percent_1h"))
        confirmed = buys + sells >= 50 and not unverified and drop is not None and 0 <= drop <= 100
        verdict = "CANDIDATE" if confirmed and total >= 65 else ("WATCH" if total >= 45 else "IGNORE")
    return {
        "mode": mode, "score": total, "verdict": verdict, "critical": critical,
        "warnings": warnings, "unverified": unverified, "breakdown": breakdown,
        "notice": "Initial hypothesis weights, not proven profitable. Not financial advice; the checks cannot guarantee a token is safe.",
    }
