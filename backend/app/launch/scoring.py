"""HUNTX safety gate and explainable intelligence score.

Weights are initial hypotheses, not proven profitable settings. Any critical finding rejects a token
regardless of its score. Inputs that could not be verified are reported as unverified and score zero
for that component (they never earn credit).
"""

WEIGHTS = {
    "liquidity_quality": 20, "buyer_activity": 15, "volume_momentum": 15, "holder_distribution": 15,
    "contract_safety": 15, "smart_wallet": 10, "social_traction": 5, "liquidity_stability": 5,
}
assert sum(WEIGHTS.values()) == 100

MODES = ("EARLY_LAUNCH", "CONFIRMED_OPPORTUNITY")


def _clamp(x):
    return max(0.0, min(1.0, x))


def safety_gate(t):
    """t: dict of observed facts; None means 'not verified'. Returns (critical, warnings, unverified)."""
    critical, warnings, unverified = [], [], []
    if t.get("mint_authority_active") is True:
        critical.append("Mint authority is still active: new supply can be created.")
    elif t.get("mint_authority_active") is None:
        unverified.append("Mint authority")
    if t.get("freeze_authority_active") is True:
        critical.append("Freeze authority is active: your tokens could be frozen.")
    elif t.get("freeze_authority_active") is None:
        unverified.append("Freeze authority")
    if t.get("sellable") is False:
        critical.append("Sell route/simulation failed: possible honeypot.")
    elif t.get("sellable") is None:
        unverified.append("Sellability")
    tax = t.get("tax_percent")
    if tax is not None and tax >= 25:
        critical.append(f"Suspicious transfer tax ({tax:.0f}%).")
    elif tax is not None and tax >= 10:
        warnings.append(f"High transfer tax ({tax:.0f}%).")
    if t.get("known_malicious_association") is True:
        critical.append("Linked to a wallet on a reliable malicious list.")
    top10 = t.get("top10_holder_percent")
    if top10 is None:
        unverified.append("Holder concentration")
    elif top10 >= 80:
        critical.append(f"Top 10 holders control {top10:.0f}% of supply.")
    elif top10 >= 50:
        warnings.append(f"Top 10 holders control {top10:.0f}% of supply.")
    dep = t.get("deployer_percent")
    if dep is not None and dep >= 20:
        warnings.append(f"Deployer holds {dep:.0f}% of supply.")
    liq = t.get("liquidity_usd")
    if liq is None:
        unverified.append("Liquidity")
    elif liq < 2000:
        critical.append(f"Liquidity is only ${liq:,.0f}.")
    if t.get("liquidity_drop_percent_1h") is not None and t["liquidity_drop_percent_1h"] >= 40:
        critical.append(f"Liquidity fell {t['liquidity_drop_percent_1h']:.0f}% in the last hour.")
    return critical, warnings, unverified


def _components(t):
    c, why = {}, {}

    liq = t.get("liquidity_usd")
    c["liquidity_quality"] = _clamp((liq or 0) / 100000) if liq is not None else 0
    why["liquidity_quality"] = "Liquidity not verified" if liq is None else f"${liq:,.0f} liquidity (full credit at $100k)"

    b, s = t.get("buys"), t.get("sells")
    if b is None or s is None or b + s < 20:
        c["buyer_activity"], why["buyer_activity"] = 0, "Too few verified transactions"
    else:
        ratio = b / (b + s)
        unique = t.get("unique_buyers")
        base = _clamp((ratio - 0.4) / 0.3)
        c["buyer_activity"] = base * (_clamp(unique / 50) if unique is not None else 0.5)
        why["buyer_activity"] = f"{b} buys vs {s} sells" + (f", {unique} unique buyers" if unique is not None else ", unique buyers unverified")

    vol, ch = t.get("volume_24h"), t.get("change_1h")
    if vol is None or liq is None or liq <= 0:
        c["volume_momentum"], why["volume_momentum"] = 0, "Volume/liquidity not verified"
    else:
        turnover = _clamp((vol / liq) / 3)
        trend = 0.5 if ch is None else _clamp((ch + 5) / 20)
        c["volume_momentum"] = 0.6 * turnover + 0.4 * trend
        why["volume_momentum"] = f"24h volume {vol / liq:.1f}x liquidity" + ("" if ch is None else f", 1h change {ch:+.1f}%")

    top10 = t.get("top10_holder_percent")
    c["holder_distribution"] = 0 if top10 is None else _clamp((80 - top10) / 60)
    why["holder_distribution"] = "Holder data not verified" if top10 is None else f"Top 10 hold {top10:.0f}%"

    crit_fields = [t.get("mint_authority_active"), t.get("freeze_authority_active"), t.get("sellable")]
    verified = [f for f in crit_fields if f is not None]
    c["contract_safety"] = 0
    if verified:
        ok = 0
        ok += 1 if t.get("mint_authority_active") is False else 0
        ok += 1 if t.get("freeze_authority_active") is False else 0
        ok += 1 if t.get("sellable") is True else 0
        c["contract_safety"] = ok / 3
    why["contract_safety"] = f"{len(verified)}/3 contract checks verified"

    sm = t.get("smart_wallet_buyers")
    c["smart_wallet"] = 0 if sm is None else _clamp(sm / 3)
    why["smart_wallet"] = "Smart-wallet data not verified" if sm is None else f"{sm} tracked wallets bought"

    soc = t.get("social_mentions")
    c["social_traction"] = 0 if soc is None else _clamp(soc / 20)
    why["social_traction"] = "No authorised social data" if soc is None else f"{soc} recent mentions"

    drop = t.get("liquidity_drop_percent_1h")
    c["liquidity_stability"] = 0 if drop is None else _clamp(1 - max(0, drop) / 40)
    why["liquidity_stability"] = "Liquidity history not verified" if drop is None else f"Liquidity change over 1h: -{max(0, drop):.0f}%"
    return c, why


def evaluate(t, mode="CONFIRMED_OPPORTUNITY"):
    if mode not in MODES:
        raise ValueError("unknown mode")
    critical, warnings, unverified = safety_gate(t)
    comps, why = _components(t)
    breakdown = {k: {"score": round(comps[k] * w, 1), "max": w, "explanation": why[k]} for k, w in WEIGHTS.items()}
    total = round(sum(v["score"] for v in breakdown.values()), 1)
    if critical:
        verdict = "REJECTED"
    elif mode == "EARLY_LAUNCH":
        verdict = "WATCH" if total >= 35 else "IGNORE"
    else:
        confirmed = (t.get("buys") or 0) + (t.get("sells") or 0) >= 50 and not unverified and t.get("liquidity_drop_percent_1h") is not None
        verdict = "CANDIDATE" if confirmed and total >= 65 else ("WATCH" if total >= 45 else "IGNORE")
    return {"mode": mode, "score": total, "verdict": verdict, "critical": critical, "warnings": warnings,
            "unverified": unverified, "breakdown": breakdown,
            "notice": "Initial hypothesis weights, not proven profitable. Not financial advice; the checks cannot guarantee a token is safe."}
