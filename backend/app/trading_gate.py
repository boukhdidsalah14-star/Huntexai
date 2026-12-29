"""Wallet trading is postponed. Its code stays in the repository but is closed unless TRADING_ENABLED=true."""
import os

from starlette.responses import JSONResponse

CLOSED = ("/me/trading/order", "/me/trading/execute", "/me/trading/confirm", "/me/trading/evm",
          "/evm-sign", "/paper", "/me/auto-trading")


def trading_enabled():
    return os.getenv("TRADING_ENABLED", "").strip().lower() == "true"


class TradingGate:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and not trading_enabled() and scope["path"].startswith(CLOSED):
            response = JSONResponse({"detail": "Trading is not part of this release."}, status_code=403)
            return await response(scope, receive, send)
        return await self.app(scope, receive, send)
