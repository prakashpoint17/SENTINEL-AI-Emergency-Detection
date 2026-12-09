"""Simulation API: a restarted stream must re-point its camera, not duplicate it.

The publisher processes are runtime-only state, so after an API restart the
operator starts the same simulation again. The camera row already exists and
camera names are unique, so the API reuses the simulated camera by name.
Physical cameras must never be adopted by this path.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.api import simulation as simulation_api
from app.core.crypto import decrypt_secret, encrypt_secret
from app.db.models import Camera
from app.db.session import SessionLocal
from fastapi.testclient import TestClient
from sqlalchemy import select


@dataclass
class _FakeSimulation:
    key: str
    name: str
    video_path: str
    rtsp_url: str
    location: str = ""
    floor: str = ""
    zone: str = ""
    fps: int = 10
    loop: bool = True
    status: str = "publishing"
    error: str | None = None
    camera_id: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    started_at: str | None = None
    pid: int | None = 1234

    def public(self) -> dict:
        return {
            "key": self.key,
            "name": self.name,
            "video_path": self.video_path,
            "rtsp_url": self.rtsp_url,
            "location": self.location,
            "floor": self.floor,
            "zone": self.zone,
            "fps": self.fps,
            "loop": self.loop,
            "status": self.status,
            "error": self.error,
            "camera_id": self.camera_id,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "pid": self.pid,
        }


class _FakeManager:
    def __init__(self) -> None:
        self.simulations: list[_FakeSimulation] = []
        self.deleted: list[str] = []

    def create(self, *, name: str, video_path: str, **kwargs) -> _FakeSimulation:
        index = len(self.simulations) + 1
        simulation = _FakeSimulation(
            key=f"sim-{index}",
            name=name,
            video_path=video_path,
            rtsp_url=f"rtsp://127.0.0.1:8554/sim/sim-{index}",
            fps=kwargs.get("fps", 10),
            loop=kwargs.get("loop", True),
        )
        self.simulations.append(simulation)
        return simulation

    def refresh(self) -> None:
        return None

    def delete(self, key: str) -> None:
        self.deleted.append(key)
        self.simulations = [s for s in self.simulations if s.key != key]


class _FakePerception:
    def module_keys(self) -> list[str]:
        return ["fire_smoke", "fall"]


def _fake_services(monkeypatch) -> _FakeManager:
    manager = _FakeManager()
    monkeypatch.setattr(simulation_api, "get_simulation_manager", lambda: manager)
    monkeypatch.setattr(simulation_api, "get_perception", lambda: _FakePerception())
    return manager


def _simulated_cameras() -> list[Camera]:
    with SessionLocal() as db:
        return list(db.scalars(select(Camera).where(Camera.origin == "simulated")))


def test_restart_reuses_existing_simulated_camera(client: TestClient, admin_headers, monkeypatch):
    manager = _fake_services(monkeypatch)

    with SessionLocal() as db:
        camera = Camera(
            name="SIM Fire Clear",
            origin="simulated",
            source_type="rtsp",
            stream_url_enc=encrypt_secret("rtsp://127.0.0.1:8554/sim/dead"),
            is_enabled=False,
        )
        db.add(camera)
        db.commit()
        camera_id = camera.id

    response = client.post(
        "/api/v1/simulation",
        headers=admin_headers,
        json={"name": "SIM Fire Clear", "video_path": "data/samples/fire/fire_demo_2.mp4"},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["camera_id"] == camera_id
    assert body["rtsp_url"] == "rtsp://127.0.0.1:8554/sim/sim-1"

    cameras = _simulated_cameras()
    assert len(cameras) == 1, "restarting a simulation must not duplicate its camera"
    camera = cameras[0]
    assert camera.id == camera_id
    assert camera.is_enabled is True
    assert decrypt_secret(camera.stream_url_enc) == "rtsp://127.0.0.1:8554/sim/sim-1"
    assert camera.modules == {"fire_smoke": True, "fall": True}
    assert manager.deleted == []


def test_physical_camera_is_never_adopted(client: TestClient, admin_headers, monkeypatch):
    manager = _fake_services(monkeypatch)

    with SessionLocal() as db:
        db.add(
            Camera(
                name="Front Door",
                origin="physical",
                source_type="rtsp",
                stream_url_enc=encrypt_secret("rtsp://10.0.0.5/stream1"),
            )
        )
        db.commit()

    response = client.post(
        "/api/v1/simulation",
        headers=admin_headers,
        json={"name": "Front Door", "video_path": "data/samples/fire/fire_demo_2.mp4"},
    )

    # Name uniqueness rejects the registration and the publisher is cleaned up.
    assert response.status_code == 409, response.text
    assert manager.deleted == ["sim-1"]

    with SessionLocal() as db:
        camera = db.scalar(select(Camera).where(Camera.name == "Front Door"))
        assert camera is not None
        assert camera.origin == "physical"
        assert decrypt_secret(camera.stream_url_enc) == "rtsp://10.0.0.5/stream1"
