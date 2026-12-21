"""Deterministic HUNTX execution-fee calculation.

This module only does arithmetic. Collection happens inside the user-signed swap
transaction and is recorded only after on-chain finality.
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


def native_fee_atomic(notional_atomic):
    """1% of a native-asset amount in its smallest unit (lamports or wei), rounded down."""
    base = int(notional_atomic)
    fee = base * FEE_RATE_BPS // 10000
    if fee <= 0:
        raise ValueError("Trade is too small to carry the 1% fee.")
    return fee


def fee_status(fee_atomic, notional_atomic):
    """COLLECTED only when the on-chain fee is 1% of the executed notional (within 0.1% of the fee)."""
    fee, notional = int(fee_atomic), int(notional_atomic)
    if fee <= 0:
        return "NOT_COLLECTED"
    if abs(fee * 100 - notional) <= max(200, notional // 1000):
        return "COLLECTED"
    return "COLLECTED_RATE_MISMATCH"
