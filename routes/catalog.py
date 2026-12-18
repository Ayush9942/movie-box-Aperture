import asyncio

from fastapi import APIRouter, Query

import nsfw
import upstream
import web_pages
from config import (
    ALLOW_NSFW_DEFAULT,
    DEFAULT_HOST,
    SUBJECT_EDUCATION,
    SUBJECT_MUSIC,
    SUBJECT_SHORT_TV,
    SUPPORTED_GENRES,
    TAB_ALL,
    TAB_ANIME,
    TAB_MOVIES,
    TAB_TV,
)

router = APIRouter(tags=["Entertainment Catalog"])


async def _filter_catalog(
    tab_id: int,
    page: int = 1,
    per_page: int = 24,
    sort: str = "HOT",
    genre: str = "ALL",
    country: str = "ALL",
    year: str = "ALL",
    language: str = "ALL",
) -> list[dict]:
    data = await upstream.bff_request(
        "/subject/filter",
        method="POST",
        payload={
            "tabId": tab_id,
            "filter": {
                "sort": sort,
                "genre": genre,
                "country": country,
                "year": year,
                "language": language,
            },
            "page": page,
            "perPage": per_page,
        },
    )
    inner = data.get("data", {}) or {}
    raw = inner.get("items") or inner.get("subjects") or []
    return [upstream.normalize_subject(s) for s in raw]


@router.get("/genres")
async def list_genres():
    return {"genres": SUPPORTED_GENRES}


