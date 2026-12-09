"""Fire/smoke plugin, registry and temporal verification.

No Ultralytics, Torch or real checkpoint is used: the loader is injected, so
these tests describe the contract rather than the model.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from app.detection.base import (
    BoundingBox,
    Detection,
    DetectorUnavailable,
    InferenceError,
)
from app.detection.fire import FireSmokeDetector
from app.detection.registry import PluginRegistry, build_registry
from app.detection.temporal import TemporalFilter, TemporalPolicy
from app.ingest.frame import Frame

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
FIRE = 1
SMOKE = 0


class FakeTensor:
    def __init__(self, values: list) -> None:
        self._values = values

    def tolist(self) -> list:
        return self._values


class FakeBoxes:
    def __init__(self, rows: list[tuple[list[float], float, int]]) -> None:
        self.xyxy = FakeTensor([row[0] for row in rows])
        self.conf = FakeTensor([row[1] for row in rows])
        self.cls = FakeTensor([row[2] for row in rows])


class FakeResult:
    def __init__(self, rows: list[tuple[list[float], float, int]]) -> None:
        self.boxes = FakeBoxes(rows)


class FakeModel:
    def __init__(
        self,
        rows: list[tuple[list[float], float, int]] | None = None,
        *,
        names: dict[int, str] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.names = names if names is not None else {0: "smoke", 1: "fire"}
        self._rows = rows or []
        self._error = error
        self.calls = 0

    def predict(self, image: np.ndarray, **kwargs) -> list[FakeResult]:
        self.calls += 1
        if self._error is not None:
            raise self._error
        return [FakeResult(self._rows)]


def make_frame(width: int = 200, height: int = 100, camera_id: str = "CAM-1") -> Frame:
    return Frame(
        camera_id=camera_id,
        index=1,
        captured_at=time.monotonic(),
        image=np.zeros((height, width, 3), dtype=np.uint8),
    )


def make_detector(tmp_path: Path, model: FakeModel, **overrides) -> FireSmokeDetector:
    weight = tmp_path / "joint_yolo.pt"
    if not weight.exists():
        weight.write_bytes(b"fake checkpoint")
    options = {
        "model_loader": lambda path: model,
        "thresholds": {"fire": 0.40, "smoke": 0.40},
        "imgsz": 640,
    }
    options.update(overrides)
    return FireSmokeDetector(weight, **options)


def detection(
    event_type: str = "fire",
    confidence: float = 0.9,
    camera_id: str = "CAM-1",
    box: BoundingBox | None = None,
) -> Detection:
    return Detection(
        camera_id=camera_id,
        event_type=event_type,
        confidence=confidence,
        bounding_boxes=(box or BoundingBox(0.1, 0.1, 0.4, 0.5),),
        timestamp=NOW,
        model_name="test-model",
        model_version="abc123",
        label=event_type,
    )


# -- bounding boxes ---------------------------------------------------------


def test_box_is_normalized_and_clamped():
    box = BoundingBox.from_absolute(-10, -10, 250, 150, width=200, height=100)
    assert (box.x1, box.y1, box.x2, box.y2) == (0.0, 0.0, 1.0, 1.0)


def test_box_rejects_inverted_coordinates():
    with pytest.raises(ValueError):
        BoundingBox(0.6, 0.1, 0.2, 0.5)


def test_detection_to_dict_contains_required_fields():
    payload = detection().to_dict()
    for key in (
        "camera_id",
        "event_type",
        "confidence",
        "bounding_boxes",
        "timestamp",
        "model_name",
        "model_version",
    ):
        assert key in payload
    assert payload["bounding_boxes"][0]["x1"] == 0.1
    assert payload["timestamp"] == "2026-01-01T12:00:00+00:00"


# -- inference --------------------------------------------------------------


def test_detections_are_grouped_per_event_with_normalized_boxes(tmp_path):
    model = FakeModel(
        [
            ([20, 10, 120, 60], 0.81, FIRE),
            ([0, 0, 100, 50], 0.55, FIRE),
            ([150, 20, 190, 80], 0.66, SMOKE),
        ]
    )
    detector = make_detector(tmp_path, model)

    found = detector.detect(make_frame(), observed_at=NOW)

    assert [item.event_type for item in found] == ["fire", "smoke"]
    fire = found[0]
    assert fire.confidence == 0.81
    assert len(fire.bounding_boxes) == 2
    assert fire.timestamp == NOW
    assert fire.model_name == "wildfire-edge-sentinel/joint_yolo"
    assert len(fire.model_version) == 12
    first = fire.bounding_boxes[0]
    assert (first.x1, first.y1, first.x2, first.y2) == (0.0, 0.0, 0.5, 0.5)


def test_class_names_are_mapped_by_name_not_id(tmp_path):
    # Same ids, swapped names: the plugin must follow `model.names`.
    model = FakeModel(
        [([10, 10, 100, 90], 0.70, 0), ([120, 10, 190, 90], 0.90, 1)],
        names={0: "fire", 1: "smoke"},
    )
    detector = make_detector(tmp_path, model)

    found = {item.event_type: item.confidence for item in detector.detect(make_frame())}

    assert found == {"fire": 0.70, "smoke": 0.90}


def test_per_class_thresholds_are_applied(tmp_path):
    model = FakeModel([([10, 10, 100, 90], 0.45, FIRE), ([120, 10, 190, 90], 0.45, SMOKE)])
    detector = make_detector(tmp_path, model, thresholds={"fire": 0.40, "smoke": 0.60})

    found = detector.detect(make_frame())

    assert [item.event_type for item in found] == ["fire"]


def test_unknown_classes_are_ignored(tmp_path):
    model = FakeModel([([10, 10, 100, 90], 0.99, 2)], names={0: "smoke", 1: "fire", 2: "person"})
    detector = make_detector(tmp_path, model)

    assert detector.detect(make_frame()) == []


def test_zero_area_boxes_are_dropped(tmp_path):
    model = FakeModel([([10, 10, 10, 10], 0.99, FIRE)])
    detector = make_detector(tmp_path, model)

    assert detector.detect(make_frame()) == []


def test_empty_results_are_handled(tmp_path):
    detector = make_detector(tmp_path, FakeModel([]))
    assert detector.detect(make_frame()) == []


def test_missing_checkpoint_is_reported_clearly(tmp_path):
    detector = FireSmokeDetector(tmp_path / "absent.pt", model_loader=lambda path: FakeModel())

    with pytest.raises(DetectorUnavailable) as error:
        detector.detect(make_frame())

    assert "not found" in str(error.value)
    assert "--download" in str(error.value)
    assert detector.health()["model_present"] is False


def test_checkpoint_without_expected_classes_is_rejected(tmp_path):
    detector = make_detector(tmp_path, FakeModel(names={0: "person", 1: "car"}))

    with pytest.raises(DetectorUnavailable) as error:
        detector.detect(make_frame())

    assert "person" in str(error.value)


def test_unreadable_checkpoint_is_wrapped(tmp_path):
    def broken_loader(path):
        raise ValueError("torch archive is corrupt")

    weight = tmp_path / "broken.pt"
    weight.write_bytes(b"not a checkpoint")
    detector = FireSmokeDetector(weight, model_loader=broken_loader)

    with pytest.raises(DetectorUnavailable) as error:
        detector.detect(make_frame())

    assert "corrupt" in str(error.value)


def test_inference_failure_is_wrapped_and_recorded(tmp_path):
    detector = make_detector(tmp_path, FakeModel(error=RuntimeError("CUDA out of memory")))

    with pytest.raises(InferenceError) as error:
        detector.detect(make_frame())

    assert "CUDA out of memory" in str(error.value)
    health = detector.health()
    assert health["loaded"] is True
    assert health["last_error"] == "CUDA out of memory"


def test_model_is_loaded_once_across_frames(tmp_path):
    model = FakeModel([([10, 10, 100, 90], 0.9, FIRE)])
    loads = 0

    def loader(path):
        nonlocal loads
        loads += 1
        return model

    weight = tmp_path / "joint_yolo.pt"
    weight.write_bytes(b"fake checkpoint")
    detector = FireSmokeDetector(weight, model_loader=loader)

    detector.detect(make_frame())
    detector.detect(make_frame())

    assert loads == 1
    assert model.calls == 2


def test_reload_picks_up_a_replacement_checkpoint(tmp_path):
    first = FakeModel([([10, 10, 100, 90], 0.9, FIRE)])
    second = FakeModel([([10, 10, 100, 90], 0.9, FIRE)], names={0: "fire", 1: "smoke"})
    detector = make_detector(tmp_path, first)
    detector.detect(make_frame())

    replacement = tmp_path / "replacement.pt"
    replacement.write_bytes(b"other checkpoint")
    detector.reload(replacement)
    detector._loader = lambda path: second  # test seam: swap the runtime
    detector.detect(make_frame())

    assert first.calls == 1
    assert second.calls == 1


# -- registry ---------------------------------------------------------------


def test_registry_rejects_duplicate_modules(tmp_path):
    registry = PluginRegistry()
    plugin = make_detector(tmp_path, FakeModel())
    registry.register(plugin)
    with pytest.raises(ValueError):
        registry.register(plugin)


def test_registry_reports_enabled_and_missing_modules(tmp_path):
    registry = PluginRegistry()
    registry.register(make_detector(tmp_path, FakeModel()))

    assert registry.enabled_for({"fire_smoke": True, "fall": True}) == ["fire_smoke"]
    assert registry.unregistered_for({"fire_smoke": True, "fall": True}) == ["fall"]
    assert registry.enabled_for({"fire_smoke": False}) == []
    assert registry.module_keys() == ["fire_smoke"]


def test_registry_unknown_module_raises():
    with pytest.raises(KeyError):
        PluginRegistry().get("violence")


def test_build_registry_does_not_load_the_checkpoint():
    registry = build_registry()
    assert registry.module_keys() == ["fire_smoke", "fall", "violence", "accident", "panic"]
    assert registry.health()["fire_smoke"]["loaded"] is False
    assert registry.health()["fall"]["loaded"] is False
    assert registry.health()["violence"]["loaded"] is False
    assert registry.health()["accident"]["loaded"] is False


# -- temporal verification --------------------------------------------------


def test_confirms_only_after_three_consecutive_hits():
    filter_ = TemporalFilter(TemporalPolicy(min_hits=3, window=5, cooldown_seconds=30))

    assert filter_.update([detection()], now=NOW) == []
    assert filter_.update([detection()], now=NOW + timedelta(seconds=1)) == []
    confirmed = filter_.update([detection()], now=NOW + timedelta(seconds=2))

    assert len(confirmed) == 1
    assert confirmed[0].event_type == "fire"
    assert confirmed[0].hits == 3
    assert confirmed[0].first_seen == NOW
    assert confirmed[0].last_seen == NOW + timedelta(seconds=2)


def test_intermittent_hits_do_not_confirm():
    filter_ = TemporalFilter(TemporalPolicy(min_hits=3, window=5))

    results = []
    for index, present in enumerate([True, False, True, False, True, False]):
        found = [detection()] if present else []
        results.extend(filter_.update(found, now=NOW + timedelta(seconds=index)))

    assert results == []


def test_cooldown_blocks_a_second_confirmation():
    policy = TemporalPolicy(min_hits=2, window=4, cooldown_seconds=30)
    filter_ = TemporalFilter(policy)

    first = []
    for index in range(2):
        first.extend(filter_.update([detection()], now=NOW + timedelta(seconds=index)))
    assert len(first) == 1

    during = []
    for index in range(2, 6):
        during.extend(filter_.update([detection()], now=NOW + timedelta(seconds=index)))
    assert during == []

    after = []
    for index in (31, 32):
        after.extend(filter_.update([detection()], now=NOW + timedelta(seconds=index)))
    assert len(after) == 1


def test_cameras_are_tracked_independently():
    filter_ = TemporalFilter(TemporalPolicy(min_hits=2, window=4))

    filter_.update([detection(camera_id="CAM-1")], now=NOW)
    assert filter_.update([detection(camera_id="CAM-2")], now=NOW) == []

    confirmed = filter_.update([detection(camera_id="CAM-2")], now=NOW + timedelta(seconds=1))

    assert [item.camera_id for item in confirmed] == ["CAM-2"]


def test_camera_scope_does_not_reset_other_cameras():
    """Regression: a scoped tick for one camera must not count as a miss for another."""
    filter_ = TemporalFilter(TemporalPolicy(min_hits=3, window=5, cooldown_seconds=0))

    confirmed = []
    for index in range(3):
        now = NOW + timedelta(seconds=index)
        # CAM-2 is evaluated first with no detections; that silence must not
        # touch CAM-1's hit counter.
        filter_.update([], now=now, camera_ids=["CAM-2"])
        confirmed.extend(
            filter_.update([detection(camera_id="CAM-1")], now=now, camera_ids=["CAM-1"])
        )

    assert [item.camera_id for item in confirmed] == ["CAM-1"]


def test_low_confidence_detections_never_count():
    filter_ = TemporalFilter(TemporalPolicy(min_hits=1, window=2, min_confidence=0.5))

    assert filter_.update([detection(confidence=0.49)], now=NOW) == []
    assert len(filter_.update([detection(confidence=0.50)], now=NOW)) == 1


def test_confirmed_event_keeps_model_metadata_and_boxes():
    filter_ = TemporalFilter(TemporalPolicy(min_hits=1))
    box = BoundingBox(0.2, 0.3, 0.6, 0.8)
    found = filter_.update([detection(box=box)], now=NOW)

    payload = found[0].to_dict()

    assert payload["model_name"] == "test-model"
    assert payload["model_version"] == "abc123"
    assert payload["bounding_boxes"] == [{"x1": 0.2, "y1": 0.3, "x2": 0.6, "y2": 0.8}]


def test_policy_rejects_incoherent_windows():
    with pytest.raises(ValueError):
        TemporalPolicy(min_hits=4, window=3)
    with pytest.raises(ValueError):
        TemporalPolicy(min_hits=0)


def test_reset_clears_a_camera():
    filter_ = TemporalFilter(TemporalPolicy(min_hits=2))
    filter_.update([detection(camera_id="CAM-1")], now=NOW)
    filter_.reset("CAM-1")
    assert filter_.state() == {}
