from fastapi import APIRouter, HTTPException, Query

import nsfw
import upstream
from config import ALLOW_NSFW_DEFAULT, DEFAULT_HOST

router = APIRouter(tags=["Search & Details"])


@router.get("/search")
async def search(
    q: str = Query(..., min_length=1),
    page: int = 1,
    per_page: int = 20,
    subject_type: int = 0,
    host: str = DEFAULT_HOST,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw", description="Include 18+ / NSFW results"),
):
    payload: dict = {"keyword": q, "page": page, "perPage": per_page}
    if subject_type > 0:
        payload["subjectType"] = subject_type
    data = await upstream.bff_request("/subject/search", method="POST", payload=payload, preferred_host=host)
    inner = data.get("data", {}) or {}
    raw = inner.get("items") or inner.get("list") or []
    items = nsfw.filter_items([upstream.normalize_subject(s) for s in raw], nsfw_enabled)
    pager = inner.get("pager", {}) or {}
    return {
        "query": q,
        "page": page,
        "nsfw": nsfw_enabled,
        "has_more": pager.get("hasMore", False),
        "total": pager.get("totalCount", len(items)),
        "items": items,
    }


@router.get("/search/suggest")
async def search_suggest(q: str = Query(..., min_length=1), host: str = DEFAULT_HOST):
    data = await upstream.bff_request(
        "/subject/search-suggest",
        method="POST",
        payload={"keyword": q, "perPage": 10},
        preferred_host=host,
    )
    inner = data.get("data", {}) or {}
    raw = inner.get("items") or inner.get("list") or []
    suggestions = []
    for item in raw:
        t = (item.get("subject") or {}).get("title") or item.get("word") or item.get("title")
        if t and t not in suggestions:
            suggestions.append(t)
    return {"query": q, "suggestions": suggestions}


@router.get("/detail/{slug}")
async def get_detail(
    slug: str,
    host: str = DEFAULT_HOST,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    resp = await upstream.bff_request(f"/detail?detailPath={slug}", preferred_host=host)
    subj = (resp.get("data") or {}).get("subject") or {}
    is_nsfw = nsfw.is_nsfw_raw(subj) if subj else False
    if is_nsfw and not nsfw_enabled:
        raise HTTPException(status_code=451, detail="NSFW content is disabled. Pass ?nsfw=true to view.")
    return {**resp, "is_nsfw": is_nsfw}


@router.get("/detail/{slug}/episodes")
async def get_episodes(slug: str, host: str = DEFAULT_HOST):
    resp = await upstream.bff_request(f"/detail?detailPath={slug}", preferred_host=host)
    data = resp.get("data") or {}
    subj = data.get("subject") or {}
    seasons = (data.get("resource") or {}).get("seasons") or []
    return {
        "subject_id": subj.get("subjectId"),
        "title": subj.get("title"),
        "seasons": [
            {
                "season": s.get("se"),
                "episode_count": s.get("maxEp"),
                "resolutions": [r.get("resolution") for r in (s.get("resolutions") or [])],
            }
            for s in seasons
        ],
    }


@router.get("/detail/{slug}/cast")
async def get_cast(slug: str, host: str = DEFAULT_HOST):
    resp = await upstream.bff_request(f"/detail?detailPath={slug}", preferred_host=host)
    data = resp.get("data") or {}
    return {"slug": slug, "cast": data.get("stars") or []}
