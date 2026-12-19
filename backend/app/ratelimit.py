"""In-memory sliding-window rate limiter (stdlib only).

Per-process: with several backend instances, each enforces its own window. For
a multi-instance deployment put a shared limiter (e.g. Redis, or the platform's
edge limiter) in front. See docs/ARCHITECTURE.md.
"""
from __future__ import annotations

import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, limit, window_seconds, clock=time.monotonic, max_keys=20000):
        self.limit = int(limit)
        self.window = float(window_seconds)
        self._clock = clock
        self._max_keys = max_keys
        self._hits = {}
        self._lock = threading.Lock()

    def check(self, key):
        """Record a hit. Returns ``(allowed, retry_after_seconds)``."""
        now = self._clock()
        with self._lock:
            if len(self._hits) > self._max_keys:
                self._prune(now)
            hits = self._hits.setdefault(key, deque())
            cutoff = now - self.window
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= self.limit:
                return False, max(1, int(hits[0] + self.window - now) + 1)
            hits.append(now)
            return True, 0

    def _prune(self, now):
        cutoff = now - self.window
        for key in [k for k, h in self._hits.items() if not h or h[-1] <= cutoff]:
            self._hits.pop(key, None)


def client_ip(headers, fallback="unknown"):
    """Client IP behind a proxy: first X-Forwarded-For hop, else the socket peer.

    X-Forwarded-For is only trustworthy when the deployment platform sets it
    (Render does). Do not rely on this for security decisions elsewhere.
    """
    forwarded = (headers.get("x-forwarded-for") or "").split(",")[0].strip()
    return forwarded or fallback


class RouteLimits:
    """Different budgets per path prefix; the first matching prefix wins."""

    def __init__(self, rules, default, clock=time.monotonic):
        self._rules = [(prefix, RateLimiter(limit, window, clock)) for prefix, limit, window in rules]
        self._default = RateLimiter(default[0], default[1], clock)

    def check(self, path, ip):
        for prefix, limiter in self._rules:
            if path.startswith(prefix):
                return limiter.check(prefix + "|" + ip)
        return self._default.check("*|" + ip)
