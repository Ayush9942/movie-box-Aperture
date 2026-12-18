import {
  API_BASE,
  DEFAULT_HEADERS,
  DEFAULT_HOST,
  DOMAIN_TTL_MS,
  HOME_CACHE_TTL_MS,
  HOME_STALE_TTL_MS,
  KNOWN_HOSTS,
  REQUEST_TIMEOUT_MS,
  STREAM_CACHE_TTL_MS,
  USER_AGENT,
} from "./config.js";
import { isNsfwRaw, type NormalizedSubject } from "./nsfw.js";

export class UpstreamError extends Error {
  constructor(
    public status: number,
    message: string
  ) {
    super(message);
  }
}

const bearerTokens = new Map<string, string>();
const homeCache = new Map<string, { ops: any[]; freshUntil: number; staleUntil: number }>();
const homeRefreshing = new Set<string>();
const streamCache = new Map<string, { value: ResolvedStream; expiresAt: number }>();
const hostFailures = new Map<string, { count: number; cooldownUntil: number }>();
let domainCache: { value: string | null; expiresAt: number } = { value: null, expiresAt: 0 };

export interface ResolvedStream {
  domain: string;
  referer: string;
  data: Record<string, any>;
  resolved_se: number;
  resolved_ep: number;
}

function addHostParam(path: string, host: string): string {
  const [base, query = ""] = path.split("?", 2);
  const params = query
    .split("&")
    .filter((p) => p && !p.startsWith("host="));
  params.push(`host=${encodeURIComponent(host)}`);
  return `${base}?${params.join("&")}`;
}

function extractToken(resp: Response): string | null {
  const xUser = resp.headers.get("x-user");
  if (xUser) {
    try {
      const parsed = JSON.parse(xUser);
      if (parsed?.token) return String(parsed.token);
    } catch {
      // ignore malformed header
    }
  }
  const cookie = resp.headers.get("set-cookie") || "";
  const match = /token=([^;]+)/.exec(cookie);
  return match ? match[1] : null;
}

