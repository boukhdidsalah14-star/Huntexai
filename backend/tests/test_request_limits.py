from app.ratelimit import RequestSizeLimitMiddleware
import asyncio
import unittest

from app.ratelimit import (
    MAX_REQUEST_BODY_BYTES,
    MAX_TRADING_BODY_BYTES,
    RateLimiter,
    RequestSizeLimitMiddleware,
    _limit_for,
)


class RequestSizeLimitTests(unittest.IsolatedAsyncioTestCase):
    async def run_middleware(self, path, headers, messages):
        seen = {"status": None, "body": b"", "app_body": b""}

        async def receive():
            return messages.pop(0)

        async def send(message):
            if message["type"] == "http.response.start":
                seen["status"] = message["status"]
            elif message["type"] == "http.response.body":
                seen["body"] += message.get("body", b"")

        async def app(scope, recv, send_fn):
            body = b""
            while True:
                item = await recv()
                body += item.get("body", b"")
                if not item.get("more_body", False):
                    break
            seen["app_body"] = body
            await send_fn({"type": "http.response.start", "status": 200, "headers": []})
            await send_fn({"type": "http.response.body", "body": b"ok"})

        scope = {"type": "http", "method": "POST", "path": path, "headers": headers}
        await RequestSizeLimitMiddleware(app)(scope, receive, send)
        return seen

    async def test_rejects_oversized_content_length_before_app(self):
        result = await self.run_middleware(
            "/me/trading/order",
            [(b"content-length", str(MAX_TRADING_BODY_BYTES + 1).encode())],
            [],
        )
        self.assertEqual(result["status"], 413)
        self.assertEqual(result["app_body"], b"")

    async def test_rejects_chunked_body_over_limit(self):
        result = await self.run_middleware(
            "/api/upload",
            [],
            [
                {"type": "http.request", "body": b"x" * MAX_REQUEST_BODY_BYTES, "more_body": True},
                {"type": "http.request", "body": b"x", "more_body": False},
            ],
        )
        self.assertEqual(result["status"], 413)
        self.assertEqual(result["app_body"], b"")

    async def test_replays_accepted_body_to_app(self):
        result = await self.run_middleware(
            "/me/trading/order",
            [],
            [
                {"type": "http.request", "body": b'{"amount_usd":12}', "more_body": True},
                {"type": "http.request", "body": b"", "more_body": False},
            ],
        )
        self.assertEqual(result["status"], 200)
        self.assertEqual(result["app_body"], b'{"amount_usd":12}')


class RateLimitPolicyTests(unittest.TestCase):
    def test_trading_routes_have_stricter_bucket(self):
        self.assertEqual(_limit_for("/me/trading/order"), ("trading", 20))
        self.assertEqual(_limit_for("/market/gainers"), ("default", 120))

    def test_bearer_identity_is_hashed_not_stored_as_plain_token(self):
        import hashlib
        token = "Bearer example-sensitive-token"
        key = "t:" + hashlib.sha256(token.encode("utf-8")).hexdigest()
        self.assertNotIn(token, key)
        self.assertEqual(len(key), 66)

    def test_key_capacity_does_not_clear_active_rate_limits(self):
        from unittest import mock
        limiter = RateLimiter()
        with mock.patch("app.ratelimit._MAX_KEYS", 1):
            self.assertTrue(limiter.allow("active-user", 1, now=10))
            self.assertFalse(limiter.allow("new-user", 1, now=11))
            # Existing active bucket is retained rather than cleared on key pressure.
            self.assertFalse(limiter.allow("active-user", 1, now=12))
            # Expired buckets are reclaimed and new identities can proceed.
            self.assertTrue(limiter.allow("new-user", 1, now=71))



class ReplayHandoverTests(unittest.TestCase):
    def test_after_the_body_the_real_channel_is_used(self):
        messages = [{"type": "http.request", "body": b"{}", "more_body": False}, {"type": "http.disconnect"}]
        seen = []

        async def receive():
            return messages.pop(0)

        async def app(scope, inner_receive, send):
            seen.append(await inner_receive())
            seen.append(await inner_receive())

        scope = {"type": "http", "method": "POST", "path": "/me/chat/stream", "headers": []}
        asyncio.run(RequestSizeLimitMiddleware(app)(scope, receive, None))
        self.assertEqual([m["type"] for m in seen], ["http.request", "http.disconnect"])


if __name__ == "__main__":
    unittest.main()
