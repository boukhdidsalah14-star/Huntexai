"""Provider-based market-data layer for HUNTX AI.

Pure-Python core (no web framework imports) so it can be unit-tested offline.
The FastAPI router lives in ``app.market.router`` and is imported separately.
"""
from app.market.status import LIVE, CACHED, DELAYED, UNAVAILABLE, classify

__all__ = ["LIVE", "CACHED", "DELAYED", "UNAVAILABLE", "classify"]
