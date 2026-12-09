"""Shared perception loop.

One thread reads the latest frame from each camera's ring, runs the detectors
that camera has enabled, and turns **verified** detections into incidents. A
single pass per sampled frame feeds every module, so adding a module does not
add another decoder.

Deliberately sequential: on CPU-only hardware, running several YOLO passes at
once only thrashes the cache. The loop samples at `DETECTION_FPS` per camera and
falls behind gracefully instead of queueing frames.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.db.models import Camera
from app.db.session import SessionLocal
from app.detection.autotune import FalseAlarmTracker
from app.detection.base import Detection, DetectorUnavailable, InferenceError
from app.detection.registry import PluginRegistry, build_registry
from app.detection.temporal import TemporalFilter, TemporalPolicy
from app.detection.verify import StructuralMotionVerifier, VerificationPolicy
from app.ingest.frame import Frame
from app.ingest.supervisor import IngestionSupervisor, get_supervisor
from app.services import incidents as incident_service
from app.services.evidence import write_clip, write_snapshot

log = logging.getLogger(__name__)

REFRESH_SECONDS = 3.0
FAST_MODULES: frozenset[str] = frozenset({"fire_smoke", "fall", "panic"})
HEAVY_MODULES: frozenset[str] = frozenset({"violence", "accident"})


@dataclass
class _CameraState:
    name: str = ""
    modules: dict[str, bool] = field(default_factory=dict)
    enabled: bool = True
    last_index: int = -1
    last_run: float = 0.0
    lane_last_index: dict[str, int] = field(default_factory=dict)
    lane_last_run: dict[str, float] = field(default_factory=dict)
    module_last_run: dict[str, float] = field(default_factory=dict)
    frames: int = 0
    detections: int = 0
    confirmed: int = 0
    incidents: int = 0
    rejected_static: int = 0
    event_types: set[str] = field(default_factory=set)
    last_error: str | None = None
    last_error_at: float | None = None


class PerceptionSupervisor:
    def __init__(
        self,
        *,
        settings: Settings | None = None,
        registry: PluginRegistry | None = None,
        temporal: TemporalFilter | None = None,
        verifier: StructuralMotionVerifier | None = None,
        ingest: IngestionSupervisor | None = None,
        snapshot_writer: Callable[..., str] | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._registry = registry or build_registry(self._settings)
        self._temporal = temporal or TemporalFilter(
            TemporalPolicy(
                min_hits=self._settings.detection_confirm_hits,
                window=self._settings.detection_window,
                cooldown_seconds=self._settings.detection_cooldown_seconds,
            )
        )
        self._verifier = verifier
        if verifier is None and self._settings.verification_enabled:
            self._verifier = StructuralMotionVerifier(
                VerificationPolicy(
                    patch=self._settings.verification_patch,
                    min_change=self._settings.verification_min_change,
                    samples=self._settings.verification_samples,
                )
            )
        self._ingest = ingest or get_supervisor()
        self._write_snapshot = snapshot_writer or write_snapshot
        self._false_alarms = FalseAlarmTracker()

        self._lock = threading.RLock()
        self._cameras: dict[str, _CameraState] = {}
        self._refreshed_at = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._heavy_thread: threading.Thread | None = None
        self._last_tick_at: float | None = None
        self._ticks = 0

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        with self._lock:
            if self._thread is not None:
                return
            self._thread = threading.Thread(name="perception-fast", target=self._loop, daemon=True)
            self._heavy_thread = threading.Thread(
                name="perception-heavy", target=self._heavy_loop, daemon=True
            )
            self._thread.start()
            self._heavy_thread.start()

    def stop(self) -> None:
        self._stop.set()
        for thread in (self._thread, self._heavy_thread):
            if thread is not None:
                thread.join(timeout=5)

    def _loop(self) -> None:
        interval = max(0.05, 1.0 / max(0.5, self._settings.detection_fps * 4))
        while not self._stop.wait(interval):
            try:
                self.tick(lane="fast", module_filter=FAST_MODULES)
            except Exception:  # noqa: BLE001 - the loop must survive a bad tick
                log.exception("fast perception tick failed")

    def _heavy_loop(self) -> None:
        interval = 1.0
        while not self._stop.wait(interval):
            try:
                self.tick(lane="heavy", module_filter=HEAVY_MODULES, min_period=3.0)
            except Exception:  # noqa: BLE001 - the loop must survive a bad tick
                log.exception("heavy perception tick failed")

    # -- work --------------------------------------------------------------

    def tick(
        self,
        now: float | None = None,
        *,
        lane: str = "all",
        module_filter: frozenset[str] | None = None,
        min_period: float | None = None,
    ) -> int:
        """One sweep. Returns the number of frames processed (for tests/logs)."""
        current = time.monotonic() if now is None else now
        self._refresh_cameras(current)
        period = (
            min_period
            if min_period is not None
            else (1.0 / max(0.1, self._settings.detection_fps))
        )
        processed = 0

        with self._lock:
            items = list(self._ingest.rings().items())
            snapshot = [(cid, self._cameras.get(cid), ring) for cid, ring in items]

        for camera_id, state, ring in snapshot:
            if state is None or not state.enabled:
                continue
            last_run = state.lane_last_run.get(lane, 0.0) if lane != "all" else state.last_run
            if current - last_run < period:
                continue
            frame = ring.latest()
            last_idx = state.lane_last_index.get(lane, -1) if lane != "all" else state.last_index
            if frame is None or frame.index == last_idx:
                continue
            if lane == "all":
                state.last_run = current
                state.last_index = frame.index
            else:
                state.lane_last_run[lane] = current
                state.lane_last_index[lane] = frame.index
            state.frames += 1
            processed += 1
            self._process(camera_id, state, frame, current, module_filter=module_filter)

        self._ticks += 1
        self._last_tick_at = current
        return processed

    def _refresh_cameras(self, now: float) -> None:
        if now - self._refreshed_at < REFRESH_SECONDS:
            return
        self._refreshed_at = now
        try:
            with SessionLocal() as db:
                rows = db.scalars(select(Camera)).all()
                fresh = {
                    camera.id: _CameraState(
                        name=camera.name,
                        modules=dict(camera.modules or {}),
                        enabled=camera.is_enabled,
                    )
                    for camera in rows
                }
        except Exception:  # noqa: BLE001 - keep the previous view on DB trouble
            log.exception("could not refresh camera modules")
            return
        with self._lock:
            for camera_id, state in fresh.items():
                previous = self._cameras.get(camera_id)
                if previous is not None:
                    state.last_index = previous.last_index
                    state.last_run = previous.last_run
                    state.lane_last_index = previous.lane_last_index
                    state.lane_last_run = previous.lane_last_run
                    state.module_last_run = previous.module_last_run
                    state.frames = previous.frames
                    state.detections = previous.detections
                    state.confirmed = previous.confirmed
                    state.incidents = previous.incidents
                    state.rejected_static = previous.rejected_static
                    state.event_types = previous.event_types
                    state.last_error = previous.last_error
                    state.last_error_at = previous.last_error_at
            self._cameras = fresh

    def _process(
        self,
        camera_id: str,
        state: _CameraState,
        frame: Frame,
        now: float,
        *,
        module_filter: frozenset[str] | None = None,
    ) -> None:
        modules = self._registry.enabled_for(state.modules)
        if module_filter is not None:
            modules = [m for m in modules if m in module_filter]
        if not modules:
            return

        observed_at = datetime.now(UTC)
        seen_types: set[str] = set()
        evaluated_types: set[str] = set()
        motion_checked: set[str] = set()
        motion_ok: dict[str, bool] = {}
        batch: list[Detection] = []
        for module_key in modules:
            plugin = self._registry.maybe(module_key)
            if plugin is None:  # pragma: no cover - enabled_for only returns registered keys
                continue

            # Heavy plugins (violence clip, YOLO11x accident, D-FINE fall) declare
            # their own cadence so one slow camera cannot monopolise the loop.
            interval = float(getattr(plugin, "min_interval_seconds", 0.0) or 0.0)
            if interval > 0:
                last_module_run = state.module_last_run.get(module_key)
                if last_module_run is not None and now - last_module_run < interval:
                    continue
            state.module_last_run[module_key] = now

            try:
                detections: list[Detection] = self._registry.detect(
                    module_key, frame, observed_at=observed_at
                )
            except DetectorUnavailable as exc:
                self._record_error(state, exc)
                continue
            except InferenceError as exc:
                self._record_error(state, exc)
                continue
            except Exception as exc:  # noqa: BLE001 - a plugin bug must not stop the loop
                self._record_error(state, exc)
                continue

            class_map = plugin.health().get("class_map") or {}
            evaluated_types.update(class_map.values() if class_map else [module_key])

            if detections:
                state.detections += len(detections)
                state.last_error = None

            seen_types.update(detection.event_type for detection in detections)
            check_motion = self._verifier is not None and bool(
                getattr(plugin, "structural_verification", True)
            )
            if check_motion:
                for detection in detections:
                    motion_checked.add(detection.event_type)
                    motion_ok[detection.event_type] = self._verifier.evaluate(
                        camera_id, detection.event_type, frame, detection.bounding_boxes
                    )

            batch.extend(detections)

        # One temporal update per sampled frame, scoped to this camera. Feeding
        # the filter once per module would make every other module's silence
        # look like a miss for this one, so no signal could ever reach
        # `min_hits` consecutive hits; scoping also stops cameras resetting each
        # other's counters.
        for event in self._temporal.update(
            batch,
            now=observed_at,
            camera_ids=[camera_id],
            evaluated_event_types=evaluated_types,
        ):
            state.confirmed += 1
            if (
                self._verifier is not None
                and event.event_type in motion_checked
                and not motion_ok.get(event.event_type, False)
            ):
                state.rejected_static += 1
                log.info(
                    "rejected static %s on %s (no structural change)",
                    event.event_type,
                    state.name,
                )
                continue
            try:
                self._persist(event, frame, camera_id)
            except Exception:  # noqa: BLE001 - DB trouble is reported, not fatal
                log.exception("could not record incident for camera %s", camera_id)

        if self._verifier is not None:
            # A signal that disappears must not be compared with a much later
            # reappearance: that would look like motion that never happened.
            for event_type in state.event_types - seen_types:
                self._verifier.reset(camera_id, event_type)
            state.event_types = seen_types

    def _persist(self, event, frame: Frame, camera_id: str) -> None:
        ring = self._ingest.rings().get(camera_id)
        buffered = ring.snapshot() if ring is not None else []
        with SessionLocal() as db:
            camera = db.get(Camera, camera_id)
            fps = float(camera.fps_target) if camera and camera.fps_target else 8.0
            incident, created = incident_service.record_event(
                db,
                event=event,
                camera=camera,
                snapshot_factory=lambda incident_id: self._write_snapshot(
                    frame.image, incident_id, when=event.last_seen
                ),
                clip_factory=(
                    lambda incident_id: write_clip(
                        buffered, incident_id, fps=fps, when=event.last_seen
                    )
                )
                if len(buffered) >= 2
                else None,
            )
        state = self._cameras.get(camera_id)
        if state is not None and created:
            state.incidents += 1
        log.info(
            "%s incident %s on %s (confidence %.2f)",
            "opened" if created else "updated",
            incident.id,
            event.camera_id,
            event.confidence,
        )

    def _record_error(self, state: _CameraState, exc: Exception) -> None:
        message = str(exc)
        if state.last_error != message:
            log.warning("detection error on %s: %s", state.name or "camera", message)
        state.last_error = message
        state.last_error_at = time.monotonic()

    # -- inspection --------------------------------------------------------

    def record_false_alarm(self, event_type: str) -> dict[str, Any]:
        """Track an operator-confirmed false alarm and auto-tune thresholds if noisy."""
        return self._false_alarms.record(event_type, registry=self._registry)

    def module_keys(self) -> list[str]:
        """Registered detector module keys, in registration order."""
        return self._registry.module_keys()

    def health(self) -> dict[str, Any]:
        with self._lock:
            cameras = {
                camera_id: {
                    "name": state.name,
                    "modules": state.modules,
                    "enabled": state.enabled,
                    "frames": state.frames,
                    "detections": state.detections,
                    "confirmed": state.confirmed,
                    "incidents": state.incidents,
                    "rejected_static": state.rejected_static,
                    "last_error": state.last_error,
                }
                for camera_id, state in self._cameras.items()
            }
            alive = self._thread is not None and self._thread.is_alive()
            ticks = self._ticks
        return {
            "enabled": self._settings.detection_enabled,
            "running": alive,
            "detection_fps": self._settings.detection_fps,
            "verification": self._settings.verification_enabled,
            "ticks": ticks,
            "cameras": cameras,
            "plugins": self._registry.health(),
            "temporal": self._temporal.state(),
            "verifier": self._verifier.state() if self._verifier is not None else {},
            "false_alarms": self._false_alarms.state(),
        }


_perception: PerceptionSupervisor | None = None
_perception_lock = threading.Lock()


def get_perception() -> PerceptionSupervisor:
    global _perception
    with _perception_lock:
        if _perception is None:
            _perception = PerceptionSupervisor()
        return _perception
