"""Responder directory with live assignment load.

Availability is derived (there is no separate presence service): an inactive
account is offline, three or more open assignments is busy, at least one open
assignment is engaged, otherwise available. The rule is exposed verbatim in the
UI so operators can interpret it.
"""

from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_capability
from app.db.models import Incident, User, utcnow
from app.schemas.admin import ResponderList, ResponderOut

router = APIRouter(prefix="/responders", tags=["responders"])

BUSY_THRESHOLD = 3


@router.get("", response_model=ResponderList)
def list_responders(
    include_inactive: bool = Query(default=True),
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("incident:read")),
) -> ResponderList:
    stmt = select(User).where(User.role == "responder").order_by(User.full_name, User.email)
    if not include_inactive:
        stmt = stmt.where(User.is_active)
    responders = db.scalars(stmt).all()

    emails = [row.email for row in responders]
    open_by_email: dict[str, int] = defaultdict(int)
    total_by_email: dict[str, int] = defaultdict(int)
    if emails:
        for email, status, count in db.execute(
            select(Incident.assigned_to, Incident.status, func.count())
            .where(Incident.assigned_to.in_(emails))
            .group_by(Incident.assigned_to, Incident.status)
        ).all():
            if email is None:
                continue
            total_by_email[email] += int(count)
            if status != "resolved":
                open_by_email[email] += int(count)

    items = []
    for row in responders:
        open_count = open_by_email.get(row.email, 0)
        if not row.is_active:
            availability = "offline"
        elif open_count >= BUSY_THRESHOLD:
            availability = "busy"
        elif open_count > 0:
            availability = "engaged"
        else:
            availability = "available"
        items.append(
            ResponderOut(
                id=row.id,
                email=row.email,
                full_name=row.full_name,
                role=row.role,
                is_active=row.is_active,
                last_login_at=row.last_login_at,
                open_assigned=open_count,
                total_assigned=total_by_email.get(row.email, 0),
                availability=availability,
            )
        )
    return ResponderList(items=items, generated_at=utcnow())
