from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

import upstream
from config import PLAYER_HEADERS

router = APIRouter(tags=["Streaming & Captions"])


@router.get("/api/stream/{subject_id}")
async def get_streams(subject_id: str, detail_path: str, se: int = 0, ep: int = 0):
    stream = await upstream.resolve_stream(subject_id, detail_path, se, ep)
    data = stream["data"]
    sources = [
        {
            "id": s.get("id"),
            "quality": f"{s.get('resolutions')}p" if s.get("resolutions") else "Auto",
            "format": s.get("format", "MP4"),
            "url": s.get("url"),
            "size": s.get("size"),
            "codec": s.get("codecName"),
        }
        for s in (data.get("streams") or [])
    ]
    return {
        "subject_id": subject_id,
        "se": stream["resolved_se"],
        "ep": stream["resolved_ep"],
        "has_resource": data.get("hasResource", False),
        "referer": stream["referer"],
        "sources": sources,
        "hls": data.get("hls") or [],
        "dash": data.get("dash") or [],
    }


@router.get("/api/stream/{subject_id}/captions")
async def get_captions(subject_id: str, detail_path: str, se: int = 0, ep: int = 0):
    captions = await upstream.resolve_captions(subject_id, detail_path, se, ep)
    return {"subject_id": subject_id, "count": len(captions), "captions": captions}


@router.get("/api/stream/{subject_id}/proxy")
async def proxy_stream(
    subject_id: str,
    request: Request,
    detail_path: str,
    se: int = 0,
    ep: int = 0,
    quality: str = "best",
):
    stream = await upstream.resolve_stream(subject_id, detail_path, se, ep)
    sources = stream["data"].get("streams") or []
    if not sources:
        raise HTTPException(status_code=404, detail="No MP4 stream available")

    picked = sources[0]
    if quality != "best":
        for s in sources:
            if quality in str(s.get("resolutions", "")):
                picked = s
                break

    url = picked.get("url")
    if not url:
        raise HTTPException(status_code=404, detail="Stream URL missing")

    req_headers = {**PLAYER_HEADERS, "Referer": stream["referer"]}
    if rng := request.headers.get("range"):
        req_headers["Range"] = rng

    client = upstream.require_client()
    upstream_req = client.build_request("GET", url, headers=req_headers)
    upstream_resp = await client.send(upstream_req, stream=True)

    async def stream_iter():
        try:
            async for chunk in upstream_resp.aiter_bytes(chunk_size=65536):
                yield chunk
        finally:
            await upstream_resp.aclose()

    resp_headers = {}
    for h in ("content-type", "content-length", "content-range", "accept-ranges"):
        if val := upstream_resp.headers.get(h):
            resp_headers[h] = val

    return StreamingResponse(stream_iter(), status_code=upstream_resp.status_code, headers=resp_headers)
