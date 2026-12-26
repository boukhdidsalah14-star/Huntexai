"""Automatic-trading state machine. Pure: no database, network or framework imports.

ACTIVE      new entries and protective exits
PAUSED      entries stopped by the user; exits keep running
EXIT_ONLY   the entry authorisation expired; exits keep running
HALTED      emergency shutdown: nothing is signed, so no stop-loss either
REVOKED     wallet unlinked; nothing is signed
EXPIRED     legacy state from the old rules (its owner was told exits had stopped); nothing is signed
"""
from contextvars import ContextVar

INACTIVE, ACTIVE, PAUSED, EXIT_ONLY, HALTED, REVOKED, EXPIRED = (
    "INACTIVE", "ACTIVE", "PAUSED", "EXIT_ONLY", "HALTED", "REVOKED", "EXPIRED")
STATES = (INACTIVE, ACTIVE, PAUSED, EXIT_ONLY, HALTED, REVOKED, EXPIRED)

TRANSITIONS = {
    "activate": {s: ACTIVE for s in STATES},
    "stop_entries": {ACTIVE: PAUSED},
    "resume": {PAUSED: ACTIVE, HALTED: PAUSED},  # leaving a shutdown never re-enables buying by itself
    "expire": {ACTIVE: EXIT_ONLY, PAUSED: EXIT_ONLY},
    "halt": {ACTIVE: HALTED, PAUSED: HALTED, EXIT_ONLY: HALTED},
    "revoke": {s: REVOKED for s in STATES if s != REVOKED},
}

# Set only by the worker around a protective SELL, so a lapsed subscription cannot strand a position.
protective_exit = ContextVar("huntx_protective_exit", default=False)


def next_state(state, event):
    """The new state, or None when the event is not allowed from this one."""
    return TRANSITIONS[event].get(state)


def effective(state, expired):
    return next_state(state, "expire") or state if expired else state


def allows(state, side):
    if side == "BUY":
        return state == ACTIVE
    return side == "SELL" and state in (ACTIVE, PAUSED, EXIT_ONLY)
