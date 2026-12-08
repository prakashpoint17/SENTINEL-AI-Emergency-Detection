"""Authentication, token lifecycle and audit tests."""

from __future__ import annotations

from app.db.models import AuditLog
from app.db.session import SessionLocal
from sqlalchemy import select

from tests.support import API, SEED_PASSWORD, login


def test_login_returns_tokens_and_profile(client):
    body = login(client, "admin@demo.local")
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 15 * 60
    assert body["user"]["role"] == "admin"
    assert body["access_token"]
    assert body["refresh_token"]
    assert "password_hash" not in body["user"]


def test_login_wrong_password_is_rejected(client):
    response = client.post(
        f"{API}/auth/login",
        json={"email": "admin@demo.local", "password": "definitely-wrong"},
    )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "auth.invalid_credentials"


def test_login_unknown_email_is_rejected(client):
    response = client.post(
        f"{API}/auth/login",
        json={"email": "nobody@demo.local", "password": SEED_PASSWORD},
    )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "auth.invalid_credentials"


def test_failed_login_is_audited(client):
    client.post(
        f"{API}/auth/login",
        json={"email": "admin@demo.local", "password": "wrong"},
    )
    with SessionLocal() as db:
        rows = db.scalars(select(AuditLog).where(AuditLog.action == "auth.login_failed")).all()
    assert len(rows) == 1
    assert rows[0].actor_email == "admin@demo.local"


def test_successful_login_is_audited(client):
    login(client, "operator@demo.local")
    with SessionLocal() as db:
        rows = db.scalars(select(AuditLog).where(AuditLog.action == "auth.login")).all()
    assert len(rows) == 1
    assert rows[0].actor_email == "operator@demo.local"


def test_me_returns_current_user(client, admin_headers):
    response = client.get(f"{API}/auth/me", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "admin@demo.local"


def test_me_requires_authentication(client):
    response = client.get(f"{API}/auth/me")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "auth.missing"


def test_invalid_token_is_rejected(client):
    response = client.get(f"{API}/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "auth.invalid"


def test_refresh_rotates_tokens(client):
    tokens = login(client, "admin@demo.local")
    response = client.post(
        f"{API}/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]


def test_access_token_is_not_accepted_as_refresh(client):
    tokens = login(client, "admin@demo.local")
    response = client.post(
        f"{API}/auth/refresh",
        json={"refresh_token": tokens["access_token"]},
    )
    assert response.status_code == 401


def test_logout_is_audited(client, admin_headers):
    response = client.post(f"{API}/auth/logout", headers=admin_headers)
    assert response.status_code == 204
    with SessionLocal() as db:
        rows = db.scalars(select(AuditLog).where(AuditLog.action == "auth.logout")).all()
    assert len(rows) == 1
