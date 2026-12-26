"""Pure trading logic shared by paper trading and (future) authorised automation.

Nothing here touches the network or a wallet. Real execution is NOT implemented; see docs/TRADING_SECURITY.md.
"""
from decimal import Decimal

LABEL_SIMULATED = "SIMULATED"


def simulate_fill(side, price, usd=None, quantity=None, fee_bps=30, slippage_bps=100):
    """Assumption-based fill. Slippage and fees are user-visible assumptions, not measured execution quality."""
    price, fee, slip = Decimal(str(price)), Decimal(fee_bps) / 10000, Decimal(slippage_bps) / 10000
    if price <= 0:
        raise ValueError("price must be positive")
    if side == "BUY":
        exec_price = price * (1 + slip)
        usd = Decimal(str(usd))
        fee_usd = usd * fee
        qty = (usd - fee_usd) / exec_price
        return {"label": LABEL_SIMULATED, "side": side, "exec_price": float(exec_price), "quantity": float(qty), "fee_usd": float(fee_usd), "notional_usd": float(usd)}
    exec_price = price * (1 - slip)
    qty = Decimal(str(quantity))
    gross = qty * exec_price
    fee_usd = gross * fee
    return {"label": LABEL_SIMULATED, "side": side, "exec_price": float(exec_price), "quantity": float(qty), "fee_usd": float(fee_usd), "notional_usd": float(gross - fee_usd)}


def exit_reason(entry_price, current_price, stop_loss_pct, take_profit_pct):
    if entry_price <= 0 or current_price <= 0:
        return None
    change = (current_price / entry_price - 1) * 100
    if stop_loss_pct and change <= -abs(stop_loss_pct):
        return "STOP_LOSS"
    if take_profit_pct and change >= abs(take_profit_pct):
        return "TAKE_PROFIT"
    return None


def pre_trade_check(cfg, *, amount_usd, report, liquidity_usd, spent_today_usd, open_positions, duplicate_open, paused=False, emergency_stop=False, mode=None):
    """Return (allowed, reasons). Every limit comes from the user's own configuration; there are no built-in caps."""
    reasons = []
    if emergency_stop:
        reasons.append("EMERGENCY_STOP_ACTIVE")
    if paused:
        reasons.append("TRADING_PAUSED")
    if duplicate_open:
        reasons.append("DUPLICATE_POSITION_OR_ORDER")
    if amount_usd is None or amount_usd <= 0:
        reasons.append("INVALID_AMOUNT")
    if cfg.get("max_trade_usd") is None or amount_usd > cfg["max_trade_usd"]:
        reasons.append("EXCEEDS_MAX_TRADE")
    if cfg.get("daily_spend_limit_usd") is None or spent_today_usd + amount_usd > cfg["daily_spend_limit_usd"]:
        reasons.append("EXCEEDS_DAILY_SPEND_LIMIT")
    if cfg.get("max_open_positions") is None or open_positions >= cfg["max_open_positions"]:
        reasons.append("MAX_OPEN_POSITIONS")
    if liquidity_usd is None or liquidity_usd < (cfg.get("min_liquidity_usd") or 0):
        reasons.append("BELOW_MIN_LIQUIDITY")
    if report is None:
        reasons.append("SAFETY_REPORT_MISSING")
    else:
        if report["verdict"] == "REJECTED" or report["critical"]:
            reasons.append("SAFETY_CRITICAL")
        if report["unverified"]:
            reasons.append("SAFETY_UNVERIFIED")
        if cfg.get("min_score") is not None and report["score"] < cfg["min_score"]:
            reasons.append("SCORE_BELOW_MINIMUM")
        if mode == "CONFIRMED_OPPORTUNITY" and report["verdict"] != "CANDIDATE":
            reasons.append("NOT_A_CONFIRMED_CANDIDATE")
        if mode == "EARLY_LAUNCH" and report["verdict"] not in ("WATCH", "CANDIDATE"):
            reasons.append("NOT_AN_EARLY_WATCH_CANDIDATE")
    return (not reasons), reasons


def summarize(closed):
    """closed: list of dicts with pnl_usd. Returns honest stats, None where undefined."""
    n = len(closed)
    wins = [c["pnl_usd"] for c in closed if c["pnl_usd"] > 0]
    losses = [c["pnl_usd"] for c in closed if c["pnl_usd"] <= 0]
    return {"label": LABEL_SIMULATED, "closed_trades": n, "realized_pnl_usd": round(sum(c["pnl_usd"] for c in closed), 6),
            "win_rate": round(len(wins) / n, 4) if n else None, "avg_win_usd": round(sum(wins) / len(wins), 6) if wins else None,
            "avg_loss_usd": round(sum(losses) / len(losses), 6) if losses else None,
            "note": "Simulated with assumed fees and slippage. Past simulated results do not predict real results."}
