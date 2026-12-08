"""System endpoints."""

from __future__ import annotations


def test_health_reports_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] is True
    assert body["version"]


def test_root_advertises_api(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["version"]
    assert body["docs"] == "/docs"
