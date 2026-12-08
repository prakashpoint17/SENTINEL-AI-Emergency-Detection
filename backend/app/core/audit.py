"""Audit trail: every security-relevant action is recorded."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import AuditLog, User


def record_audit(
    db: Session,
    *,
    action: str,
    actor: User | None = None,
    actor_email: str | None = None,
    entity: str = "",
    entity_id: str | None = None,
    meta: dict | None = None,
    ip: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else actor_email,
        action=action,
        entity=entity,
        entity_id=str(entity_id) if entity_id is not None else None,
        meta=meta or {},
        ip=ip,
    )
    db.add(entry)
    return entry
