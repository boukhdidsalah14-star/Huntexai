"""Explainable token danger and smart-wallet evidence helpers.

A wallet is only called a tracked smart wallet when its public address is present in
an explicitly configured, maintained label map. Large holders are never silently
promoted to smart-money labels.
"""
import json
import os
import re


def risk_summary(report):
    critical = list(report.get("critical") or [])
    warnings = list(report.get("warnings") or [])
    unverified = list(report.get("unverified") or [])
    score = report.get("score")
    if critical:
        level = "CRITICAL"
    elif len(unverified) >= 4:
        level = "UNKNOWN"
    elif len(warnings) >= 2:
        level = "HIGH"
    elif warnings:
        level = "ELEVATED"
    elif score is not None and score >= 65 and not unverified:
        level = "LOWER"
    else:
        level = "INCOMPLETE"
    checks = 5  # mint authority, freeze authority, sellability, holder concentration, liquidity
    core_unverified = {"Mint authority", "Freeze authority", "Sellability", "Holder concentration", "Liquidity"}
    missing = len(core_unverified.intersection(unverified))
    verified = max(0, checks - missing)
    return {
        "level": level,
        "score": score,
        "verified_checks": verified,
        "total_checks": checks,
        "coverage_percent": round(verified / checks * 100),
        "coverage_basis": "core safety facts: mint authority, freeze authority, sellability, holder concentration, and liquidity",
        "critical_count": len(critical),
        "warning_count": len(warnings),
        "unverified_count": len(unverified),
        "critical": critical,
        "warnings": warnings,
        "unverified": unverified,
        "notice": "Risk screening is evidence-based but incomplete. A low score is not proof of safety and cannot predict future price or selling ability.",
    }


def configured_smart_wallet_labels(raw=None):
    raw = os.getenv("HUNTX_SMART_WALLET_LABELS_JSON", "") if raw is None else raw
    if not raw or len(raw) > 100000:
        return {}
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    # Only public wallet addresses and short human-readable source labels are retained.
    labels = {}
    for address, label in list(data.items())[:5000]:
        if isinstance(address, str) and re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", address) and isinstance(label, str) and label.strip():
            labels[address] = label.strip()[:80]
    return labels


def match_smart_wallets(holders, labels):
    matches = []
    for holder in holders or []:
        address = holder.get("wallet_address")
        if address and address in labels:
            matches.append({
                "wallet_address": address,
                "label": labels[address],
                "token_percent": holder.get("supply_percent"),
                "source": "HUNTX_SMART_WALLET_LABELS_JSON",
            })
    return matches
