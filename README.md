# Aperture Media API

Stateless FastAPI media gateway for discovering movies, TV shows, and anime series with mirror failover, bearer token auto-refresh, metadata, subtitle tracks, and stream resolution.

## Endpoints

### Home & Catalog
- `GET /home` — Featured banners and operating sections
- `GET /sections` — Available home section list
- `GET /movies` — Movies catalog (`sort=HOT|NEWEST|RATING|RECOMMEND`)
- `GET /tv-series` — TV Shows catalog

### Anime
- `GET /anime` — Combined Anime hub (Anime Series, Trending Anime, New Releases, Featured)
- `GET /anime/series` — Dedicated Anime Series catalog
- `GET /anime/movies` — Anime Movies catalog
- `GET /anime/trending` — Trending Anime
- `GET /anime/search?q=...` — Anime-filtered search

### Search, Details & Streaming
- `GET /search?q=...` — Full-text search
- `GET /search/suggest?q=...` — Typeahead suggestions
- `GET /detail/{slug}` — Full metadata, cast, and seasons
- `GET /api/stream/{subject_id}?detail_path=...&se=0&ep=0` — Direct MP4 / HLS / DASH sources
- `GET /api/stream/{subject_id}/captions?detail_path=...&se=0&ep=0` — Subtitle tracks
- `GET /api/stream/{subject_id}/proxy?detail_path=...` — Range-aware MP4 stream proxy
- `GET /health` — Health check

## Run Locally

```bash
pip install -r requirements.txt
python main.py
```

Open Swagger UI at `http://localhost:8000/docs`.
