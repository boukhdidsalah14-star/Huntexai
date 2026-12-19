"""Aggregates providers, caches snapshots and labels data freshness honestly."""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from app.market import sections as section_logic
from app.market.cache import SnapshotCache
from app.market.normalize import dedupe, with_age
from app.market.status import LIVE, UNAVAILABLE, classify


def _iso(epoch):
    return None if epoch is None else datetime.fromtimestamp(epoch, timezone.utc).isoformat()


class MarketService:
    def __init__(self, providers, *, clock=time.time, ttl=30, search_ttl=20, cache=None):
        self.providers = list(providers)
        self.clock = clock
        self.ttl = ttl
        self.search_ttl = search_ttl
        self.cache = cache or SnapshotCache(clock)
        self._refresh_lock = threading.Lock()
        self.health = {
            p.name: {"configured": p.configured(), "lastOkAt": None, "lastErrorAt": None, "lastError": None}
            for p in self.providers
        }

    # ---- provider bookkeeping -------------------------------------------------
    def _ok(self, name):
        self.health[name].update(lastOkAt=_iso(self.clock()))

    def _fail(self, name, message):
        self.health[name].update(lastErrorAt=_iso(self.clock()), lastError=str(message)[:200])

    # ---- universe -------------------------------------------------------------
    def _fetch_universe(self):
        active = [p for p in self.providers if p.configured()]
        errors, tokens, sources = {}, [], []
        for p in self.providers:
            if not p.configured():
                errors[p.name] = "not configured"
        if not active:
            return None, errors
        with ThreadPoolExecutor(max_workers=len(active)) as pool:
            futures = [(p, pool.submit(p.universe)) for p in active]
            for p, future in futures:
                try:
                    found, provider_errors = future.result()
                except Exception as exc:
                    errors[p.name] = str(exc)[:200]
                    self._fail(p.name, exc)
                    continue
                tokens.extend(found)
                sources.append(p.name)
                self._ok(p.name)
                for feed, message in (provider_errors or {}).items():
                    errors[p.name + ":" + feed] = message
        if not tokens:
            return None, errors
        snapshot = {"tokens": dedupe(tokens), "sources": sources}
        self.cache.set("universe", snapshot)
        return snapshot, errors

    def _universe(self):
        """Return ``(snapshot, fetched_at, errors)``; snapshot is None when nothing is available."""
        entry = self.cache.get("universe")
        if entry and self.clock() - entry[1] <= self.ttl:
            return entry[0], entry[1], {}
        with self._refresh_lock:  # single-flight refresh: concurrent callers wait, then reuse it
            entry = self.cache.get("universe")
            if entry and self.clock() - entry[1] <= self.ttl:
                return entry[0], entry[1], {}
            snapshot, errors = self._fetch_universe()
            if snapshot is not None:
                return snapshot, self.cache.get("universe")[1], errors
            if entry:
                return entry[0], entry[1], errors
            return None, None, errors

    # ---- response envelope ------------------------------------------------------
    def _envelope(self, name, items, fetched_at, sources, errors, extra=None):
        age = None if fetched_at is None else max(0.0, self.clock() - fetched_at)
        status = classify(age)
        if status == UNAVAILABLE:
            items = []
        stamp = _iso(fetched_at)
        items = [dict(t, lastUpdated=stamp) for t in items]
        notice = None
        if status == UNAVAILABLE:
            notice = "No market data provider is reachable right now. No data is shown rather than guessing."
        elif errors and status != LIVE:
            notice = "Provider refresh failed; showing the last verified data from %d seconds ago." % int(age)
        body = {
            "ok": status != UNAVAILABLE,
            "status": status,
            "section": name,
            "count": len(items),
            "items": items,
            "sources": sources or [],
            "fetchedAt": stamp,
            "ageSeconds": None if age is None else int(age),
            "providerErrors": errors or {},
            "notice": notice,
        }
        body.update(extra or {})
        return body

    # ---- public API ---------------------------------------------------------------
    def section(self, name, **params):
        if name not in section_logic.SECTIONS:
            raise ValueError("unknown section: " + str(name))
        snapshot, fetched_at, errors = self._universe()
        if snapshot is None:
            return self._envelope(name, [], None, [], errors, {"rankBasis": section_logic.RANK_BASIS[name]})
        now_ms = int(self.clock() * 1000)
        rows = section_logic.build_section(name, snapshot["tokens"], now_ms=now_ms, **params)
        return self._envelope(name, rows, fetched_at, snapshot["sources"], errors, {"rankBasis": section_logic.RANK_BASIS[name]})

    def search(self, query, *, chain="all", limit=40):
        query = (query or "").strip()
        key = "search:" + query.lower()
        entry = self.cache.get(key)
        errors = {}
        if not (entry and self.clock() - entry[1] <= self.search_ttl):
            tokens, sources = [], []
            for p in self.providers:
                if not (p.supports_search and p.configured()):
                    continue
                try:
                    tokens.extend(p.search(query))
                    sources.append(p.name)
                    self._ok(p.name)
                except Exception as exc:
                    errors[p.name] = str(exc)[:200]
                    self._fail(p.name, exc)
            if sources:
                self.cache.set(key, {"tokens": dedupe(tokens), "sources": sources})
                entry = self.cache.get(key)
        if not entry:
            return self._envelope("search", [], None, [], errors, {"query": query})
        snapshot, fetched_at = entry
        pool = [t for t in snapshot["tokens"] if chain in ("all", "", None) or t.get("chainId") == chain]
        pool.sort(key=lambda t: t.get("liquidityUsd") or 0, reverse=True)
        now_ms = int(self.clock() * 1000)
        rows = [with_age(t, now_ms) for t in pool[:limit]]
        return self._envelope("search", rows, fetched_at, snapshot["sources"], errors, {"query": query})

    def status(self):
        entry = self.cache.get("universe")
        age = None if entry is None else int(max(0.0, self.clock() - entry[1]))
        return {
            "providers": [dict(self.health[p.name], name=p.name, supportsSearch=p.supports_search) for p in self.providers],
            "universe": {"cachedTokens": len(entry[0]["tokens"]) if entry else 0, "ageSeconds": age, "status": classify(age)},
        }
