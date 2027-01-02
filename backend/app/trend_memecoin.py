"""Dedicated Trend-to-Memecoin discovery crawler.

Uses only keyless public Google News RSS, Wikipedia search and Hacker News Algolia.
This is a research/discovery aid: it never claims complete social coverage or predicts demand.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
import json
import re
import threading
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/intelligence", tags=["trend-to-memecoin"])
CACHE_TTL_SECONDS = 600
_cache = {}
_cache_lock = threading.Lock()


def _clean(value, limit=420):
    return unescape(re.sub(r"<[^>]+>", " ", str(value or ""))).replace("\\n", " ").strip()[:limit]


def _safe_url(value):
    value = str(value or "").strip()
    return value if value.startswith("https://") else ""


def _read_url(url, accept="application/json"):
    request = Request(url, headers={"User-Agent": "HUNTX-AI-TrendCrawler/1.0", "Accept": accept})
    with urlopen(request, timeout=9) as response:
        raw = response.read(1_000_001)
    if len(raw) > 1_000_000:
        raise ValueError("Provider response exceeded the 1 MB safety limit")
    return raw


def _parse_google_news(xml_bytes):
    root = ET.fromstring(xml_bytes)
    rows = []
    for item in root.findall(".//item")[:20]:
        title = _clean(item.findtext("title"), 240)
        link = _safe_url(item.findtext("link"))
        description = _clean(item.findtext("description"), 420)
        published = item.findtext("pubDate")
        try:
            published_at = parsedate_to_datetime(published).astimezone(timezone.utc).isoformat() if published else None
        except (TypeError, ValueError, OverflowError):
            published_at = None
        if title and link:
            rows.append({"title": title, "url": link, "summary": description, "source": "Google News RSS",
                         "publishedAt": published_at, "kind": "NEWS"})
    return rows


def _fetch_news(query):
    url = "https://news.google.com/rss/search?" + urlencode({"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"})
    return _parse_google_news(_read_url(url, "application/rss+xml, application/xml, text/xml"))


def _fetch_wikipedia(query):
    url = "https://en.wikipedia.org/w/api.php?" + urlencode({
        "action": "query", "list": "search", "format": "json", "srsearch": query, "srlimit": 6
    })
    data = json.loads(_read_url(url).decode("utf-8"))
    rows = []
    for item in (data.get("query") or {}).get("search") or []:
        title = _clean(item.get("title"), 180)
        if title:
            rows.append({"title": title, "url": "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_")),
                         "summary": _clean(item.get("snippet"), 500), "source": "Wikipedia",
                         "publishedAt": None, "kind": "BACKGROUND"})
    return rows


def _fetch_hackernews(query):
    url = "https://hn.algolia.com/api/v1/search?" + urlencode({"query": query, "tags": "story", "hitsPerPage": 12})
    data = json.loads(_read_url(url).decode("utf-8"))
    rows = []
    for item in data.get("hits") or []:
        title = _clean(item.get("title"), 240)
        link = _safe_url(item.get("url")) or ("https://news.ycombinator.com/item?id=" + str(item.get("objectID") or ""))
        if title and link:
            rows.append({"title": title, "url": link,
                         "summary": f"{int(item.get('points') or 0)} points on Hacker News",
                         "source": "Hacker News", "publishedAt": item.get("created_at"), "kind": "DISCUSSION"})
    return rows


def _parse_bluesky(payload):
    rows = []
    for item in payload.get("posts") or []:
        record = item.get("record") or {}
        author = item.get("author") or {}
        handle = _clean(author.get("handle"), 120)
        uri = str(item.get("uri") or "")
        rkey = uri.rsplit("/", 1)[-1] if "/" in uri else ""
        post_text = _clean(record.get("text"), 420)
        if not handle or not rkey or not post_text:
            continue
        likes = int(item.get("likeCount") or 0)
        reposts = int(item.get("repostCount") or 0)
        replies = int(item.get("replyCount") or 0)
        rows.append({
            "title": post_text[:220],
            "url": "https://bsky.app/profile/" + quote(handle, safe="") + "/post/" + quote(rkey, safe=""),
            "summary": f"@{handle} · {likes} likes · {reposts} reposts · {replies} replies",
            "source": "Bluesky",
            "publishedAt": item.get("indexedAt") or record.get("createdAt"),
            "kind": "SOCIAL",
        })
    return rows


def _fetch_bluesky(query):
    params = urlencode({"q": query, "limit": 20, "sort": "latest"})
    # Bluesky's public AppView has intermittently returned edge-policy 403s
    # for searchPosts on the cached hostname. Try the canonical AppView first,
    # then the case-variant public route documented as a temporary workaround.
    urls = (
        "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?" + params,
        "https://public.api.bsky.app/xrpc/app.bsky.feed.SEARCHPOSTS?" + params,
        "https://api.bsky.app/xrpc/app.bsky.feed.searchposts?" + params,
    )
    errors = []
    for url in urls:
        try:
            data = json.loads(_read_url(url).decode("utf-8"))
            return _parse_bluesky(data)
        except HTTPError as exc:
            errors.append("HTTP " + str(exc.code))
            if exc.code not in (403, 429, 500, 502, 503, 504):
                raise
        except Exception as exc:
            errors.append(type(exc).__name__)
    raise RuntimeError("Bluesky public search temporarily unavailable (" + ", ".join(errors) + ").")


def _coin_ideas(query):
    words = [word for word in re.sub(r"[^a-z0-9]+", " ", query.lower()).split() if len(word) > 1][:4]
    if not words:
        return []
    initials = "".join(word[0] for word in words).upper()[:5] or words[0][:4].upper()
    title = " ".join(word.capitalize() for word in words)
    return [
        {"name": title + " Club", "ticker": (initials + "CLUB")[:8], "concept": "Community-led meme identity inspired by the searched subject."},
        {"name": "The " + title + " Effect", "ticker": (initials + "FX")[:8], "concept": "A playful culture and storytelling angle built around the subject's recognisable story."},
        {"name": title + " Internet", "ticker": (initials + "NET")[:8], "concept": "A broader internet-culture brand if independent communities adopt the trend."},
    ]


def _build_report(query, provider_rows, errors):
    all_rows = []
    for rows in provider_rows.values():
        all_rows.extend(rows or [])
    unique = {}
    for row in all_rows:
        if row.get("url"):
            unique.setdefault(row["url"], row)
    results = list(unique.values())
    now = datetime.now(timezone.utc)
    recent_cutoff = now - timedelta(hours=24)
    recent = dated = 0
    for row in results:
        stamp = row.get("publishedAt")
        if not stamp:
            continue
        try:
            parsed = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
            dated += 1
            if parsed >= recent_cutoff:
                recent += 1
        except (TypeError, ValueError):
            continue
    sources = [name for name, rows in provider_rows.items() if rows]
    background = next((row for row in provider_rows.get("Wikipedia", []) if row.get("summary")), None)
    news_count = len(provider_rows.get("Google News RSS", []))
    discussion_count = len(provider_rows.get("Hacker News", []))
    social_count = len(provider_rows.get("Bluesky", []))
    momentum = ("INSUFFICIENT DATA" if not results else "RECENT ACTIVITY DETECTED" if recent >= 3
                else "SOME RECENT ACTIVITY" if recent else "NO RECENT MOMENTUM VERIFIED")
    data_state = "UNAVAILABLE" if not results else "LIVE" if len(sources) >= 2 else "PARTIAL"
    return {
        "ok": bool(results), "query": query, "dataState": data_state,
        "scannedAt": now.isoformat(), "sourceCount": len(sources), "sources": sources,
        "sourceErrors": errors, "resultCount": len(results), "recentDatedResultCount": recent,
        "datedResultCount": dated, "momentum": momentum,
        "background": {"title": background["title"] if background else None,
                       "summary": background["summary"] if background else None,
                       "url": background["url"] if background else None,
                       "source": "Wikipedia" if background else None,
                       "notice": "Background is shown only when a matching public encyclopedia result is returned; verify important facts against primary sources."},
        "storyStatus": "BACKGROUND FOUND" if background else "BACKGROUND NOT VERIFIED",
        "evidence": sorted(results, key=lambda row: row.get("publishedAt") or "", reverse=True)[:30],
        "sourceBreakdown": {"newsArticles": news_count, "communityDiscussions": discussion_count,
                            "backgroundEntries": len(provider_rows.get("Wikipedia", [])), "socialPosts": social_count},
        "coinConcepts": _coin_ideas(query) if (news_count or discussion_count or social_count) else [],
        "coverageNotice": ("Independent crawler using public Google News RSS, Wikipedia, Hacker News and Bluesky public search. "
                           "This is not full social-network coverage. Search-result counts are not unique people, "
                           "market demand, virality, or proof a memecoin will succeed. Coin concepts are creative suggestions, not launch recommendations.")
    }


def search_trend_subject(query, force_refresh=False):
    normalized = " ".join(query.split())[:120]
    key = normalized.casefold()
    now = time.time()
    with _cache_lock:
        cached = _cache.get(key)
        if not force_refresh and cached and now - cached["at"] < CACHE_TTL_SECONDS:
            return {**cached["payload"], "dataState": "CACHED", "cacheHit": True}
    providers = {"Google News RSS": _fetch_news, "Wikipedia": _fetch_wikipedia, "Hacker News": _fetch_hackernews, "Bluesky": _fetch_bluesky}
    rows, errors = {}, {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {name: pool.submit(fn, normalized) for name, fn in providers.items()}
        for name, job in jobs.items():
            try:
                rows[name] = job.result()
            except Exception as exc:
                rows[name] = []
                errors[name] = type(exc).__name__
    payload = _build_report(normalized, rows, errors)
    payload["cacheHit"] = False
    with _cache_lock:
        _cache[key] = {"at": now, "payload": payload}
    return payload


@router.get("/memecoin-search")
def memecoin_trend_search(q: str = Query(..., min_length=2, max_length=120),
                          refresh: bool = Query(False)):
    """Search any subject for evidence, background and creative memecoin concept directions."""
    query = " ".join(q.split())
    if len(query) < 2:
        raise HTTPException(422, "Enter at least two characters.")
    return search_trend_subject(query, force_refresh=refresh)
