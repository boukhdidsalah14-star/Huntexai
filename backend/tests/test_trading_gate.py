import asyncio
import os
import unittest
from unittest import mock

from app.trading_gate import TradingGate
from app.main import app


class TradingGateTests(unittest.TestCase):
    def status(self, path):
        seen = []

        async def inner(scope, receive, send):
            seen.append(200)

        async def send(message):
            if message["type"] == "http.response.start":
                seen.append(message["status"])

        asyncio.run(TradingGate(inner)({"type": "http", "path": path, "headers": []}, None, send))
        return seen[0]

    def test_trading_routes_are_closed_by_default(self):
        self.assertIn(TradingGate, [item.cls for item in app.user_middleware])
        with mock.patch.dict(os.environ, {"TRADING_ENABLED": ""}):
            for path in ("/me/trading/order", "/me/trading/execute", "/me/trading/evm/order", "/paper/open",
                         "/evm-sign/submit", "/me/auto-trading/activate"):
                self.assertEqual(self.status(path), 403, path)
            self.assertEqual(self.status("/health"), 200)
