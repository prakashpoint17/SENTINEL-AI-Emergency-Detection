"""Liveness endpoint. Must never raise, even when a dependency is down."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.ingest.supervisor import get_supervisor
from app.pipeline.perception import get_perception

router = APIRouter(tags=["system"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    database_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001 - health must never 500
        database_ok = False

    ingestion = {"workers": 0, "live": 0}
    try:
        statuses = get_supervisor().all_status()
        ingestion = {
            "workers": len(statuses),
            "live": sum(1 for item in statuses.values() if item.get("state") == "live"),
        }
    except Exception:  # noqa: BLE001
        ingestion = {"workers": 0, "live": 0}

    detection = {
        "enabled": settings.detection_enabled,
        "running": False,
        "cameras": 0,
        "incidents": 0,
    }
    try:
        summary = get_perception().health()
        detection = {
            "enabled": settings.detection_enabled,
            "running": bool(summary.get("running")),
            "cameras": len(summary.get("cameras", {})),
            "incidents": sum(
                int(item.get("incidents", 0)) for item in summary.get("cameras", {}).values()
            ),
        }
    except Exception:  # noqa: BLE001
        pass

    return {
        "status": "ok" if database_ok else "degraded",
        "version": settings.version,
        "environment": settings.environment,
        "database": database_ok,
        "ingestion": ingestion,
        "detection": detection,
    }
