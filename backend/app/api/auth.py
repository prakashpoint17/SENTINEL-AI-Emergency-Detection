"""Authentication: login, refresh, profile, logout."""

from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user, get_db
from app.api.errors import api_error
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.models import User, utcnow
from app.schemas.auth import LoginRequest, RefreshRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    """Equalise response time when the email is unknown."""
    return hash_password("timing-equalizer-not-a-real-password")


def _token_response(user: User) -> TokenResponse:
    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        refresh_token=create_refresh_token(user.id, user.role),
        expires_in=settings.access_token_minutes * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email))

    if user is None:
        verify_password(payload.password, _dummy_hash())
        record_audit(
            db,
            action="auth.login_failed",
            actor_email=payload.email,
            entity="user",
            ip=client_ip(request),
            meta={"reason": "unknown_email"},
        )
        db.commit()
        raise api_error(401, "auth.invalid_credentials", "Invalid email or password")

    if not verify_password(payload.password, user.password_hash):
        record_audit(
            db,
            action="auth.login_failed",
            actor=user,
            entity="user",
            entity_id=user.id,
            ip=client_ip(request),
            meta={"reason": "bad_password"},
        )
        db.commit()
        raise api_error(401, "auth.invalid_credentials", "Invalid email or password")

    if not user.is_active:
        raise api_error(403, "auth.disabled", "This account is disabled")

    user.last_login_at = utcnow()
    record_audit(
        db,
        action="auth.login",
        actor=user,
        entity="user",
        entity_id=user.id,
        ip=client_ip(request),
    )
    db.commit()
    return _token_response(user)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        claims = decode_token(payload.refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise api_error(401, "auth.invalid", str(exc)) from exc

    user = db.get(User, claims["sub"])
    if user is None or not user.is_active:
        raise api_error(401, "auth.inactive", "User is inactive or unknown")
    return _token_response(user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    record_audit(
        db,
        action="auth.logout",
        actor=user,
        entity="user",
        entity_id=user.id,
        ip=client_ip(request),
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
