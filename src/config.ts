export const API_VERSION = "2.0.0";

const env = typeof process !== "undefined" && process.env ? process.env : {};

export const PORT = Number(env.PORT || 8000);
export const BIND_HOST = env.BIND_HOST || "0.0.0.0";
export const REQUEST_TIMEOUT_MS = Number(env.REQUEST_TIMEOUT_MS || 8000);
export const DOMAIN_TTL_MS = Number(env.DOMAIN_TTL_MS || 300_000);
export const HOME_CACHE_TTL_MS = Number(env.HOME_CACHE_TTL_MS || 300_000);
export const HOME_STALE_TTL_MS = Number(env.HOME_STALE_TTL_MS || 1_800_000);
export const STREAM_CACHE_TTL_MS = Number(env.STREAM_CACHE_TTL_MS || 30_000);

export const ALLOW_NSFW_DEFAULT = ["1", "true", "yes"].includes(
  (env.ALLOW_NSFW_DEFAULT || "false").trim().toLowerCase()
);

export const API_BASE = "https://h5-api.aoneroom.com/wefeed-h5api-bff";
export const WEB_BASE = "https://movieboxhd.net";

export const DEFAULT_HOST = env.UPSTREAM_HOST || "movieboxhd.net";
export const KNOWN_HOSTS = (
  env.UPSTREAM_HOSTS ||
  "movieboxhd.net,moviebox.ph,movie-box.co,movieboxonline.net,123moviesfree.club,sflix.film,netnaija.film"
)
  .split(",")
  .map((h) => h.trim())
  .filter(Boolean);

export const TAB_ALL = 0;
export const TAB_MOVIES = 2;
export const TAB_TV = 5;
export const TAB_ANIME = 8;

export const SUBJECT_ALL = 0;
export const SUBJECT_MOVIES = 1;
export const SUBJECT_TV = 2;
export const SUBJECT_EDUCATION = 5;
export const SUBJECT_MUSIC = 6;
export const SUBJECT_SHORT_TV = 7;
export const SUBJECT_ANIME = 10;

export const SUPPORTED_GENRES = [
  "ALL", "Action", "Adventure", "Animation", "Biography", "Comedy",
  "Crime", "Documentary", "Drama", "Family", "Fantasy", "History",
  "Horror", "Music", "Mystery", "Romance", "Sci-Fi", "Sport",
  "Thriller", "War", "Western",
];

export const USER_AGENT =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36";

export const DEFAULT_HEADERS: Record<string, string> = {
  "User-Agent": USER_AGENT,
  "X-Client-Info": '{"timezone":"Asia/Dhaka"}',
  "X-Request-Lang": "en",
  Accept: "application/json",
  "Content-Type": "application/json",
};

export function parseNsfwParam(raw?: string | null): boolean {
  if (!raw) return ALLOW_NSFW_DEFAULT;
  return ["1", "true", "yes"].includes(raw.trim().toLowerCase());
}
