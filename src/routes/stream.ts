import { Hono } from "hono";
import { USER_AGENT } from "../config.js";
import { resolveCaptions, resolveStream } from "../upstream.js";

export const streamRoutes = new Hono();

streamRoutes.get("/api/stream/:subjectId", async (c) => {
  const subjectId = c.req.param("subjectId");
  const detailPath = c.req.query("detail_path") || "";
  if (!detailPath) return c.json({ detail: "Query parameter 'detail_path' is required" }, 400);

  const se = Number(c.req.query("se") || 0);
  const ep = Number(c.req.query("ep") || 0);
  const stream = await resolveStream(subjectId, detailPath, se, ep);
  const data = stream.data;

  const sources = ((data.streams as any[]) || []).map((s) => ({
    id: s.id,
    quality: s.resolutions ? `${s.resolutions}p` : "Auto",
    format: s.format || "MP4",
    url: s.url,
    size: s.size,
    codec: s.codecName,
  }));

  return c.json({
    subject_id: subjectId,
    se: stream.resolved_se,
    ep: stream.resolved_ep,
    has_resource: Boolean(data.hasResource),
    referer: stream.referer,
    sources,
    hls: data.hls || [],
    dash: data.dash || [],
  });
});

streamRoutes.get("/api/stream/:subjectId/captions", async (c) => {
  const subjectId = c.req.param("subjectId");
  const detailPath = c.req.query("detail_path") || "";
  if (!detailPath) return c.json({ detail: "Query parameter 'detail_path' is required" }, 400);

  const se = Number(c.req.query("se") || 0);
  const ep = Number(c.req.query("ep") || 0);
  const captions = await resolveCaptions(subjectId, detailPath, se, ep);
  return c.json({ subject_id: subjectId, count: captions.length, captions });
});

streamRoutes.get("/api/stream/:subjectId/proxy", async (c) => {
  const subjectId = c.req.param("subjectId");
  const detailPath = c.req.query("detail_path") || "";
  if (!detailPath) return c.json({ detail: "Query parameter 'detail_path' is required" }, 400);

  const se = Number(c.req.query("se") || 0);
  const ep = Number(c.req.query("ep") || 0);
  const quality = c.req.query("quality") || "best";

  const stream = await resolveStream(subjectId, detailPath, se, ep);
  const sources: any[] = stream.data.streams || [];
  if (sources.length === 0) return c.json({ detail: "No MP4 stream available" }, 404);

  let picked = sources[0];
  if (quality !== "best") {
    const match = sources.find((s) => String(s.resolutions || "").includes(quality));
    if (match) picked = match;
  }

  const url = picked.url;
  if (!url) return c.json({ detail: "Stream URL missing" }, 404);

  const reqHeaders: Record<string, string> = {
    "User-Agent": USER_AGENT,
    Referer: stream.referer,
  };
  const range = c.req.header("range");
  if (range) reqHeaders.Range = range;

  const upstreamResp = await fetch(url, { headers: reqHeaders });
  const respHeaders = new Headers();
  for (const h of ["content-type", "content-length", "content-range", "accept-ranges"]) {
    const val = upstreamResp.headers.get(h);
    if (val) respHeaders.set(h, val);
  }

  return new Response(upstreamResp.body, {
    status: upstreamResp.status,
    headers: respHeaders,
  });
});
