"""Incident workspace: query, acknowledge, assign, escalate, resolve.

List endpoints are readable by every role; every state change requires its own
capability and writes both an `incident_transitions` row and an audit entry.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, require_capability
from app.api.errors import api_error
from app.db.models import Incident, NotificationLog, User
from app.schemas.admin import NotificationDeliveryOut
from app.schemas.incident import (
    AssignIn,
    EscalateIn,
    IncidentDetail,
    IncidentOut,
    IncidentSummary,
    IncidentTransitionOut,
    ResolveIn,
)
from app.services import incidents as service
from app.services.evidence import clip_file, snapshot_file

router = APIRouter(prefix="/incidents", tags=["incidents"])

StatusFilter = Literal["open", "acknowledged", "assigned", "escalated", "resolved"]
SeverityFilter = Literal["info", "warning", "critical"]


def _snapshot_url(incident: Incident) -> str | None:
    if not incident.snapshot_path:
        return None
    return f"/incidents/{incident.id}/snapshot"


def _clip_url(incident: Incident) -> str | None:
    if not incident.clip_path:
        return None
    return f"/incidents/{incident.id}/clip"


def _serialize(incident: Incident) -> IncidentOut:
    payload = IncidentOut.model_validate(incident)
    payload.snapshot_url = _snapshot_url(incident)
    payload.clip_url = _clip_url(incident)
    return payload


def _detail(db: Session, incident: Incident) -> IncidentDetail:
    payload = IncidentDetail.model_validate(incident)
    payload.snapshot_url = _snapshot_url(incident)
    payload.clip_url = _clip_url(incident)
    payload.history = [
        IncidentTransitionOut.model_validate(row) for row in service.history(db, incident.id)
    ]
    payload.notifications = [
        NotificationDeliveryOut.model_validate(row)
        for row in db.scalars(
            select(NotificationLog)
            .where(NotificationLog.incident_id == incident.id)
            .order_by(NotificationLog.created_at.desc())
        ).all()
    ]
    return payload


def _get_or_404(db: Session, incident_id: str) -> Incident:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise api_error(404, "incident.not_found", "Incident not found")
    return incident


def _scoped_or_404(db: Session, incident_id: str, user: User) -> Incident:
    """Responders only ever see incidents assigned to them.

    Returning 404 (rather than 403) avoids confirming that an unassigned incident
    exists, which matters if a responder account is shared or compromised.
    """
    incident = _get_or_404(db, incident_id)
    if user.role == "responder" and incident.assigned_to != user.email:
        raise api_error(404, "incident.not_found", "Incident not found")
    return incident


@router.get("", response_model=list[IncidentOut])
def list_incidents(
    status_filter: StatusFilter | None = Query(default=None, alias="status"),
    severity: SeverityFilter | None = None,
    event_type: str | None = Query(default=None, max_length=40),
    camera_id: str | None = Query(default=None, max_length=36),
    assigned_to: str | None = Query(default=None, max_length=255),
    q: str | None = Query(default=None, max_length=80),
    since: datetime | None = Query(default=None),
    until: datetime | None = Query(default=None),
    active: bool = Query(default=False, description="Only incidents that are not resolved"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("incident:read")),
) -> list[IncidentOut]:
    stmt = select(Incident)
    if status_filter:
        stmt = stmt.where(Incident.status == status_filter)
    if active:
        stmt = stmt.where(Incident.status != "resolved")
    if severity:
        stmt = stmt.where(Incident.severity == severity)
    if event_type:
        stmt = stmt.where(Incident.event_type == event_type)
    if camera_id:
        stmt = stmt.where(Incident.camera_id == camera_id)
    if assigned_to:
        stmt = stmt.where(Incident.assigned_to == assigned_to)
    if since is not None:
        stmt = stmt.where(Incident.first_seen_at >= since)
    if until is not None:
        stmt = stmt.where(Incident.first_seen_at <= until)
    if q:
        needle = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Incident.id.ilike(needle),
                Incident.camera_name.ilike(needle),
                Incident.event_type.ilike(needle),
            )
        )
    if user.role == "responder":
        stmt = stmt.where(Incident.assigned_to == user.email)

    stmt = stmt.order_by(
        case((Incident.status == "resolved", 1), else_=0),
        Incident.last_seen_at.desc(),
    )
    rows = db.scalars(stmt.limit(limit).offset(offset)).all()
    return [_serialize(incident) for incident in rows]


@router.get("/summary", response_model=IncidentSummary)
def incident_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("incident:read")),
) -> IncidentSummary:
    return IncidentSummary(**service.summary(db))


@router.get("/{incident_id}", response_model=IncidentDetail)
def get_incident(
    incident_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("incident:read")),
) -> IncidentDetail:
    return _detail(db, _scoped_or_404(db, incident_id, user))


@router.get("/{incident_id}/snapshot")
def incident_snapshot(
    incident_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("incident:read")),
) -> Response:
    incident = _scoped_or_404(db, incident_id, user)
    path = snapshot_file(incident.snapshot_path)
    if path is None:
        raise api_error(404, "incident.no_snapshot", "No evidence snapshot is available")
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/{incident_id}/clip")
def incident_clip(
    incident_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("incident:read")),
) -> Response:
    incident = _scoped_or_404(db, incident_id, user)
    path = clip_file(incident.clip_path)
    if path is None:
        raise api_error(404, "incident.no_clip", "No evidence video clip is available")
    return FileResponse(
        path,
        media_type="video/mp4",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/{incident_id}/ack", response_model=IncidentOut)
def acknowledge_incident(
    incident_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("incident:ack")),
) -> IncidentOut:
    incident = _scoped_or_404(db, incident_id, user)
    try:
        incident = service.acknowledge(db, incident, user, client_ip(request))
    except service.InvalidTransition as exc:
        raise api_error(409, "incident.invalid_transition", str(exc)) from exc
    return _serialize(incident)


@router.post("/{incident_id}/assign", response_model=IncidentOut)
def assign_incident(
    incident_id: str,
    payload: AssignIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("incident:assign")),
) -> IncidentOut:
    incident = _scoped_or_404(db, incident_id, user)
    assignee = user
    if payload.assignee:
        assignee = db.scalar(select(User).where(User.email == payload.assignee))
        if assignee is None or not assignee.is_active:
            raise api_error(404, "incident.assignee_unknown", "No active user with that email")
    try:
        incident = service.assign(db, incident, user, assignee, client_ip(request))
    except service.InvalidTransition as exc:
        raise api_error(409, "incident.invalid_transition", str(exc)) from exc
    return _serialize(incident)


@router.post("/{incident_id}/escalate", response_model=IncidentOut)
def escalate_incident(
    incident_id: str,
    payload: EscalateIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("incident:escalate")),
) -> IncidentOut:
    incident = _scoped_or_404(db, incident_id, user)
    try:
        incident = service.escalate(db, incident, user, payload.reason, client_ip(request))
    except service.InvalidTransition as exc:
        raise api_error(409, "incident.invalid_transition", str(exc)) from exc
    return _serialize(incident)


@router.post("/{incident_id}/resolve", response_model=IncidentOut)
def resolve_incident(
    incident_id: str,
    payload: ResolveIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("incident:resolve")),
) -> IncidentOut:
    incident = _scoped_or_404(db, incident_id, user)
    try:
        incident = service.resolve(
            db,
            incident,
            user,
            payload.note,
            client_ip(request),
            false_alarm=payload.false_alarm,
        )
    except service.InvalidTransition as exc:
        raise api_error(409, "incident.invalid_transition", str(exc)) from exc
    return _serialize(incident)


@router.delete("/{incident_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_incident(
    incident_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("incident:resolve")),
) -> Response:
    """Remove a test incident. Resolution is the normal path; deletion is for cleanup."""
    incident = _get_or_404(db, incident_id)
    db.delete(incident)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
