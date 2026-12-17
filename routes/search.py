from fastapi import APIRouter, Query

import upstream
from config import DEFAULT_HOST

router = APIRouter(tags=["Search & Details"])


@router.get("/search")
async def search(
    q: str = Query(..., min_length=1),
    page: int = 1,
    per_page: int = 20,
    subject_type: int = 0,
    host: str = DEFAULT_HOST,
):
    payload: dict = {"keyword": q, "page": page, "perPage": per_page}
    if subject_type > 0:
        payload["subjectType"] = subject_type
    data = await upstream.bff_request("/subject/search", method="POST", payload=payload, preferred_host=host)
    inner = data.get("data", {}) or {}
    raw = inner.get("items") or inner.get("list") or []
    items = [upstream.normalize_subject(s) for s in raw]
    pager = inner.get("pager", {}) or {}
    return {
        "query": q,
        "page": page,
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
async def get_detail(slug: str, host: str = DEFAULT_HOST):
    return await upstream.bff_request(f"/detail?detailPath={slug}", preferred_host=host)
