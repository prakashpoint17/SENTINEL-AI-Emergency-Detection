"""System monitoring and notification administration."""

from __future__ import annotations

import time

import psutil
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, require_capability
from app.core.audit import record_audit
from app.core.config import get_settings
from app.db.models import NotificationLog, User, utcnow
from app.ingest.supervisor import get_supervisor
from app.pipeline.perception import get_perception
from app.schemas.admin import (
    ChannelStatus,
    MetricValue,
    NotificationConfigOut,
    NotificationDeliveryOut,
    NotificationTestIn,
    NotificationTestOut,
    SystemMetricsOut,
)
from app.services.notifications import channel_statuses, test_channels

router = APIRouter(tags=["system"])

_STARTED = time.monotonic()


@router.get("/system/metrics", response_model=SystemMetricsOut)
def system_metrics(
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("admin:read")),
) -> SystemMetricsOut:
    settings = get_settings()
    cpu_percent = psutil.cpu_percent(interval=0.1)
    memory = psutil.virtual_memory()
    try:
        disk = psutil.disk_usage(str(settings.data_dir))
        disk_metric = MetricValue(
            percent=round(disk.percent, 1),
            used_bytes=int(disk.used),
            total_bytes=int(disk.total),
        )
    except Exception as exc:  # noqa: BLE001 - disk stats are best effort
        disk_metric = MetricValue(detail=str(exc))

    database_ok = True
    latency_ms = 0.0
    try:
        started = time.perf_counter()
        db.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
    except Exception:  # noqa: BLE001 - health must render even when the DB is down
        database_ok = False

    ingestion_cameras: list[dict] = []
    try:
        statuses = get_supervisor().all_status()
        ingestion_cameras = [
            {
                "camera_id": camera_id,
                "name": item.get("name"),
                "state": item.get("state"),
                "measured_fps": item.get("measured_fps"),
                "frames": item.get("frames"),
                "reconnects": item.get("reconnects"),
                "last_frame_age_seconds": item.get("last_frame_age_seconds"),
                "error": item.get("error"),
                "source_type": item.get("source_type"),
            }
            for camera_id, item in statuses.items()
        ]
    except Exception:  # noqa: BLE001
        ingestion_cameras = []

    try:
        detection = get_perception().health()
    except Exception as exc:  # noqa: BLE001
        detection = {"running": False, "error": str(exc), "plugins": {}, "cameras": {}}

    return SystemMetricsOut(
        generated_at=utcnow(),
        process_uptime_seconds=int(time.monotonic() - _STARTED),
        cpu=MetricValue(
            percent=round(cpu_percent, 1), detail=f"{psutil.cpu_count()} logical cores"
        ),
        memory=MetricValue(
            percent=round(memory.percent, 1),
            used_bytes=int(memory.used),
            total_bytes=int(memory.total),
        ),
        disk=disk_metric,
        database={"ok": database_ok, "latency_ms": latency_ms},
        redis={
            "status": "unavailable",
            "detail": "Redis is not part of this free-tier SQLite deployment.",
        },
        workers={
            "celery": "unavailable",
            "detail": "Detection runs in the in-process perception thread; no Celery workers.",
        },
        ingestion={
            "workers": len(ingestion_cameras),
            "live": sum(1 for item in ingestion_cameras if item["state"] == "live"),
            "cameras": sorted(ingestion_cameras, key=lambda item: item.get("name") or ""),
        },
        detection=detection,
        notifications=[ChannelStatus(**item) for item in channel_statuses()],
    )


@router.get("/notifications/config", response_model=NotificationConfigOut)
def notification_config(
    _user: User = Depends(require_capability("admin:read")),
) -> NotificationConfigOut:
    return NotificationConfigOut(
        channels=[ChannelStatus(**item) for item in channel_statuses()],
        severity_routing={
            "critical": ["telegram", "ntfy", "smtp"],
            "warning": ["telegram", "ntfy", "smtp"],
            "info": ["telegram", "ntfy", "smtp"],
        },
        retry_attempts=0,
        delivery_log_retention_days=0,
    )


@router.post("/notifications/test", response_model=NotificationTestOut)
def notification_test(
    payload: NotificationTestIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("admin:write")),
) -> NotificationTestOut:
    results = test_channels(payload.channel)
    for channel, ok in results.items():
        db.add(
            NotificationLog(
                incident_id=None,
                channel=channel,
                success=ok,
                detail="manual test",
            )
        )
    record_audit(
        db,
        action="notifications.tested",
        actor=user,
        entity="notification",
        meta={"channel": payload.channel, "results": results},
        ip=client_ip(request),
    )
    db.commit()
    delivered = sum(1 for ok in results.values() if ok)
    return NotificationTestOut(
        results=results,
        detail=f"{delivered}/{len(results)} channel(s) accepted the test message.",
    )


@router.get("/notifications/logs", response_model=list[NotificationDeliveryOut])
def notification_logs(
    channel: str | None = Query(default=None, max_length=20),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("admin:read")),
) -> list[NotificationLog]:
    stmt = select(NotificationLog).order_by(NotificationLog.created_at.desc())
    if channel:
        stmt = stmt.where(NotificationLog.channel == channel)
    return list(db.scalars(stmt.limit(limit)).all())
