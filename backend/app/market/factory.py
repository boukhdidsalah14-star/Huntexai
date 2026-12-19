"""Builds the default MarketService from environment variables.

MARKET_CHAINS        comma list of chains to include (default: solana)
MARKET_TTL_SECONDS   universe cache TTL (default: 30)
BIRDEYE_API_KEY      enables the Birdeye provider when set
"""
from __future__ import annotations

import os

from app.market.providers import BirdeyeProvider, DexScreenerProvider
from app.market.service import MarketService


def build_default_service(env=None):
    env = os.environ if env is None else env
    chains = tuple(c.strip().lower() for c in env.get("MARKET_CHAINS", "solana").split(",") if c.strip()) or ("solana",)
    try:
        ttl = max(5, int(env.get("MARKET_TTL_SECONDS", "30")))
    except ValueError:
        ttl = 30
    providers = [DexScreenerProvider(chains=chains), BirdeyeProvider(api_key=env.get("BIRDEYE_API_KEY", ""))]
    return MarketService(providers, ttl=ttl)
