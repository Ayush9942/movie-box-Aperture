import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import upstream
from config import API_VERSION, BIND_HOST, DEFAULT_HOST, PORT
from routes import catalog, home, search, stream


@asynccontextmanager
async def lifespan(_: FastAPI):
    upstream.init_client()
    # Pre-warm home feed & bearer token in background so first /home request is instant
    asyncio.create_task(upstream._background_refresh_home(DEFAULT_HOST))
    yield
    await upstream.close_client()


app = FastAPI(
    title="Movie Box Aperture",
    description="Stateless REST API for movies, TV shows, anime series, metadata, captions, and stream resolution.",
    version=API_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(home.router)
app.include_router(catalog.router)
app.include_router(search.router)
app.include_router(stream.router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": API_VERSION}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host=BIND_HOST, port=PORT, reload=False)
