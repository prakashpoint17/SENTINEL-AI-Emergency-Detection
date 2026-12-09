"""CCTV Simulation Manager.

Publishes a local video file to MediaMTX with FFmpeg so it looks like a real
RTSP camera.  Nothing here talks to the AI pipeline: the simulated camera is a
normal `Camera` row whose `stream_url` is the generated RTSP URL, so the existing
`IngestionSupervisor` connects to it exactly like a physical IP camera.

Design notes
------------
* FFmpeg is launched with an argument list, never `shell=True`.
* FFmpeg stderr goes to a file, not a pipe, so a chatty stream cannot deadlock
  the process by filling the OS pipe buffer.
* A simulation has an explicitly separate status from the camera / detection
  state: "the publisher is running" is **not** "an incident was detected".
* Child processes are terminated on shutdown.
"""

from __future__ import annotations

import logging
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import BASE_DIR, get_settings

log = logging.getLogger(__name__)

VIDEO_SUFFIXES = frozenset({".mp4", ".avi", ".mkv", ".mov", ".webm", ".m4v", ".mpg", ".mpeg"})

# Windows: do not flash a console window for every child process.
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0

_SLUG = re.compile(r"[^a-z0-9]+")


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _slugify(value: str) -> str:
    slug = _SLUG.sub("-", value.strip().lower()).strip("-")
    return slug[:40] or "camera"


def _candidate_binaries(name: str, configured: str) -> list[str]:
    """Where a media binary may live on this machine.

    The developer machine has FFmpeg unpacked at ``C:\\ffmpeg\\bin`` but not on
    the *persistent* PATH, so a bare ``shutil.which`` is not enough.
    """
    candidates: list[str] = []
    if configured:
        candidates.append(configured)
    located = shutil.which(name)
    if located:
        candidates.append(located)
    if sys.platform == "win32":
        candidates += [
            rf"C:\ffmpeg\bin\{name}.exe",
            rf"C:\ffmpeg\{name}.exe",
        ]
    candidates.append(name)
    return candidates


@dataclass
class Simulation:
    """In-memory record of one simulated camera stream."""

    key: str
    name: str
    video_path: str  # relative to the project root, as stored
    rtsp_url: str
    location: str = ""
    floor: str = ""
    zone: str = ""
    fps: int = 10
    loop: bool = True
    status: str = "stopped"
    error: str | None = None
    camera_id: str | None = None
    created_at: str = field(default_factory=_now)
    started_at: str | None = None
    process: subprocess.Popen | None = field(default=None, repr=False)
    stderr_path: Path | None = field(default=None, repr=False)

    def public(self) -> dict:
        return {
            "key": self.key,
            "name": self.name,
            "video_path": self.video_path,
            "rtsp_url": self.rtsp_url,
            "location": self.location,
            "floor": self.floor,
            "zone": self.zone,
            "fps": self.fps,
            "loop": self.loop,
            "status": self.status,
            "error": self.error,
            "camera_id": self.camera_id,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "pid": self.process.pid if self.process and self.process.poll() is None else None,
        }


