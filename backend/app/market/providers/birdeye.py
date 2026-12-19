"""Birdeye provider (requires ``BIRDEYE_API_KEY``).

NOTE: written against Birdeye's public API documentation and not yet verified
against a live key. Parsing is defensive, so unknown fields stay ``None``.
Which endpoints are available depends on the Birdeye subscription tier; a feed
that the tier does not allow is reported in ``errors`` instead of being faked.
"""
from __future__ import annotations

import os

from app.market.normalize import normalize_birdeye_token
from app.market.providers.base import MarketProvider, ProviderError, default_fetch

BASE = "https://public-api.birdeye.so"
FEEDS = {
    "trending": "/defi/token_trending?sort_by=rank&sort_type=asc&offset=0&limit=20",
    "new_listing": "/defi/v2/tokens/new_listing?limit=20&meme_platform_enabled=true",
}


class BirdeyeProvider(MarketProvider):
    name = "birdeye"

    def __init__(self, api_key=None, fetch=None, chain="solana"):
        self.api_key = api_key if api_key is not None else os.getenv("BIRDEYE_API_KEY", "")
        self.chain = chain
        self._fetch = fetch or default_fetch({"X-API-KEY": self.api_key, "x-chain": chain})

    def configured(self):
        return bool(self.api_key)

    @staticmethod
    def _rows(payload):
        data = payload.get("data") if isinstance(payload, dict) else None
        if isinstance(data, dict):
            data = data.get("tokens") or data.get("items")
        return data if isinstance(data, list) else []

    def universe(self):
        if not self.configured():
            raise ProviderError("BIRDEYE_API_KEY is not set")
        tokens, errors = [], {}
        for name, path in FEEDS.items():
            try:
                rows = self._rows(self._fetch(BASE + path))
            except Exception as exc:
                errors[name] = str(exc)[:160]
                continue
            tokens.extend(t for t in (normalize_birdeye_token(r, self.chain, self.name) for r in rows) if t)
        if not tokens:
            raise ProviderError("Birdeye returned no usable tokens (" + ("; ".join(sorted(errors)) or "empty feeds") + ")")
        return tokens, errors
