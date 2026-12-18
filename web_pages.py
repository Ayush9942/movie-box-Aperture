import json
import re
import time

import upstream
from config import DEFAULT_HEADERS, HOME_CACHE_TTL

WEB_BASE = "https://movieboxhd.net"

WEB_ROUTES = {
    "home": "/",
    "movies": "/web/movie",
    "tv_series": "/web/tv-series",
    "animated_series": "/web/animated-series",
    "short_tv": "/web/short-tv",
    "sports": "/sports",
    "recently_updated": "/recently-updated",
}

_page_cache: dict[str, tuple[list[dict], float]] = {}


def _resolve_ref(arr: list, val):
    if isinstance(val, int) and 0 <= val < len(arr):
        return arr[val]
    return val


def _extract_subjects_from_nuxt(html: str) -> list[dict]:
    m = re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return []
    try:
        arr = json.loads(m.group(1))
    except json.JSONDecodeError:
        return []
    if not isinstance(arr, list):
        return []

    subjects: list[dict] = []
    seen: set[str] = set()
    for item in arr:
        if not isinstance(item, dict) or "subjectId" not in item or "title" not in item:
            continue
        sid = str(_resolve_ref(arr, item.get("subjectId")) or "")
        title = _resolve_ref(arr, item.get("title"))
        if not sid or sid in seen or not isinstance(title, str) or not title.strip():
            continue
        seen.add(sid)

        cover_raw = _resolve_ref(arr, item.get("cover"))
        cover_url = _resolve_ref(arr, cover_raw.get("url")) if isinstance(cover_raw, dict) else ""
        stills_raw = _resolve_ref(arr, item.get("stills"))
        stills_url = _resolve_ref(arr, stills_raw.get("url")) if isinstance(stills_raw, dict) else ""

        raw_sub = {
            "subjectId": sid,
            "detailPath": _resolve_ref(arr, item.get("detailPath")) or "",
            "title": title,
            "subjectType": _resolve_ref(arr, item.get("subjectType")) or 0,
            "cover": {"url": cover_url or ""},
            "stills": {"url": stills_url or ""},
            "releaseDate": str(_resolve_ref(arr, item.get("releaseDate")) or ""),
            "imdbRatingValue": str(_resolve_ref(arr, item.get("imdbRatingValue")) or ""),
            "contentRating": str(_resolve_ref(arr, item.get("contentRating")) or ""),
            "genre": str(_resolve_ref(arr, item.get("genre")) or ""),
            "corner": str(_resolve_ref(arr, item.get("corner")) or ""),
            "description": str(_resolve_ref(arr, item.get("description")) or ""),
        }
        subjects.append(upstream.normalize_subject(raw_sub))
    return subjects


async def fetch_web_route(route_key: str) -> list[dict]:
    """Fetch & parse subjects from movieboxhd.net SSR route with TTL cache."""
    path = WEB_ROUTES[route_key]
    now = time.time()
    cached = _page_cache.get(path)
    if cached and now < cached[1]:
        return cached[0]

    client = upstream.require_client()
    try:
        resp = await client.get(
            f"{WEB_BASE}{path}",
            headers={"User-Agent": DEFAULT_HEADERS["User-Agent"], "Accept": "text/html"},
        )
        if resp.status_code == 200:
            items = _extract_subjects_from_nuxt(resp.text)
            if items:
                _page_cache[path] = (items, now + HOME_CACHE_TTL)
                return items
    except Exception:
        pass
    return []