class SimulationManager:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._streams: dict[str, Simulation] = {}
        self._ffmpeg: str | None = None
        self._ffprobe: str | None = None
        self._probed = False

    # -- binaries ----------------------------------------------------------

    def _resolve_binaries(self) -> None:
        if self._probed:
            return
        settings = get_settings()
        for candidate in _candidate_binaries("ffmpeg", settings.ffmpeg_binary):
            if shutil.which(candidate) or Path(candidate).is_file():
                self._ffmpeg = candidate
                break
        for candidate in _candidate_binaries("ffprobe", settings.ffprobe_binary):
            if shutil.which(candidate) or Path(candidate).is_file():
                self._ffprobe = candidate
                break
        self._probed = True
        log.info("simulation binaries: ffmpeg=%s ffprobe=%s", self._ffmpeg, self._ffprobe)

    @property
    def ffmpeg(self) -> str | None:
        self._resolve_binaries()
        return self._ffmpeg

    @property
    def ffprobe(self) -> str | None:
        self._resolve_binaries()
        return self._ffprobe

    def health(self) -> dict:
        settings = get_settings()
        return {
            "enabled": settings.simulation_enabled,
            "ffmpeg": self.ffmpeg,
            "ffprobe": self.ffprobe,
            "mediamtx_host": settings.mediamtx_host,
            "mediamtx_rtsp_port": settings.mediamtx_rtsp_port,
            "mediamtx_reachable": self._rtsp_reachable(
                settings.mediamtx_host, settings.mediamtx_rtsp_port
            ),
            "active_streams": len(self._streams),
            "max_streams": settings.simulation_max_streams,
        }

    @staticmethod
    def _rtsp_reachable(host: str, port: int, timeout: float = 1.5) -> bool:
        import socket

        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            return False

    # -- video library -----------------------------------------------------

    def list_videos(self) -> list[dict]:
        """Sample and uploaded clips usable as a simulated source."""
        roots = [BASE_DIR / "data" / "samples", BASE_DIR / "data" / "uploads"]
        seen: set[str] = set()
        videos: list[dict] = []
        for root in roots:
            if not root.is_dir():
                continue
            for path in sorted(root.rglob("*")):
                if not path.is_file() or path.suffix.lower() not in VIDEO_SUFFIXES:
                    continue
                try:
                    relative = path.resolve().relative_to(BASE_DIR.resolve()).as_posix()
                except ValueError:
                    continue
                if relative in seen:
                    continue
                seen.add(relative)
                videos.append(
                    {
                        "name": path.name,
                        "path": relative,
                        "folder": path.parent.name,
                        "size_bytes": path.stat().st_size,
                    }
                )
        return videos

    def resolve_video(self, relative: str) -> Path:
        path = Path(relative)
        resolved = path.resolve() if path.is_absolute() else (BASE_DIR / relative).resolve()
        try:
            resolved.relative_to(BASE_DIR.resolve())
        except ValueError as exc:
            raise ValueError("video path must live inside the project directory") from exc
        if not resolved.is_file():
            raise ValueError(f"video file not found: {relative}")
        if resolved.suffix.lower() not in VIDEO_SUFFIXES:
            raise ValueError(f"unsupported video type: {resolved.suffix}")
        return resolved

    # -- lifecycle ---------------------------------------------------------

    def create(
        self,
        *,
        name: str,
        video_path: str,
        location: str = "",
        floor: str = "",
        zone: str = "",
        fps: int = 10,
        loop: bool = True,
        key: str | None = None,
    ) -> Simulation:
        settings = get_settings()
        if not settings.simulation_enabled:
            raise RuntimeError("the simulation lab is disabled in this build")
        if not self.ffmpeg:
            raise RuntimeError(
                "FFmpeg was not found. Install it and set FFMPEG_BINARY, "
                "or put ffmpeg.exe on the PATH."
            )

        resolved = self.resolve_video(video_path)

        with self._lock:
            if len(self._streams) >= settings.simulation_max_streams:
                raise RuntimeError(
                    f"maximum of {settings.simulation_max_streams} concurrent simulations reached"
                )
            stream_key = key or f"{_slugify(name)}-{secrets.token_hex(3)}"
            if stream_key in self._streams:
                raise RuntimeError(f"a simulation with key '{stream_key}' already exists")

            rtsp_url = (
                f"rtsp://{settings.mediamtx_host}:{settings.mediamtx_rtsp_port}"
                f"/{settings.simulation_stream_prefix}/{stream_key}"
            )
            simulation = Simulation(
                key=stream_key,
                name=name,
                video_path=video_path,
                rtsp_url=rtsp_url,
                location=location,
                floor=floor,
                zone=zone,
                fps=fps,
                loop=loop,
            )
            self._streams[stream_key] = simulation
            try:
                self._launch(simulation, resolved)
            except Exception:
                self._streams.pop(stream_key, None)
                raise
            return simulation

    def _launch(self, simulation: Simulation, resolved_video: Path) -> None:
        settings = get_settings()
        assert self._ffmpeg is not None

        stderr_path = BASE_DIR / "data" / "simulation" / f"{simulation.key}.log"
        stderr_path.parent.mkdir(parents=True, exist_ok=True)
        simulation.stderr_path = stderr_path
        sink = stderr_path.open("wb")

        command: list[str] = [
            self._ffmpeg,
            "-hide_banner",
            "-loglevel",
            "warning",
            "-nostdin",
        ]
        if simulation.loop:
            command += ["-stream_loop", "-1"]
        command += ["-re", "-i", str(resolved_video)]
        command += [
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-tune",
            "zerolatency",
            "-pix_fmt",
            "yuv420p",
            "-g",
            "20",
            "-r",
            str(simulation.fps),
            "-f",
            "rtsp",
            "-rtsp_transport",
            "tcp",
            simulation.rtsp_url,
        ]

        simulation.status = "starting"
        simulation.error = None
        try:
            process = subprocess.Popen(  # noqa: S603 - argument list, no shell
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=sink,
                cwd=str(BASE_DIR),
                creationflags=_CREATE_NO_WINDOW,
            )
        finally:
            sink.close()

        simulation.process = process
        simulation.started_at = _now()

        start = time.monotonic()
        deadline = start + settings.simulation_start_timeout_seconds
        # Let FFmpeg finish negotiating the RTSP publish before probing.
        probe_after = start + 1.5
        while time.monotonic() < deadline:
            if process.poll() is not None:
                simulation.status = "failed"
                simulation.error = self._stderr_tail(simulation) or (
                    f"FFmpeg exited with code {process.returncode}"
                )
                raise RuntimeError(simulation.error)

            now = time.monotonic()
            if now >= probe_after and self._probe(simulation.rtsp_url, timeout=5.0):
                simulation.status = "publishing"
                return
            if now >= probe_after:
                # Probe at most once a second so a slow ffprobe cannot spin.
                probe_after = now + 1.0
            time.sleep(0.25)

        if process.poll() is not None:
            simulation.status = "failed"
            simulation.error = self._stderr_tail(simulation) or "FFmpeg stopped unexpectedly"
            raise RuntimeError(simulation.error)

        # The publisher is alive but no reader could open the stream within the
        # timeout. Report failure rather than pretending a stream is usable: the
        # ingestion worker will not be able to open it either.
        self._terminate(simulation)
        simulation.status = "failed"
        simulation.error = self._stderr_tail(simulation) or (
            "FFmpeg published but the RTSP stream never became readable"
        )
        raise RuntimeError(simulation.error)

    def _probe(self, url: str, timeout: float = 5.0) -> bool:
        if not self.ffprobe:
            return True  # cannot verify, do not block on a missing ffprobe
        try:
            result = subprocess.run(  # noqa: S603 - argument list, no shell
                [
                    self._ffprobe,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-rtsp_transport",
                    "tcp",
                    "-rw_timeout",
                    "3000000",
                    "-show_entries",
                    "stream=codec_name",
                    "-of",
                    "csv=p=0",
                    url,
                ],
                capture_output=True,
                timeout=timeout,
                creationflags=_CREATE_NO_WINDOW,
            )
        except (subprocess.TimeoutExpired, OSError):
            return False
        return result.returncode == 0 and bool(result.stdout.strip())

    @staticmethod
    def _stderr_tail(simulation: Simulation, limit: int = 600) -> str:
        path = simulation.stderr_path
        if path is None or not path.is_file():
            return ""
        try:
            text = path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return ""
        return text[-limit:]

    def stop(self, key: str) -> Simulation:
        with self._lock:
            simulation = self._streams.get(key)
        if simulation is None:
            raise KeyError(key)
        self._terminate(simulation)
        simulation.status = "stopped"
        return simulation

    def start(self, key: str) -> Simulation:
        with self._lock:
            simulation = self._streams.get(key)
        if simulation is None:
            raise KeyError(key)
        if simulation.process is not None and simulation.process.poll() is None:
            simulation.status = "publishing"
            return simulation
        self._launch(simulation, self.resolve_video(simulation.video_path))
        return simulation

    def restart(self, key: str) -> Simulation:
        self.stop(key)
        return self.start(key)

    def delete(self, key: str) -> None:
        with self._lock:
            simulation = self._streams.pop(key, None)
        if simulation is None:
            raise KeyError(key)
        self._terminate(simulation)

    @staticmethod
    def _terminate(simulation: Simulation) -> None:
        process = simulation.process
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:  # pragma: no cover - OS level stubbornness
                    log.warning("simulation %s pid %s did not exit", simulation.key, process.pid)
        simulation.process = None
        simulation.status = "stopped"

    def get(self, key: str) -> Simulation | None:
        with self._lock:
            return self._streams.get(key)

    def list(self) -> list[Simulation]:
        with self._lock:
            return list(self._streams.values())

    def refresh(self) -> None:
        """Detect publishers that died on their own."""
        with self._lock:
            simulations = list(self._streams.values())
        for simulation in simulations:
            process = simulation.process
            if process is not None and process.poll() is not None:
                if simulation.status not in {"failed", "stopped"}:
                    simulation.status = "failed"
                    simulation.error = self._stderr_tail(simulation) or (
                        f"FFmpeg exited with code {process.returncode}"
                    )
                simulation.process = None

    def shutdown(self) -> None:
        with self._lock:
            simulations = list(self._streams.values())
        for simulation in simulations:
            try:
                self._terminate(simulation)
            except Exception:  # noqa: BLE001 - shutdown must not raise
                log.exception("failed to stop simulation %s", simulation.key)


_manager: SimulationManager | None = None
_manager_lock = threading.Lock()


def get_simulation_manager() -> SimulationManager:
    global _manager
    with _manager_lock:
        if _manager is None:
            _manager = SimulationManager()
        return _manager
