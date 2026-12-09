"""Streaming endpoints: status, snapshot and the WebSocket preview handshake."""

from __future__ import annotations

import time

import numpy as np
import pytest
from app.api import streaming
from app.ingest.frame import Frame
from app.ingest.ring import FrameRing
from starlette.websockets import WebSocketDisconnect

from tests.support import API

CAMERA = {
    "name": "CAM-STREAM",
    "location": "Block C",
    "zone": "Dock",
    "source_type": "rtsp",
    "stream_url": "rtsp://10.0.0.8:554/stream1",
}


class FakeSupervisor:
    def __init__(self, ring: FrameRing | None = None) -> None:
        self._ring = ring

    def ring(self, camera_id: str) -> FrameRing | None:
        return self._ring

    def status(self, camera_id: str) -> dict:
        return {
            "camera_id": camera_id,
            "state": "live" if self._ring else "idle",
            "frames": self._ring.total if self._ring else 0,
            "measured_fps": 8.0,
            "last_frame_age_seconds": 0.1,
            "error": None,
        }


def make_ring() -> FrameRing:
    ring = FrameRing(capacity=4)
    ring.put(
        Frame(
            camera_id="cam",
            index=1,
            captured_at=time.monotonic(),
            image=np.zeros((90, 160, 3), dtype=np.uint8),
        )
    )
    return ring


def create_camera(client, headers) -> str:
    response = client.post(f"{API}/cameras", json=CAMERA, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_status_is_idle_without_a_worker(client, admin_headers):
    camera_id = create_camera(client, admin_headers)
    response = client.get(f"{API}/cameras/{camera_id}/status", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["state"] == "idle"


def test_status_reports_disabled_camera(client, admin_headers):
    camera_id = create_camera(client, admin_headers)
    client.patch(f"{API}/cameras/{camera_id}", json={"is_enabled": False}, headers=admin_headers)
    response = client.get(f"{API}/cameras/{camera_id}/status", headers=admin_headers)
    assert response.json()["state"] == "disabled"


def test_status_unknown_camera_is_404(client, admin_headers):
    response = client.get(
        f"{API}/cameras/00000000-0000-0000-0000-000000000000/status",
        headers=admin_headers,
    )
    assert response.status_code == 404


def test_frame_is_503_until_the_first_frame(client, admin_headers, monkeypatch):
    camera_id = create_camera(client, admin_headers)
    monkeypatch.setattr(streaming, "get_supervisor", lambda: FakeSupervisor(ring=None))
    response = client.get(f"{API}/cameras/{camera_id}/frame", headers=admin_headers)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "camera.no_frame"


def test_frame_returns_jpeg(client, admin_headers, monkeypatch):
    camera_id = create_camera(client, admin_headers)
    monkeypatch.setattr(streaming, "get_supervisor", lambda: FakeSupervisor(make_ring()))
    response = client.get(f"{API}/cameras/{camera_id}/frame", headers=admin_headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content[:2] == b"\xff\xd8"
    assert response.headers["cache-control"] == "no-store"


def test_preview_socket_streams_frame_then_status(client, admin_headers, monkeypatch):
    camera_id = create_camera(client, admin_headers)
    monkeypatch.setattr(streaming, "get_supervisor", lambda: FakeSupervisor(make_ring()))
    token = admin_headers["Authorization"].split(" ", 1)[1]

    with client.websocket_connect(f"{API}/cameras/{camera_id}/preview") as socket:
        socket.send_json({"type": "auth", "token": token})
        first = socket.receive()
        assert "bytes" in first
        assert first["bytes"][:2] == b"\xff\xd8"
        message = socket.receive_json()
        assert message["type"] == "status"
        assert message["state"] == "live"


def test_preview_socket_rejects_anonymous(client, admin_headers):
    camera_id = create_camera(client, admin_headers)
    with (
        pytest.raises(WebSocketDisconnect) as error,
        client.websocket_connect(f"{API}/cameras/{camera_id}/preview") as socket,
    ):
        socket.send_json({"type": "auth", "token": "not-a-token"})
        socket.receive_json()
    assert error.value.code == 4401


def test_preview_socket_handles_client_leaving_before_auth(client, admin_headers):
    """Navigating away during the handshake must not raise a server error."""
    camera_id = create_camera(client, admin_headers)
    with client.websocket_connect(f"{API}/cameras/{camera_id}/preview") as socket:
        socket.close()
    # A fresh socket still works after the abandoned handshake.
    status = client.get(f"{API}/cameras/{camera_id}/status", headers=admin_headers)
    assert status.status_code == 200
