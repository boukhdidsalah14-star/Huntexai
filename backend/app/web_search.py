"""Web search mode of the spider crawler. Real results only, each with its source link.

Full web coverage needs BRAVE_SEARCH_API_KEY or SEARXNG_URL. Without one, keyless public APIs give limited coverage (news RSS, encyclopedia and tech-news results), and the response says so.
"""
import html
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlencode
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen

from fastapi import APIRouter, Query

router = APIRouter(tags=["web-search"])


def _get(url, headers=None):
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "HUNTX-AI/1.0", **(headers or {})})
    with urlopen(request, timeout=10) as response:
        return json.loads(response.read(2_000_000).decode("utf-8"))


def _clean(text):
    return html.unescape(re.sub(r"<[^>]+>", "", str(text or ""))).strip()[:400]


def _row(title, url, text, source, published_at=None):
    return {"title": _clean(title), "url": str(url or ""), "text": _clean(text), "source": source,
            "type": "WEB", "publishedAt": published_at}


def _published_at(value):
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError):
        return None


def brave(q):
    data = _get("https://api.search.brave.com/res/v1/web/search?" + urlencode({"q": q, "count": 20}),
                {"X-Subscription-Token": os.getenv("BRAVE_SEARCH_API_KEY", "").strip()})
    return [_row(x.get("title"), x.get("url"), x.get("description"), "Brave Search") for x in (data.get("web") or {}).get("results") or []]


def searxng(q):
    data = _get(os.getenv("SEARXNG_URL", "").rstrip("/") + "/search?" + urlencode({"q": q, "format": "json"}))
    return [_row(x.get("title"), x.get("url"), x.get("content"), "SearXNG") for x in data.get("results") or []]


def google_news(q):
    """Keyless public news search via Google News RSS; this is news coverage, not full-web indexing."""
    url = "https://news.google.com/rss/search?" + urlencode({"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"})
    request = Request(url, headers={"Accept": "application/rss+xml, application/xml", "User-Agent": "HUNTX-AI/1.0"})
    with urlopen(request, timeout=10) as response:
        root = ET.fromstring(response.read(1_500_000))
    rows = []
    for item in root.findall(".//item")[:12]:
        source = item.findtext("source") or "Google News RSS"
        row = _row(item.findtext("title"), item.findtext("link"),
                   item.findtext("description"), "Google News RSS · " + _clean(source), _published_at(item.findtext("pubDate")))
        if row["url"].startswith(("https://", "http://")):
            rows.append(row)
    return rows


def wikipedia(q):
    data = _get("https://en.wikipedia.org/w/api.php?" + urlencode({"action": "query", "list": "search", "format": "json", "srsearch": q, "srlimit": 8}))
    return [_row(x.get("title"), "https://en.wikipedia.org/wiki/" + quote(str(x.get("title")).replace(" ", "_")), x.get("snippet"), "Wikipedia")
            for x in (data.get("query") or {}).get("search") or []]


def hackernews(q):
    data = _get("https://hn.algolia.com/api/v1/search?" + urlencode({"query": q, "tags": "story", "hitsPerPage": 10}))
    return [_row(x.get("title"), x.get("url") or "https://news.ycombinator.com/item?id=" + str(x.get("objectID")),
                 f"{x.get('points', 0)} points", "Hacker News", x.get("created_at")) for x in data.get("hits") or []]


def _providers():
    configured = [fn for env, fn in (("BRAVE_SEARCH_API_KEY", brave), ("SEARXNG_URL", searxng)) if os.getenv(env, "").strip()]
    free_sources = [google_news, wikipedia, hackernews]
    # Keep free sources as fallbacks even when a configured search provider is down.
    return (configured + free_sources, "WEB") if configured else (free_sources, "LIMITED_KEYLESS")


@router.get("/crawler/web")
def web_search(q: str = Query(..., min_length=2, max_length=200), limit: int = Query(20, ge=1, le=40)):
    providers, coverage = _providers()
    results, errors, seen = [], {}, set()
    with ThreadPoolExecutor(max_workers=len(providers)) as pool:
        jobs = [(fn.__name__, pool.submit(fn, q.strip())) for fn in providers]
    for name, job in jobs:
        try:
            for row in job.result():
                if row["url"].startswith(("https://", "http://")) and row["url"] not in seen:
                    seen.add(row["url"])
                    results.append(row)
        except Exception as exc:
            errors[name] = type(exc).__name__
    configured_names = {"brave", "searxng"}
    configured_success = any(name in configured_names and name not in errors for name, _ in jobs)
    effective_coverage = "WEB" if coverage == "WEB" and configured_success else "LIMITED_KEYLESS"
    notice = ("Results include a configured web-search provider plus public feeds." if effective_coverage == "WEB" else
              "Limited coverage: Google News RSS, Wikipedia and Hacker News only. Full web search needs a working search provider configured on the server.")
    return {"ok": len(results) > 0, "query": q.strip(), "coverage": effective_coverage, "scannedAt": datetime.now(timezone.utc).isoformat(), "sourceCount": len([name for name, _ in jobs if name not in errors]), "count": len(results[:limit]),
            "results": results[:limit], "sourceErrors": errors, "notice": notice}
