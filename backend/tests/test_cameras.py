"""Camera registry: masking, at-rest encryption, validation, lifecycle."""

from __future__ import annotations

from app.core.crypto import decrypt_secret
from app.db.models import Camera
from app.db.session import SessionLocal
from sqlalchemy import select

from tests.support import API

RTSP_WITH_CREDENTIALS = "rtsp://admin:s3cret@10.0.0.5:554/stream1"


def camera_payload(**overrides) -> dict:
    payload = {
        "name": "CAM-001",
        "location": "Block A",
        "floor": "2",
        "zone": "Corridor",
        "source_type": "rtsp",
        "stream_url": RTSP_WITH_CREDENTIALS,
        "fps_target": 10,
        "modules": {"fire_smoke": True, "fall": True},
        "sensitivity": {"fire_smoke": 0.4},
    }
    payload.update(overrides)
    return payload


def test_create_camera_masks_credentials(client, admin_headers):
    response = client.post(f"{API}/cameras", json=camera_payload(), headers=admin_headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["stream_url"] == "rtsp://admin:***@10.0.0.5:554/stream1"
    assert body["has_credentials"] is True
    assert body["zone"] == "Corridor"


def test_credentials_are_encrypted_at_rest(client, admin_headers):
    client.post(f"{API}/cameras", json=camera_payload(), headers=admin_headers)
    with SessionLocal() as db:
        camera = db.scalar(select(Camera).where(Camera.name == "CAM-001"))
        assert camera is not None
        assert camera.stream_url_enc
        assert "s3cret" not in camera.stream_url_enc
        assert decrypt_secret(camera.stream_url_enc) == RTSP_WITH_CREDENTIALS


def test_duplicate_camera_name_conflicts(client, admin_headers):
    client.post(f"{API}/cameras", json=camera_payload(), headers=admin_headers)
    response = client.post(f"{API}/cameras", json=camera_payload(), headers=admin_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "camera.exists"


def test_rtsp_requires_rtsp_scheme(client, admin_headers):
    response = client.post(
        f"{API}/cameras",
        json=camera_payload(stream_url="http://10.0.0.5/stream"),
        headers=admin_headers,
    )
    assert response.status_code == 422


def test_file_source_requires_url(client, admin_headers):
    response = client.post(
        f"{API}/cameras",
        json=camera_payload(source_type="file", stream_url=None),
        headers=admin_headers,
    )
    assert response.status_code == 422


def test_webcam_source_needs_no_url(client, admin_headers):
    response = client.post(
        f"{API}/cameras",
        json=camera_payload(name="CAM-WEB", source_type="webcam", stream_url=None),
        headers=admin_headers,
    )
    assert response.status_code == 201
    assert response.json()["has_credentials"] is False


def test_patch_merges_and_revalidates(client, admin_headers):
    created = client.post(f"{API}/cameras", json=camera_payload(), headers=admin_headers).json()

    ok = client.patch(
        f"{API}/cameras/{created['id']}",
        json={"zone": "Stairwell", "modules": {"fall": False}},
        headers=admin_headers,
    )
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["zone"] == "Stairwell"
    assert body["modules"] == {"fall": False}
    assert body["name"] == "CAM-001"

    bad = client.patch(
        f"{API}/cameras/{created['id']}",
        json={"stream_url": "http://10.0.0.5/stream"},
        headers=admin_headers,
    )
    assert bad.status_code == 422
    assert bad.json()["detail"]["code"] == "camera.invalid"


def test_patch_can_clear_credentials_for_webcam(client, admin_headers):
    created = client.post(f"{API}/cameras", json=camera_payload(), headers=admin_headers).json()
    response = client.patch(
        f"{API}/cameras/{created['id']}",
        json={"source_type": "webcam", "stream_url": None},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["has_credentials"] is False


def test_get_unknown_camera_is_404(client, admin_headers):
    response = client.get(
        f"{API}/cameras/00000000-0000-0000-0000-000000000000", headers=admin_headers
    )
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "camera.not_found"


def test_list_supports_search_and_pagination(client, admin_headers):
    client.post(f"{API}/cameras", json=camera_payload(name="CAM-001"), headers=admin_headers)
    client.post(
        f"{API}/cameras",
        json=camera_payload(name="CAM-002", zone="Loading Bay"),
        headers=admin_headers,
    )

    all_rows = client.get(f"{API}/cameras", headers=admin_headers).json()
    assert len(all_rows) == 2

    filtered = client.get(f"{API}/cameras?q=Loading", headers=admin_headers).json()
    assert [row["name"] for row in filtered] == ["CAM-002"]

    paged = client.get(f"{API}/cameras?limit=1&offset=1", headers=admin_headers).json()
    assert len(paged) == 1


def test_patch_to_existing_name_returns_conflict(client, admin_headers):
    first = client.post(f"{API}/cameras", json=camera_payload(name="CAM-A"), headers=admin_headers)
    second = client.post(f"{API}/cameras", json=camera_payload(name="CAM-B"), headers=admin_headers)
    assert first.status_code == 201
    assert second.status_code == 201

    response = client.patch(
        f"{API}/cameras/{second.json()['id']}",
        json={"name": "CAM-A"},
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "camera.exists"


def test_delete_camera(client, admin_headers):
    created = client.post(f"{API}/cameras", json=camera_payload(), headers=admin_headers).json()
    response = client.delete(f"{API}/cameras/{created['id']}", headers=admin_headers)
    assert response.status_code == 204
    assert client.get(f"{API}/cameras/{created['id']}", headers=admin_headers).status_code == 404
