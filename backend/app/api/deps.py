"""Shared FastAPI dependencies: DB session, current user, authorisation."""

from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.api.errors import api_error
from app.core.rbac import has_capability
from app.core.security import TokenError, decode_token
from app.db.models import User
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)

__all__ = [
    "bearer_scheme",
    "client_ip",
    "get_current_user",
    "get_db",
    "require_capability",
    "require_roles",
]


def client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise api_error(401, "auth.missing", "Authentication required")
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
    except TokenError as exc:
        raise api_error(401, "auth.invalid", str(exc)) from exc

    user = db.get(User, payload["sub"])
    if user is None or not user.is_active:
        raise api_error(401, "auth.inactive", "User is inactive or unknown")
    return user


def require_roles(*roles: str):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise api_error(403, "auth.forbidden", f"Role '{user.role}' is not permitted")
        return user

    return dependency


def require_capability(capability: str):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if not has_capability(user.role, capability):
            raise api_error(403, "auth.forbidden", f"Role '{user.role}' lacks '{capability}'")
        return user

    return dependency
