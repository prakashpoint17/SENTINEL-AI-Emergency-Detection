"""User and role administration. Every route requires an admin capability."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, require_capability
from app.api.errors import api_error
from app.core.audit import record_audit
from app.core.security import hash_password
from app.db.models import User
from app.schemas.admin import RoleName, UserCreate, UserList, UserUpdate
from app.schemas.auth import UserOut

router = APIRouter(prefix="/users", tags=["users"])


def _get_or_404(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise api_error(404, "user.not_found", "User not found")
    return user


def _active_admins(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count()).select_from(User).where(User.role == "admin", User.is_active)
        )
        or 0
    )


@router.get("", response_model=UserList)
def list_users(
    q: str | None = Query(default=None, max_length=80),
    role: RoleName | None = None,
    active: bool | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("admin:read")),
) -> UserList:
    conditions = []
    if q:
        needle = f"%{q.strip()}%"
        conditions.append(or_(User.email.ilike(needle), User.full_name.ilike(needle)))
    if role:
        conditions.append(User.role == role)
    if active is not None:
        conditions.append(User.is_active.is_(active))

    total = int(
        db.scalar(select(func.count()).select_from(User).where(*conditions)) or 0
    )
    rows = db.scalars(
        select(User).where(*conditions).order_by(User.created_at).limit(limit).offset(offset)
    ).all()
    return UserList(items=[UserOut.model_validate(row) for row in rows], total=total)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_capability("admin:write")),
) -> UserOut:
    try:
        user = User(
            email=payload.email,
            full_name=payload.full_name,
            role=payload.role,
            password_hash=hash_password(payload.password),
            is_active=payload.is_active,
        )
    except ValueError as exc:
        raise api_error(422, "user.weak_password", str(exc)) from exc

    db.add(user)
    record_audit(
        db,
        action="user.created",
        actor=actor,
        entity="user",
        entity_id=user.id,
        meta={"email": user.email, "role": user.role},
        ip=client_ip(request),
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise api_error(409, "user.exists", "A user with this email already exists") from exc
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/{user_id}", response_model=UserOut)
def get_user(
    user_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("admin:read")),
) -> UserOut:
    return UserOut.model_validate(_get_or_404(db, user_id))


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    payload: UserUpdate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_capability("admin:write")),
) -> UserOut:
    user = _get_or_404(db, user_id)
    changes = payload.model_dump(exclude_unset=True)

    loses_admin = user.role == "admin" and user.is_active and (
        changes.get("role") not in (None, "admin") or changes.get("is_active") is False
    )
    if loses_admin and _active_admins(db) <= 1:
        raise api_error(409, "user.last_admin", "At least one active administrator must remain")
    if user.id == actor.id and changes.get("is_active") is False:
        raise api_error(409, "user.self_disable", "You cannot deactivate your own account")

    for field in ("full_name", "role", "is_active"):
        if field in changes:
            setattr(user, field, changes[field])
    if changes.get("password"):
        try:
            user.password_hash = hash_password(changes["password"])
        except ValueError as exc:
            raise api_error(422, "user.weak_password", str(exc)) from exc

    record_audit(
        db,
        action="user.updated",
        actor=actor,
        entity="user",
        entity_id=user.id,
        meta={"fields": sorted(changes), "role": user.role, "is_active": user.is_active},
        ip=client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)
