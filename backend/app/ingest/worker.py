"""One reader thread per enabled camera.

The worker owns reconnection: a dead RTSP stream or a file that reached its end
must never take the process down or spin the CPU. Backoff is exponential and
capped, and state is always readable for the health panel.
"""

from __future__ import annotations

import threading
import time
from collections import deque

from app.ingest.frame import Frame
from app.ingest.ring import FrameRing
from app.ingest.source import FrameSource, SourceFactory, build_source, redact
from app.ingest.spec import CameraSpec

STATE_STARTING = "starting"
STATE_LIVE = "live"
STATE_RECONNECTING = "reconnecting"
STATE_ENDED = "ended"
STATE_ERROR = "error"
STATE_STOPPED = "stopped"


class CameraWorker(threading.Thread):
    def __init__(
        self,
        spec: CameraSpec,
        ring: FrameRing,
        *,
        source_factory: SourceFactory = build_source,
        max_backoff: float = 20.0,
    ) -> None:
        super().__init__(name=f"camera-{spec.name}", daemon=True)
        self.spec = spec
        self.ring = ring
        self._source_factory = source_factory
        self._max_backoff = max_backoff
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._state = STATE_STARTING
        self._error: str | None = None
        self._frames = 0
        self._reconnects = 0
        self._last_frame_at: float | None = None
        self._timestamps: deque[float] = deque(maxlen=30)

    # -- lifecycle ---------------------------------------------------------

    def stop(self) -> None:
        self._stop_event.set()

    @property
    def stopped(self) -> bool:
        return self._stop_event.is_set()

    # -- status ------------------------------------------------------------

    def status(self) -> dict:
        with self._lock:
            now = time.monotonic()
            measured = 0.0
            if len(self._timestamps) >= 2:
                span = self._timestamps[-1] - self._timestamps[0]
                if span > 0:
                    measured = (len(self._timestamps) - 1) / span
            return {
                "camera_id": self.spec.id,
                "name": self.spec.name,
                "state": self._state,
                "source_type": self.spec.source_type,
                "frames": self._frames,
                "reconnects": self._reconnects,
                "measured_fps": round(measured, 1),
                "last_frame_age_seconds": (
                    round(now - self._last_frame_at, 2) if self._last_frame_at else None
                ),
                "error": self._error,
            }

    def _set_state(self, state: str, error: str | None = None) -> None:
        with self._lock:
            self._state = state
            self._error = error

    def _record_frame(self) -> None:
        now = time.monotonic()
        with self._lock:
            self._frames += 1
            self._last_frame_at = now
            self._timestamps.append(now)

    # -- main loop ---------------------------------------------------------

    def run(self) -> None:
        backoff = 1.0
        while not self._stop_event.is_set():
            try:
                source = self._source_factory(
                    self.spec.source_type, self.spec.url, loop=self.spec.loop
                )
            except Exception as exc:  # noqa: BLE001 - every failure is reportable
                self._set_state(STATE_ERROR, redact(str(exc)))
                if self._wait(backoff):
                    break
                backoff = min(backoff * 2, self._max_backoff)
                continue

            backoff = 1.0
            self._set_state(STATE_LIVE)
            error: str | None = None
            try:
                self._pump(source)
            except Exception as exc:  # noqa: BLE001 - decoder errors are routine
                error = redact(str(exc))
            finally:
                source.close()

            if self._stop_event.is_set():
                break
            if self._state == STATE_ENDED:
                break

            with self._lock:
                self._reconnects += 1
            self._set_state(STATE_RECONNECTING, error)
            if self._wait(backoff):
                break
            backoff = min(backoff * 2, self._max_backoff)

        self._set_state(STATE_STOPPED)

    def _pump(self, source: FrameSource) -> None:
        period = 1.0 / max(1, self.spec.fps_target)
        deadline = time.monotonic()

        while not self._stop_event.is_set():
            image = source.read()
            if image is None:
                if self.spec.source_type in {"file", "upload"} and not self.spec.loop:
                    self._set_state(STATE_ENDED)
                return

            self.ring.put(
                Frame(
                    camera_id=self.spec.id,
                    index=self._frames + 1,
                    captured_at=time.monotonic(),
                    image=image,
                )
            )
            self._record_frame()
            if self._state == STATE_STARTING:
                self._set_state(STATE_LIVE)

            deadline += period
            delay = deadline - time.monotonic()
            if delay > 0:
                if self._stop_event.wait(delay):
                    return
            elif delay < -1.0:
                # Fell more than a second behind (slow decode): resync instead
                # of bursting frames to catch up.
                deadline = time.monotonic()

    def _wait(self, seconds: float) -> bool:
        return self._stop_event.wait(seconds)
