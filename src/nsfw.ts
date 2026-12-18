const NSFW_RATINGS = new Set(["NC-17", "X", "XXX", "R18", "18+", "ADULT", "EROTIC"]);
const NSFW_KEYWORDS =
  /\b(hentai|erotic|erotica|porn|pornography|xxx|nsfw|18\+|adult\s+only|uncensored\s+18|softcore|hardcore)\b/i;

export interface NormalizedSubject {
  subject_id: string;
  slug: string;
  title: string;
  subject_type: number;
  poster_url: string;
  backdrop_url: string;
  release_date: string;
  year: string;
  rating: string;
  content_rating: string;
  genre: string;
  badge: string;
  description: string;
  is_nsfw: boolean;
}

export function isNsfwRaw(sub: Record<string, unknown>): boolean {
  const rating = String(sub.contentRating ?? "").trim().toUpperCase();
  if (NSFW_RATINGS.has(rating)) return true;

  const restrictLevel = String(sub.restrictLevel ?? "").trim().toUpperCase();
  if (NSFW_RATINGS.has(restrictLevel) || restrictLevel === "ADULT" || restrictLevel === "HIGH") {
    return true;
  }

  const combined = `${sub.genre ?? ""} ${sub.title ?? ""} ${sub.description ?? ""} ${sub.tag ?? ""}`;
  return NSFW_KEYWORDS.test(combined);
}

export function filterItems<T extends { is_nsfw?: boolean }>(items: T[], includeNsfw: boolean): T[] {
  if (includeNsfw) return items;
  return items.filter((item) => !item.is_nsfw);
}

export function filterSections<T extends { items: Array<{ is_nsfw?: boolean }>; count?: number }>(
  sections: T[],
  includeNsfw: boolean
): T[] {
  if (includeNsfw) return sections;
  const out: T[] = [];
  for (const sec of sections) {
    const filtered = filterItems(sec.items, false);
    if (filtered.length > 0) {
      out.push({ ...sec, count: filtered.length, items: filtered });
    }
  }
  return out;
}
