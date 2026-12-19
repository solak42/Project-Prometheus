"""FastAPI application entrypoint for Project Prometheus."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.api.ws import ws_router
from app.core.config import APP_NAME, APP_VERSION, CORS_ORIGINS, DEFAULT_DB_PATH, PROJECT_ROOT
from app.simulation.engine import SimulationEngine
from app.storage.database import Database
from app.storage.repository import WorldRepository


def create_app(db_path: Path = DEFAULT_DB_PATH) -> FastAPI:
    """Application factory supporting isolated SQLite paths for tests and local runs."""
    db = Database(db_path=db_path)
    repository = WorldRepository(db=db)
    engine = SimulationEngine(repository=repository)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await engine.start()
        try:
            yield
        finally:
            await engine.stop()

    app = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.database = db
    app.state.repository = repository
    app.state.engine = engine

    app.include_router(api_router)
    app.include_router(ws_router)

    # Serve pre-built offline frontend bundle directly on 127.0.0.1:8000 when present
    # (zero Node.js, Vite, internet, or external services required at runtime)
    frontend_dist = PROJECT_ROOT / "frontend" / "dist"
    index_html = frontend_dist / "index.html"
    assets_dir = frontend_dist / "assets"
    audio_dir = frontend_dist / "audio"
    ui_dir = frontend_dist / "ui"
    app.state.static_frontend_served = False

    if index_html.exists():
        app.state.static_frontend_served = True
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")
        if audio_dir.exists():
            app.mount("/audio", StaticFiles(directory=str(audio_dir)), name="frontend-audio")
        if ui_dir.exists():
            app.mount("/ui", StaticFiles(directory=str(ui_dir)), name="frontend-ui")

        _no_cache_headers = {
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        }

        @app.get("/", include_in_schema=False)
        def serve_spa_root() -> FileResponse:
            return FileResponse(str(index_html), headers=_no_cache_headers)

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa_fallback(full_path: str) -> FileResponse:
            # Never shadow API or WebSocket namespaces
            if full_path.startswith("api/") or full_path == "api" or full_path.startswith("ws/"):
                from fastapi import HTTPException

                raise HTTPException(status_code=404, detail="Not found")
            candidate = (frontend_dist / full_path).resolve()
            if (
                candidate.is_file()
                and str(candidate).startswith(str(frontend_dist.resolve()))
            ):
                return FileResponse(str(candidate))
            return FileResponse(str(index_html), headers=_no_cache_headers)

    return app


_env_db_path = os.environ.get("PROMETHEUS_DB_PATH")
app = create_app(db_path=Path(_env_db_path) if _env_db_path else DEFAULT_DB_PATH)
