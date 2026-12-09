"""Incident lifecycle: creation from verified detections and operator workflow.

The pipeline creates incidents; humans move them through the status machine.
Every transition is written to the audit log with the acting user, and illegal
transitions raise `InvalidTransition` (mapped to 409 by the API) rather than
silently overwriting state.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.db.models import (
    Camera,
    Incident,
    IncidentTransition,
    NotificationLog,
    User,
    new_id,
    utcnow,
)
from app.detection.temporal import ConfirmedEvent
from app.notifications.broadcast import broadcast_incident

STATUSES: tuple[str, ...] = ("open", "acknowledged", "assigned", "escalated", "resolved")
SEVERITIES: tuple[str, ...] = ("info", "warning", "critical")

# Event type -> starting severity. Escalation always raises it to critical.
SEVERITY_BY_EVENT: dict[str, str] = {
    "fire": "critical",
    "smoke": "warning",
    "fall": "critical",
    "violence": "critical",
    "accident": "critical",
    "panic": "warning",
}

# Who may move where. Resolution is terminal.
TRANSITIONS: dict[str, frozenset[str]] = {
    "open": frozenset({"acknowledged", "assigned", "escalated", "resolved"}),
    "acknowledged": frozenset({"assigned", "escalated", "resolved"}),
    "assigned": frozenset({"escalated", "resolved"}),
    "escalated": frozenset({"resolved"}),
    "resolved": frozenset(),
}


class InvalidTransition(ValueError):
    def __init__(self, current: str, target: str) -> None:
        super().__init__(f"incident cannot move from {current!r} to {target!r}")
        self.current = current
        self.target = target


def severity_for(event_type: str) -> str:
    return SEVERITY_BY_EVENT.get(event_type, "warning")


def _move(
    db: Session,
    incident: Incident,
    target: str,
    *,
    actor: str,
    reason: str | None = None,
) -> None:
    """Validate, apply and record one transition.

    The transition row is the operational history; the audit entry is written by
    the caller because it carries the acting user and request IP.
    """
    if target not in TRANSITIONS.get(incident.status, frozenset()):
        raise InvalidTransition(incident.status, target)
    previous = incident.status
    incident.status = target
    db.add(
        IncidentTransition(
            incident_id=incident.id,
            from_status=previous,
            to_status=target,
            actor=actor,
            reason=reason,
        )
    )


def _log_deliveries(db: Session, incident_id: str, results: dict[str, bool]) -> None:
    """Persist one row per outbound channel so the incident page can show delivery."""
    for channel, ok in results.items():
        db.add(
            NotificationLog(
                incident_id=incident_id,
                channel=channel,
                success=ok,
                detail=None if ok else "failed or channel not configured",
            )
        )
    db.commit()


def _publish_ws(incident: Incident, event_type: str) -> None:
    """Best-effort real-time WebSocket push; never break the workflow on failure."""
    with contextlib.suppress(Exception):
        from app.api.events import incident_event

        incident_event(
            incident.id,
            event_type,
            {
                "incident_id": incident.id,
                "camera_id": incident.camera_id,
                "camera_name": incident.camera_name,
                "event_type": incident.event_type,
                "severity": incident.severity,
                "status": incident.status,
                "confidence": round(incident.confidence, 4),
                "detection_count": incident.detection_count,
                "last_seen_at": (
                    incident.last_seen_at.isoformat() if incident.last_seen_at else None
                ),
            },
        )


def _deliver(db: Session, incident: Incident, payload: dict, *, ws_event: str) -> None:
    results = broadcast_incident(payload)
    _log_deliveries(db, incident.id, results)
    _publish_ws(incident, ws_event)


def record_event(
    db: Session,
    *,
    event: ConfirmedEvent,
    camera: Camera | None,
    snapshot_factory: Callable[[str], str | None] | None = None,
) -> tuple[Incident, bool]:
    """Merge into the open incident for this camera/event, or open a new one.

    Returns `(incident, created)`. Merging keeps one row per ongoing situation
    instead of a row per confirmed detection.
    """
    settings = get_settings()
    cutoff = utcnow() - timedelta(seconds=settings.incident_merge_seconds)

    incident = db.scalar(
        select(Incident)
        .where(
            Incident.camera_id == event.camera_id,
            Incident.event_type == event.event_type,
            Incident.status != "resolved",
            Incident.last_seen_at >= cutoff,
        )
        .order_by(Incident.last_seen_at.desc())
    )

    box = event.bounding_boxes[0].to_dict() if event.bounding_boxes else None

    if incident is not None:
        incident.last_seen_at = event.last_seen
        incident.detection_count += 1
        incident.confidence = max(incident.confidence, event.confidence)
        incident.box = box
        incident.model_version = event.model_version
        db.commit()
        db.refresh(incident)
        # Broadcast after every update so operators get a fresh alert
        _deliver(
            db,
            incident,
            {
                "incident_id": incident.id,
                "camera_id": incident.camera_id,
                "event_type": incident.event_type,
                "severity": incident.severity,
                "confidence": round(incident.confidence, 4),
                "timestamp": incident.last_seen_at.isoformat() if incident.last_seen_at else None,
                "snapshot_path": incident.snapshot_path,
                "message": f"{incident.event_type} confirmed ({incident.detection_count} hits)",
            },
            ws_event="update_incident",
        )
        return incident, False

    incident_id = new_id()
    snapshot_path = snapshot_factory(incident_id) if snapshot_factory else None
    incident = Incident(
        id=incident_id,
        camera_id=event.camera_id,
        camera_name=camera.name if camera else "",
        event_type=event.event_type,
        severity=severity_for(event.event_type),
        status="open",
        confidence=event.confidence,
        model_name=event.model_name,
        model_version=event.model_version,
        detection_count=1,
        box=box,
        snapshot_path=snapshot_path,
        first_seen_at=event.first_seen,
        last_seen_at=event.last_seen,
    )
    db.add(incident)
    db.flush()
    db.add(
        IncidentTransition(
            incident_id=incident.id,
            from_status="",
            to_status="open",
            actor="system",
            reason=f"{event.event_type} confirmed ({event.hits} hits)",
        )
    )
    record_audit(
        db,
        action="incident.opened",
        actor_email="system",
        entity="incident",
        entity_id=incident.id,
        meta={
            "camera_id": incident.camera_id,
            "camera_name": incident.camera_name,
            "event_type": incident.event_type,
            "severity": incident.severity,
            "confidence": round(incident.confidence, 4),
            "model": f"{incident.model_name}@{incident.model_version}",
        },
    )
    db.commit()
    db.refresh(incident)
    # Broadcast new incident
    _deliver(
        db,
        incident,
        {
            "incident_id": incident.id,
            "camera_id": incident.camera_id,
            "event_type": incident.event_type,
            "severity": incident.severity,
            "confidence": round(incident.confidence, 4),
            "timestamp": incident.last_seen_at.isoformat() if incident.last_seen_at else None,
            "snapshot_path": incident.snapshot_path,
            "message": f"{incident.event_type} confirmed ({event.hits} hits)",
        },
        ws_event="new_incident",
    )
    return incident, True


def _audit(db: Session, incident: Incident, action: str, user: User, meta: dict, ip: str | None):
    record_audit(
        db,
        action=action,
        actor=user,
        entity="incident",
        entity_id=incident.id,
        meta={"status": incident.status, **meta},
        ip=ip,
    )


def acknowledge(db: Session, incident: Incident, user: User, ip: str | None = None) -> Incident:
    _move(db, incident, "acknowledged", actor=user.email, reason="acknowledged")
    incident.acked_at = utcnow()
    incident.acked_by = user.email
    _audit(db, incident, "incident.acknowledged", user, {"camera": incident.camera_name}, ip)
    db.commit()
    db.refresh(incident)
    _publish_ws(incident, "update_incident")
    return incident


def assign(
    db: Session,
    incident: Incident,
    user: User,
    assignee: User,
    ip: str | None = None,
) -> Incident:
    _move(db, incident, "assigned", actor=user.email, reason=assignee.email)
    incident.assigned_to = assignee.email
    incident.assigned_at = utcnow()
    if incident.acked_at is None:
        # Assignment is an acknowledgement: somebody has taken ownership.
        incident.acked_at = utcnow()
        incident.acked_by = user.email
    _audit(db, incident, "incident.assigned", user, {"assignee": assignee.email}, ip)
    db.commit()
    db.refresh(incident)
    _publish_ws(incident, "update_incident")
    return incident


def escalate(
    db: Session,
    incident: Incident,
    user: User,
    reason: str,
    ip: str | None = None,
) -> Incident:
    _move(db, incident, "escalated", actor=user.email, reason=reason)
    incident.escalated_at = utcnow()
    incident.escalation_reason = reason
    incident.severity = "critical"
    _audit(db, incident, "incident.escalated", user, {"reason": reason}, ip)
    db.commit()
    db.refresh(incident)
    _publish_ws(incident, "update_incident")
    return incident


def resolve(
    db: Session,
    incident: Incident,
    user: User,
    note: str = "",
    ip: str | None = None,
    *,
    false_alarm: bool = False,
) -> Incident:
    _move(
        db,
        incident,
        "resolved",
        actor=user.email,
        reason="false alarm" if false_alarm else (note or "resolved"),
    )
    incident.resolved_at = utcnow()
    incident.resolved_by = user.email
    incident.resolution_note = note or None
    incident.false_alarm = false_alarm
    _audit(
        db,
        incident,
        "incident.resolved",
        user,
        {"note": note, "false_alarm": false_alarm},
        ip,
    )
    if false_alarm:
        with contextlib.suppress(Exception):
            from app.pipeline.perception import get_perception

            get_perception().record_false_alarm(incident.event_type)
    db.commit()
    db.refresh(incident)
    _publish_ws(incident, "update_incident")
    return incident


def summary(db: Session) -> dict:
    by_status = {status: 0 for status in STATUSES}
    for status, count in db.execute(
        select(Incident.status, func.count()).group_by(Incident.status)
    ).all():
        by_status[status] = int(count)

    by_severity: dict[str, int] = {severity: 0 for severity in SEVERITIES}
    for severity, count in db.execute(
        select(Incident.severity, func.count())
        .where(Incident.status != "resolved")
        .group_by(Incident.severity)
    ).all():
        by_severity[severity] = int(count)

    return {
        "by_status": by_status,
        "open_by_severity": by_severity,
        "active": sum(count for status, count in by_status.items() if status != "resolved"),
    }


def history(db: Session, incident_id: str) -> list[IncidentTransition]:
    return list(
        db.scalars(
            select(IncidentTransition)
            .where(IncidentTransition.incident_id == incident_id)
            .order_by(IncidentTransition.created_at)
        ).all()
    )
