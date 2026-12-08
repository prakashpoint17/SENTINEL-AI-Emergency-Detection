"""Stage-2 verification: structural motion inside a detection box.

The temporal filter proves a detection *persists*. It cannot tell a fire from a
red wall or a security light, because both persist. This verifier compares the
image patch inside the box across frames and asks whether its **structure**
changes:

* a static object (wall, sunset, lamp) is pixel-identical apart from brightness;
* a flame or smoke plume changes shape every frame.

Patches are mean/std normalized before comparison, so a light that flickers
brightness still scores near zero. That is the specific failure mode measured on
the corridor clip (see `docs/DETECTION.md`).

This is deliberately a weak, cheap check — not a classifier. It runs on the same
frame that produced the detection, needs no model and no GPU, and can only
*reject*; it never raises confidence.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from app.detection.base import BoundingBox
from app.ingest.frame import Frame


@dataclass(frozen=True, slots=True)
class VerificationPolicy:
    patch: int = 24
    min_change: float = 0.035
    samples: int = 2

    def __post_init__(self) -> None:
        if self.patch < 4:
            raise ValueError("patch must be at least 4 pixels")
        if not 0.0 <= self.min_change <= 1.0:
            raise ValueError("min_change must be within 0..1")
        if self.samples < 1:
            raise ValueError("samples must be at least 1")


def _normalized_patch(image: np.ndarray, box: BoundingBox, size: int) -> np.ndarray | None:
    height, width = image.shape[:2]
    x1 = int(box.x1 * width)
    y1 = int(box.y1 * height)
    x2 = int(round(box.x2 * width))
    y2 = int(round(box.y2 * height))
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(width, x2), min(height, y2)
    if x2 - x1 < 2 or y2 - y1 < 2:
        return None

    crop = image[y1:y2, x1:x2]
    grey = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
    resized = cv2.resize(grey, (size, size), interpolation=cv2.INTER_AREA).astype(np.float32)
    resized -= resized.mean()
    deviation = float(resized.std())
    if deviation < 1e-6:
        return np.zeros_like(resized)
    # Scale to unit standard deviation: global brightness cancels out.
    return resized / deviation


class StructuralMotionVerifier:
    """`evaluate()` returns True once motion has been seen in `samples` pairs."""

    def __init__(self, policy: VerificationPolicy | None = None) -> None:
        self.policy = policy or VerificationPolicy()
        self._previous: dict[tuple[str, str], np.ndarray] = {}
        self._streak: dict[tuple[str, str], int] = {}
        self._last_change: dict[tuple[str, str], float] = {}

    def evaluate(
        self, camera_id: str, event_type: str, frame: Frame, boxes: tuple[BoundingBox, ...]
    ) -> bool:
        if not boxes:
            return False
        key = (camera_id, event_type)
        largest = max(boxes, key=lambda item: item.area)
        patch = _normalized_patch(frame.image, largest, self.policy.patch)
        if patch is None:
            self.reset(camera_id, event_type)
            return False

        previous = self._previous.get(key)
        self._previous[key] = patch
        if previous is None or previous.shape != patch.shape:
            self._streak[key] = 0
            return False

        change = float(np.abs(patch - previous).mean())
        self._last_change[key] = change
        if change >= self.policy.min_change:
            self._streak[key] = self._streak.get(key, 0) + 1
        else:
            self._streak[key] = 0
        return self._streak.get(key, 0) >= self.policy.samples

    def change(self, camera_id: str, event_type: str) -> float | None:
        return self._last_change.get((camera_id, event_type))

    def reset(self, camera_id: str | None = None, event_type: str | None = None) -> None:
        for store in (self._previous, self._streak, self._last_change):
            for key in [
                key
                for key in store
                if (camera_id is None or key[0] == camera_id)
                and (event_type is None or key[1] == event_type)
            ]:
                del store[key]

    def state(self) -> dict[str, float]:
        return {
            f"{camera_id}:{event_type}": round(
                self._last_change.get((camera_id, event_type), 0.0), 4
            )
            for camera_id, event_type in self._previous
        }
