import { HOME_CACHE_TTL_MS, REQUEST_TIMEOUT_MS, USER_AGENT, WEB_BASE } from "./config.js";
import type { NormalizedSubject } from "./nsfw.js";
import { normalizeSubject } from "./upstream.js";

export const WEB_ROUTES = {
  home: "/",
  movies: "/web/movie",
  tv_series: "/web/tv-series",
  animated_series: "/web/animated-series",
  short_tv: "/web/short-tv",
  sports: "/sports",
  recently_updated: "/recently-updated",
} as const;

export type WebRouteKey = keyof typeof WEB_ROUTES;

const pageCache = new Map<string, { items: NormalizedSubject[]; expiresAt: number }>();

function resolveRef(arr: unknown[], val: unknown): unknown {
  if (typeof val === "number" && Number.isInteger(val) && val >= 0 && val < arr.length) {
    return arr[val];
  }
  return val;
}

export function extractSubjectsFromNuxt(html: string): NormalizedSubject[] {
  const match = /<script[^>]*id="__NUXT_DATA__"[^>]*>([\s\S]*?)<\/script>/.exec(html);
  if (!match) return [];

  let arr: unknown[];
  try {
    const parsed = JSON.parse(match[1]);
    if (!Array.isArray(parsed)) return [];
    arr = parsed;
  } catch {
    return [];
  }

  const subjects: NormalizedSubject[] = [];
  const seen = new Set<string>();

  for (const item of arr) {
    if (!item || typeof item !== "object" || Array.isArray(item)) continue;
    const rec = item as Record<string, unknown>;
    if (!("subjectId" in rec) || !("title" in rec)) continue;

    const sid = String(resolveRef(arr, rec.subjectId) ?? "");
    const title = resolveRef(arr, rec.title);
    if (!sid || seen.has(sid) || typeof title !== "string" || !title.trim()) continue;
    seen.add(sid);

    const coverRaw = resolveRef(arr, rec.cover);
    const coverUrl =
      coverRaw && typeof coverRaw === "object"
        ? resolveRef(arr, (coverRaw as Record<string, unknown>).url)
        : "";
    const stillsRaw = resolveRef(arr, rec.stills);
    const stillsUrl =
      stillsRaw && typeof stillsRaw === "object"
        ? resolveRef(arr, (stillsRaw as Record<string, unknown>).url)
        : "";

    subjects.push(
      normalizeSubject({
        subjectId: sid,
        detailPath: resolveRef(arr, rec.detailPath) ?? "",
        title,
        subjectType: resolveRef(arr, rec.subjectType) ?? 0,
        cover: { url: coverUrl ?? "" },
        stills: { url: stillsUrl ?? "" },
        releaseDate: String(resolveRef(arr, rec.releaseDate) ?? ""),
        imdbRatingValue: String(resolveRef(arr, rec.imdbRatingValue) ?? ""),
        contentRating: String(resolveRef(arr, rec.contentRating) ?? ""),
        genre: String(resolveRef(arr, rec.genre) ?? ""),
        corner: String(resolveRef(arr, rec.corner) ?? ""),
        description: String(resolveRef(arr, rec.description) ?? ""),
      })
    );
  }
  return subjects;
}

export async function fetchWebRoute(routeKey: WebRouteKey): Promise<NormalizedSubject[]> {
  const path = WEB_ROUTES[routeKey];
  const now = Date.now();
  const cached = pageCache.get(path);
  if (cached && now < cached.expiresAt) return cached.items;

  try {
    const resp = await fetch(`${WEB_BASE}${path}`, {
      headers: { "User-Agent": USER_AGENT, Accept: "text/html" },
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
    if (resp.ok) {
      const html = await resp.text();
      const items = extractSubjectsFromNuxt(html);
      if (items.length > 0) {
        pageCache.set(path, { items, expiresAt: now + HOME_CACHE_TTL_MS });
        return items;
      }
    }
  } catch {
    // caller falls back to BFF JSON API
  }
  return [];
}
