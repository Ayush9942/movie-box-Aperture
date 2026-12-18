import { Hono } from "hono";
import {
  DEFAULT_HOST,
  parseNsfwParam,
  SUBJECT_MUSIC,
  SUBJECT_SHORT_TV,
  SUPPORTED_GENRES,
  TAB_ALL,
  TAB_ANIME,
  TAB_MOVIES,
  TAB_TV,
} from "../config.js";
import { filterItems, type NormalizedSubject } from "../nsfw.js";
import { bffRequest, getHomeOperatingList, normalizeSubject } from "../upstream.js";
import { fetchWebRoute } from "../webPages.js";

export const catalogRoutes = new Hono();

async function filterCatalog(
  tabId: number,
  page = 1,
  perPage = 24,
  sort = "HOT",
  genre = "ALL",
  country = "ALL",
  year = "ALL",
  language = "ALL"
): Promise<NormalizedSubject[]> {
  const data = await bffRequest("/subject/filter", "POST", {
    tabId,
    filter: { sort, genre, country, year, language },
    page,
    perPage,
  });
  const inner = data?.data || {};
  const raw = inner.items || inner.subjects || [];
  return raw.map(normalizeSubject);
}

catalogRoutes.get("/genres", (c) => c.json({ genres: SUPPORTED_GENRES }));

catalogRoutes.get("/discover", async (c) => {
  const category = (c.req.query("category") || "all").toLowerCase();
  const sort = c.req.query("sort") || "HOT";
  const genre = c.req.query("genre") || "ALL";
  const country = c.req.query("country") || "ALL";
  const year = c.req.query("year") || "ALL";
  const language = c.req.query("language") || "ALL";
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));

  const tabMap: Record<string, number> = { all: TAB_ALL, movies: TAB_MOVIES, tv: TAB_TV, anime: TAB_ANIME };
  const tabId = tabMap[category] ?? TAB_ALL;
  const items = filterItems(
    await filterCatalog(tabId, page, perPage, sort, genre, country, year, language),
    nsfwEnabled
  );
  return c.json({ category, sort, genre, page, nsfw: nsfwEnabled, count: items.length, items });
});

catalogRoutes.get("/trending", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const items = filterItems(await filterCatalog(TAB_ALL, page, perPage, "HOT"), nsfwEnabled);
  return c.json({ category: "trending", page, nsfw: nsfwEnabled, count: items.length, items });
});

catalogRoutes.get("/new-releases", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const items = filterItems(await filterCatalog(TAB_ALL, page, perPage, "NEWEST"), nsfwEnabled);
  return c.json({ category: "new-releases", page, nsfw: nsfwEnabled, count: items.length, items });
});

catalogRoutes.get("/recently-updated", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const webItems = await fetchWebRoute("recently_updated");
  const items = webItems.length > 0 ? webItems : await filterCatalog(TAB_ALL, page, perPage, "NEWEST");
  const filtered = filterItems(items, nsfwEnabled);
  return c.json({ category: "recently-updated", page, nsfw: nsfwEnabled, count: filtered.length, items: filtered });
});

// ── Movies ──────────────────────────────────────────────────────────────────

async function handleMovies(c: any, defaultSort = "HOT") {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const sort = c.req.query("sort") || defaultSort;
  const genre = c.req.query("genre") || "ALL";
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));

  let items = await filterCatalog(TAB_MOVIES, page, perPage, sort, genre);
  if (items.length === 0 && page === 1 && genre === "ALL") {
    items = await fetchWebRoute("movies");
  }
  const filtered = filterItems(items, nsfwEnabled);
  return c.json({ category: "movies", page, sort, genre, nsfw: nsfwEnabled, count: filtered.length, items: filtered });
}

catalogRoutes.get("/movies", (c) => handleMovies(c, "HOT"));
catalogRoutes.get("/movies/popular", (c) => handleMovies(c, "HOT"));
catalogRoutes.get("/movies/new", (c) => handleMovies(c, "NEWEST"));
catalogRoutes.get("/movies/top-rated", (c) => handleMovies(c, "RATING"));

// ── TV Shows, Dramas & Short TV ─────────────────────────────────────────────

