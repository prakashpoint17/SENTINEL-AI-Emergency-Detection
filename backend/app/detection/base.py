"""Detection plugin contract and result types.

A plugin owns exactly one emergency type. It receives a decoded frame and returns
`Detection` values whose boxes are **normalized** to 0..1, so every downstream
stage (verification, incident FSM, API) is independent of the source resolution.

The contract is deliberately small: no plugin is allowed to decode video, touch
the database or send alerts. That keeps a new detector a single file plus one
registry line, and keeps the shared perception pass authoritative.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

from app.ingest.frame import Frame


class DetectorError(RuntimeError):
    """Base class for detector failures."""


class DetectorUnavailable(DetectorError):
    """The plugin cannot run at all: missing weights, unreadable checkpoint, no runtime."""


class InferenceError(DetectorError):
    """The plugin loaded but this particular frame could not be processed."""


@dataclass(frozen=True, slots=True)
class BoundingBox:
    """A box in normalized image coordinates (0..1), origin at the top-left."""

    x1: float
    y1: float
    x2: float
    y2: float

    def __post_init__(self) -> None:
        for name in ("x1", "y1", "x2", "y2"):
            value = getattr(self, name)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be within 0..1, got {value!r}")
        if self.x2 < self.x1 or self.y2 < self.y1:
            raise ValueError("box must satisfy x1 <= x2 and y1 <= y2")

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    @property
    def area(self) -> float:
        return self.width * self.height

    def to_dict(self) -> dict[str, float]:
        return {"x1": self.x1, "y1": self.y1, "x2": self.x2, "y2": self.y2}

    @classmethod
    def from_absolute(
        cls, x1: float, y1: float, x2: float, y2: float, *, width: int, height: int
    ) -> BoundingBox:
        """Normalize a pixel box, clamping to the frame instead of failing.

        Models occasionally emit a box a pixel outside the image; dropping the
        detection for that would lose real events.
        """

        if width <= 0 or height <= 0:
            raise ValueError("frame dimensions must be positive")

        def clamp(value: float) -> float:
            return min(1.0, max(0.0, value))

        return cls(
            x1=clamp(x1 / width),
            y1=clamp(y1 / height),
            x2=clamp(x2 / width),
            y2=clamp(y2 / height),
        )


@dataclass(frozen=True, slots=True)
class Detection:
    """One emergency signal found in one frame.

    Detections of the same `event_type` in the same frame are grouped: the
    confidence is the best one seen and `bounding_boxes` holds every instance.
    """

    camera_id: str
    event_type: str
    confidence: float
    bounding_boxes: tuple[BoundingBox, ...]
    timestamp: datetime
    model_name: str
    model_version: str
    label: str = ""

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence must be within 0..1, got {self.confidence!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "camera_id": self.camera_id,
            "event_type": self.event_type,
            "confidence": round(self.confidence, 4),
            "bounding_boxes": [box.to_dict() for box in self.bounding_boxes],
            "timestamp": self.timestamp.astimezone(UTC).isoformat(),
            "model_name": self.model_name,
            "model_version": self.model_version,
            "label": self.label,
        }


@runtime_checkable
class DetectorPlugin(Protocol):
    """What the registry needs from every detector."""

    module_key: str
    name: str

    @property
    def version(self) -> str: ...

    def detect(self, frame: Frame, *, observed_at: datetime | None = None) -> list[Detection]: ...

    def health(self) -> dict[str, Any]: ...
