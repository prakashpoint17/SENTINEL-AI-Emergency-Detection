"""Keeps exactly one live worker per enabled camera.

The reconciler is a single background thread: it diffs the registry against the
running workers every few seconds, so create / disable / delete in the UI takes
effect without restarting the API.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

from sqlalchemy import select

from app.core.config import get_settings
from app.core.crypto import decrypt_secret
from app.db.models import Camera, utcnow
from app.db.session import SessionLocal
from app.ingest.ring import FrameRing
from app.ingest.source import SourceFactory, build_source
from app.ingest.spec import CameraSpec
from app.ingest.worker import STATE_LIVE, CameraWorker

log = logging.getLogger(__name__)

TOUCH_INTERVAL_SECONDS = 10.0


class IngestionSupervisor:
    def __init__(
        self,
        *,
        ring_capacity: int | None = None,
        source_factory: SourceFactory = build_source,
        reconcile_seconds: float = 3.0,
        max_backoff: float = 20.0,
    ) -> None:
        settings = get_settings()
        self._ring_capacity = ring_capacity or settings.ring_capacity
        self._source_factory = source_factory
        self._reconcile_seconds = reconcile_seconds
        self._max_backoff = max_backoff
        self._lock = threading.RLock()
        self._workers: dict[str, CameraWorker] = {}
        self._rings: dict[str, FrameRing] = {}
        self._retired: list[CameraWorker] = []
        self._last_touch: dict[str, float] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        with self._lock:
            if self._thread is not None:
                return
            # Start workers before returning so the first UI poll sees them.
            try:
                self.sync()
            except Exception:  # noqa: BLE001 - the reconciler will retry
                log.exception("initial ingestion sync failed")
            self._thread = threading.Thread(
                name="ingestion-reconciler", target=self._loop, daemon=True
            )
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=5)
        with self._lock:
            workers = list(self._workers.values())
            self._workers.clear()
        for worker in workers:
            worker.stop()
        for worker in workers:
            worker.join(timeout=1.5)

    def _loop(self) -> None:
        while not self._stop.wait(self._reconcile_seconds):
            try:
                self.sync()
                self._touch_live()
                self._reap()
            except Exception:  # noqa: BLE001 - a reconciler crash would freeze ingestion
                log.exception("ingestion reconcile failed")

    # -- reconciliation ----------------------------------------------------

    def sync(self) -> None:
        """Align running workers with the enabled cameras in the registry."""
        specs = self._load_specs()
        with self._lock:
            for camera_id, worker in list(self._workers.items()):
                spec = specs.get(camera_id)
                if spec is None or spec.config_key != worker.spec.config_key:
                    worker.stop()
                    self._retired.append(worker)
                    del self._workers[camera_id]

            for camera_id, spec in specs.items():
                if camera_id in self._workers:
                    continue
                ring = self._rings.get(camera_id)
                if ring is None:
                    ring = FrameRing(self._ring_capacity)
                    self._rings[camera_id] = ring
                worker = CameraWorker(
                    spec, ring, source_factory=self._source_factory, max_backoff=self._max_backoff
                )
                self._workers[camera_id] = worker
                worker.start()

    def _load_specs(self) -> dict[str, CameraSpec]:
        specs: dict[str, CameraSpec] = {}
        with SessionLocal() as db:
            cameras = db.scalars(select(Camera).where(Camera.is_enabled.is_(True))).all()
            for camera in cameras:
                try:
                    url = decrypt_secret(camera.stream_url_enc)
                except Exception:  # noqa: BLE001 - one bad row must not stop the rest
                    log.warning("camera %s has an undecryptable stream URL", camera.id)
                    continue
                specs[camera.id] = CameraSpec(
                    id=camera.id,
                    name=camera.name,
                    source_type=camera.source_type,
                    url=url,
                    loop=camera.loop,
                    fps_target=camera.fps_target,
                )
        return specs

    def _touch_live(self) -> None:
        now = time.monotonic()
        touched: list[str] = []
        with self._lock:
            for camera_id, worker in self._workers.items():
                if worker.status()["state"] != STATE_LIVE:
                    continue
                if now - self._last_touch.get(camera_id, 0.0) < TOUCH_INTERVAL_SECONDS:
                    continue
                self._last_touch[camera_id] = now
                touched.append(camera_id)
        if not touched:
            return
        with SessionLocal() as db:
            for camera_id in touched:
                camera = db.get(Camera, camera_id)
                if camera is not None:
                    camera.last_seen_at = utcnow()
            db.commit()

    def _reap(self) -> None:
        with self._lock:
            still_running = []
            for worker in self._retired:
                if worker.is_alive():
                    still_running.append(worker)
                else:
                    worker.join(timeout=0)
            self._retired = still_running

    # -- inspection --------------------------------------------------------

    def ring(self, camera_id: str) -> FrameRing | None:
        with self._lock:
            return self._rings.get(camera_id)

    def status(self, camera_id: str) -> dict[str, Any]:
        with self._lock:
            worker = self._workers.get(camera_id)
        if worker is None:
            return {"camera_id": camera_id, "state": "idle"}
        return worker.status()

    def all_status(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            workers = dict(self._workers)
        return {camera_id: worker.status() for camera_id, worker in workers.items()}

    def rings(self) -> dict[str, FrameRing]:
        """Snapshot of camera id -> ring, for the perception loop."""
        with self._lock:
            return dict(self._rings)


_supervisor: IngestionSupervisor | None = None
_supervisor_lock = threading.Lock()


def get_supervisor() -> IngestionSupervisor:
    global _supervisor
    with _supervisor_lock:
        if _supervisor is None:
            _supervisor = IngestionSupervisor()
        return _supervisor