catalogRoutes.get("/tv-series", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const sort = c.req.query("sort") || "HOT";
  const genre = c.req.query("genre") || "ALL";
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));

  let items = await filterCatalog(TAB_TV, page, perPage, sort, genre);
  if (items.length === 0 && page === 1 && genre === "ALL") {
    items = await fetchWebRoute("tv_series");
  }
  const filtered = filterItems(items, nsfwEnabled);
  return c.json({ category: "tv-series", page, sort, genre, nsfw: nsfwEnabled, count: filtered.length, items: filtered });
});

catalogRoutes.get("/dramas/kdrama", async (c) => {
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const ops = await getHomeOperatingList(DEFAULT_HOST);
  let items: NormalizedSubject[] = [];
  for (const op of ops) {
    if (String(op.title || "").toLowerCase().includes("k-drama")) {
      items.push(...(op.subjects || []).map(normalizeSubject));
    }
  }
  if (items.length === 0) items = await filterCatalog(TAB_TV, 1, 24, "HOT", "ALL", "Korea");
  const filtered = filterItems(items, nsfwEnabled);
  return c.json({ category: "kdrama", nsfw: nsfwEnabled, count: filtered.length, items: filtered });
});

catalogRoutes.get("/dramas/cdrama", async (c) => {
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const ops = await getHomeOperatingList(DEFAULT_HOST);
  let items: NormalizedSubject[] = [];
  for (const op of ops) {
    if (String(op.title || "").toLowerCase().includes("c-drama")) {
      items.push(...(op.subjects || []).map(normalizeSubject));
    }
  }
  if (items.length === 0) items = await filterCatalog(TAB_TV, 1, 24, "HOT", "ALL", "China");
  const filtered = filterItems(items, nsfwEnabled);
  return c.json({ category: "cdrama", nsfw: nsfwEnabled, count: filtered.length, items: filtered });
});

catalogRoutes.get("/short-tv", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 20);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));

  const webItems = page === 1 ? await fetchWebRoute("short_tv") : [];
  if (webItems.length > 0) {
    const filtered = filterItems(webItems, nsfwEnabled);
    return c.json({ category: "short-tv", page, nsfw: nsfwEnabled, count: filtered.length, items: filtered });
  }

  const data = await bffRequest("/subject/search", "POST", {
    keyword: "drama",
    page,
    perPage,
    subjectType: SUBJECT_SHORT_TV,
  });
  const raw = data?.data?.items || [];
  const filtered = filterItems(raw.map(normalizeSubject), nsfwEnabled);
  return c.json({ category: "short-tv", page, nsfw: nsfwEnabled, count: filtered.length, items: filtered });
});

// ── Anime & Anime Series ────────────────────────────────────────────────────

async function resolveAnimeSeries(page: number, perPage: number, nsfwEnabled: boolean) {
  const [webItems, animTv, searchRes] = await Promise.allSettled([
    fetchWebRoute("animated_series"),
    filterCatalog(TAB_TV, page, perPage, "HOT", "Animation"),
    bffRequest("/subject/search", "POST", {
      keyword: "anime",
      page,
      perPage,
      subjectType: 2,
    }),
  ]);

  const combined: NormalizedSubject[] = [];
  const seen = new Set<string>();
  const addUnique = (list: NormalizedSubject[]) => {
    for (const item of list) {
      if (item.subject_id && !seen.has(item.subject_id)) {
        seen.add(item.subject_id);
        combined.push(item);
      }
    }
  };

  if (webItems.status === "fulfilled") addUnique(webItems.value);
  if (animTv.status === "fulfilled") addUnique(animTv.value);
  if (searchRes.status === "fulfilled") {
    const raw = searchRes.value?.data?.items || [];
    addUnique(raw.map(normalizeSubject));
  }

  return filterItems(combined, nsfwEnabled);
}

