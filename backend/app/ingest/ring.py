"""Bounded, thread-safe ring buffer of recent frames.

One writer (the camera worker) and many readers (detectors, preview). Readers
never block the writer: a slow consumer just sees older frames.
"""

from __future__ import annotations

import threading
from collections import deque

from app.ingest.frame import Frame


class FrameRing:
    def __init__(self, capacity: int = 60) -> None:
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self._frames: deque[Frame] = deque(maxlen=capacity)
        self._lock = threading.Lock()
        self._total = 0

    @property
    def capacity(self) -> int:
        return self._frames.maxlen or 0

    @property
    def total(self) -> int:
        """Frames ever written, including ones already evicted."""
        with self._lock:
            return self._total

    def put(self, frame: Frame) -> None:
        with self._lock:
            self._frames.append(frame)
            self._total += 1

    def latest(self) -> Frame | None:
        with self._lock:
            return self._frames[-1] if self._frames else None

    def snapshot(self, limit: int | None = None) -> list[Frame]:
        with self._lock:
            frames = list(self._frames)
        if limit is not None:
            return frames[-limit:]
        return frames

    def __len__(self) -> int:
        with self._lock:
            return len(self._frames)
