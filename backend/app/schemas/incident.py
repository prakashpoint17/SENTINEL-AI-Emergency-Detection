"""Incident API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.admin import NotificationDeliveryOut

Status = Literal["open", "acknowledged", "assigned", "escalated", "resolved"]
Severity = Literal["info", "warning", "critical"]


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    camera_id: str | None
    camera_name: str
    event_type: str
    severity: Severity
    status: Status
    confidence: float
    model_name: str
    model_version: str
    detection_count: int
    box: dict | None
    snapshot_url: str | None = None
    clip_url: str | None = None

    first_seen_at: datetime
    last_seen_at: datetime

    acked_at: datetime | None = None
    acked_by: str | None = None
    assigned_to: str | None = None
    assigned_at: datetime | None = None
    escalated_at: datetime | None = None
    escalation_reason: str | None = None
    resolved_at: datetime | None = None
    resolved_by: str | None = None
    resolution_note: str | None = None

    created_at: datetime
    updated_at: datetime


class IncidentSummary(BaseModel):
    active: int
    by_status: dict[str, int]
    open_by_severity: dict[str, int]


class IncidentTransitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_status: str
    to_status: str
    actor: str
    reason: str | None = None
    created_at: datetime


class IncidentDetail(IncidentOut):
    history: list[IncidentTransitionOut] = Field(default_factory=list)
    notifications: list[NotificationDeliveryOut] = Field(default_factory=list)
    false_alarm: bool = False


class AssignIn(BaseModel):
    """Omit `assignee` to assign the incident to yourself."""

    assignee: str | None = Field(default=None, max_length=255)


class EscalateIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ResolveIn(BaseModel):
    note: str = Field(default="", max_length=500)
    false_alarm: bool = False
