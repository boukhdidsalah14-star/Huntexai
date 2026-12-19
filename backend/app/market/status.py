"""Data-freshness states shown to the user.

The state is derived from the age of the data, never from where it came from:
data fetched 10 seconds ago is LIVE even if our cache served it, and data that
is hours old is never presented as available.
"""
from __future__ import annotations

LIVE = "LIVE"
CACHED = "CACHED"
DELAYED = "DELAYED"
UNAVAILABLE = "UNAVAILABLE"

LIVE_WINDOW_SECONDS = 45
CACHED_WINDOW_SECONDS = 300
DELAYED_WINDOW_SECONDS = 3600


def classify(age_seconds, *, live=LIVE_WINDOW_SECONDS, cached=CACHED_WINDOW_SECONDS, delayed=DELAYED_WINDOW_SECONDS):
    """Return the data state for data of the given age (None = no data)."""
    if age_seconds is None or age_seconds < 0:
        return UNAVAILABLE
    if age_seconds <= live:
        return LIVE
    if age_seconds <= cached:
        return CACHED
    if age_seconds <= delayed:
        return DELAYED
    return UNAVAILABLE
