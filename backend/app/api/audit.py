"""Read-only audit trail for administrators."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_capability
from app.db.models import AuditLog, User
from app.schemas.admin import AuditList

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=AuditList)
def list_audit(
    action: str | None = Query(default=None, max_length=80),
    actor: str | None = Query(default=None, max_length=255),
    entity: str | None = Query(default=None, max_length=60),
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("admin:read")),
) -> AuditList:
    conditions = []
    if action:
        conditions.append(AuditLog.action.ilike(f"{action.strip()}%"))
    if actor:
        conditions.append(or_(AuditLog.actor_email.ilike(f"%{actor.strip()}%")))
    if entity:
        conditions.append(AuditLog.entity == entity.strip())
    if since is not None:
        conditions.append(AuditLog.created_at >= since)
    if until is not None:
        conditions.append(AuditLog.created_at <= until)

    total = int(db.scalar(select(func.count()).select_from(AuditLog).where(*conditions)) or 0)
    rows = db.scalars(
        select(AuditLog)
        .where(*conditions)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return AuditList(items=rows, total=total)
