"""Temporal verification, kept strictly separate from model inference.

A single confident frame is not an emergency: headlights, welding, sunset and
camera shake all produce one-frame fire-like detections. This filter confirms an
event only when the same signal is seen in `min_hits` **consecutive** sampled
frames (tracked within a `window` of the last frames), then applies a cooldown so
a persistent fire does not re-alert every frame.

It knows nothing about YOLO, frames or pixels — it consumes `Detection` values,
which is what makes it testable with fabricated data and reusable by every
future plugin (fall, fight, accident).
"""

from __future__ import annotations

import threading
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from app.detection.base import BoundingBox, Detection


@dataclass(frozen=True, slots=True)
class TemporalPolicy:
    """Confirmation rules. Defaults follow the checkpoint's own card: 3 hits."""

    min_hits: int = 3
    window: int = 5
    min_confidence: float = 0.40
    cooldown_seconds: float = 30.0

    def __post_init__(self) -> None:
        if self.min_hits < 1:
            raise ValueError("min_hits must be at least 1")
        if self.window < self.min_hits:
            raise ValueError("window must be at least min_hits")
        if not 0.0 <= self.min_confidence <= 1.0:
            raise ValueError("min_confidence must be within 0..1")
        if self.cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must not be negative")


@dataclass(frozen=True, slots=True)
class ConfirmedEvent:
    camera_id: str
    event_type: str
    confidence: float
    bounding_boxes: tuple[BoundingBox, ...]
    first_seen: datetime
    last_seen: datetime
    hits: int
    model_name: str
    model_version: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "camera_id": self.camera_id,
            "event_type": self.event_type,
            "confidence": round(self.confidence, 4),
            "bounding_boxes": [box.to_dict() for box in self.bounding_boxes],
            "first_seen": self.first_seen.astimezone(UTC).isoformat(),
            "last_seen": self.last_seen.astimezone(UTC).isoformat(),
            "hits": self.hits,
            "model_name": self.model_name,
            "model_version": self.model_version,
        }


@dataclass
class _Track:
    hits: deque[bool]
    first_seen: datetime
    last_seen: datetime
    last_confirmed_at: datetime | None = None
    confidence: float = 0.0
    boxes: tuple[BoundingBox, ...] = field(default_factory=tuple)
    model_name: str = ""
    model_version: str = ""


class TemporalFilter:
    """Per (camera, event_type) hit counters with a confirmation cooldown."""

    def __init__(self, policy: TemporalPolicy | None = None) -> None:
        self.policy = policy or TemporalPolicy()
        self._lock = threading.RLock()
        self._tracks: dict[tuple[str, str], _Track] = {}

    def update(
        self,
        detections: list[Detection],
        *,
        now: datetime | None = None,
        camera_ids: Iterable[str] | None = None,
        evaluated_event_types: Iterable[str] | None = None,
    ) -> list[ConfirmedEvent]:
        """Record one sampled frame's detections and return newly confirmed events.

        `camera_ids` scopes the sweep to given cameras. `evaluated_event_types`
        scopes misses to only the event types whose plugins actually ran on this
        tick, so slower-interval plugins (like accident/violence) are not reset
        when faster plugins run between their intervals.
        """
        observed_at = now or datetime.now(UTC)
        with self._lock:
            return self._update_locked(
                detections,
                observed_at=observed_at,
                camera_ids=camera_ids,
                evaluated_event_types=evaluated_event_types,
            )

    def _update_locked(
        self,
        detections: list[Detection],
        *,
        observed_at: datetime,
        camera_ids: Iterable[str] | None,
        evaluated_event_types: Iterable[str] | None,
    ) -> list[ConfirmedEvent]:
        observed: dict[tuple[str, str], Detection] = {
            (item.camera_id, item.event_type): item
            for item in detections
            if item.confidence >= self.policy.min_confidence
        }

        if camera_ids is None:
            keys = set(observed) | set(self._tracks)
        else:
            scope = set(camera_ids)
            keys = {key for key in set(observed) | set(self._tracks) if key[0] in scope}

        if evaluated_event_types is not None:
            evaluated = set(evaluated_event_types)
            keys = {key for key in keys if key in observed or key[1] in evaluated}

        confirmed: list[ConfirmedEvent] = []
        for key in keys:
            detection = observed.get(key)
            track = self._tracks.get(key)
            if track is None:
                if detection is None:  # pragma: no cover - set union guarantees otherwise
                    continue
                track = _Track(
                    hits=deque(maxlen=self.policy.window),
                    first_seen=observed_at,
                    last_seen=observed_at,
                )
                self._tracks[key] = track

            track.hits.append(detection is not None)
            if detection is not None:
                track.last_seen = observed_at
                track.confidence = max(track.confidence, detection.confidence)
                track.boxes = detection.bounding_boxes
                track.model_name = detection.model_name
                track.model_version = detection.model_version

            hits = sum(track.hits)
            recent = list(track.hits)[-self.policy.min_hits :]
            if len(recent) < self.policy.min_hits or not all(recent):
                continue
            if not self._cooldown_elapsed(track, observed_at):
                continue

            track.last_confirmed_at = observed_at
            confirmed.append(
                ConfirmedEvent(
                    camera_id=key[0],
                    event_type=key[1],
                    confidence=track.confidence,
                    bounding_boxes=track.boxes,
                    first_seen=track.first_seen,
                    last_seen=track.last_seen,
                    hits=hits,
                    model_name=track.model_name,
                    model_version=track.model_version,
                )
            )
            # Clear the window: a continuing fire re-confirms after another
            # min_hits frames, not on every frame.
            track.hits.clear()

        self._evict()
        return confirmed

    def _cooldown_elapsed(self, track: _Track, now: datetime) -> bool:
        if track.last_confirmed_at is None:
            return True
        return now - track.last_confirmed_at >= timedelta(seconds=self.policy.cooldown_seconds)

    def _evict(self) -> None:
        """Forget signals that faded away and never confirmed."""
        for key, track in list(self._tracks.items()):
            if not any(track.hits) and track.last_confirmed_at is None:
                del self._tracks[key]

    def reset(self, camera_id: str | None = None) -> None:
        with self._lock:
            if camera_id is None:
                self._tracks.clear()
                return
            for key in [key for key in self._tracks if key[0] == camera_id]:
                del self._tracks[key]

    def state(self) -> dict[str, Any]:
        with self._lock:
            return {
                f"{camera_id}:{event_type}": {
                    "hits": sum(track.hits),
                    "window": track.hits.maxlen,
                    "confidence": round(track.confidence, 4),
                    "last_seen": track.last_seen.isoformat(),
                    "last_confirmed": (
                        track.last_confirmed_at.isoformat() if track.last_confirmed_at else None
                    ),
                }
                for (camera_id, event_type), track in self._tracks.items()
            }
