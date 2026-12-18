import asyncio
import json
import re
import time
from typing import Any

import httpx
from fastapi import HTTPException

from config import (
    API_BASE,
    CONNECT_TIMEOUT,
    DEFAULT_HEADERS,
    DEFAULT_HOST,
    DOMAIN_TTL,
    HOME_CACHE_TTL,
    HOME_STALE_TTL,
    KNOWN_HOSTS,
    PLAYER_HEADERS,
    REQUEST_TIMEOUT,
    STREAM_CACHE_TTL,
)
from nsfw import is_nsfw_raw

_client: httpx.AsyncClient | None = None
_bearer_tokens: dict[str, str] = {}
_bearer_lock = asyncio.Lock()
_home_cache: dict[str, tuple[list[dict], float, float]] = {}  # host -> (ops, fresh_until, stale_until)
_home_refreshing: set[str] = set()
_stream_cache: dict[tuple[str, str, int, int], tuple[dict, float]] = {}
_domain_cache: dict[str, Any] = {"value": None, "expires": 0.0}
_host_failures: dict[str, tuple[int, float]] = {}


def init_client() -> None:
    global _client
    if _client is None:
        timeout = httpx.Timeout(REQUEST_TIMEOUT, connect=CONNECT_TIMEOUT)
        limits = httpx.Limits(max_connections=100, max_keepalive_connections=25)
        _client = httpx.AsyncClient(timeout=timeout, limits=limits, follow_redirects=True)


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def require_client() -> httpx.AsyncClient:
    if _client is None:
        init_client()
    assert _client is not None
    return _client


def _add_host_param(path: str, host: str) -> str:
    if "?" in path:
        base, query = path.split("?", 1)
        params = [p for p in query.split("&") if p and not p.startswith("host=")]
        return f"{base}?{'&'.join(params)}&host={host}" if params else f"{base}?host={host}"
    return f"{path}?host={host}"


def _extract_token(resp: httpx.Response) -> str | None:
    x_user = resp.headers.get("x-user")
    if x_user:
        try:
            tok = json.loads(x_user).get("token")
            if tok:
                return tok
        except json.JSONDecodeError:
            pass
    cookie = resp.headers.get("set-cookie", "")
    m = re.search(r"token=([^;]+)", cookie)
    return m.group(1) if m else None


async def fetch_token(host: str) -> str:
    client = require_client()
    try:
        resp = await client.get(
            f"{API_BASE}/home?host={host}",
            headers={
                "User-Agent": DEFAULT_HEADERS["User-Agent"],
                "Referer": f"https://{host}/",
                "Origin": f"https://{host}",
            },
        )
        if resp.status_code == 200:
            tok = _extract_token(resp)
            if tok:
                _bearer_tokens[host] = tok
                return tok
    except Exception:
        pass
    return ""


async def get_bearer_token(host: str) -> str:
    if host in _bearer_tokens:
        return _bearer_tokens[host]
    async with _bearer_lock:
        if host in _bearer_tokens:
            return _bearer_tokens[host]
        return await fetch_token(host)


def ordered_hosts(preferred: str | None = None) -> list[str]:
    now = time.time()
    healthy = []
    cooling = []
    pool = ([preferred] if preferred else []) + [h for h in KNOWN_HOSTS if h != preferred]
    for h in pool:
        fails, until = _host_failures.get(h, (0, 0.0))
        if fails >= 3 and now < until:
            cooling.append(h)
        else:
            healthy.append(h)
    return healthy + cooling


