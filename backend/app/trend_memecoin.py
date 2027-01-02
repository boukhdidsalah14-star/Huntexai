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


def _fetch_gdelt_global():
    """Keyless global news discovery through GDELT's public DOC API."""
    query = '(viral OR trending OR meme OR animal OR product OR brand OR celebrity OR gaming OR technology OR internet OR war OR conflict OR election OR politics OR sports OR music OR film OR launch OR crisis)'
    url = "https://api.gdeltproject.org/api/v2/doc/doc?" + urlencode({
        "query": query, "mode": "ArtList", "format": "json", "maxrecords": 75,
        "sort": "HybridRel", "timespan": "24h",
    })
    payload = json.loads(_read_url(url).decode("utf-8"))
    rows = []
    for item in payload.get("articles") or []:
        title = _clean(item.get("title"), 240)
        link = _safe_url(item.get("url"))
        if not title or not link:
            continue
        stamp = str(item.get("seendate") or "")
        published = None
        if len(stamp) >= 14:
            try:
                published = datetime.strptime(stamp[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc).isoformat()
            except ValueError:
                pass
        rows.append({
            "title": title, "url": link, "summary": _clean(item.get("domain"), 180),
            "source": "GDELT Global News", "publishedAt": published, "kind": "NEWS",
        })
    return rows


def _fetch_wikipedia_top():
    """Retrieve yesterday's globally viewed Wikipedia pages as a discovery signal."""
    day = datetime.now(timezone.utc) - timedelta(days=1)
    url = "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/" + day.strftime("%Y/%m/%d")
    payload = json.loads(_read_url(url, "application/json").decode("utf-8"))
    rows = []
    for item in ((payload.get("items") or [{}])[0].get("articles") or [])[:50]:
        title = _clean(item.get("article"), 180)
        if not title or title in ("Main_Page", "Special:Search") or title.startswith(("Special:", "Wikipedia:")):
            continue
        views = int(item.get("views") or 0)
        display = title.replace("_", " ")
        rows.append({
            "title": display, "url": "https://en.wikipedia.org/wiki/" + quote(title, safe=""),
            "summary": f"{views:,} Wikipedia page views yesterday", "source": "Wikipedia Pageviews",
            "publishedAt": day.isoformat(), "kind": "ATTENTION_PROXY", "views": views,
        })
    return rows


def _fetch_hn_global():
    """Retrieve public Hacker News front-page stories without credentials."""
    payload = json.loads(_read_url("https://hacker-news.firebaseio.com/v0/topstories.json").decode("utf-8"))
    ids = [int(value) for value in payload[:35] if str(value).isdigit()]
    def fetch_item(item_id):
        try:
            return json.loads(_read_url(f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json").decode("utf-8"))
        except Exception:
            return None
    with ThreadPoolExecutor(max_workers=10) as pool:
        items = list(pool.map(fetch_item, ids))
    rows = []
    for item in items:
        if not item:
            continue
        title = _clean(item.get("title"), 240)
        if not title:
            continue
        item_id = int(item.get("id") or 0)
        rows.append({
            "title": title, "url": _safe_url(item.get("url")) or f"https://news.ycombinator.com/item?id={item_id}",
            "summary": f"{int(item.get('score') or 0)} points · {int(item.get('descendants') or 0)} comments",
            "source": "Hacker News", "publishedAt": datetime.fromtimestamp(int(item.get("time") or 0), timezone.utc).isoformat() if item.get("time") else None,
            "kind": "DISCUSSION",
        })
    return rows


def _fetch_google_global():
    url = "https://news.google.com/rss/search?" + urlencode({
        "q": '(viral OR trending OR meme OR animal OR product OR brand OR celebrity OR gaming OR technology OR war OR conflict OR election OR politics OR sports OR music OR film OR launch)',
        "hl": "en-US", "gl": "US", "ceid": "US:en",
    })
    return _parse_google_news(_read_url(url, "application/rss+xml, application/xml, text/xml"))



def _fetch_bluesky_global():
    terms = ("viral meme", "animal trend", "new product", "internet culture", "world events politics", "sports entertainment")
    def safe_search(term):
        try:
            return _fetch_bluesky(term)
        except Exception:
            return []
    with ThreadPoolExecutor(max_workers=4) as pool:
        batches = list(pool.map(safe_search, terms))
    rows, seen = [], set()
    for batch in batches:
        for row in batch:
            if row.get("url") not in seen:
                seen.add(row.get("url"))
                rows.append(row)
    return rows


def _build_discovery_report(provider_rows, errors):
    """Build evidence-backed candidate clusters; scores measure evidence only, not coin success."""
    all_rows = []
    for rows in provider_rows.values():
        all_rows.extend(rows or [])
    unique = {}
    for row in all_rows:
        if row.get("url"):
            unique.setdefault(row["url"], row)
    evidence = sorted(unique.values(), key=lambda row: row.get("publishedAt") or "", reverse=True)
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=24)
    recent = []
    for row in evidence:
        try:
            stamp = datetime.fromisoformat(str(row.get("publishedAt") or "").replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            if stamp >= cutoff:
                recent.append(row)
        except (TypeError, ValueError):
            pass
    stop = {
        "about","after","again","also","been","being","could","from","have","into","just","more","most",
        "news","over","said","says","than","that","their","there","these","this","those","today","were",
        "what","when","where","which","while","with","your","world","global","page","views","story",
        "people","video","live","watch","update","updates","report","reports","new","latest","daily",
        "viral","meme","memes","animal","animals","product","products","celebrity","gaming","technology","internet",
        "points","comments","yesterday","official","wikipedia","hacker","frontpage",
    }
    from collections import Counter, defaultdict
    counts = Counter()
    by_term = defaultdict(list)
    for row in evidence:
        text = (row.get("title") or "") + " " + (row.get("summary") or "")
        words = set(re.findall(r"[A-Za-z][A-Za-z0-9'-]{2,23}", text.lower()))
        for word in words:
            if word in stop or word.isdigit():
                continue
            counts[word] += 1
            if len(by_term[word]) < 8:
                by_term[word].append(row)
    candidates = []
    for term, count in counts.most_common(60):
        rows = by_term[term]
        source_names = sorted({row.get("source") for row in rows if row.get("source")})
        if count < 2 or len(source_names) < 2:
            continue
        recent_count = sum(1 for row in rows if row in recent)
        score = min(95, 30 + min(count, 8) * 5 + min(len(source_names), 4) * 7 + min(recent_count, 5) * 3)
        sample = rows[:5]
        candidates.append({
            "name": term.title(), "topic": term, "evidenceCount": count,
            "sourceCount": len(source_names), "recentEvidenceCount": recent_count,
            "evidenceScore": score,
            "momentum": "RECENT CROSS-SOURCE ACTIVITY" if recent_count >= 2 and len(source_names) >= 2
                        else "CROSS-SOURCE MENTIONS" if len(source_names) >= 2 else "INSUFFICIENT DATA",
            "description": f"'{term}' appeared in {count} public records across {len(source_names)} source families. This is a discovery lead, not proof of virality or demand.",
            "sources": source_names,
            "evidence": sample,
            "coinConcepts": _coin_ideas(term),
        })
    candidates.sort(key=lambda item: (item["evidenceScore"], item["evidenceCount"]), reverse=True)
    successful = [name for name, rows in provider_rows.items() if rows]
    return {
        "ok": bool(evidence), "mode": "worldwide_discovery", "query": "Worldwide trend discovery",
        "dataState": "UNAVAILABLE" if not evidence else "LIVE" if len(successful) >= 2 else "PARTIAL",
        "scannedAt": now.isoformat(), "sourceCount": len(successful), "sources": successful,
        "sourceErrors": errors, "resultCount": len(evidence), "recentDatedResultCount": len(recent),
        "datedResultCount": sum(1 for row in evidence if row.get("publishedAt")),
        "momentum": "CROSS-SOURCE RECENT ACTIVITY" if len(recent) >= 5 else "SOME RECENT ACTIVITY" if recent else "MOMENTUM NOT VERIFIED",
        "storyStatus": "DISCOVERY MODE · VERIFY EACH STORY",
        "background": {"title": None, "summary": None, "url": None, "source": None,
                       "notice": "Worldwide discovery combines public news, community and attention-proxy records. Verify important claims at their original sources."},
        "sourceBreakdown": {name: len(rows) for name, rows in provider_rows.items()},
        "opportunities": candidates[:20],
        "evidence": evidence[:100],
        "coinConcepts": [],
        "coverageNotice": "Worldwide discovery uses keyless public GDELT global news, Google News RSS, Wikipedia pageviews, Hacker News front-page data and selected Bluesky public searches. It is not the entire internet: X, TikTok, Instagram, Facebook and private communities are not fully covered. Scores rank evidence volume, source diversity and recency only; they do not predict price, virality or memecoin success.",
        "cacheHit": False,
    }


def discover_worldwide_trends(force_refresh=False):
    key = "__worldwide_discovery__"
    now = time.time()
    with _cache_lock:
        cached = _cache.get(key)
        if not force_refresh and cached and now - cached["at"] < CACHE_TTL_SECONDS:
            return {**cached["payload"], "dataState": "CACHED", "cacheHit": True}
    providers = {
        "GDELT Global News": _fetch_gdelt_global,
        "Google News RSS": _fetch_google_global,
        "Wikipedia Pageviews": _fetch_wikipedia_top,
        "Hacker News": _fetch_hn_global,
        "Bluesky": lambda: _fetch_bluesky_global(),
    }
    rows, errors = {}, {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {name: pool.submit(fn) for name, fn in providers.items()}
        for name, job in jobs.items():
            try:
                rows[name] = job.result()
            except Exception as exc:
                rows[name] = []
                errors[name] = type(exc).__name__ + ": " + str(exc)[:120]
    payload = _build_discovery_report(rows, errors)
    with _cache_lock:
        _cache[key] = {"at": now, "payload": payload}
    return payload


@router.get("/memecoin-search")
def memecoin_trend_search(q: str = Query("", max_length=120),
                          mode: str = Query("subject", pattern="^(subject|discover)$"),
                          refresh: bool = Query(False)):
    """Search a subject or discover worldwide opportunities from free public sources."""
    query = " ".join(q.split())
    if mode == "discover" or not query:
        return discover_worldwide_trends(force_refresh=refresh)
    if len(query) < 2:
        raise HTTPException(422, "Enter at least two characters, or leave the field empty for worldwide discovery.")
    return search_trend_subject(query, force_refresh=refresh)
