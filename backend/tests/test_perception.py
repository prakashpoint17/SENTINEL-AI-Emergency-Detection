"""Perception loop: ring -> detector -> temporal -> verifier -> incident."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
from app.core.config import Settings
from app.db.models import Camera, Incident
from app.db.session import SessionLocal
from app.detection.base import BoundingBox, Detection
from app.detection.registry import PluginRegistry
from app.ingest.frame import Frame
from app.ingest.ring import FrameRing
from app.pipeline.perception import PerceptionSupervisor
from sqlalchemy import func, select


class FakeDetector:
    module_key = "fire_smoke"
    name = "fake fire"

    def __init__(self, always: bool = True) -> None:
        self.always = always
        self.calls = 0

    @property
    def version(self) -> str:
        return "fake-v1"

    def detect(self, frame: Frame, *, observed_at: datetime | None = None) -> list[Detection]:
        self.calls += 1
        if not self.always:
            return []
        return [
            Detection(
                camera_id=frame.camera_id,
                event_type="fire",
                confidence=0.9,
                bounding_boxes=(BoundingBox(0.1, 0.1, 0.5, 0.5),),
                timestamp=observed_at or datetime.now(UTC),
                model_name=self.name,
                model_version=self.version,
            )
        ]

    def health(self) -> dict:
        return {"calls": self.calls}


class ExplodingDetector(FakeDetector):
    def detect(self, frame: Frame, *, observed_at: datetime | None = None) -> list[Detection]:
        raise RuntimeError("model exploded")


class SlowDetector(FakeDetector):
    """A heavy plugin that declares its own cadence (e.g. YOLO11x accident)."""

    module_key = "fall"
    name = "slow fall"
    min_interval_seconds = 1.0
    structural_verification = False

    def detect(self, frame: Frame, *, observed_at: datetime | None = None) -> list[Detection]:
        self.calls += 1
        return [
            Detection(
                camera_id=frame.camera_id,
                event_type="fall",
                confidence=0.9,
                bounding_boxes=(BoundingBox(0.1, 0.1, 0.5, 0.5),),
                timestamp=observed_at or datetime.now(UTC),
                model_name=self.name,
                model_version=self.version,
            )
        ]


class SilentDetector(FakeDetector):
    """A module that is evaluated every frame but never detects anything."""

    module_key = "fall"
    name = "silent fall"
    structural_verification = False

    def detect(self, frame: Frame, *, observed_at: datetime | None = None) -> list[Detection]:
        self.calls += 1
        return []


class FakeIngest:
    def __init__(self, rings: dict[str, FrameRing]) -> None:
        self._rings = rings

    def rings(self) -> dict[str, FrameRing]:
        return dict(self._rings)


class AlwaysStatic:
    def evaluate(self, camera_id, event_type, frame, boxes) -> bool:
        return False

    def state(self) -> dict:
        return {}

    def reset(self, camera_id=None, event_type=None) -> None:  # noqa: ARG002
        return None


def _camera(modules: dict[str, bool] | None = None) -> Camera:
    with SessionLocal() as db:
        camera = Camera(
            name="CAM-LOOP",
            source_type="file",
            modules=modules if modules is not None else {"fire_smoke": True},
        )
        db.add(camera)
        db.commit()
        db.refresh(camera)
        return camera


def _settings(**overrides) -> Settings:
    values = {
        "detection_fps": 1000.0,
        "verification_enabled": False,
        "detection_confirm_hits": 3,
        "detection_window": 5,
        "detection_cooldown_seconds": 0.0,
    }
    values.update(overrides)
    return Settings(**values)


def _frame(camera_id: str, index: int) -> Frame:
    image = np.zeros((72, 96, 3), np.uint8)
    image[10:40, 20:60] = 200
    return Frame(camera_id=camera_id, index=index, captured_at=float(index), image=image)


def _run(supervisor: PerceptionSupervisor, count: int, start: float = 100.0) -> int:
    processed = 0
    for step in range(count):
        processed += supervisor.tick(now=start + step * 0.01)
    return processed


def test_three_consecutive_hits_open_one_incident(client):
    camera = _camera()
    ring = FrameRing()
    detector = FakeDetector()
    registry = PluginRegistry()
    registry.register(detector)
    supervisor = PerceptionSupervisor(
        settings=_settings(),
        registry=registry,
        ingest=FakeIngest({camera.id: ring}),
        snapshot_writer=lambda image, incident_id, when=None: "snapshots/test.jpg",
    )

    for index in range(3):
        ring.put(_frame(camera.id, index))
        supervisor.tick(now=100.0 + index * 0.01)

    with SessionLocal() as db:
        rows = db.scalars(select(Incident)).all()
    assert len(rows) == 1
    assert rows[0].event_type == "fire"
    assert rows[0].camera_name == "CAM-LOOP"
    assert rows[0].confidence == 0.9

    health = supervisor.health()
    state = health["cameras"][camera.id]
    assert state["confirmed"] == 1
    assert state["incidents"] == 1


def test_static_lookalike_is_confirmed_then_rejected(client):
    camera = _camera()
    ring = FrameRing()
    detector = FakeDetector()
    registry = PluginRegistry()
    registry.register(detector)
    supervisor = PerceptionSupervisor(
        settings=_settings(),
        registry=registry,
        verifier=AlwaysStatic(),
        ingest=FakeIngest({camera.id: ring}),
        snapshot_writer=lambda *args, **kwargs: "snapshots/test.jpg",
    )

    for index in range(3):
        ring.put(_frame(camera.id, index))
        supervisor.tick(now=100.0 + index * 0.01)

    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Incident)) == 0
    assert supervisor.health()["cameras"][camera.id]["rejected_static"] == 1


def test_repeat_frame_is_not_processed_twice(client):
    camera = _camera()
    ring = FrameRing()
    detector = FakeDetector()
    registry = PluginRegistry()
    registry.register(detector)
    supervisor = PerceptionSupervisor(
        settings=_settings(),
        registry=registry,
        ingest=FakeIngest({camera.id: ring}),
        snapshot_writer=lambda *args, **kwargs: "snapshots/test.jpg",
    )

    ring.put(_frame(camera.id, 7))
    first = supervisor.tick(now=100.0)
    second = supervisor.tick(now=101.0)
    assert first == 1
    assert second == 0
    assert detector.calls == 1


def test_two_modules_do_not_reset_each_others_counters(client):
    """Regression: a silent detector must not reset a loud one's hit counter.

    The temporal filter used to be fed once per module, so every other module's
    empty result counted as a miss and no incident could ever be confirmed.
    """
    camera = _camera(modules={"fire_smoke": True, "fall": True})
    ring = FrameRing()
    registry = PluginRegistry()
    registry.register(FakeDetector())
    registry.register(SilentDetector())
    supervisor = PerceptionSupervisor(
        settings=_settings(),
        registry=registry,
        ingest=FakeIngest({camera.id: ring}),
        snapshot_writer=lambda *args, **kwargs: "snapshots/test.jpg",
    )

    for index in range(3):
        ring.put(_frame(camera.id, index))
        supervisor.tick(now=100.0 + index * 0.01)

    with SessionLocal() as db:
        rows = db.scalars(select(Incident)).all()
    assert len(rows) == 1
    assert rows[0].event_type == "fire"


def test_module_interval_limits_heavy_plugins(client):
    camera = _camera(modules={"fall": True})
    ring = FrameRing()
    detector = SlowDetector()
    registry = PluginRegistry()
    registry.register(detector)
    supervisor = PerceptionSupervisor(
        settings=_settings(),
        registry=registry,
        ingest=FakeIngest({camera.id: ring}),
        snapshot_writer=lambda *args, **kwargs: "snapshots/test.jpg",
    )

    for index in range(11):
        ring.put(_frame(camera.id, index))
        supervisor.tick(now=100.0 + index * 0.1)

    # 11 sampled frames across 1.0 s: the 1 s module runs at 100.0 and 101.0.
    assert detector.calls == 2


def test_disabled_camera_is_skipped(client):
    camera = _camera()
    with SessionLocal() as db:
        row = db.get(Camera, camera.id)
        row.is_enabled = False
        db.commit()

    ring = FrameRing()
    ring.put(_frame(camera.id, 1))
    registry = PluginRegistry()
    detector = FakeDetector()
    registry.register(detector)
    supervisor = PerceptionSupervisor(
        settings=_settings(), registry=registry, ingest=FakeIngest({camera.id: ring})
    )
    assert supervisor.tick(now=100.0) == 0
    assert detector.calls == 0


def test_plugin_failure_is_recorded_not_fatal(client):
    camera = _camera()
    ring = FrameRing()
    ring.put(_frame(camera.id, 1))
    registry = PluginRegistry()
    registry.register(ExplodingDetector())
    supervisor = PerceptionSupervisor(
        settings=_settings(), registry=registry, ingest=FakeIngest({camera.id: ring})
    )
    supervisor.tick(now=100.0)
    state = supervisor.health()["cameras"][camera.id]
    assert state["last_error"] == "model exploded"
    assert state["frames"] == 1


def test_camera_without_enabled_modules_is_not_inferred(client):
    camera = _camera(modules={})
    ring = FrameRing()
    ring.put(_frame(camera.id, 1))
    registry = PluginRegistry()
    detector = FakeDetector()
    registry.register(detector)
    supervisor = PerceptionSupervisor(
        settings=_settings(), registry=registry, ingest=FakeIngest({camera.id: ring})
    )
    supervisor.tick(now=100.0)
    assert detector.calls == 0
