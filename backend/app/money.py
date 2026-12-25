"""Canonical money unit for HUNTX.

All monetary API fields and database columns named *_usd, balance, price, fee,
P/L and subscription price are stored as USD in dollars (a decimal number),
never in cents. A provider that returns cents is converted exactly once, at
the boundary where the provider value enters HUNTX (cents / 100).
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_usd(value):
    """Validate and return a positive USD amount as a float (dollars)."""
    if value is None or isinstance(value, bool):
        raise ValueError("USD amount is required")
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError):
        raise ValueError("USD amount must be a number")
    if not amount.is_finite() or amount <= 0:
        raise ValueError("USD amount must be a finite positive number")
    exponent = amount.as_tuple().exponent
    if isinstance(exponent, int) and -exponent > 2:
        raise ValueError("USD amount supports at most two decimal places")
    return float(amount)


def cents_to_usd(cents):
    """Convert provider cents to HUNTX USD. Use once, at the provider boundary."""
    return float(Decimal(int(cents)) / Decimal(100))


def usd_to_cents(amount_usd):
    """Convert HUNTX USD to provider cents. Use once, at the provider boundary."""
    return int((Decimal(str(amount_usd)) * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_usd(value):
    """Format a USD amount for API display fields. $200 -> '$200.00'."""
    amount = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"
