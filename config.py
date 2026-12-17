import os

API_VERSION = "1.0.0"

PORT = int(os.environ.get("PORT", "8000"))
BIND_HOST = os.environ.get("BIND_HOST", "0.0.0.0")
REQUEST_TIMEOUT = float(os.environ.get("REQUEST_TIMEOUT", "25"))
DOMAIN_TTL = int(os.environ.get("DOMAIN_TTL", "300"))
HOME_CACHE_TTL = float(os.environ.get("HOME_CACHE_TTL", "300"))
STREAM_CACHE_TTL = float(os.environ.get("STREAM_CACHE_TTL", "30"))

API_BASE = "https://h5-api.aoneroom.com/wefeed-h5api-bff"

DEFAULT_HOST = os.environ.get("UPSTREAM_HOST", "moviebox.ph")
KNOWN_HOSTS = [
    h.strip()
    for h in os.environ.get(
        "UPSTREAM_HOSTS",
        "moviebox.ph,movie-box.co,movieboxonline.net,movieboxhd.net,123moviesfree.club,sflix.film,netnaija.film",
    ).split(",")
    if h.strip()
]

TAB_ALL = 0
TAB_MOVIES = 2
TAB_TV = 5
TAB_ANIME = 8

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36"
    ),
    "X-Client-Info": '{"timezone":"Asia/Dhaka"}',
    "X-Request-Lang": "en",
    "Accept": "application/json",
    "Content-Type": "application/json",
}

PLAYER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
}
