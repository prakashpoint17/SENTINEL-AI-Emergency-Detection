"""Role-based access control across the camera registry."""

from __future__ import annotations

from tests.support import API

PAYLOAD = {
    "name": "CAM-RBAC",
    "location": "Block B",
    "zone": "Entrance",
    "source_type": "rtsp",
    "stream_url": "rtsp://10.0.0.9:554/stream1",
}


def test_unauthenticated_request_is_rejected(client):
    response = client.get(f"{API}/cameras")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "auth.missing"


def test_operator_can_create_camera(client, operator_headers):
    response = client.post(f"{API}/cameras", json=PAYLOAD, headers=operator_headers)
    assert response.status_code == 201, response.text
    assert "10.0.0.9" in response.json()["stream_url"]


def test_responder_can_read_but_not_create(client, responder_headers):
    listing = client.get(f"{API}/cameras", headers=responder_headers)
    assert listing.status_code == 200

    response = client.post(f"{API}/cameras", json=PAYLOAD, headers=responder_headers)
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "auth.forbidden"


def test_operator_cannot_delete_camera(client, operator_headers, admin_headers):
    created = client.post(f"{API}/cameras", json=PAYLOAD, headers=operator_headers).json()

    denied = client.delete(f"{API}/cameras/{created['id']}", headers=operator_headers)
    assert denied.status_code == 403
    assert denied.json()["detail"]["code"] == "auth.forbidden"

    allowed = client.delete(f"{API}/cameras/{created['id']}", headers=admin_headers)
    assert allowed.status_code == 204


def test_responder_cannot_patch_camera(client, responder_headers, admin_headers):
    created = client.post(f"{API}/cameras", json=PAYLOAD, headers=admin_headers).json()
    response = client.patch(
        f"{API}/cameras/{created['id']}",
        json={"zone": "Roof"},
        headers=responder_headers,
    )
    assert response.status_code == 403
