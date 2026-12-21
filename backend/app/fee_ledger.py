"""Deterministic HUNTX execution-fee calculation.

This module calculates the contractual 1% fee. It does not transfer funds.
A fee is only eligible for accrual after the caller has verified a successful
on-chain trade. Collection remains a separate, explicitly configured flow.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

FEE_RATE_BPS = 100
BPS_DENOMINATOR = Decimal("10000")
USD_QUANTUM = Decimal("0.00000001")


def calculate_execution_fee(notional_usd):
    """Return (fee_base_usd, fee_amount_usd) using fixed-point arithmetic."""
    try:
        base = Decimal(str(notional_usd))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Trade notional must be a valid finite positive number.")
    if not base.is_finite() or base <= 0:
        raise ValueError("Trade notional must be a valid finite positive number.")
    fee = (base * Decimal(FEE_RATE_BPS) / BPS_DENOMINATOR).quantize(
        USD_QUANTUM, rounding=ROUND_HALF_UP
    )
    if fee <= 0:
        raise ValueError("Trade notional is too small to calculate a positive fee.")
    return base.quantize(USD_QUANTUM, rounding=ROUND_HALF_UP), fee
