"""Crowd panic / sudden running behaviour detector (optical-flow prototype).

Uses OpenCV Farneback dense optical flow on downscaled grayscale frames to
detect sudden, high-speed, multi-directional crowd movement. Designed to reject
uniform camera pan/shake (too much uniform motion) and single-direction
jogging/traffic (low directional entropy).
"""

from __future__ import annotations

import threading
import time
from datetime import UTC, datetime
from typing import Any

import cv2
import numpy as np

from app.core.config import Settings
from app.detection.base import BoundingBox, Detection
from app.ingest.frame import Frame

_FLOW_W = 160
_FLOW_H = 90


class PanicDetector:
    """Optical-flow crowd panic and sudden-rush heuristic detector."""

    module_key = "panic"
    model_name = "opencv-farneback-crowd-panic"
    model_version = "1.0.0-heuristic"
    structural_verification = False

    def __init__(
        self,
        *,
        confidence_threshold: float = 0.55,
        min_interval_seconds: float = 0.5,
        speed_threshold: float = 2.6,
        min_active_ratio: float = 0.06,
        max_active_ratio: float = 0.72,
    ) -> None:
        self.confidence_threshold = confidence_threshold
        self.min_interval_seconds = min_interval_seconds
        self.speed_threshold = speed_threshold
        self.min_active_ratio = min_active_ratio
        self.max_active_ratio = max_active_ratio

        self._lock = threading.Lock()
        self._prev_gray: dict[str, np.ndarray] = {}
        self._inferences = 0
        self._last_latency_ms: float | None = None
        self._last_error: str | None = None

    @classmethod
    def from_settings(cls, settings: Settings) -> PanicDetector:
        return cls(
            confidence_threshold=settings.panic_confidence,
            min_interval_seconds=settings.panic_min_interval_seconds,
        )

    def detect(
        self, frame: Frame, *, observed_at: datetime | None = None
    ) -> list[Detection]:
        started = time.perf_counter()
        at = observed_at or datetime.now(UTC)

        gray_full = cv2.cvtColor(frame.image, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray_full, (_FLOW_W, _FLOW_H), interpolation=cv2.INTER_AREA)

        with self._lock:
            prev = self._prev_gray.get(frame.camera_id)
            self._prev_gray[frame.camera_id] = gray

        if prev is None:
            return []

        flow = cv2.calcOpticalFlowFarneback(
            prev, gray, None, 0.5, 3, 15, 3, 5, 1.2, 0
        )
        mag, ang = cv2.cartToPolar(flow[..., 0], flow[..., 1])
        active_mask = mag > self.speed_threshold
        active_ratio = float(np.mean(active_mask))

        latency_ms = round((time.perf_counter() - started) * 1000.0, 1)
        with self._lock:
            self._inferences += 1
            self._last_latency_ms = latency_ms

        if active_ratio < self.min_active_ratio or active_ratio > self.max_active_ratio:
            return []

        active_mags = mag[active_mask]
        active_angs = ang[active_mask]
        # 8-bin directional entropy (0..1 normalized) distinguishes chaotic panic
        # / scattering from uniform jogging or traffic flow.
        hist, _ = np.histogram(active_angs, bins=8, range=(0.0, 2.0 * np.pi))
        probs = hist / max(1, int(hist.sum()))
        nz = probs[probs > 0]
        entropy = float(-np.sum(nz * np.log2(nz)) / np.log2(8)) if len(nz) > 1 else 0.0

        mean_speed = float(np.mean(active_mags))
        speed_score = min(1.0, (mean_speed - self.speed_threshold) / 4.5)
        area_score = min(1.0, active_ratio / 0.25)
        confidence = round(0.45 * speed_score + 0.35 * entropy + 0.20 * area_score, 4)

        if confidence < self.confidence_threshold or entropy < 0.45:
            return []

        ys, xs = np.where(active_mask)
        box = BoundingBox.from_absolute(
            float(xs.min()),
            float(ys.min()),
            float(xs.max() + 1),
            float(ys.max() + 1),
            width=_FLOW_W,
            height=_FLOW_H,
        )

        return [
            Detection(
                camera_id=frame.camera_id,
                event_type="panic",
                confidence=confidence,
                bounding_boxes=(box,),
                timestamp=at,
                model_name=self.model_name,
                model_version=self.model_version,
            )
        ]

    def health(self) -> dict[str, Any]:
        with self._lock:
            return {
                "module": self.module_key,
                "name": "Panic / crowd rush (Optical Flow)",
                "model_name": self.model_name,
                "model_path": "builtin:opencv-farneback",
                "model_present": True,
                "loaded": True,
                "prototype": True,
                "model_version": self.model_version,
                "device": "cpu",
                "imgsz": _FLOW_W,
                "thresholds": {"panic": self.confidence_threshold},
                "class_map": {"panic": "panic"},
                "classes": ["panic"],
                "inferences": self._inferences,
                "last_latency_ms": self._last_latency_ms,
                "last_error": self._last_error,
                "min_interval_seconds": self.min_interval_seconds,
                "structural_verification": self.structural_verification,
            }
