"""Incident lifecycle: detection -> incident, operator workflow, evidence."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from app.core.config import get_settings
from app.db.models import Camera, Incident, IncidentTransition
from app.db.session import SessionLocal
from app.detection.base import BoundingBox
from app.detection.temporal import ConfirmedEvent
from app.services import incidents as service
from sqlalchemy import select

from tests.support import API


def _camera(name: str = "CAM-INC") -> Camera:
    with SessionLocal() as db:
        camera = Camera(name=name, source_type="file", modules={"fire_smoke": True})
        db.add(camera)
        db.commit()
        db.refresh(camera)
        return camera


def _event(camera_id: str, *, event_type: str = "fire", confidence: float = 0.81) -> ConfirmedEvent:
    now = datetime.now(UTC)
    return ConfirmedEvent(
        camera_id=camera_id,
        event_type=event_type,
        confidence=confidence,
        bounding_boxes=(BoundingBox(0.1, 0.2, 0.4, 0.5),),
        first_seen=now,
        last_seen=now,
        hits=3,
        model_name="test-detector",
        model_version="abc123",
    )


def _open(event_type: str = "fire", name: str = "CAM-INC") -> Incident:
    camera = _camera(name)
    with SessionLocal() as db:
        incident, created = service.record_event(
            db, event=_event(camera.id, event_type=event_type), camera=camera
        )
        assert created
        return incident


def test_record_event_merges_within_window(client):
    camera = _camera()
    with SessionLocal() as db:
        first, created = service.record_event(db, event=_event(camera.id), camera=camera)
        second, created_again = service.record_event(
            db, event=_event(camera.id, confidence=0.9), camera=camera
        )
    assert created is True
    assert created_again is False
    assert first.id == second.id
    assert second.detection_count == 2
    assert second.confidence == 0.9


def test_record_event_opens_one_row_per_camera_and_type(client):
    first = _open(name="CAM-A")
    second = _open(event_type="smoke", name="CAM-B")
    assert first.id != second.id


def test_incident_requires_authentication(client):
    assert client.get(f"{API}/incidents").status_code == 401
    assert client.get(f"{API}/incidents/summary").status_code == 401


def test_viewer_can_read_but_not_acknowledge(client, admin_headers):
    incident = _open()
    login = client.post(
        f"{API}/auth/login", json={"email": "admin@demo.local", "password": "TestPass123!"}
    )
    assert login.status_code == 200

    # Seed has no viewer by default; create one through the database.
    from app.core.security import hash_password
    from app.db.models import User

    with SessionLocal() as db:
        viewer = User(
            email="viewer@demo.local",
            full_name="Viewer",
            role="viewer",
            password_hash=hash_password("TestPass123!"),
        )
        db.add(viewer)
        db.commit()

    token = client.post(
        f"{API}/auth/login",
        json={"email": "viewer@demo.local", "password": "TestPass123!"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    listing = client.get(f"{API}/incidents", headers=headers)
    assert listing.status_code == 200
    assert listing.json()[0]["id"] == incident.id

    blocked = client.post(f"{API}/incidents/{incident.id}/ack", headers=headers)
    assert blocked.status_code == 403


def test_full_operator_workflow(client, admin_headers, operator_headers, responder_headers):
    incident = _open()
    base = f"{API}/incidents/{incident.id}"

    acked = client.post(f"{base}/ack", headers=operator_headers)
    assert acked.status_code == 200, acked.text
    assert acked.json()["status"] == "acknowledged"
    assert acked.json()["acked_by"] == "operator@demo.local"

    duplicate = client.post(f"{base}/ack", headers=operator_headers)
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "incident.invalid_transition"

    assigned = client.post(
        f"{base}/assign", json={"assignee": "responder@demo.local"}, headers=operator_headers
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["status"] == "assigned"
    assert assigned.json()["assigned_to"] == "responder@demo.local"

    escalated = client.post(
        f"{base}/escalate", json={"reason": "Spreading to rack B"}, headers=operator_headers
    )
    assert escalated.status_code == 200, escalated.text
    assert escalated.json()["status"] == "escalated"
    assert escalated.json()["severity"] == "critical"

    resolved = client.post(
        f"{base}/resolve",
        json={"note": "Extinguished by responder", "false_alarm": False},
        headers=responder_headers,
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolved_by"] == "responder@demo.local"

    detail = client.get(base, headers=responder_headers).json()
    transitions = [(row["from_status"], row["to_status"]) for row in detail["history"]]
    assert transitions[0] == ("", "open")
    assert ("open", "acknowledged") in transitions
    assert ("acknowledged", "assigned") in transitions
    assert ("assigned", "escalated") in transitions
    assert ("escalated", "resolved") in transitions

    active = client.get(f"{API}/incidents", params={"active": "true"}, headers=admin_headers)
    assert active.json() == []

    summary = client.get(f"{API}/incidents/summary", headers=admin_headers).json()
    assert summary["by_status"]["resolved"] == 1
    assert summary["active"] == 0


def test_incident_timestamps_are_utc_aware(client, admin_headers):
    """SQLite drops `tzinfo`; a naive timestamp is read as local time by the browser."""
    incident = _open()
    payload = client.get(f"{API}/incidents/{incident.id}", headers=admin_headers).json()

    stamps = [
        payload["first_seen_at"],
        payload["last_seen_at"],
        payload["created_at"],
        payload["updated_at"],
        payload["history"][0]["created_at"],
    ]
    for value in stamps:
        assert value.endswith(("Z", "+00:00")), value


def test_assignment_to_unknown_user_is_404(client, admin_headers):
    incident = _open()
    response = client.post(
        f"{API}/incidents/{incident.id}/assign",
        json={"assignee": "nobody@demo.local"},
        headers=admin_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "incident.assignee_unknown"


def test_delete_incident_cleans_history(client, admin_headers):
    incident = _open()
    response = client.delete(f"{API}/incidents/{incident.id}", headers=admin_headers)
    assert response.status_code == 204

    with SessionLocal() as db:
        assert db.get(Incident, incident.id) is None
        remaining = db.scalars(
            select(IncidentTransition).where(IncidentTransition.incident_id == incident.id)
        ).all()
        assert remaining == []


def test_snapshot_is_served_and_path_traversal_is_refused(client, admin_headers):
    incident = _open()
    settings = get_settings()
    relative = Path("incidents") / "2026-01-01" / f"{incident.id}.jpg"
    target = settings.evidence_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"\xff\xd8\xff\xd9")

    with SessionLocal() as db:
        row = db.get(Incident, incident.id)
        row.snapshot_path = relative.as_posix()
        db.commit()

    response = client.get(f"{API}/incidents/{incident.id}/snapshot", headers=admin_headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"

    with SessionLocal() as db:
        row = db.get(Incident, incident.id)
        row.snapshot_path = "../../etc/passwd"
        db.commit()

    escaped = client.get(f"{API}/incidents/{incident.id}/snapshot", headers=admin_headers)
    assert escaped.status_code == 404
