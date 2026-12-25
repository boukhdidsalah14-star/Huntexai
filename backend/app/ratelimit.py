"""Small in-process sliding-window rate limiter and bounded request-body middleware.

Limits are per client IP (or a hash of the bearer token for /me routes).
State is per process: multi-instance deployments need a shared edge/Redis
limiter as well. Limits are configurable with environment variables.
"""
import hashlib
import json
import os
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

DEFAULT_LIMIT = int(os.getenv("RATE_LIMIT_PER_MIN", "120"))
TRADING_LIMIT = int(os.getenv("RATE_LIMIT_TRADING_PER_MIN", "20"))
MAX_REQUEST_BODY_BYTES = int(os.getenv("MAX_REQUEST_BODY_BYTES", str(1024 * 1024)))
MAX_TRADING_BODY_BYTES = int(os.getenv("MAX_TRADING_BODY_BYTES", str(64 * 1024)))
WINDOW_SECONDS = 60
_MAX_KEYS = 20000
# Behind a reverse proxy the socket peer is the proxy, so every user would share one IP bucket.
# Set this to the number of proxies that append to X-Forwarded-For. 0 ignores the header,
# which a client can otherwise forge.
TRUSTED_PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS", "0"))


def client_ip(peer: str, forwarded_for: str, hops: int) -> str:
    """Take the entry written by the outermost trusted proxy, counting from the right."""
    if hops > 0:
        entries = [part.strip() for part in forwarded_for.split(",") if part.strip()]
        if len(entries) >= hops:
            return entries[-hops]
    return peer


class RateLimiter:
    def __init__(self):
        self._hits = defaultdict(deque)

    def allow(self, key: str, limit: int, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        q = self._hits.get(key)
        if q is None:
            if len(self._hits) >= _MAX_KEYS:
                expired = [
                    existing for existing, hits in self._hits.items()
                    if not hits or now - hits[-1] > WINDOW_SECONDS
                ]
                for existing in expired:
                    self._hits.pop(existing, None)
            if len(self._hits) >= _MAX_KEYS:
                return False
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


class RequestSizeLimitMiddleware:
    """Bound request bodies before FastAPI/JSON parsing, including chunked bodies."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") in {"GET", "HEAD", "OPTIONS"}:
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        limit = MAX_TRADING_BODY_BYTES if path.startswith("/me/trading") else MAX_REQUEST_BODY_BYTES
        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        raw_length = headers.get(b"content-length")
        if raw_length:
            try:
                if int(raw_length) > limit:
                    await self._reject(send)
                    return
            except ValueError:
                await self._reject(send)
                return

        chunks = []
        total = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            chunk = message.get("body", b"")
            total += len(chunk)
            if total > limit:
                await self._reject(send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break

        index = 0

        async def replay_receive():
            nonlocal index
            if index < len(chunks):
                chunk = chunks[index]
                index += 1
                return {"type": "http.request", "body": chunk, "more_body": index < len(chunks)}
            # Body replayed: hand over to the real channel. Returning an empty body forever would make
            # streaming responses, which wait here for a disconnect, spin and freeze the server.
            return await receive()

        await self.app(scope, replay_receive, send)

    async def _reject(self, send):
        body = json.dumps({"detail": "Request body is too large."}).encode()
        await send({
            "type": "http.response.start",
            "status": 413,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
        })
        await send({"type": "http.response.body", "body": body})


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path == "/health" or request.method == "OPTIONS":
            return await call_next(request)
        bucket, limit = _limit_for(request.url.path)
        address = client_ip(
            request.client.host if request.client else "unknown",
            ",".join(request.headers.getlist("x-forwarded-for")),
            TRUSTED_PROXY_HOPS,
        )
        # Always enforce an IP bucket so rotating Authorization headers cannot bypass it.
        if not limiter.allow(f"{bucket}:ip:{address}", limit):
            return JSONResponse(
                {"detail": "Too many requests. Slow down and try again shortly."},
                status_code=429,
                headers={"Retry-After": "30"},
            )
        auth = request.headers.get("authorization", "")
        if request.url.path.startswith("/me/") and auth:
            token_key = hashlib.sha256(auth.encode("utf-8")).hexdigest()
            if not limiter.allow(f"{bucket}:token:{token_key}", limit):
                return JSONResponse(
                    {"detail": "Too many requests. Slow down and try again shortly."},
                    status_code=429,
                    headers={"Retry-After": "30"},
                )
        return await call_next(request)
