"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, cameras, detection, health, incidents, streaming
from app.core.config import get_settings
from app.db.seed import seed_database
from app.db.session import init_db
from app.ingest.supervisor import get_supervisor
from app.pipeline.perception import get_perception


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_dirs()
    init_db()
    seed_database()
    supervisor = get_supervisor()
    perception = get_perception()
    if settings.ingest_enabled:
        supervisor.start()
    if settings.detection_enabled:
        perception.start()
    try:
        yield
    finally:
        perception.stop()
        supervisor.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description="Emergency situation detection from CCTV. Free-tier build.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)

    api = APIRouter(prefix=settings.api_prefix)
    api.include_router(auth.router)
    api.include_router(cameras.router)
    api.include_router(streaming.router)
    api.include_router(incidents.router)
    api.include_router(detection.router)
    app.include_router(api)

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "name": settings.app_name,
            "version": settings.version,
            "docs": "/docs",
            "api": settings.api_prefix,
        }

    return app


app = create_app()