async function fetchToken(host: string): Promise<string> {
  try {
    const resp = await fetch(`${API_BASE}/home?host=${encodeURIComponent(host)}`, {
      headers: {
        "User-Agent": USER_AGENT,
        Referer: `https://${host}/`,
        Origin: `https://${host}`,
      },
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
    if (resp.ok) {
      const tok = extractToken(resp);
      if (tok) {
        bearerTokens.set(host, tok);
        return tok;
      }
    }
  } catch {
    // fallback handled by caller
  }
  return "";
}

async function getBearerToken(host: string): Promise<string> {
  return bearerTokens.get(host) || fetchToken(host);
}

function orderedHosts(preferred?: string): string[] {
  const now = Date.now();
  const pool = preferred
    ? [preferred, ...KNOWN_HOSTS.filter((h) => h !== preferred)]
    : [...KNOWN_HOSTS];

  const healthy: string[] = [];
  const cooling: string[] = [];
  for (const h of pool) {
    const st = hostFailures.get(h);
    if (st && st.count >= 3 && now < st.cooldownUntil) {
      cooling.push(h);
    } else {
      healthy.push(h);
    }
  }
  return [...healthy, ...cooling];
}

export async function bffRequest(
  path: string,
  method: "GET" | "POST" = "GET",
  payload?: Record<string, unknown>,
  preferredHost?: string
): Promise<any> {
  let lastErr = "unknown";

  for (const host of orderedHosts(preferredHost)) {
    const isHomeCall = path.split("?", 1)[0] === "/home";
    let token = isHomeCall ? (bearerTokens.get(host) || "") : await getBearerToken(host);

    const buildHeaders = (tok: string): Record<string, string> => {
      const hdrs: Record<string, string> = {
        ...DEFAULT_HEADERS,
        Referer: `https://${host}/`,
        Origin: `https://${host}`,
      };
      if (tok) hdrs.Authorization = `Bearer ${tok}`;
      return hdrs;
    };

    const url = `${API_BASE}${addHostParam(path, host)}`;
    const body = method === "POST" && payload ? JSON.stringify(payload) : undefined;

    try {
      let resp = await fetch(url, {
        method,
        headers: buildHeaders(token),
        body,
        signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
      });

      const rotated = extractToken(resp);
      if (rotated) bearerTokens.set(host, rotated);

      let text = await resp.text();
      const isAuthFail =
        resp.status === 401 ||
        (resp.status === 400 && text.toLowerCase().includes("invalid token"));

      if (isAuthFail) {
        bearerTokens.delete(host);
        token = await fetchToken(host);
        if (token) {
          resp = await fetch(url, {
            method,
            headers: buildHeaders(token),
            body,
            signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
          });
          const rotated2 = extractToken(resp);
          if (rotated2) bearerTokens.set(host, rotated2);
          text = await resp.text();
        }
      }

      if (!resp.ok) {
        lastErr = `${host}: HTTP ${resp.status}`;
        const prev = hostFailures.get(host)?.count || 0;
        hostFailures.set(host, { count: prev + 1, cooldownUntil: Date.now() + 60_000 });
        continue;
      }

      hostFailures.delete(host);
      return JSON.parse(text);
    } catch (err: any) {
      lastErr = `${host}: ${err?.message || String(err)}`;
      const prev = hostFailures.get(host)?.count || 0;
      hostFailures.set(host, { count: prev + 1, cooldownUntil: Date.now() + 60_000 });
    }
  }

  throw new UpstreamError(502, `All upstream hosts failed (${lastErr})`);
}

async function refreshHomeCache(host: string): Promise<any[]> {
  const data = await bffRequest("/home", "GET", undefined, host);
  const ops = data?.data?.operatingList || [];
  const now = Date.now();
  homeCache.set(host, {
    ops,
    freshUntil: now + HOME_CACHE_TTL_MS,
    staleUntil: now + HOME_STALE_TTL_MS,
  });
  return ops;
}

export async function backgroundRefreshHome(host = DEFAULT_HOST): Promise<void> {
  if (homeRefreshing.has(host)) return;
  homeRefreshing.add(host);
  try {
    await refreshHomeCache(host);
  } catch {
    // non-fatal background refresh
  } finally {
    homeRefreshing.delete(host);
  }
}

export async function getHomeOperatingList(host = DEFAULT_HOST): Promise<any[]> {
  const now = Date.now();
  const cached = homeCache.get(host);
  if (cached) {
    if (now < cached.freshUntil) return cached.ops;
    if (now < cached.staleUntil) {
      void backgroundRefreshHome(host);
      return cached.ops;
    }
  }
  return refreshHomeCache(host);
}

export async function getPlayerDomain(forceRefresh = false): Promise<string> {
  const now = Date.now();
  if (!forceRefresh && domainCache.value && now < domainCache.expiresAt) {
    return domainCache.value;
  }
  const data = await bffRequest("/media-player/get-domain");
  const domain = String(data?.data || "https://netfilm.world").replace(/\/+$/, "");
  domainCache = { value: domain, expiresAt: now + DOMAIN_TTL_MS };
  return domain;
}

export async function resolveStream(
  subjectId: string,
  detailPath: string,
  se = 0,
  ep = 0
): Promise<ResolvedStream> {
  const key = `${subjectId}:${detailPath}:${se}:${ep}`;
  const now = Date.now();
  const cached = streamCache.get(key);
  if (cached && now < cached.expiresAt) return cached.value;

  const domain = await getPlayerDomain();
  const referer = `${domain}/spa/videoPlayPage/movies/${detailPath}?id=${subjectId}&type=/movie/detail&detailSe=${se}&detailEp=${ep}&lang=en`;
  const token = await getBearerToken(DEFAULT_HOST);
  const headers: Record<string, string> = {
    "User-Agent": USER_AGENT,
    Referer: referer,
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  const url = `${API_BASE}/subject/play?subjectId=${encodeURIComponent(subjectId)}&se=${se}&ep=${ep}&detailPath=${encodeURIComponent(detailPath)}&host=${encodeURIComponent(DEFAULT_HOST)}`;
  const resp = await fetch(url, { headers, signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
  if (!resp.ok) {
    throw new UpstreamError(502, `Upstream player HTTP ${resp.status}`);
  }

  let data: Record<string, any> = ((await resp.json()) as any)?.data || {};
  let resolvedSe = se;
  let resolvedEp = ep;

  if (!data.hasResource && (se !== 0 || ep !== 0)) {
    const fbUrl = `${API_BASE}/subject/play?subjectId=${encodeURIComponent(subjectId)}&se=0&ep=0&detailPath=${encodeURIComponent(detailPath)}&host=${encodeURIComponent(DEFAULT_HOST)}`;
    const fbResp = await fetch(fbUrl, { headers, signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
    if (fbResp.ok) {
      const fbData: Record<string, any> = ((await fbResp.json()) as any)?.data || {};
      if (fbData.hasResource) {
        data = fbData;
        resolvedSe = 0;
        resolvedEp = 0;
      }
    }
  }

  const result: ResolvedStream = { domain, referer, data, resolved_se: resolvedSe, resolved_ep: resolvedEp };
  streamCache.set(key, { value: result, expiresAt: now + STREAM_CACHE_TTL_MS });
  return result;
}

export async function resolveCaptions(
  subjectId: string,
  detailPath: string,
  se = 0,
  ep = 0
): Promise<any[]> {
  const stream = await resolveStream(subjectId, detailPath, se, ep);
  const data = stream.data;
  const streams = data.streams || [];
  const dash = data.dash || [];

  let streamId: string | undefined;
  let fmt = "MP4";
  if (streams.length > 0) {
    streamId = streams[0].id;
    fmt = streams[0].format || "MP4";
  } else if (dash.length > 0) {
    streamId = dash[0].id;
    fmt = dash[0].format || "DASH";
  }
  if (!streamId) return [];

  const resp = await bffRequest(
    `/subject/caption?format=${encodeURIComponent(fmt)}&id=${encodeURIComponent(streamId)}&subjectId=${encodeURIComponent(subjectId)}&detailPath=${encodeURIComponent(detailPath)}`
  );
  const inner = resp?.data || {};
  return Array.isArray(inner) ? inner : inner.captions || [];
}

export function normalizeSubject(sub: Record<string, any>): NormalizedSubject {
  const cover = (sub.cover as Record<string, any>) || {};
  const stills = (sub.stills as Record<string, any>) || {};
  const releaseDate = String(sub.releaseDate || "");
  return {
    subject_id: String(sub.subjectId || ""),
    slug: String(sub.detailPath || ""),
    title: String(sub.title || ""),
    subject_type: Number(sub.subjectType || 0),
    poster_url: String(cover.url || ""),
    backdrop_url: String(stills.url || cover.url || ""),
    release_date: releaseDate,
    year: releaseDate.slice(0, 4),
    rating: String(sub.imdbRatingValue || ""),
    content_rating: String(sub.contentRating || ""),
    genre: String(sub.genre || ""),
    badge: String(sub.corner || ""),
    description: String(sub.description || ""),
    is_nsfw: isNsfwRaw(sub),
  };
}
