"""Shared test helpers."""

from __future__ import annotations

from fastapi.testclient import TestClient

API = "/api/v1"
SEED_PASSWORD = "TestPass123!"


def login(client: TestClient, email: str, password: str = SEED_PASSWORD) -> dict:
    response = client.post(f"{API}/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
