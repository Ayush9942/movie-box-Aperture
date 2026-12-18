import { Hono } from "hono";
import { DEFAULT_HOST, parseNsfwParam } from "../config.js";
import { filterItems, filterSections, isNsfwRaw } from "../nsfw.js";
import { getHomeOperatingList, normalizeSubject } from "../upstream.js";
import { fetchWebRoute } from "../webPages.js";

export const homeRoutes = new Hono();

async function buildHomePayload(host: string, nsfwEnabled: boolean) {
  const ops = await getHomeOperatingList(host);
  const sections: Array<{ section: string; type: string; count: number; items: any[] }> = [];

  for (const op of ops) {
    const opType = op.type;
    const title = op.title || "Featured";
    if (opType === "BANNER") {
      const items = ((op.banner?.items as any[]) || []).map((b) => {
        const subj = b.subject || {};
        return {
          subject_id: String(subj.subjectId || b.subjectId || ""),
          slug: subj.detailPath || b.detailPath || "",
          title: subj.title || b.title || "",
          poster_url: subj.cover?.url || b.image?.url || "",
          backdrop_url: b.image?.url || "",
          is_nsfw: Object.keys(subj).length > 0 ? isNsfwRaw(subj) : false,
        };
      });
      sections.push({ section: "Banner", type: opType, count: items.length, items });
    } else if (
      opType === "SUBJECTS_MOVIE" ||
      opType === "SUBJECTS_TV" ||
      opType === "SUBJECTS_ANIMATION" ||
      opType === "APPOINTMENT_LIST"
    ) {
      const items = ((op.subjects as any[]) || []).map(normalizeSubject);
      if (items.length > 0) {
        sections.push({ section: title, type: opType, count: items.length, items });
      }
    }
  }

  let filtered = filterSections(sections, nsfwEnabled);
  if (filtered.length === 0) {
    const webItems = filterItems(await fetchWebRoute("home"), nsfwEnabled);
    if (webItems.length > 0) {
      filtered = [{ section: "Featured", type: "WEB_HOME", count: webItems.length, items: webItems }];
    }
  }

  return { status: "success", host, nsfw: nsfwEnabled, sections: filtered };
}

homeRoutes.get("/home", async (c) => {
  const host = c.req.query("host") || DEFAULT_HOST;
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  return c.json(await buildHomePayload(host, nsfwEnabled));
});

homeRoutes.get("/home/all", async (c) => {
  const host = c.req.query("host") || DEFAULT_HOST;
  const dedupe = c.req.query("dedupe") !== "false";
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const homeData = await buildHomePayload(host, nsfwEnabled);

  const items: any[] = [];
  const seen = new Set<string>();
  for (const sec of homeData.sections) {
    for (const item of sec.items) {
      if (!item.subject_id) continue;
      if (dedupe && seen.has(item.subject_id)) continue;
      seen.add(item.subject_id);
      items.push(item);
    }
  }
  return c.json({ host, nsfw: nsfwEnabled, count: items.length, items });
});

homeRoutes.get("/sections", async (c) => {
  const host = c.req.query("host") || DEFAULT_HOST;
  const ops = await getHomeOperatingList(host);
  return c.json({
    host,
    sections: ops.map((op) => ({
      title: op.title || "",
      type: op.type || "",
      count: (op.subjects || []).length,
    })),
  });
});

homeRoutes.get("/browse/:section", async (c) => {
  const section = c.req.param("section");
  const host = c.req.query("host") || DEFAULT_HOST;
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const homeData = await buildHomePayload(host, nsfwEnabled);
  const matched = homeData.sections.filter((s) =>
    s.section.toLowerCase().includes(section.toLowerCase())
  );
  if (matched.length === 0) {
    return c.json({ detail: `Section matching '${section}' not found` }, 404);
  }
  return c.json({ query: section, nsfw: nsfwEnabled, sections: matched });
});

homeRoutes.get("/coming-soon", async (c) => {
  const host = c.req.query("host") || DEFAULT_HOST;
  const nsfwEnabled = parseNsfwParam(c.req.query("nsfw"));
  const ops = await getHomeOperatingList(host);
  const items: any[] = [];
  for (const op of ops) {
    if (op.type === "APPOINTMENT_LIST" || String(op.title || "").toLowerCase().includes("coming soon")) {
      for (const s of op.subjects || []) items.push(normalizeSubject(s));
    }
  }
  const filtered = filterItems(items, nsfwEnabled);
  return c.json({ category: "coming-soon", nsfw: nsfwEnabled, count: filtered.length, items: filtered });
});