async def bff_request(
    path: str,
    method: str = "GET",
    payload: dict | None = None,
    preferred_host: str | None = None,
) -> dict:
    client = require_client()
    last_err = "unknown"

    for host in ordered_hosts(preferred_host):
        # /home itself returns x-user token, so avoid a duplicate /home round-trip
        is_home_call = path.split("?", 1)[0] == "/home"
        token = _bearer_tokens.get(host, "") if is_home_call else await get_bearer_token(host)
        headers = {
            **DEFAULT_HEADERS,
            "Referer": f"https://{host}/",
            "Origin": f"https://{host}",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"

        url = f"{API_BASE}{_add_host_param(path, host)}"
        try:
            if method.upper() == "POST":
                resp = await client.post(url, headers=headers, json=payload)
            else:
                resp = await client.get(url, headers=headers)

            if rotated := _extract_token(resp):
                _bearer_tokens[host] = rotated

            is_auth_fail = resp.status_code == 401
            if not is_auth_fail and resp.status_code == 400:
                if "invalid token" in resp.text.lower():
                    is_auth_fail = True

            if is_auth_fail:
                _bearer_tokens.pop(host, None)
                token = await fetch_token(host)
                if token:
                    headers["Authorization"] = f"Bearer {token}"
                    if method.upper() == "POST":
                        resp = await client.post(url, headers=headers, json=payload)
                    else:
                        resp = await client.get(url, headers=headers)
                    if rotated2 := _extract_token(resp):
                        _bearer_tokens[host] = rotated2

            if resp.status_code != 200:
                last_err = f"{host}: HTTP {resp.status_code}"
                fails, _ = _host_failures.get(host, (0, 0.0))
                _host_failures[host] = (fails + 1, time.time() + 60.0)
                continue

            _host_failures.pop(host, None)
            return resp.json()
        except Exception as exc:
            last_err = f"{host}: {exc}"
            fails, _ = _host_failures.get(host, (0, 0.0))
            _host_failures[host] = (fails + 1, time.time() + 60.0)

    raise HTTPException(status_code=502, detail=f"All upstream hosts failed ({last_err})")


async def _refresh_home_cache(host: str) -> list[dict]:
    data = await bff_request("/home", preferred_host=host)
    ops = data.get("data", {}).get("operatingList", []) or []
    now = time.time()
    _home_cache[host] = (ops, now + HOME_CACHE_TTL, now + HOME_STALE_TTL)
    return ops


async def _background_refresh_home(host: str) -> None:
    if host in _home_refreshing:
        return
    _home_refreshing.add(host)
    try:
        await _refresh_home_cache(host)
    except Exception:
        pass
    finally:
        _home_refreshing.discard(host)


async def get_home_operating_list(host: str = DEFAULT_HOST) -> list[dict]:
    """Return cached home operatingList with stale-while-revalidate for instant responses."""
    now = time.time()
    cached = _home_cache.get(host)
    if cached:
        ops, fresh_until, stale_until = cached
        if now < fresh_until:
            return ops
        if now < stale_until:
            asyncio.create_task(_background_refresh_home(host))
            return ops
    return await _refresh_home_cache(host)


async def get_player_domain(force_refresh: bool = False) -> str:
    now = time.time()
    if not force_refresh and _domain_cache["value"] and now < _domain_cache["expires"]:
        return _domain_cache["value"]
    data = await bff_request("/media-player/get-domain")
    domain = (data.get("data") or "https://netfilm.world").rstrip("/")
    _domain_cache["value"] = domain
    _domain_cache["expires"] = now + DOMAIN_TTL
    return domain


async def resolve_stream(subject_id: str, detail_path: str, se: int = 0, ep: int = 0) -> dict:
    key = (subject_id, detail_path, se, ep)
    now = time.time()
    cached = _stream_cache.get(key)
    if cached and now < cached[1]:
        return cached[0]

    client = require_client()
    domain = await get_player_domain()
    referer = (
        f"{domain}/spa/videoPlayPage/movies/{detail_path}"
        f"?id={subject_id}&type=/movie/detail&detailSe={se}&detailEp={ep}&lang=en"
    )
    token = await get_bearer_token(DEFAULT_HOST)
    headers = {"User-Agent": PLAYER_HEADERS["User-Agent"], "Referer": referer}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    url = (
        f"{API_BASE}/subject/play"
        f"?subjectId={subject_id}&se={se}&ep={ep}&detailPath={detail_path}&host={DEFAULT_HOST}"
    )
    resp = await client.get(url, headers=headers)
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Upstream player HTTP {resp.status_code}")

    data = resp.json().get("data", {}) or {}
    if not data.get("hasResource") and (se != 0 or ep != 0):
        # Fallback to se=0, ep=0 for movies
        fb_url = (
            f"{API_BASE}/subject/play"
            f"?subjectId={subject_id}&se=0&ep=0&detailPath={detail_path}&host={DEFAULT_HOST}"
        )
        fb_resp = await client.get(fb_url, headers=headers)
        if fb_resp.status_code == 200:
            fb_data = fb_resp.json().get("data", {}) or {}
            if fb_data.get("hasResource"):
                data = fb_data
                se, ep = 0, 0

    result = {"domain": domain, "referer": referer, "data": data, "resolved_se": se, "resolved_ep": ep}
    _stream_cache[key] = (result, now + STREAM_CACHE_TTL)
    return result


async def resolve_captions(subject_id: str, detail_path: str, se: int = 0, ep: int = 0) -> list[dict]:
    stream = await resolve_stream(subject_id, detail_path, se, ep)
    data = stream["data"]
    streams = data.get("streams") or []
    dash = data.get("dash") or []
    stream_id = None
    fmt = "MP4"
    if streams:
        stream_id = streams[0].get("id")
        fmt = streams[0].get("format", "MP4")
    elif dash:
        stream_id = dash[0].get("id")
        fmt = dash[0].get("format", "DASH")
    if not stream_id:
        return []
    resp = await bff_request(
        f"/subject/caption?format={fmt}&id={stream_id}&subjectId={subject_id}&detailPath={detail_path}"
    )
    inner = resp.get("data", {}) or {}
    return inner.get("captions", []) if isinstance(inner, dict) else inner


def normalize_subject(sub: dict) -> dict:
    cover = sub.get("cover") or {}
    stills = sub.get("stills") or {}
    return {
        "subject_id": str(sub.get("subjectId", "")),
        "slug": sub.get("detailPath", ""),
        "title": sub.get("title", ""),
        "subject_type": sub.get("subjectType", 0),
        "poster_url": cover.get("url", ""),
        "backdrop_url": stills.get("url") or cover.get("url", ""),
        "release_date": sub.get("releaseDate", ""),
        "year": (sub.get("releaseDate") or "")[:4],
        "rating": sub.get("imdbRatingValue", ""),
        "content_rating": sub.get("contentRating", ""),
        "genre": sub.get("genre", ""),
        "badge": sub.get("corner", ""),
        "description": sub.get("description", ""),
        "is_nsfw": is_nsfw_raw(sub),
    }
