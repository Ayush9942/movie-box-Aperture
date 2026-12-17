from fastapi import APIRouter

import upstream
from config import DEFAULT_HOST

router = APIRouter(tags=["Home"])


@router.get("/home")
async def get_home(host: str = DEFAULT_HOST):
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
                })
            sections.append({"section": "Banner", "count": len(items), "items": items})
        elif op_type in ("SUBJECTS_MOVIE", "SUBJECTS_TV", "SUBJECTS_ANIMATION"):
            items = [upstream.normalize_subject(s) for s in (op.get("subjects") or [])]
            if items:
                sections.append({"section": title, "count": len(items), "items": items})
    return {"status": "success", "host": host, "sections": sections}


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
