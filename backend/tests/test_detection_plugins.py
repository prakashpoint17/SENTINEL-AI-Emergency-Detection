"""Detector plugins: class mapping, thresholds, lazy loading and clip buffering."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from app.core.config import Settings
from app.detection.accident import AccidentDetector
from app.detection.base import DetectorUnavailable
from app.detection.fall import FallDetector
from app.detection.registry import build_registry
from app.detection.violence import ViolenceDetector
from app.ingest.frame import Frame


def _frame(index: int = 0, camera_id: str = "CAM-TEST") -> Frame:
    image = np.zeros((72, 96, 3), np.uint8)
    image[10:40, 20:60] = 180
    return Frame(camera_id=camera_id, index=index, captured_at=float(index), image=image)


class _FallItem(SimpleNamespace):
    pass


class _FakeFallModel:
    names = {0: "person", 1: "fallen_person"}

    def __init__(self, items: list[_FallItem] | None = None) -> None:
        self.items = items if items is not None else []

    def __call__(self, image, threshold: float | None = None):  # noqa: ARG002
        return self.items


def _fall_weights(tmp_path):
    folder = tmp_path / "fall"
    folder.mkdir()
    (folder / "model.safetensors").write_bytes(b"fake fall weights")
    (folder / "config.json").write_text("{}", encoding="utf-8")
    return folder


def test_fall_maps_fallen_person_and_ignores_person(tmp_path):
    items = [
        _FallItem(box=(10.0, 10.0, 58.0, 54.0), score=0.82, label="fallen_person"),
        _FallItem(box=(0.0, 0.0, 20.0, 40.0), score=0.99, label="person"),
        _FallItem(box=(1.0, 1.0, 2.0, 2.0), score=0.10, label="fallen_person"),
    ]
    detector = FallDetector(
        _fall_weights(tmp_path),
        confidence=0.5,
        model_loader=lambda path, device: _FakeFallModel(items),
    )

    found = detector.detect(_frame())

    assert [item.event_type for item in found] == ["fall"]
    assert found[0].confidence == pytest.approx(0.82)
    assert found[0].label == "fallen_person"
    box = found[0].bounding_boxes[0]
    assert 0.0 <= box.x1 < box.x2 <= 1.0
    assert 0.0 <= box.y1 < box.y2 <= 1.0
    assert detector.version != "unloaded"
    assert len(detector.version) == 12
    assert detector.health()["classes"] == ["person", "fallen_person"]


def test_fall_missing_checkpoint_is_reported(tmp_path):
    detector = FallDetector(tmp_path / "missing")
    with pytest.raises(DetectorUnavailable, match="download_detection_models.py --fall"):
        detector.detect(_frame())


def test_fall_loader_failure_is_reported(tmp_path):
    folder = _fall_weights(tmp_path)

    def broken(path, device):  # noqa: ARG001
        raise RuntimeError("corrupt checkpoint")

    detector = FallDetector(folder, model_loader=broken)
    with pytest.raises(DetectorUnavailable, match="cannot load fall checkpoint"):
        detector.detect(_frame())


class _ViolenceModel:
    def __init__(self, logits: list[float]) -> None:
        self.logits = logits
        self.calls = 0

    def __call__(self, tensor):
        self.calls += 1
        assert tensor.shape == (1, 3, 16, 64, 64)
        return torch.tensor([self.logits], dtype=torch.float32)


def _violence_weights(tmp_path):
    path = tmp_path / "violence.pt"
    path.write_bytes(b"fake violence weights")
    return path


def test_violence_needs_a_full_clip_then_holds_a_positive(tmp_path):
    model = _ViolenceModel([0.0, 2.0])
    now = [0.0]
    detector = ViolenceDetector(
        _violence_weights(tmp_path),
        confidence=0.4,
        num_frames=16,
        frame_size=64,
        classify_interval_seconds=100.0,
        hold_seconds=10.0,
        model_loader=lambda path, device: model,
        clock=lambda: now[0],
    )
    start = datetime(2026, 1, 1, tzinfo=UTC)

    for index in range(15):
        now[0] = float(index)
        assert detector.detect(_frame(index), observed_at=start + timedelta(seconds=index)) == []

    now[0] = 15.0
    found = detector.detect(_frame(15), observed_at=start + timedelta(seconds=15))
    assert [item.event_type for item in found] == ["violence"]
    assert found[0].confidence == pytest.approx(0.880797, rel=1e-4)
    assert found[0].bounding_boxes[0].to_dict() == {"x1": 0.0, "y1": 0.0, "x2": 1.0, "y2": 1.0}
    assert model.calls == 1

    # The next sampled frames reuse the held decision without a second forward pass.
    now[0] = 16.0
    held = detector.detect(_frame(16), observed_at=start + timedelta(seconds=20))
    assert [item.event_type for item in held] == ["violence"]
    assert model.calls == 1

    # After the hold expires the signal disappears.
    now[0] = 17.0
    assert detector.detect(_frame(17), observed_at=start + timedelta(seconds=40)) == []


def test_violence_below_threshold_never_fires(tmp_path):
    detector = ViolenceDetector(
        _violence_weights(tmp_path),
        confidence=0.4,
        num_frames=16,
        frame_size=64,
        classify_interval_seconds=0.0,
        model_loader=lambda path, device: _ViolenceModel([2.0, 0.0]),
        clock=lambda: 0.0,
    )
    start = datetime(2026, 1, 1, tzinfo=UTC)
    found = [
        detector.detect(_frame(index), observed_at=start + timedelta(seconds=index))
        for index in range(16)
    ]
    assert all(batch == [] for batch in found)
    assert detector.health()["model_present"] is True


class _AccidentModel:
    names = {0: "accident", 1: "vehicle"}

    def __init__(self, cls: list[int], conf: list[float]) -> None:
        self.cls = cls
        self.conf = conf

    def predict(self, image, **kwargs):  # noqa: ARG002
        boxes = SimpleNamespace(
            xyxy=[[10.0, 10.0, 58.0, 54.0], [0.0, 0.0, 20.0, 20.0]],
            conf=self.conf,
            cls=self.cls,
        )
        return [SimpleNamespace(boxes=boxes)]


def _accident_weights(tmp_path):
    path = tmp_path / "accident.pt"
    path.write_bytes(b"fake accident weights")
    return path


def test_accident_maps_only_accident_class(tmp_path):
    model = _AccidentModel(cls=[0, 1], conf=[0.72, 0.99])
    detector = AccidentDetector(
        _accident_weights(tmp_path),
        confidence=0.35,
        model_loader=lambda path: model,
    )

    found = detector.detect(_frame())

    assert [item.event_type for item in found] == ["accident"]
    assert found[0].confidence == pytest.approx(0.72)
    assert found[0].label == "accident"
    assert detector.version != "unloaded"
    assert detector.health()["classes"] == ["accident", "vehicle"]


def test_accident_missing_checkpoint_is_reported(tmp_path):
    detector = AccidentDetector(tmp_path / "missing.pt")
    with pytest.raises(DetectorUnavailable, match="download_detection_models.py --accident"):
        detector.detect(_frame())


def test_registry_registers_every_module_without_loading_weights():
    registry = build_registry(Settings())
    assert registry.module_keys() == ["fire_smoke", "fall", "violence", "accident", "panic"]
    health = registry.health()
    assert health["fire_smoke"]["module"] == "fire_smoke"
    assert health["fall"]["loaded"] is False
    assert health["violence"]["loaded"] is False
    assert health["accident"]["loaded"] is False
