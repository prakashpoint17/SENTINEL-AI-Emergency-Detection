"""Ingestion: ring buffer, sources, worker lifecycle and supervisor sync."""

from __future__ import annotations

import time

import cv2
import numpy as np
import pytest
from app.ingest.frame import Frame
from app.ingest.ring import FrameRing
from app.ingest.source import SourceError, build_source, redact
from app.ingest.spec import CameraSpec
from app.ingest.supervisor import IngestionSupervisor
from app.ingest.worker import STATE_LIVE, STATE_STOPPED, CameraWorker


def frame(index: int, camera_id: str = "cam-1") -> Frame:
    image = np.full((48, 64, 3), index % 255, dtype=np.uint8)
    return Frame(camera_id=camera_id, index=index, captured_at=time.monotonic(), image=image)


def test_ring_evicts_oldest_and_reports_total():
    ring = FrameRing(capacity=3)
    for index in range(1, 6):
        ring.put(frame(index))

    assert len(ring) == 3
    assert ring.total == 5
    assert ring.latest() is not None
    assert ring.latest().index == 5
    assert [item.index for item in ring.snapshot(2)] == [4, 5]


def test_empty_ring_returns_none():
    assert FrameRing(capacity=2).latest() is None


def test_file_source_ends_then_loops(tmp_path):
    path = tmp_path / "clip.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"mp4v"), 10, (64, 48))
    if not writer.isOpened():
        pytest.skip("no video encoder available in this OpenCV build")
    for index in range(6):
        writer.write(np.full((48, 64, 3), 40 + index * 10, dtype=np.uint8))
    writer.release()

    once = build_source("file", str(path), loop=False)
    frames = 0
    while once.read() is not None:
        frames += 1
        if frames > 30:
            break
    once.close()
    assert frames >= 5

    looping = build_source("file", str(path), loop=True)
    seen = [looping.read() for _ in range(8)]
    looping.close()
    assert all(item is not None for item in seen)


def test_missing_file_raises_source_error(tmp_path):
    with pytest.raises(SourceError):
        build_source("file", str(tmp_path / "missing.mp4"))


def test_screen_source_is_rejected():
    with pytest.raises(SourceError):
        build_source("screen", "screen://0")


def test_redact_strips_passwords_from_urls():
    assert (
        redact("cannot open source: rtsp://admin:s3cret@10.0.0.5:554/stream1")
        == "cannot open source: rtsp://admin:***@10.0.0.5:554/stream1"
    )
    assert redact("plain message with no url") == "plain message with no url"
    assert redact("file:///data/samples/x.mp4") == "file:///data/samples/x.mp4"


class FakeSource:
    def __init__(self, frames: int = 5) -> None:
        self.remaining = frames
        self.closed = False

    def read(self) -> np.ndarray | None:
        if self.remaining <= 0:
            return None
        self.remaining -= 1
        return np.zeros((32, 32, 3), dtype=np.uint8)

    def close(self) -> None:
        self.closed = True


def test_worker_pumps_frames_and_stops():
    ring = FrameRing(capacity=8)
    spec = CameraSpec(
        id="cam-1",
        name="CAM-TEST",
        source_type="rtsp",
        url="rtsp://example/stream",
        loop=True,
        fps_target=50,
    )
    worker = CameraWorker(
        spec, ring, source_factory=lambda *a, **k: FakeSource(50), max_backoff=0.01
    )
    worker.start()

    deadline = time.monotonic() + 3
    while ring.total < 5 and time.monotonic() < deadline:
        time.sleep(0.02)

    status = worker.status()
    assert ring.total >= 5
    assert status["state"] == STATE_LIVE
    assert status["measured_fps"] > 0
    assert status["last_frame_age_seconds"] is not None

    worker.stop()
    worker.join(timeout=3)
    assert not worker.is_alive()
    assert worker.status()["state"] == STATE_STOPPED


def spec_for(camera_id: str, url: str = "rtsp://example/stream") -> CameraSpec:
    return CameraSpec(
        id=camera_id,
        name=f"CAM-{camera_id}",
        source_type="rtsp",
        url=url,
        loop=True,
        fps_target=50,
    )


def test_supervisor_starts_and_stops_workers_on_sync(monkeypatch):
    starts: list[str] = []

    def factory(source_type, url, *, loop=False):
        starts.append(url)
        return FakeSource(500)

    supervisor = IngestionSupervisor(source_factory=factory, reconcile_seconds=60)
    specs = {"cam-1": spec_for("cam-1")}
    monkeypatch.setattr(supervisor, "_load_specs", lambda: specs)

    try:
        supervisor.sync()
        assert len(starts) == 1
        assert supervisor.status("cam-1")["state"] in {"starting", STATE_LIVE}

        # Same config: no restart.
        supervisor.sync()
        assert len(starts) == 1

        # Config change: restart with the new URL.
        monkeypatch.setattr(
            supervisor,
            "_load_specs",
            lambda: {"cam-1": spec_for("cam-1", "rtsp://example/second")},
        )
        supervisor.sync()
        assert len(starts) == 2

        # Disabled: worker is retired and status collapses to idle.
        monkeypatch.setattr(supervisor, "_load_specs", lambda: {})
        supervisor.sync()
        assert supervisor.status("cam-1")["state"] == "idle"
    finally:
        supervisor.stop()
