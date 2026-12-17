import asyncio

from fastapi import APIRouter, Query

import upstream
from config import DEFAULT_HOST, TAB_ANIME, TAB_MOVIES, TAB_TV

router = APIRouter(tags=["Catalog & Anime"])


async def _filter_catalog(
    tab_id: int,
    page: int = 1,
    per_page: int = 24,
    sort: str = "HOT",
    genre: str = "ALL",
) -> list[dict]:
    data = await upstream.bff_request(
        "/subject/filter",
        method="POST",
        payload={
            "tabId": tab_id,
            "filter": {
                "sort": sort,
                "genre": genre,
                "country": "ALL",
                "year": "ALL",
                "language": "ALL",
            },
            "page": page,
            "perPage": per_page,
        },
    )
    inner = data.get("data", {}) or {}
    raw = inner.get("items") or inner.get("subjects") or []
    return [upstream.normalize_subject(s) for s in raw]


@router.get("/movies")
async def get_movies(
    page: int = 1,
    per_page: int = 24,
    sort: str = Query("HOT", description="HOT, NEWEST, RATING, RECOMMEND"),
):
    items = await _filter_catalog(TAB_MOVIES, page, per_page, sort)
    return {"category": "movies", "page": page, "sort": sort, "count": len(items), "items": items}


@router.get("/tv-series")
async def get_tv_series(
    page: int = 1,
    per_page: int = 24,
    sort: str = Query("HOT", description="HOT, NEWEST, RATING, RECOMMEND"),
):
    items = await _filter_catalog(TAB_TV, page, per_page, sort)
    return {"category": "tv-series", "page": page, "sort": sort, "count": len(items), "items": items}


@router.get("/anime")
async def get_anime_hub(page: int = 1, per_page: int = 24):
    """Combined Anime hub: Anime Series, Trending Anime, New Anime, and Home Top Anime."""
    series_task = get_anime_series(page=page, per_page=per_page)
    trending_task = _filter_catalog(TAB_ANIME, page, per_page, "HOT")
    newest_task = _filter_catalog(TAB_ANIME, page, per_page, "NEWEST")
    home_task = upstream.get_home_operating_list(DEFAULT_HOST)

    series_res, trending, newest, ops = await asyncio.gather(
        series_task, trending_task, newest_task, home_task, return_exceptions=True
    )

    series_items = series_res.get("items", []) if isinstance(series_res, dict) else []
    trending_items = trending if isinstance(trending, list) else []
    newest_items = newest if isinstance(newest, list) else []

    top_anime = []
    if isinstance(ops, list):
        for op in ops:
            if "anime" in (op.get("title") or "").lower():
                top_anime.extend(upstream.normalize_subject(s) for s in (op.get("subjects") or []))

    return {
        "category": "anime",
        "page": page,
        "sections": [
            {"section": "Popular Anime Series", "items": series_items},
            {"section": "Trending Anime", "items": trending_items},
            {"section": "New Anime Releases", "items": newest_items},
            {"section": "Featured Top Anime", "items": top_anime},
        ],
    }


@router.get("/anime/series")
async def get_anime_series(page: int = 1, per_page: int = 24):
    """Dedicated endpoint for Anime Series (TV Animation + Anime series search)."""
    anim_tv_task = _filter_catalog(TAB_TV, page, per_page, "HOT", genre="Animation")
    search_task = upstream.bff_request(
        "/subject/search",
        method="POST",
        payload={"keyword": "anime", "page": page, "perPage": per_page, "subjectType": 2},
    )
    anim_tv, search_res = await asyncio.gather(anim_tv_task, search_task, return_exceptions=True)

    combined: list[dict] = []
    seen: set[str] = set()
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

    return {"category": "anime-series", "page": page, "count": len(combined), "items": combined}


@router.get("/anime/movies")
async def get_anime_movies(page: int = 1, per_page: int = 24):
    items = await _filter_catalog(TAB_MOVIES, page, per_page, "HOT", genre="Animation")
    return {"category": "anime-movies", "page": page, "count": len(items), "items": items}


@router.get("/anime/trending")
async def get_anime_trending(page: int = 1, per_page: int = 24):
    items = await _filter_catalog(TAB_ANIME, page, per_page, "HOT")
    return {"category": "anime-trending", "page": page, "count": len(items), "items": items}


@router.get("/anime/search")
async def search_anime(q: str = Query(..., min_length=1), page: int = 1, per_page: int = 20):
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
    return {"query": q, "page": page, "count": len(items), "items": items}
