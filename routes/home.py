from fastapi import APIRouter, HTTPException, Query

import nsfw
import upstream
import web_pages
from config import ALLOW_NSFW_DEFAULT, DEFAULT_HOST

router = APIRouter(tags=["Home & Discovery"])
WEB_SOURCE_NOTE = "movieboxhd.net"


@router.get("/home")
async def get_home(
    host: str = DEFAULT_HOST,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw", description="Include 18+ / NSFW content"),
):
    ops = await upstream.get_home_operating_list(host)
    sections = []
    for op in ops:
        op_type = op.get("type")
        title = op.get("title", "Featured")
        if op_type == "BANNER":
            items = []
            for b in (op.get("banner") or {}).get("items") or []:
                subj = b.get("subject") or {}
                items.append({
                    "subject_id": str(subj.get("subjectId") or b.get("subjectId") or ""),
                    "slug": subj.get("detailPath") or b.get("detailPath") or "",
                    "title": subj.get("title") or b.get("title") or "",
                    "poster_url": (subj.get("cover") or {}).get("url") or (b.get("image") or {}).get("url") or "",
                    "backdrop_url": (b.get("image") or {}).get("url") or "",
                    "is_nsfw": nsfw.is_nsfw_raw(subj) if subj else False,
                })
            sections.append({"section": "Banner", "type": op_type, "count": len(items), "items": items})
        elif op_type in ("SUBJECTS_MOVIE", "SUBJECTS_TV", "SUBJECTS_ANIMATION", "APPOINTMENT_LIST"):
            items = [upstream.normalize_subject(s) for s in (op.get("subjects") or [])]
            if items:
                sections.append({"section": title, "type": op_type, "count": len(items), "items": items})
    filtered = nsfw.filter_sections(sections, include_nsfw=nsfw_enabled)
    if not filtered:
        web_items = nsfw.filter_items(await web_pages.fetch_web_route("home"), nsfw_enabled)
        if web_items:
            filtered = [{"section": "Featured", "type": "WEB_HOME", "count": len(web_items), "items": web_items}]
    return {"status": "success", "host": host, "source": WEB_SOURCE_NOTE if not sections else "bff", "nsfw": nsfw_enabled, "sections": filtered}


@router.get("/home/all")
async def get_home_all(
    dedupe: bool = True,
    host: str = DEFAULT_HOST,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    home_data = await get_home(host=host, nsfw_enabled=nsfw_enabled)
    items: list[dict] = []
    seen: set[str] = set()
    for sec in home_data["sections"]:
        for item in sec["items"]:
            sid = item.get("subject_id")
            if not sid:
                continue
            if dedupe and sid in seen:
                continue
            seen.add(sid)
            items.append(item)
    return {"host": host, "nsfw": nsfw_enabled, "count": len(items), "items": items}


@router.get("/sections")
async def list_sections(host: str = DEFAULT_HOST):
    ops = await upstream.get_home_operating_list(host)
    return {
        "host": host,
        "sections": [
            {
                "title": op.get("title", ""),
                "type": op.get("type", ""),
                "count": len(op.get("subjects") or []),
            }
            for op in ops
        ],
    }


@router.get("/browse/{section}")
async def browse_section(
    section: str,
    host: str = DEFAULT_HOST,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    home_data = await get_home(host=host, nsfw_enabled=nsfw_enabled)
    matched = [
        sec for sec in home_data["sections"]
        if section.lower() in sec["section"].lower()
    ]
    if not matched:
        raise HTTPException(status_code=404, detail=f"Section matching '{section}' not found")
    return {"query": section, "nsfw": nsfw_enabled, "sections": matched}


@router.get("/coming-soon")
async def get_coming_soon(
    host: str = DEFAULT_HOST,
    nsfw_enabled: bool = Query(ALLOW_NSFW_DEFAULT, alias="nsfw"),
):
    ops = await upstream.get_home_operating_list(host)
    items = []
    for op in ops:
        if op.get("type") == "APPOINTMENT_LIST" or "coming soon" in (op.get("title") or "").lower():
            items.extend(upstream.normalize_subject(s) for s in (op.get("subjects") or []))
    filtered = nsfw.filter_items(items, include_nsfw=nsfw_enabled)
    return {"category": "coming-soon", "nsfw": nsfw_enabled, "count": len(filtered), "items": filtered}
