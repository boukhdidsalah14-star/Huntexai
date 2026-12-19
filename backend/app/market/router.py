"""FastAPI routes for the market-data layer.

``require_access`` is an optional dependency (injected by ``app.main``) that
enforces trial/paid entitlement on the backend; the router itself knows nothing
about users, which avoids a circular import.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.market import sections as section_logic

CHAIN_PATTERN = r"^(all|[a-z0-9_-]{1,40})$"


def create_router(service, require_access=None):
    dependencies = [Depends(require_access)] if require_access else []
    router = APIRouter(prefix="/market", tags=["market"], dependencies=dependencies)

    @router.get("/status")
    def market_status():
        """Provider configuration and health, so the UI can say exactly what is (not) connected."""
        return {"ok": True, **service.status()}

    @router.get("/sections/{name}")
    def market_section(
        name: str,
        chain: str = Query("all", pattern=CHAIN_PATTERN),
        limit: int = Query(50, ge=1, le=100),
        q: str = Query("", max_length=80),
        min_liquidity: float | None = Query(None, ge=0),
        min_volume24h: float | None = Query(None, ge=0),
        max_age_hours: int = Query(24, ge=1, le=168),
        max_mcap: float | None = Query(None, ge=0),
        sort: str = Query("liquidity", pattern="^(" + "|".join(section_logic.SORT_KEYS) + ")$"),
    ):
        if name not in section_logic.SECTIONS:
            raise HTTPException(404, "Unknown section. Use one of: " + ", ".join(section_logic.SECTIONS))
        params = {"chain": chain, "limit": limit}
        if name in ("gainers", "losers"):
            if min_liquidity is not None:
                params["min_liquidity"] = min_liquidity
            if min_volume24h is not None:
                params["min_volume24h"] = min_volume24h
        elif name == "new":
            params["max_age_hours"] = max_age_hours
            if min_liquidity is not None:
                params["min_liquidity"] = min_liquidity
        elif name == "trending":
            if min_liquidity is not None:
                params["min_liquidity"] = min_liquidity
        else:
            params.update(q=q, sort=sort, max_mcap=max_mcap)
            if min_liquidity is not None:
                params["min_liquidity"] = min_liquidity
            if min_volume24h is not None:
                params["min_volume24h"] = min_volume24h
        return service.section(name, **params)

    @router.get("/search")
    def market_search(
        q: str = Query(..., min_length=2, max_length=80),
        chain: str = Query("all", pattern=CHAIN_PATTERN),
        limit: int = Query(40, ge=1, le=100),
    ):
        return service.search(q, chain=chain, limit=limit)

    return router