@router.get("/discover")
async def discover(
    category: str = Query("all", description="all, movies, tv, anime"),
    sort: str = Query("HOT", description="HOT, NEWEST, RATING, RECOMMEND"),
    genre: str = Query("ALL"),
    country: str = Query("ALL"),
    year: str = Query("ALL"),
    language: str = Query("ALL"),
    page: int = 1,
    per_page: int = 24,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    tab_map = {"all": TAB_ALL, "movies": TAB_MOVIES, "tv": TAB_TV, "anime": TAB_ANIME}
    tab_id = tab_map.get(category.lower(), TAB_ALL)
    items = await _filter_catalog(tab_id, page, per_page, sort, genre, country, year, language)
    filtered = nsfw.filter_items(items, include_nsfw=nsfw_enabled)
    return {
        "category": category,
        "sort": sort,
        "genre": genre,
        "page": page,
        "nsfw": nsfw_enabled,
        "count": len(filtered),
        "items": filtered,
    }


@router.get("/trending")
async def get_trending(
    page: int = 1,
    per_page: int = 24,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    items = nsfw.filter_items(await _filter_catalog(TAB_ALL, page, per_page, "HOT"), nsfw_enabled)
    return {"category": "trending", "page": page, "nsfw": nsfw_enabled, "count": len(items), "items": items}


@router.get("/new-releases")
async def get_new_releases(
    page: int = 1,
    per_page: int = 24,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    items = nsfw.filter_items(await _filter_catalog(TAB_ALL, page, per_page, "NEWEST"), nsfw_enabled)
    return {"category": "new-releases", "page": page, "nsfw": nsfw_enabled, "count": len(items), "items": items}


# ── Movies ───────────────────────────────────────────────────────────────────

@router.get("/recently-updated")
async def get_recently_updated(
    page: int = 1,
    per_page: int = 24,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    web_items = await web_pages.fetch_web_route("recently_updated")
    items = web_items if web_items else await _filter_catalog(TAB_ALL, page, per_page, "NEWEST")
    filtered = nsfw.filter_items(items, nsfw_enabled)
    return {"category": "recently-updated", "page": page, "nsfw": nsfw_enabled, "count": len(filtered), "items": filtered}


@router.get("/movies")
async def get_movies(
    page: int = 1,
    per_page: int = 24,
    sort: str = Query("HOT", description="HOT, NEWEST, RATING, RECOMMEND"),
    genre: str = Query("ALL"),
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    items = await _filter_catalog(TAB_MOVIES, page, per_page, sort, genre)
    if not items and page == 1 and genre == "ALL":
        items = await web_pages.fetch_web_route("movies")
    filtered = nsfw.filter_items(items, nsfw_enabled)
    return {"category": "movies", "page": page, "sort": sort, "genre": genre, "nsfw": nsfw_enabled, "count": len(filtered), "items": filtered}


@router.get("/movies/popular")
async def get_popular_movies(page: int = 1, per_page: int = 24, nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    return await get_movies(page=page, per_page=per_page, sort="HOT", nsfw_enabled=nsfw_enabled)


@router.get("/movies/new")
async def get_new_movies(page: int = 1, per_page: int = 24, nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    return await get_movies(page=page, per_page=per_page, sort="NEWEST", nsfw_enabled=nsfw_enabled)


@router.get("/movies/top-rated")
async def get_top_rated_movies(page: int = 1, per_page: int = 24, nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    return await get_movies(page=page, per_page=per_page, sort="RATING", nsfw_enabled=nsfw_enabled)


# ── TV Shows, Dramas & Short TV ──────────────────────────────────────────────

@router.get("/tv-series")
async def get_tv_series(
    page: int = 1,
    per_page: int = 24,
    sort: str = Query("HOT", description="HOT, NEWEST, RATING, RECOMMEND"),
    genre: str = Query("ALL"),
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    items = await _filter_catalog(TAB_TV, page, per_page, sort, genre)
    if not items and page == 1 and genre == "ALL":
        items = await web_pages.fetch_web_route("tv_series")
    filtered = nsfw.filter_items(items, nsfw_enabled)
    return {"category": "tv-series", "page": page, "sort": sort, "genre": genre, "nsfw": nsfw_enabled, "count": len(filtered), "items": filtered}


@router.get("/dramas/kdrama")
async def get_kdramas(nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    ops = await upstream.get_home_operating_list(DEFAULT_HOST)
    items = []
    for op in ops:
        if "k-drama" in (op.get("title") or "").lower():
            items.extend(upstream.normalize_subject(s) for s in (op.get("subjects") or []))
    if not items:
        items = await _filter_catalog(TAB_TV, 1, 24, "HOT", country="Korea")
    filtered = nsfw.filter_items(items, nsfw_enabled)
    return {"category": "kdrama", "nsfw": nsfw_enabled, "count": len(filtered), "items": filtered}


@router.get("/dramas/cdrama")
async def get_cdramas(nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    ops = await upstream.get_home_operating_list(DEFAULT_HOST)
    items = []
    for op in ops:
        if "c-drama" in (op.get("title") or "").lower():
            items.extend(upstream.normalize_subject(s) for s in (op.get("subjects") or []))
    if not items:
        items = await _filter_catalog(TAB_TV, 1, 24, "HOT", country="China")
    filtered = nsfw.filter_items(items, nsfw_enabled)
    return {"category": "cdrama", "nsfw": nsfw_enabled, "count": len(filtered), "items": filtered}


@router.get("/short-tv")
async def get_short_tv(page: int = 1, per_page: int = 20, nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    web_items = await web_pages.fetch_web_route("short_tv") if page == 1 else []
    if web_items:
        items = nsfw.filter_items(web_items, nsfw_enabled)
        return {"category": "short-tv", "page": page, "nsfw": nsfw_enabled, "count": len(items), "items": items}
    data = await upstream.bff_request(
        "/subject/search",
        method="POST",
        payload={"keyword": "drama", "page": page, "perPage": per_page, "subjectType": SUBJECT_SHORT_TV},
    )
    raw = (data.get("data") or {}).get("items") or []
    items = nsfw.filter_items([upstream.normalize_subject(s) for s in raw], nsfw_enabled)
    return {"category": "short-tv", "page": page, "nsfw": nsfw_enabled, "count": len(items), "items": items}


# ── Anime (Series, Movies, Trending, New, Search) ────────────────────────────

@router.get("/anime")
async def get_anime_hub(
    page: int = 1,
    per_page: int = 24,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    series_task = get_anime_series(page=page, per_page=per_page, nsfw_enabled=nsfw_enabled)
    trending_task = _filter_catalog(TAB_ANIME, page, per_page, "HOT")
    newest_task = _filter_catalog(TAB_ANIME, page, per_page, "NEWEST")
    movies_task = _filter_catalog(TAB_MOVIES, page, per_page, "HOT", genre="Animation")
    home_task = upstream.get_home_operating_list(DEFAULT_HOST)

    series_res, trending, newest, anim_movies, ops = await asyncio.gather(
        series_task, trending_task, newest_task, movies_task, home_task, return_exceptions=True
    )

    series_items = series_res.get("items", []) if isinstance(series_res, dict) else []
    trending_items = nsfw.filter_items(trending, nsfw_enabled) if isinstance(trending, list) else []
    newest_items = nsfw.filter_items(newest, nsfw_enabled) if isinstance(newest, list) else []
    movie_items = nsfw.filter_items(anim_movies, nsfw_enabled) if isinstance(anim_movies, list) else []

    top_anime = []
    if isinstance(ops, list):
        for op in ops:
            if "anime" in (op.get("title") or "").lower():
                top_anime.extend(upstream.normalize_subject(s) for s in (op.get("subjects") or []))
    top_anime = nsfw.filter_items(top_anime, nsfw_enabled)

    return {
        "category": "anime",
        "page": page,
        "nsfw": nsfw_enabled,
        "sections": [
            {"section": "Popular Anime Series", "count": len(series_items), "items": series_items},
            {"section": "Trending Anime", "count": len(trending_items), "items": trending_items},
            {"section": "New Anime Releases", "count": len(newest_items), "items": newest_items},
            {"section": "Anime Movies", "count": len(movie_items), "items": movie_items},
            {"section": "Featured Top Anime", "count": len(top_anime), "items": top_anime},
        ],
    }


@router.get("/anime/series")
async def get_anime_series(
    page: int = 1,
    per_page: int = 24,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    web_task = web_pages.fetch_web_route("animated_series")
    anim_tv_task = _filter_catalog(TAB_TV, page, per_page, "HOT", genre="Animation")
    search_task = upstream.bff_request(
        "/subject/search",
        method="POST",
        payload={"keyword": "anime", "page": page, "perPage": per_page, "subjectType": 2},
    )
    web_items, anim_tv, search_res = await asyncio.gather(web_task, anim_tv_task, search_task, return_exceptions=True)

    combined: list[dict] = []
    seen: set[str] = set()
    for item in (web_items if isinstance(web_items, list) else []):
        if item["subject_id"] and item["subject_id"] not in seen:
            seen.add(item["subject_id"])
            combined.append(item)
    for item in (anim_tv if isinstance(anim_tv, list) else []):
        if item["subject_id"] and item["subject_id"] not in seen:
            seen.add(item["subject_id"])
            combined.append(item)

    if isinstance(search_res, dict):
        raw = (search_res.get("data") or {}).get("items") or []
        for s in raw:
            norm = upstream.normalize_subject(s)
            if norm["subject_id"] and norm["subject_id"] not in seen:
                seen.add(norm["subject_id"])
                combined.append(norm)

    filtered = nsfw.filter_items(combined, nsfw_enabled)
    return {"category": "anime-series", "page": page, "nsfw": nsfw_enabled, "count": len(filtered), "items": filtered}


@router.get("/anime/movies")
async def get_anime_movies(page: int = 1, per_page: int = 24, nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    items = nsfw.filter_items(await _filter_catalog(TAB_MOVIES, page, per_page, "HOT", genre="Animation"), nsfw_enabled)
    return {"category": "anime-movies", "page": page, "nsfw": nsfw_enabled, "count": len(items), "items": items}


@router.get("/anime/trending")
async def get_anime_trending(page: int = 1, per_page: int = 24, nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    items = nsfw.filter_items(await _filter_catalog(TAB_ANIME, page, per_page, "HOT"), nsfw_enabled)
    return {"category": "anime-trending", "page": page, "nsfw": nsfw_enabled, "count": len(items), "items": items}


@router.get("/anime/new")
async def get_anime_new(page: int = 1, per_page: int = 24, nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    items = nsfw.filter_items(await _filter_catalog(TAB_ANIME, page, per_page, "NEWEST"), nsfw_enabled)
    return {"category": "anime-new", "page": page, "nsfw": nsfw_enabled, "count": len(items), "items": items}


@router.get("/anime/search")
async def search_anime(
    q: str = Query(..., min_length=1),
    page: int = 1,
    per_page: int = 20,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    data = await upstream.bff_request(
        "/subject/search",
        method="POST",
        payload={"keyword": q, "page": page, "perPage": per_page},
    )
    raw = (data.get("data") or {}).get("items") or []
    items = [
        upstream.normalize_subject(s)
        for s in raw
        if s.get("subjectType") in (2, 10, 5) or "anim" in (s.get("genre") or "").lower()
    ]
    filtered = nsfw.filter_items(items, nsfw_enabled)
    return {"query": q, "page": page, "nsfw": nsfw_enabled, "count": len(filtered), "items": filtered}


# ── Music, Documentaries, Live Sports & Channels ─────────────────────────────

@router.get("/music")
async def get_music(q: str = "music", page: int = 1, per_page: int = 20, nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    data = await upstream.bff_request(
        "/subject/search",
        method="POST",
        payload={"keyword": q, "page": page, "perPage": per_page, "subjectType": SUBJECT_MUSIC},
    )
    raw = (data.get("data") or {}).get("items") or []
    items = nsfw.filter_items([upstream.normalize_subject(s) for s in raw], nsfw_enabled)
    return {"category": "music", "page": page, "nsfw": nsfw_enabled, "count": len(items), "items": items}


@router.get("/documentaries")
async def get_documentaries(page: int = 1, per_page: int = 24, nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw")):
    items = nsfw.filter_items(await _filter_catalog(TAB_ALL, page, per_page, "HOT", genre="Documentary"), nsfw_enabled)
    return {"category": "documentaries", "page": page, "nsfw": nsfw_enabled, "count": len(items), "items": items}


@router.get("/sports")
async def get_live_sports(host: str = DEFAULT_HOST):
    ops = await upstream.get_home_operating_list(host)
    sports = [op for op in ops if op.get("type") == "SPORT_LIVE"]
    web_sports = await web_pages.fetch_web_route("sports")
    return {"category": "sports", "count": len(sports) + len(web_sports), "sections": sports, "items": web_sports}
