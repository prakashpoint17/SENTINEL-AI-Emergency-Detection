"""Tests for optical-flow panic detection, mixed-cadence temporal filtering, and auto-tuning."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
from app.core.config import get_settings
from app.detection.autotune import FalseAlarmTracker
from app.detection.base import BoundingBox, Detection
from app.detection.panic import PanicDetector
from app.detection.registry import build_registry
from app.detection.temporal import TemporalFilter, TemporalPolicy
from app.ingest.frame import Frame


def _frame(img: np.ndarray, idx: int = 0) -> Frame:
    return Frame(camera_id="cam-1", index=idx, captured_at=float(idx), image=img)


def test_registry_includes_all_five_modules() -> None:
    registry = build_registry(get_settings())
    assert set(registry.module_keys()) == {
        "fire_smoke",
        "fall",
        "violence",
        "accident",
        "panic",
    }


def test_panic_detector_ignores_static_and_uniform_pan() -> None:
    detector = PanicDetector(confidence_threshold=0.50)
    rng = np.random.default_rng(7)
    base = rng.integers(30, 220, size=(180, 320, 3), dtype=np.uint8)

    # First frame seeds buffer, second identical frame is static -> no panic.
    assert detector.detect(_frame(base, 0)) == []
    assert detector.detect(_frame(base.copy(), 1)) == []

    # Uniform horizontal shift across whole frame (camera pan / uniform jogger)
    panned = np.roll(base, shift=12, axis=1)
    assert detector.detect(_frame(panned, 2)) == []


def test_panic_detector_detects_chaotic_multidirectional_motion() -> None:
    detector = PanicDetector(confidence_threshold=0.45)
    img1 = np.zeros((180, 320, 3), dtype=np.uint8)
    # Place 4 bright blocks moving in 4 orthogonal directions (scattering panic).
    blocks = [(50, 80), (50, 220), (120, 80), (120, 220)]
    for y, x in blocks:
        img1[y - 12 : y + 12, x - 12 : x + 12] = 240

    img2 = np.zeros_like(img1)
    deltas = [(-10, -10), (-10, 10), (10, -10), (10, 10)]
    for (y, x), (dy, dx) in zip(blocks, deltas, strict=True):
        img2[y + dy - 12 : y + dy + 12, x + dx - 12 : x + dx + 12] = 240

    assert detector.detect(_frame(img1, 0)) == []
    detections = detector.detect(_frame(img2, 1))
    assert len(detections) == 1
    assert detections[0].event_type == "panic"
    assert detections[0].confidence >= 0.45


def test_temporal_filter_preserves_streak_when_other_module_skipped() -> None:
    filt = TemporalFilter(TemporalPolicy(min_hits=3, window=5, min_confidence=0.35))
    t0 = datetime(2026, 12, 9, 10, 0, 0, tzinfo=UTC)
    box = (BoundingBox(0.1, 0.1, 0.5, 0.5),)
    acc = Detection("cam-1", "accident", 0.70, box, t0, "m", "1")

    # Tick 1: accident runs & hits (1/3)
    assert (
        filt.update(
            [acc], now=t0, camera_ids=["cam-1"], evaluated_event_types={"accident", "fire"}
        )
        == []
    )
    # Tick 2: only fire runs (accident skipped due to min_interval_seconds) -> streak must NOT reset
    assert (
        filt.update(
            [],
            now=t0 + timedelta(seconds=1),
            camera_ids=["cam-1"],
            evaluated_event_types={"fire"},
        )
        == []
    )
    # Tick 3: accident runs & hits (2/3)
    assert (
        filt.update(
            [acc],
            now=t0 + timedelta(seconds=3),
            camera_ids=["cam-1"],
            evaluated_event_types={"accident", "fire"},
        )
        == []
    )
    # Tick 4: accident runs & hits (3/3) -> confirmed!
    confirmed = filt.update(
        [acc],
        now=t0 + timedelta(seconds=6),
        camera_ids=["cam-1"],
        evaluated_event_types={"accident", "fire"},
    )
    assert len(confirmed) == 1
    assert confirmed[0].event_type == "accident"


def test_false_alarm_tracker_autotunes_threshold() -> None:
    registry = build_registry(get_settings())
    tracker = FalseAlarmTracker(trigger_per_hour=3, step=0.05, max_threshold=0.80)
    fire = registry.get("fire_smoke")
    initial = fire.thresholds["fire"]
    now = datetime(2026, 12, 9, 10, 0, 0, tzinfo=UTC)

    tracker.record("fire", now=now, registry=registry)
    tracker.record("fire", now=now + timedelta(minutes=5), registry=registry)
    assert fire.thresholds["fire"] == initial

    res = tracker.record("fire", now=now + timedelta(minutes=10), registry=registry)
    assert res["false_alarms_last_hour"] == 3
    assert res["tuned"] is not None
    assert fire.thresholds["fire"] == round(initial + 0.05, 4)
