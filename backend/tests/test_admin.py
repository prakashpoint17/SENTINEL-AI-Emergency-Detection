"""Administration, analytics, responder scoping and password recovery."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.db.models import Camera, Incident
from app.db.session import SessionLocal

from tests.support import API


def _incident(
    *,
    event_type: str = "fire",
    severity: str = "critical",
    status: str = "open",
    camera_name: str = "CAM-TEST",
    assigned_to: str | None = None,
    false_alarm: bool = False,
    acked_minutes: int | None = None,
    resolved_minutes: int | None = None,
) -> Incident:
    now = datetime.now(UTC)
    with SessionLocal() as db:
        camera = db.query(Camera).filter(Camera.name == camera_name).one_or_none()
        if camera is None:
            camera = Camera(name=camera_name, source_type="file", modules={"fire_smoke": True})
            db.add(camera)
            db.commit()
            db.refresh(camera)
        incident = Incident(
            camera_id=camera.id,
            camera_name=camera_name,
            event_type=event_type,
            severity=severity,
            status=status,
            confidence=0.82,
            model_name="test-detector",
            model_version="abc123",
            detection_count=3,
            first_seen_at=now - timedelta(minutes=30),
            last_seen_at=now,
            assigned_to=assigned_to,
            assigned_at=now if assigned_to else None,
            acked_at=(now - timedelta(minutes=30) + timedelta(minutes=acked_minutes))
            if acked_minutes is not None
            else None,
            resolved_at=(now - timedelta(minutes=30) + timedelta(minutes=resolved_minutes))
            if resolved_minutes is not None
            else None,
            resolved_by="responder@demo.local" if resolved_minutes is not None else None,
            false_alarm=false_alarm,
        )
        db.add(incident)
        db.commit()
        db.refresh(incident)
        return incident


# -- users -----------------------------------------------------------------


def test_user_management_is_admin_only(client, admin_headers, operator_headers):
    assert client.get(f"{API}/users", headers=operator_headers).status_code == 403
    listing = client.get(f"{API}/users", headers=admin_headers)
    assert listing.status_code == 200
    assert listing.json()["total"] == 3


def test_create_user_and_login(client, admin_headers):
    created = client.post(
        f"{API}/users",
        json={
            "email": "New.Operator@Demo.Local",
            "full_name": "New Operator",
            "role": "operator",
            "password": "StrongPass123!",
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    assert created.json()["email"] == "new.operator@demo.local"

    duplicate = client.post(
        f"{API}/users",
        json={
            "email": "new.operator@demo.local",
            "full_name": "Dup",
            "role": "viewer",
            "password": "StrongPass123!",
        },
        headers=admin_headers,
    )
    assert duplicate.status_code == 409

    login = client.post(
        f"{API}/auth/login",
        json={"email": "new.operator@demo.local", "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "operator"


def test_last_admin_cannot_be_demoted(client, admin_headers):
    listing = client.get(f"{API}/users", headers=admin_headers).json()
    admin = next(row for row in listing["items"] if row["role"] == "admin")
    response = client.patch(
        f"{API}/users/{admin['id']}",
        json={"role": "viewer"},
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "user.last_admin"


def test_audit_log_contains_administration_actions(client, admin_headers):
    client.post(
        f"{API}/users",
        json={
            "email": "audited@demo.local",
            "full_name": "Audited",
            "role": "viewer",
            "password": "StrongPass123!",
        },
        headers=admin_headers,
    )
    listing = client.get(
        f"{API}/audit", params={"action": "user.created"}, headers=admin_headers
    )
    assert listing.status_code == 200
    assert listing.json()["total"] >= 1
    assert listing.json()["items"][0]["entity"] == "user"


# -- analytics -------------------------------------------------------------


def test_analytics_use_stored_incidents(client, operator_headers):
    _incident(event_type="fire", severity="critical", acked_minutes=2, resolved_minutes=10)
    _incident(event_type="fall", severity="critical", status="resolved", false_alarm=True)

    response = client.get(f"{API}/analytics/overview?days=7", headers=operator_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["totals"]["incidents"] == 2
    assert body["by_type"]["fire"] == 1
    assert body["by_type"]["fall"] == 1
    assert body["totals"]["false_alarms"] == 1
    assert body["response"]["avg_ack_seconds"] == 120.0
    assert len(body["trend"]) == 7
    assert body["cameras"]["total"] >= 1


def test_incidents_csv_export(client, admin_headers):
    incident = _incident()
    response = client.get(f"{API}/reports/incidents.csv?days=7", headers=admin_headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert incident.id in response.text


# -- responders ------------------------------------------------------------


def test_responders_report_assignment_load(client, operator_headers, admin_headers):
    _incident(assigned_to="responder@demo.local")
    response = client.get(f"{API}/responders", headers=operator_headers)
    assert response.status_code == 200
    responder = next(
        row for row in response.json()["items"] if row["email"] == "responder@demo.local"
    )
    assert responder["open_assigned"] == 1
    assert responder["availability"] == "engaged"
    assert client.get(f"{API}/responders", headers=admin_headers).status_code == 200


def test_responder_only_sees_assigned_incidents(
    client, admin_headers, responder_headers
):
    unassigned = _incident(event_type="fire")
    assert client.get(f"{API}/incidents", headers=responder_headers).json() == []
    assert (
        client.get(f"{API}/incidents/{unassigned.id}", headers=responder_headers).status_code
        == 404
    )

    assigned = _incident(event_type="fall", assigned_to="responder@demo.local")
    rows = client.get(f"{API}/incidents", headers=responder_headers).json()
    assert [row["id"] for row in rows] == [assigned.id]
    assert (
        client.get(f"{API}/incidents/{assigned.id}", headers=responder_headers).status_code
        == 200
    )
    # Admin still sees both.
    assert len(client.get(f"{API}/incidents", headers=admin_headers).json()) == 2


def test_incident_filters(client, admin_headers):
    _incident(event_type="fire", severity="critical")
    fall = _incident(event_type="fall", severity="warning")
    rows = client.get(
        f"{API}/incidents", params={"event_type": "fall"}, headers=admin_headers
    ).json()
    assert [row["id"] for row in rows] == [fall.id]
    rows = client.get(f"{API}/incidents", params={"q": "CAM-TEST"}, headers=admin_headers).json()
    assert len(rows) == 2


# -- notifications and health ---------------------------------------------


def test_notification_config_and_logs(client, admin_headers, operator_headers):
    assert client.get(f"{API}/notifications/config", headers=operator_headers).status_code == 403
    config = client.get(f"{API}/notifications/config", headers=admin_headers)
    assert config.status_code == 200
    assert {channel["name"] for channel in config.json()["channels"]} == {
        "Telegram",
        "ntfy",
        "SMTP",
    }
    logs = client.get(f"{API}/notifications/logs", headers=admin_headers)
    assert logs.status_code == 200


def test_notification_test_endpoint(client, admin_headers, monkeypatch):
    monkeypatch.setattr(
        "app.api.system.test_channels",
        lambda channel="all": {"telegram": True, "ntfy": False, "smtp": False},
    )
    response = client.post(
        f"{API}/notifications/test", json={"channel": "all"}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["results"]["telegram"] is True
    assert "1/3" in response.json()["detail"]


def test_system_metrics(client, admin_headers):
    response = client.get(f"{API}/system/metrics", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["database"]["ok"] is True
    assert "memory" in body
    assert body["workers"]["celery"] == "unavailable"


def test_detection_models_registry(client, admin_headers):
    response = client.get(f"{API}/detection/models", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert {model["module_key"] for model in body["models"]} == {
        "fire_smoke",
        "fall",
        "violence",
        "accident",
    }
    assert all(model["evaluated_on_platform"] is False for model in body["models"])


# -- password recovery -----------------------------------------------------


def test_password_reset_flow(client):
    request = client.post(f"{API}/auth/forgot-password", json={"email": "responder@demo.local"})
    assert request.status_code == 202
    token = request.json()["reset_token"]
    assert token

    reset = client.post(
        f"{API}/auth/reset-password",
        json={"token": token, "new_password": "EvenStronger123!"},
    )
    assert reset.status_code == 200

    old = client.post(
        f"{API}/auth/login",
        json={"email": "responder@demo.local", "password": "TestPass123!"},
    )
    assert old.status_code == 401
    new = client.post(
        f"{API}/auth/login",
        json={"email": "responder@demo.local", "password": "EvenStronger123!"},
    )
    assert new.status_code == 200


def test_unknown_email_password_request_does_not_leak(client):
    response = client.post(f"{API}/auth/forgot-password", json={"email": "nobody@demo.local"})
    assert response.status_code == 202
    assert response.json()["reset_token"] is None
