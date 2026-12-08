"""Idempotent development seed data."""

from __future__ import annotations

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import User
from app.db.session import SessionLocal


def _seed_users() -> list[tuple[str, str, str]]:
    settings = get_settings()
    return [
        ("admin", settings.seed_admin_email, "Control Room Admin"),
        ("operator", settings.seed_operator_email, "Control Room Operator"),
        ("responder", settings.seed_responder_email, "Field Responder"),
    ]


def seed_database() -> int:
    """Create the demo users if they do not exist. Returns rows created."""
    settings = get_settings()
    created = 0
    with SessionLocal() as db:
        for role, email, full_name in _seed_users():
            exists = db.scalar(select(User).where(User.email == email))
            if exists is not None:
                continue
            db.add(
                User(
                    email=email,
                    full_name=full_name,
                    role=role,
                    password_hash=hash_password(settings.seed_password),
                )
            )
            created += 1
        db.commit()
    return created
