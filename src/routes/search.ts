import { Hono } from "hono";
import { DEFAULT_HOST, parseNsfwParam } from "../config.js";
import { filterItems, isNsfwRaw } from "../nsfw.js";
import { bffRequest, normalizeSubject } from "../upstream.js";

export const searchRoutes = new Hono();

searchRoutes.get("/search", async (c) => {
  const q = c.req.query("q") || "";
  if (!q.trim()) return c.json({ detail: "Query parameter 'q' is required" }, 400);
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 20);
  const subjectType = Number(c.req.query("subject_type") || 0);
  const host = c.req.query("host") || DEFAULT_HOST;
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));

  const payload: Record<string, unknown> = { keyword: q, page, perPage };
  if (subjectType > 0) payload.subjectType = subjectType;

  const data = await bffRequest("/subject/search", "POST", payload, host);
  const inner = data?.data || {};
  const raw = inner.items || inner.list || [];
  const items = filterItems(raw.map(normalizeSubject), nsfwEnabled);
  const pager = inner.pager || {};

  return c.json({
    query: q,
    page,
    nsfw: nsfwEnabled,
    has_more: Boolean(pager.hasMore),
    total: pager.totalCount || items.length,
    items,
  });
});

searchRoutes.get("/search/suggest", async (c) => {
  const q = c.req.query("q") || "";
  if (!q.trim()) return c.json({ detail: "Query parameter 'q' is required" }, 400);
  const host = c.req.query("host") || DEFAULT_HOST;

  const data = await bffRequest("/subject/search-suggest", "POST", { keyword: q, perPage: 10 }, host);
  const inner = data?.data || {};
  const raw = inner.items || inner.list || [];
  const suggestions: string[] = [];
  for (const item of raw) {
    const t = item?.subject?.title || item?.word || item?.title;
    if (t && !suggestions.includes(t)) suggestions.push(t);
  }
  return c.json({ query: q, suggestions });
});

searchRoutes.get("/detail/:slug", async (c) => {
  const slug = c.req.param("slug");
  const host = c.req.query("host") || DEFAULT_HOST;
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));

  const resp = await bffRequest(`/detail?detailPath=${encodeURIComponent(slug)}`, "GET", undefined, host);
  const subj = resp?.data?.subject || {};
  const isNsfw = Object.keys(subj).length > 0 ? isNsfwRaw(subj) : false;
  if (isNsfw && !nsfwEnabled) {
    return c.json({ detail: "NSFW content is disabled. Pass ?nsfw=true to view." }, 451);
  }
  return c.json({ ...resp, is_nsfw: isNsfw });
});

searchRoutes.get("/detail/:slug/episodes", async (c) => {
  const slug = c.req.param("slug");
  const host = c.req.query("host") || DEFAULT_HOST;
  const resp = await bffRequest(`/detail?detailPath=${encodeURIComponent(slug)}`, "GET", undefined, host);
  const data = resp?.data || {};
  const subj = data.subject || {};
  const seasons = data.resource?.seasons || [];

  return c.json({
    subject_id: subj.subjectId,
    title: subj.title,
    seasons: seasons.map((s: any) => ({
      season: s.se,
      episode_count: s.maxEp,
      resolutions: (s.resolutions || []).map((r: any) => r.resolution),
    })),
  });
});

searchRoutes.get("/detail/:slug/cast", async (c) => {
  const slug = c.req.param("slug");
  const host = c.req.query("host") || DEFAULT_HOST;
  const resp = await bffRequest(`/detail?detailPath=${encodeURIComponent(slug)}`, "GET", undefined, host);
  return c.json({ slug, cast: resp?.data?.stars || [] });
});
