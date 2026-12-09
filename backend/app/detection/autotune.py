"""False-alarm rate tracking and threshold auto-tuning.

Tracks operator-confirmed false alarms over a rolling 1-hour window per
`event_type`. When the hourly false-alarm rate reaches `trigger_per_hour`,
the corresponding detector's confidence threshold is nudged upward (capped at
`max_threshold`) so noisy cameras/scenes self-stabilize without suppressing
real high-confidence emergencies.
"""

from __future__ import annotations

import threading
from collections import deque
from datetime import UTC, datetime, timedelta
from typing import Any

_EVENT_TO_MODULE: dict[str, str] = {
    "fire": "fire_smoke",
    "smoke": "fire_smoke",
    "fall": "fall",
    "violence": "violence",
    "accident": "accident",
    "panic": "panic",
}


class FalseAlarmTracker:
    """Rolling 1-hour false-alarm counter and bounded threshold auto-tuner."""

    def __init__(
        self,
        *,
        window_seconds: float = 3600.0,
        trigger_per_hour: int = 3,
        step: float = 0.03,
        max_threshold: float = 0.85,
    ) -> None:
        self.window_seconds = window_seconds
        self.trigger_per_hour = trigger_per_hour
        self.step = step
        self.max_threshold = max_threshold
        self._lock = threading.Lock()
        self._events: dict[str, deque[datetime]] = {}
        self._adjustments: dict[str, list[dict[str, Any]]] = {}

    def _prune(self, bucket: deque[datetime], now: datetime) -> None:
        cutoff = now - timedelta(seconds=self.window_seconds)
        while bucket and bucket[0] < cutoff:
            bucket.popleft()

    def record(
        self,
        event_type: str,
        *,
        now: datetime | None = None,
        registry: Any = None,
    ) -> dict[str, Any]:
        at = now or datetime.now(UTC)
        with self._lock:
            bucket = self._events.setdefault(event_type, deque())
            self._prune(bucket, at)
            bucket.append(at)
            rate = len(bucket)

        tuned: dict[str, Any] | None = None
        if rate >= self.trigger_per_hour and registry is not None:
            tuned = self._autotune(event_type, registry, rate, at)
        return {"event_type": event_type, "false_alarms_last_hour": rate, "tuned": tuned}

    def _autotune(
        self, event_type: str, registry: Any, rate: int, at: datetime
    ) -> dict[str, Any] | None:
        module_key = _EVENT_TO_MODULE.get(event_type, event_type)
        plugin = registry.maybe(module_key) if hasattr(registry, "maybe") else None
        if plugin is None:
            return None

        thresholds = getattr(plugin, "thresholds", None)
        if isinstance(thresholds, dict) and event_type in thresholds:
            current = float(thresholds[event_type])
            updated = round(min(self.max_threshold, current + self.step), 4)
            if updated <= current:
                return None
            thresholds[event_type] = updated
        else:
            current_val = getattr(plugin, "confidence_threshold", None)
            if not isinstance(current_val, (int, float)):
                return None
            current = float(current_val)
            updated = round(min(self.max_threshold, current + self.step), 4)
            if updated <= current:
                return None
            plugin.confidence_threshold = updated

        entry = {
            "at": at.isoformat(),
            "event_type": event_type,
            "module": module_key,
            "from": round(current, 4),
            "to": updated,
            "false_alarms_last_hour": rate,
        }
        with self._lock:
            self._adjustments.setdefault(event_type, []).append(entry)
        return entry

    def state(self, *, now: datetime | None = None) -> dict[str, Any]:
        at = now or datetime.now(UTC)
        with self._lock:
            rates: dict[str, int] = {}
            for event_type, bucket in self._events.items():
                self._prune(bucket, at)
                rates[event_type] = len(bucket)
            return {
                "window_seconds": self.window_seconds,
                "trigger_per_hour": self.trigger_per_hour,
                "false_alarms_per_hour": rates,
                "adjustments": {k: list(v[-5:]) for k, v in self._adjustments.items()},
            }
