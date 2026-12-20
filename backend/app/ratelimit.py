"""Small in-process sliding-window rate limiter.

Limits are per client IP (or per bearer token for /me routes). State is per
process: on a multi-instance deployment put a shared limiter (e.g. Redis or the
platform edge) in front as well. Limits are configurable with env vars.
"""
import os
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

DEFAULT_LIMIT = int(os.getenv("RATE_LIMIT_PER_MIN", "120"))
TRADING_LIMIT = int(os.getenv("RATE_LIMIT_TRADING_PER_MIN", "20"))
WINDOW_SECONDS = 60
_MAX_KEYS = 20000


class RateLimiter:
    def __init__(self):
        self._hits = defaultdict(deque)

    def allow(self, key: str, limit: int, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        if len(self._hits) > _MAX_KEYS:
            self._hits.clear()
        q = self._hits[key]
        while q and now - q[0] > WINDOW_SECONDS:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


limiter = RateLimiter()


def _limit_for(path: str) -> tuple[str, int]:
    if path.startswith("/me/trading"):
        return "trading", TRADING_LIMIT
    return "default", DEFAULT_LIMIT


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path == "/health" or request.method == "OPTIONS":
            return await call_next(request)
        bucket, limit = _limit_for(request.url.path)
        auth = request.headers.get("authorization", "")
        ident = "t:" + auth[-24:] if auth else "ip:" + (request.client.host if request.client else "unknown")
        if not limiter.allow(f"{bucket}:{ident}", limit):
            return JSONResponse({"detail": "Too many requests. Slow down and try again shortly."}, status_code=429, headers={"Retry-After": "30"})
        return await call_next(request)
