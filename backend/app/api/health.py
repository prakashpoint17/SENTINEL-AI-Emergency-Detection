"""Liveness endpoint. Must never raise, even when a dependency is down."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(tags=["system"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    database_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001 - health must never 500
        database_ok = False
    return {
        "status": "ok" if database_ok else "degraded",
        "version": settings.version,
        "environment": settings.environment,
        "database": database_ok,
    }
