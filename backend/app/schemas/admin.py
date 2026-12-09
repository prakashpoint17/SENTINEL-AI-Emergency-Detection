"""Administration, audit, analytics and monitoring schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.auth import UserOut, normalize_email

RoleName = Literal["admin", "operator", "responder", "viewer"]


class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(default="", max_length=160)
    role: RoleName = "viewer"
    password: str = Field(min_length=8, max_length=64)
    is_active: bool = True

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        return value.strip()


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=160)
    role: RoleName | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=64)

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class UserList(BaseModel):
    items: list[UserOut]
    total: int


class AuditEntryOut(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    actor_id: str | None = None
    actor_email: str | None = None
    action: str
    entity: str
    entity_id: str | None = None
    meta: dict
    ip: str | None = None
    created_at: datetime


class AuditList(BaseModel):
    items: list[AuditEntryOut]
    total: int


class ResponderOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    last_login_at: datetime | None = None
    open_assigned: int = 0
    total_assigned: int = 0
    availability: Literal["available", "engaged", "busy", "offline"]


class ResponderList(BaseModel):
    items: list[ResponderOut]
    generated_at: datetime


class NotificationDeliveryOut(BaseModel):
    model_config = {"from_attributes": True}

    channel: str
    success: bool
    detail: str | None = None
    created_at: datetime


class ChannelStatus(BaseModel):
    name: str
    configured: bool
    detail: str


class NotificationConfigOut(BaseModel):
    channels: list[ChannelStatus]
    severity_routing: dict[str, list[str]]
    retry_attempts: int
    delivery_log_retention_days: int


class NotificationTestIn(BaseModel):
    channel: Literal["all", "telegram", "ntfy", "smtp"] = "all"


class NotificationTestOut(BaseModel):
    results: dict[str, bool]
    detail: str


class MetricValue(BaseModel):
    percent: float | None = None
    used_bytes: int | None = None
    total_bytes: int | None = None
    detail: str | None = None


class SystemMetricsOut(BaseModel):
    generated_at: datetime
    process_uptime_seconds: int
    cpu: MetricValue
    memory: MetricValue
    disk: MetricValue
    database: dict
    redis: dict
    workers: dict
    ingestion: dict
    detection: dict
    notifications: list[ChannelStatus]
