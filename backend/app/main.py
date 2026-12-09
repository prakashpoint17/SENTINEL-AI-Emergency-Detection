"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import update

from app.api import (
    analytics,
    audit,
    auth,
    cameras,
    detection,
    events,
    health,
    incidents,
    responders,
    simulation,
    streaming,
    system,
    uploads,
    users,
)
from app.core.config import get_settings
from app.db.models import Camera
from app.db.seed import seed_database
from app.db.session import SessionLocal, init_db
from app.ingest.supervisor import get_supervisor
from app.pipeline.perception import get_perception


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_dirs()
    init_db()
    seed_database()
    # Simulated streams are in-memory FFmpeg children; none survive a restart.
    # Disable leftover simulated cameras so Live Monitoring never shows phantom feeds.
    with SessionLocal() as db:
        db.execute(
            update(Camera)
            .where(Camera.origin == "simulated", Camera.is_enabled.is_(True))
            .values(is_enabled=False)
        )
        db.commit()
    supervisor = get_supervisor()
    perception = get_perception()
    if settings.ingest_enabled:
        supervisor.start()
    if settings.detection_enabled:
        perception.start()
    # Wire incident events to WebSocket broadcast
    from app.api.events import init_incident_ws_bridge
    init_incident_ws_bridge(_app)
    try:
        yield
    finally:
        perception.stop()
        supervisor.stop()
        if settings.simulation_enabled:
            from app.simulation.manager import get_simulation_manager

            get_simulation_manager().shutdown()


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
    api.include_router(responders.router)
    api.include_router(analytics.router)
    api.include_router(users.router)
    api.include_router(audit.router)
    api.include_router(system.router)
    api.include_router(uploads.router)
    api.include_router(detection.router)
    api.include_router(simulation.router)
    api.include_router(events.router)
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
