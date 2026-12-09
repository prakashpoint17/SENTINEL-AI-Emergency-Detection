"""Video upload endpoint used by the live monitoring "analyse footage" flow."""

from __future__ import annotations

from tests.support import API


def test_upload_video_returns_stored_path(client, admin_headers):
    response = client.post(
        f"{API}/uploads/video",
        files={"file": ("street fight.mp4", b"\x00\x00\x00\x18ftypmp42test", "video/mp4")},
        headers=admin_headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["size_bytes"] > 0
    assert body["path"].endswith(".mp4")
    assert body["stored_name"].endswith(".mp4")

    # The returned path is valid input for an upload source camera.
    created = client.post(
        f"{API}/cameras",
        json={
            "name": "UPLOAD-TEST",
            "source_type": "upload",
            "stream_url": body["path"],
            "modules": {"violence": True},
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    assert created.json()["source_type"] == "upload"


def test_upload_rejects_non_video(client, admin_headers):
    response = client.post(
        f"{API}/uploads/video",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        headers=admin_headers,
    )
    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "upload.unsupported_type"


def test_upload_requires_camera_write(client, responder_headers):
    response = client.post(
        f"{API}/uploads/video",
        files={"file": ("clip.mp4", b"data", "video/mp4")},
        headers=responder_headers,
    )
    assert response.status_code == 403