catalogRoutes.get("/anime", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));

  const [series, trending, newest, movies, ops] = await Promise.allSettled([
    resolveAnimeSeries(page, perPage, nsfwEnabled),
    filterCatalog(TAB_ANIME, page, perPage, "HOT"),
    filterCatalog(TAB_ANIME, page, perPage, "NEWEST"),
    filterCatalog(TAB_MOVIES, page, perPage, "HOT", "Animation"),
    getHomeOperatingList(DEFAULT_HOST),
  ]);

  const seriesItems = series.status === "fulfilled" ? series.value : [];
  const trendingItems = trending.status === "fulfilled" ? filterItems(trending.value, nsfwEnabled) : [];
  const newestItems = newest.status === "fulfilled" ? filterItems(newest.value, nsfwEnabled) : [];
  const movieItems = movies.status === "fulfilled" ? filterItems(movies.value, nsfwEnabled) : [];

  const topAnime: NormalizedSubject[] = [];
  if (ops.status === "fulfilled") {
    for (const op of ops.value) {
      if (String(op.title || "").toLowerCase().includes("anime")) {
        topAnime.push(...(op.subjects || []).map(normalizeSubject));
      }
    }
  }
  const filteredTop = filterItems(topAnime, nsfwEnabled);

  return c.json({
    category: "anime",
    page,
    nsfw: nsfwEnabled,
    sections: [
      { section: "Popular Anime Series", count: seriesItems.length, items: seriesItems },
      { section: "Trending Anime", count: trendingItems.length, items: trendingItems },
      { section: "New Anime Releases", count: newestItems.length, items: newestItems },
      { section: "Anime Movies", count: movieItems.length, items: movieItems },
      { section: "Featured Top Anime", count: filteredTop.length, items: filteredTop },
    ],
  });
});

catalogRoutes.get("/anime/series", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const items = await resolveAnimeSeries(page, perPage, nsfwEnabled);
  return c.json({ category: "anime-series", page, nsfw: nsfwEnabled, count: items.length, items });
});

catalogRoutes.get("/anime/movies", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const items = filterItems(await filterCatalog(TAB_MOVIES, page, perPage, "HOT", "Animation"), nsfwEnabled);
  return c.json({ category: "anime-movies", page, nsfw: nsfwEnabled, count: items.length, items });
});

catalogRoutes.get("/anime/trending", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const items = filterItems(await filterCatalog(TAB_ANIME, page, perPage, "HOT"), nsfwEnabled);
  return c.json({ category: "anime-trending", page, nsfw: nsfwEnabled, count: items.length, items });
});

catalogRoutes.get("/anime/new", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const items = filterItems(await filterCatalog(TAB_ANIME, page, perPage, "NEWEST"), nsfwEnabled);
  return c.json({ category: "anime-new", page, nsfw: nsfwEnabled, count: items.length, items });
});

catalogRoutes.get("/anime/search", async (c) => {
  const q = c.req.query("q") || "";
  if (!q.trim()) return c.json({ detail: "Query parameter 'q' is required" }, 400);
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 20);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));

  const data = await bffRequest("/subject/search", "POST", { keyword: q, page, perPage });
  const raw: any[] = data?.data?.items || [];
  const items = raw
    .filter((s) => [2, 5, 10].includes(Number(s.subjectType)) || String(s.genre || "").toLowerCase().includes("anim"))
    .map(normalizeSubject);
  const filtered = filterItems(items, nsfwEnabled);
  return c.json({ query: q, page, nsfw: nsfwEnabled, count: filtered.length, items: filtered });
});

// ── Music, Documentaries & Live Sports ──────────────────────────────────────

catalogRoutes.get("/music", async (c) => {
  const q = c.req.query("q") || "music";
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 20);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));

  const data = await bffRequest("/subject/search", "POST", {
    keyword: q,
    page,
    perPage,
    subjectType: SUBJECT_MUSIC,
  });
  const raw = data?.data?.items || [];
  const items = filterItems(raw.map(normalizeSubject), nsfwEnabled);
  return c.json({ category: "music", page, nsfw: nsfwEnabled, count: items.length, items });
});

catalogRoutes.get("/documentaries", async (c) => {
  const page = Number(c.req.query("page") || 1);
  const perPage = Number(c.req.query("per_page") || 24);
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const items = filterItems(await filterCatalog(TAB_ALL, page, perPage, "HOT", "Documentary"), nsfwEnabled);
  return c.json({ category: "documentaries", page, nsfw: nsfwEnabled, count: items.length, items });
});

catalogRoutes.get("/sports", async (c) => {
  const host = c.req.query("host") || DEFAULT_HOST;
  const [ops, webSports] = await Promise.all([
    getHomeOperatingList(host),
    fetchWebRoute("sports"),
  ]);
  const sports = ops.filter((op) => op.type === "SPORT_LIVE");
  return c.json({ category: "sports", count: sports.length + webSports.length, sections: sports, items: webSports });
});
