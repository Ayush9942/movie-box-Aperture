<div align="center">

# Movie Box Aperture

**All-in-One Entertainment REST API — Movies, TV Shows, Dramas, Anime Series, Live Sports, Music, Documentaries & Direct Streaming**

[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](Dockerfile)
[![NSFW Filter](https://img.shields.io/badge/NSFW_Control-Safe_By_Default-111111?style=for-the-badge)](#nsfw--content-safety-control)

[Features](#features) • [Quickstart](#quickstart) • [NSFW Control](#nsfw--content-safety-control) • [Workflows](#api-workflows--examples) • [Full Reference](#complete-endpoint-reference) • [Deployment](#deployment--configuration)

</div>

---

## Overview

**Movie Box Aperture** is a stateless, high-performance FastAPI gateway designed to power web apps, mobile clients, and media dashboards. It unifies every major entertainment vertical under one consistent JSON schema:

- **Movies** — Popular, New Releases, Top Rated, Genre & Regional Cinema
- **TV Shows & Dramas** — Western TV, K-Dramas, C-Dramas, and Short-Form Vertical TV
- **Anime** — Dedicated **Anime Series**, Anime Movies, Trending Anime, New Releases & Anime Search
- **Music, Documentaries & Live Sports** — Dedicated discovery endpoints
- **Direct Streaming & Subtitles** — MP4, HLS (`.m3u8`), DASH (`.mpd`), multi-language captions, and a Range-aware MP4 proxy
- **User-Controlled NSFW Filter** — Safe by default (`?nsfw=false`), with explicit opt-in (`?nsfw=true`) across every endpoint

---

## Architecture

```text
  Client (Android / Web / Desktop / TV)
                 │
                 ▼
     ┌───────────────────────────┐
     │    Movie Box Aperture     │  FastAPI + Async HTTPX
     │  ───────────────────────  │
     │  • NSFW Content Filter    │  Safe by default (?nsfw=false)
     │  • Mirror Failover        │  7-host circuit breaker
     │  • Token Auto-Rotation    │  Zero manual auth setup
     │  • TTL Response Cache     │  Home (300s) & Streams (30s)
     └───────────┬───────────────┘
                 │
                 ▼
      Upstream Media Network
```

---

## Features

| Capability | Details |
| --- | --- |
| **Complete Entertainment Catalog** | Movies, TV Series, K-Dramas, C-Dramas, Short TV, Anime Series, Anime Movies, Music, Documentaries, Live Sports |
| **NSFW Toggle (`?nsfw=`)** | Filter 18+ / adult titles out by default (`nsfw=false`) or allow them per-request (`nsfw=true`) |
| **Anime Series Dedicated Hub** | Combines TV Animation catalog + anime series search + curated Top Anime sections |
| **Real-Time Search & Typeahead** | Instant keyword search, category scoping, and live autocomplete suggestions |
| **Deep Metadata** | Posters, backdrops, IMDb ratings, content ratings, genres, cast & crew, and season/episode trees |
| **Multi-Format Streaming** | Direct MP4 (up to 1080p+), adaptive HLS/DASH manifests, and Range-aware MP4 proxy |
| **Interactive Swagger Docs** | Built-in OpenAPI UI at `/docs` and ReDoc at `/redoc` |

---

## Quickstart

### 1. Local Python Setup

```bash
git clone https://github.com/Ayush9942/movie-box-Aperture.git
cd movie-box-Aperture
pip install -r requirements.txt
python main.py
```

The server starts on **`http://0.0.0.0:8000`**.
Open **`http://localhost:8000/docs`** in your browser to test every endpoint interactively.

### 2. Docker Setup

```bash
docker build -t movie-box-aperture .
docker run -d -p 8000:8000 -e ALLOW_NSFW_DEFAULT=false --name aperture-api movie-box-aperture
```

---

## NSFW & Content Safety Control

Every discovery, catalog, search, and detail endpoint respects the user's NSFW preference:

- **Safe by Default (`nsfw=false`)**: Adult / 18+ / `NC-17` / `X` / `XXX` titles are automatically excluded.
- **Per-Request Opt-In (`?nsfw=true`)**: Clients can pass `?nsfw=true` on any endpoint when a user explicitly enables mature content in their app settings.
- **Detail Protection**: `GET /detail/{slug}` returns **HTTP `451`** if the requested title is flagged as NSFW and `nsfw=false`.
- **Metadata Flag**: Every normalized media object includes `"is_nsfw": true | false`.

```bash
# Safe catalog (default)
curl "http://localhost:8000/discover?category=anime&nsfw=false"

# User opted in to NSFW content
curl "http://localhost:8000/discover?category=anime&nsfw=true"
```

---

## API Workflows & Examples

### 1. Watch a Movie

```bash
# 1) Search for a movie
curl "http://localhost:8000/search?q=Inception&nsfw=false"

# 2) Fetch full metadata, cast & backdrop using its slug
curl "http://localhost:8000/detail/inception-example-slug"

# 3) Resolve playable MP4 / HLS / DASH streams
curl "http://localhost:8000/api/stream/123456789?detail_path=inception-example-slug&se=0&ep=0"

# 4) Fetch subtitle tracks
curl "http://localhost:8000/api/stream/123456789/captions?detail_path=inception-example-slug&se=0&ep=0"
```

### 2. Watch an Anime Series or TV Show

```bash
# 1) Browse Anime Series
curl "http://localhost:8000/anime/series?page=1&nsfw=false"

# 2) Inspect seasons & episode counts
curl "http://localhost:8000/detail/attack-on-titan-slug/episodes"

# 3) Resolve stream for Season 1, Episode 3
curl "http://localhost:8000/api/stream/987654321?detail_path=attack-on-titan-slug&se=1&ep=3"
```

### Example Normalized Item Response

```json
{
  "subject_id": "8906247916759695608",
  "slug": "avatar-example-slug",
  "title": "Avatar",
  "subject_type": 1,
  "poster_url": "https://...",
  "backdrop_url": "https://...",
  "release_date": "2009-12-18",
  "year": "2009",
  "rating": "7.9",
  "content_rating": "PG-13",
  "genre": "Action,Adventure,Fantasy",
  "badge": "HD",
  "description": "...",
  "is_nsfw": false
}
```

---

## Complete Endpoint Reference

All list, catalog, search, and detail endpoints accept `?nsfw=false` (default) or `?nsfw=true`.

### Home & Discovery
| Method | Endpoint | Query Params | Description |
| --- | --- | --- | --- |
| `GET` | `/home` | `host`, `nsfw` | Featured banners and all curated home sections |
| `GET` | `/home/all` | `dedupe`, `host`, `nsfw` | Flattened, deduplicated home catalog |
| `GET` | `/trending` | `page`, `per_page`, `nsfw` | Currently popular titles across all categories |
| `GET` | `/new-releases` | `page`, `per_page`, `nsfw` | Latest releases |
| `GET` | `/coming-soon` | `host`, `nsfw` | Upcoming titles |
| `GET` | `/sections` | `host` | List all available home section names & types |
| `GET` | `/browse/{section}` | `host`, `nsfw` | Filter home sections by keyword |
| `GET` | `/genres` | — | List all supported filter genres |
| `GET` | `/discover` | `category`, `sort`, `genre`, `country`, `year`, `language`, `page`, `per_page`, `nsfw` | Universal multi-filter discovery |

### Movies
| Method | Endpoint | Query Params | Description |
| --- | --- | --- | --- |
| `GET` | `/movies` | `page`, `per_page`, `sort`, `genre`, `nsfw` | Movies catalog (`HOT`, `NEWEST`, `RATING`, `RECOMMEND`) |
| `GET` | `/movies/popular` | `page`, `per_page`, `nsfw` | Popular movies |
| `GET` | `/movies/new` | `page`, `per_page`, `nsfw` | Newly released movies |
| `GET` | `/movies/top-rated` | `page`, `per_page`, `nsfw` | Top-rated movies |

### TV Shows, Dramas & Short TV
| Method | Endpoint | Query Params | Description |
| --- | --- | --- | --- |
| `GET` | `/tv-series` | `page`, `per_page`, `sort`, `genre`, `nsfw` | TV Shows catalog |
| `GET` | `/dramas/kdrama` | `nsfw` | Korean Dramas |
| `GET` | `/dramas/cdrama` | `nsfw` | Chinese Dramas |
| `GET` | `/short-tv` | `page`, `per_page`, `nsfw` | Short-form vertical TV dramas |

### Anime
| Method | Endpoint | Query Params | Description |
| --- | --- | --- | --- |
| `GET` | `/anime` | `page`, `per_page`, `nsfw` | Combined Anime hub (Series, Trending, New, Movies, Featured) |
| `GET` | `/anime/series` | `page`, `per_page`, `nsfw` | Dedicated Anime Series catalog |
| `GET` | `/anime/movies` | `page`, `per_page`, `nsfw` | Anime Movies catalog |
| `GET` | `/anime/trending` | `page`, `per_page`, `nsfw` | Trending Anime |
| `GET` | `/anime/new` | `page`, `per_page`, `nsfw` | New Anime releases |
| `GET` | `/anime/search` | `q`, `page`, `per_page`, `nsfw` | Anime-filtered search |

### Music, Documentaries & Live Sports
| Method | Endpoint | Query Params | Description |
| --- | --- | --- | --- |
| `GET` | `/music` | `q`, `page`, `per_page`, `nsfw` | Music videos & concerts |
| `GET` | `/documentaries` | `page`, `per_page`, `nsfw` | Documentaries |
| `GET` | `/sports` | `host` | Live sports sections |

### Search, Metadata & Streaming
| Method | Endpoint | Query Params | Description |
| --- | --- | --- | --- |
| `GET` | `/search` | `q`, `page`, `per_page`, `subject_type`, `host`, `nsfw` | Full-text search across all media |
| `GET` | `/search/suggest` | `q`, `host` | Real-time typeahead autocomplete |
| `GET` | `/detail/{slug}` | `host`, `nsfw` | Full title metadata (HTTP 451 if NSFW and `nsfw=false`) |
| `GET` | `/detail/{slug}/episodes` | `host` | Season & episode breakdown |
| `GET` | `/detail/{slug}/cast` | `host` | Cast & crew list |
| `GET` | `/api/stream/{subject_id}` | `detail_path`, `se`, `ep` | Direct MP4 / HLS / DASH stream URLs + `referer` |
| `GET` | `/api/stream/{subject_id}/captions` | `detail_path`, `se`, `ep` | Multi-language subtitle tracks |
| `GET` | `/api/stream/{subject_id}/proxy` | `detail_path`, `se`, `ep`, `quality` | Range-aware MP4 stream proxy |
| `GET` | `/health` | — | Service health & version |

---

## Deployment & Configuration

| Environment Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `8000` | HTTP server port |
| `BIND_HOST` | `0.0.0.0` | Network bind interface |
| `ALLOW_NSFW_DEFAULT` | `false` | Default NSFW policy when `?nsfw=` is omitted (`true` or `false`) |
| `UPSTREAM_HOST` | `moviebox.ph` | Primary upstream host |
| `UPSTREAM_HOSTS` | 7 mirrors | Comma-separated mirror list for automatic failover |
| `REQUEST_TIMEOUT` | `25` | Upstream HTTP request timeout in seconds |
| `HOME_CACHE_TTL` | `300` | Home feed cache duration in seconds |
| `STREAM_CACHE_TTL` | `30` | Stream resolution cache duration in seconds |
