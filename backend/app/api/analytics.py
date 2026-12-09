"""Analytics computed from stored incident and notification rows.

Nothing here is hard-coded: every number is a query over the operational tables.
The response times are wall-clock deltas from the detection timestamp, so they
include the time an operator took to notice the alert.
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_capability
from app.db.models import Camera, Incident, NotificationLog, User, utcnow
from app.ingest.supervisor import get_supervisor

router = APIRouter(tags=["analytics"])

TREND_TYPES = ("fire", "smoke", "fall", "violence", "accident", "panic", "other")


def _filters(
    days: int,
    camera_id: str | None,
    event_type: str | None,
    severity: str | None,
) -> tuple[datetime, list]:
    cutoff = utcnow() - timedelta(days=days)
    conditions = [Incident.first_seen_at >= cutoff]
    if camera_id:
        conditions.append(Incident.camera_id == camera_id)
    if event_type:
        conditions.append(Incident.event_type == event_type)
    if severity:
        conditions.append(Incident.severity == severity)
    return cutoff, conditions


def _seconds(start: datetime | None, end: datetime | None) -> float | None:
    if start is None or end is None:
        return None
    delta = (end - start).total_seconds()
    return round(delta, 1) if delta >= 0 else None


def _average(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def _camera_availability(db: Session) -> dict:
    total = int(db.scalar(select(func.count()).select_from(Camera)) or 0)
    enabled = int(
        db.scalar(select(func.count()).select_from(Camera).where(Camera.is_enabled)) or 0
    )
    live = 0
    try:
        statuses = get_supervisor().all_status().values()
        live = sum(1 for item in statuses if item.get("state") == "live")
    except Exception:  # noqa: BLE001 - analytics must not fail when ingestion is off
        live = 0
    return {"total": total, "enabled": enabled, "live": live}


@router.get("/analytics/overview")
def analytics_overview(
    days: int = Query(default=30, ge=1, le=365),
    camera_id: str | None = Query(default=None, max_length=36),
    event_type: str | None = Query(default=None, max_length=40),
    severity: str | None = Query(default=None, max_length=16),
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("analytics:read")),
) -> dict:
    cutoff, conditions = _filters(days, camera_id, event_type, severity)
    rows = db.scalars(
        select(Incident).where(*conditions).order_by(Incident.first_seen_at)
    ).all()

    by_type: dict[str, int] = defaultdict(int)
    by_severity: dict[str, int] = defaultdict(int)
    by_status: dict[str, int] = defaultdict(int)
    by_camera: dict[str, dict] = {}
    trend: dict[str, dict[str, int]] = {}
    ack_seconds: list[float] = []
    resolve_seconds: list[float] = []

    today = utcnow().date()
    for offset in range(days):
        day = (today - timedelta(days=days - 1 - offset)).isoformat()
        trend[day] = {name: 0 for name in TREND_TYPES}

    for incident in rows:
        kind = incident.event_type if incident.event_type in TREND_TYPES else "other"
        by_type[incident.event_type] += 1
        by_severity[incident.severity] += 1
        by_status[incident.status] += 1

        key = incident.camera_id or f"deleted:{incident.camera_name}"
        bucket = by_camera.setdefault(
            key,
            {
                "camera_id": incident.camera_id,
                "camera_name": incident.camera_name or "Unassigned camera",
                "count": 0,
                "critical": 0,
                "resolved": 0,
            },
        )
        bucket["count"] += 1
        bucket["critical"] += int(incident.severity == "critical")
        bucket["resolved"] += int(incident.status == "resolved")

        day = incident.first_seen_at.date().isoformat()
        if day in trend:
            trend[day][kind] += 1

        ack = _seconds(incident.first_seen_at, incident.acked_at)
        if ack is not None:
            ack_seconds.append(ack)
        resolve = _seconds(incident.first_seen_at, incident.resolved_at)
        if resolve is not None:
            resolve_seconds.append(resolve)

    delivery_rows = db.execute(
        select(
            NotificationLog.channel,
            NotificationLog.success,
            func.count(),
        )
        .where(NotificationLog.created_at >= cutoff)
        .group_by(NotificationLog.channel, NotificationLog.success)
    ).all()
    notifications: dict[str, dict[str, int]] = {}
    for channel, success, count in delivery_rows:
        entry = notifications.setdefault(channel, {"delivered": 0, "failed": 0})
        entry["delivered" if success else "failed"] += int(count)

    return {
        "window_days": days,
        "generated_at": utcnow().isoformat(),
        "totals": {
            "incidents": len(rows),
            "detections": sum(int(row.detection_count) for row in rows),
            "critical": sum(1 for row in rows if row.severity == "critical"),
            "active": sum(1 for row in rows if row.status != "resolved"),
            "resolved": sum(1 for row in rows if row.status == "resolved"),
            "false_alarms": sum(1 for row in rows if row.false_alarm),
        },
        "by_type": dict(by_type),
        "by_severity": dict(by_severity),
        "by_status": dict(by_status),
        "by_camera": sorted(by_camera.values(), key=lambda item: item["count"], reverse=True),
        "trend": [{"date": day, **counts} for day, counts in trend.items()],
        "response": {
            "avg_ack_seconds": _average(ack_seconds),
            "avg_resolution_seconds": _average(resolve_seconds),
            "ack_sample": len(ack_seconds),
            "resolution_sample": len(resolve_seconds),
        },
        "notifications": notifications,
        "cameras": _camera_availability(db),
    }


def _csv_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


@router.get("/reports/incidents.csv")
def incidents_csv(
    days: int = Query(default=30, ge=1, le=365),
    camera_id: str | None = Query(default=None, max_length=36),
    event_type: str | None = Query(default=None, max_length=40),
    severity: str | None = Query(default=None, max_length=16),
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("analytics:read")),
) -> Response:
    _, conditions = _filters(days, camera_id, event_type, severity)
    rows = db.scalars(
        select(Incident).where(*conditions).order_by(Incident.first_seen_at.desc())
    ).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "incident_id",
            "event_type",
            "severity",
            "status",
            "camera_id",
            "camera_name",
            "confidence",
            "model_name",
            "model_version",
            "detection_count",
            "first_seen_at",
            "last_seen_at",
            "acked_at",
            "acked_by",
            "assigned_to",
            "resolved_at",
            "resolved_by",
            "false_alarm",
            "resolution_note",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                _csv_value(row.id),
                _csv_value(row.event_type),
                _csv_value(row.severity),
                _csv_value(row.status),
                _csv_value(row.camera_id),
                _csv_value(row.camera_name),
                _csv_value(round(row.confidence, 4)),
                _csv_value(row.model_name),
                _csv_value(row.model_version),
                _csv_value(row.detection_count),
                _csv_value(row.first_seen_at),
                _csv_value(row.last_seen_at),
                _csv_value(row.acked_at),
                _csv_value(row.acked_by),
                _csv_value(row.assigned_to),
                _csv_value(row.resolved_at),
                _csv_value(row.resolved_by),
                _csv_value(row.false_alarm),
                _csv_value(row.resolution_note),
            ]
        )

    stamp = utcnow().strftime("%Y%m%d-%H%M")
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="sentinel-incidents-{stamp}.csv"',
            "Cache-Control": "no-store",
            "X-Exported-By": user.email,
        },
    )
