"""Public RSS trend intelligence for HUNTX.

This service detects recurring crypto/meme narratives in a small, explicit
set of public RSS feeds. It is not social-network coverage or proof of virality.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import re
import time
import xml.etree.ElementTree as ET

from fastapi import APIRouter, Query

router = APIRouter(prefix="/intelligence", tags=["trend-intelligence"])
TIMEOUT_SECONDS = 8
CACHE_TTL_SECONDS = 600
MAX_FEED_BYTES = 1_500_000
FEEDS = (
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
    ("Cointelegraph", "https://cointelegraph.com/rss"),
    ("Decrypt", "https://decrypt.co/feed"),
)
STOP_WORDS = {
    "about", "after", "again", "also", "among", "because", "before", "being",
    "between", "could", "cryptocurrency", "crypto", "digital", "during", "from",
    "have", "into", "market", "more", "most", "other", "over", "said", "says",
    "should", "than", "that", "their", "there", "these", "they", "this", "those",
    "through", "token", "tokens", "under", "using", "what", "when", "where",
    "which", "while", "with", "would", "your", "will", "price", "bitcoin",
    "ethereum", "solana", "latest", "news", "update", "updates",
}
_cache = {"at": 0.0, "payload": None}
_cache_lock = Lock()


def _clean_text(value: str | None) -> str:
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", value).strip()


def _parse_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError):
        return None


def _fetch_feed(source: str, url: str) -> list[dict]:
    request = Request(url, headers={
        "User-Agent": "HUNTX-AI/1.0 (public RSS trend research)",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
    })
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        body = response.read(MAX_FEED_BYTES + 1)
    if len(body) > MAX_FEED_BYTES:
        raise ValueError("RSS feed exceeded the configured size limit")
    root = ET.fromstring(body)
    rows = []
    for item in root.findall(".//item")[:50]:
        title = _clean_text(item.findtext("title"))
        description = _clean_text(item.findtext("description"))
        link = (item.findtext("link") or "").strip()
        if not title or not link.startswith(("https://", "http://")):
            continue
        rows.append({
            "title": title[:240],
            "description": description[:600],
            "url": link[:1000],
            "publishedAt": _parse_date(item.findtext("pubDate")),
            "source": source,
        })
    # Atom feeds expose namespaced entry nodes.
    if not rows:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for item in root.findall(".//atom:entry", ns)[:50]:
            title = _clean_text(item.findtext("atom:title", default="", namespaces=ns))
            summary = _clean_text(item.findtext("atom:summary", default="", namespaces=ns))
            link_node = item.find("atom:link", ns)
            link = link_node.attrib.get("href", "") if link_node is not None else ""
            if title and link.startswith(("https://", "http://")):
                rows.append({
                    "title": title[:240], "description": summary[:600],
                    "url": link[:1000],
                    "publishedAt": _parse_date(item.findtext("atom:updated", namespaces=ns)),
                    "source": source,
                })
    return rows


def _keywords(article: dict) -> list[str]:
    text = (article.get("title", "") + " " + article.get("description", "")).lower()
    words = re.findall(r"[a-z][a-z0-9-]{2,24}", text)
    return [word for word in words if word not in STOP_WORDS and not word.isdigit()]


def _build_payload(feed_rows: dict[str, list[dict]], errors: dict[str, str]) -> dict:
    articles = []
    for rows in feed_rows.values():
        articles.extend(rows)
    deduped = {}
    for article in articles:
        deduped.setdefault(article["url"], article)
    articles = list(deduped.values())

    mentions = Counter()
    evidence = defaultdict(list)
    sources = defaultdict(set)
    for article in articles:
        for keyword in set(_keywords(article)):
            mentions[keyword] += 1
            sources[keyword].add(article["source"])
            if len(evidence[keyword]) < 5:
                evidence[keyword].append({
                    "title": article["title"],
                    "url": article["url"],
                    "source": article["source"],
                    "publishedAt": article.get("publishedAt"),
                })

    trends = []
    for keyword, count in mentions.items():
        # A candidate narrative needs multiple independent article records.
        if count < 2:
            continue
        trends.append({
            "name": keyword,
            "mentionCount": count,
            "sourceCount": len(sources[keyword]),
            "confidence": "medium" if len(sources[keyword]) >= 2 and count >= 3 else "low",
            "evidence": evidence[keyword],
            "firstObservedAt": min(
                (a.get("publishedAt") for a in articles
                 if keyword in _keywords(a) and a.get("publishedAt")),
                default=None,
            ),
            "observedAt": datetime.now(timezone.utc).isoformat(),
            "classification": "emerging_public_discussion",
        })
    trends.sort(key=lambda item: (item["sourceCount"], item["mentionCount"]), reverse=True)
    now = datetime.now(timezone.utc).isoformat()
    successful_sources = [name for name, rows in feed_rows.items() if rows]
    return {
        "ok": bool(articles),
        "dataState": "LIVE" if articles else "UNAVAILABLE",
        "mode": "public_rss_narrative_scan",
        "scannedAt": now,
        "sourceCount": len(successful_sources),
        "sources": successful_sources,
        "sourceErrors": errors,
        "articleCount": len(articles),
        "trendCount": len(trends),
        "trends": trends[:50],
        "articles": sorted(
            articles,
            key=lambda item: item.get("publishedAt") or "",
            reverse=True,
        )[:60],
        "coverageNotice": (
            "This is a limited public RSS narrative scan, not full internet or social-network "
            "coverage. Mention counts are article counts from the configured feeds, not proof "
            "of virality, token demand, or investment quality."
        ),
    }


def scan_public_trends(force_refresh: bool = False) -> dict:
    now = time.time()
    with _cache_lock:
        cached = _cache.get("payload")
        if not force_refresh and cached and now - _cache["at"] < CACHE_TTL_SECONDS:
            return {**cached, "dataState": "CACHED", "cacheHit": True}
    rows, errors = {}, {}
    for source, url in FEEDS:
        try:
            rows[source] = _fetch_feed(source, url)
        except Exception as exc:
            errors[source] = (type(exc).__name__ + ": " + str(exc))[:180]
    payload = _build_payload(rows, errors)
    payload["cacheHit"] = False
    with _cache_lock:
        _cache.update({"at": now, "payload": payload})
    return payload


@router.get("/trends")
def public_trends(
    limit: int = Query(20, ge=1, le=50),
    refresh: bool = Query(False),
):
    """Return public RSS-derived narrative candidates with linked evidence."""
    result = scan_public_trends(force_refresh=refresh)
    return {**result, "trends": result["trends"][:limit]}
