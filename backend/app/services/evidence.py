"""Evidence snapshots and rolling-buffer video clips on local disk.

Free-tier substitute for S3: the storage interface is self-contained, so
swapping in MinIO/S3 later touches this file only. Paths stored in the database
are relative to `EVIDENCE_DIR`; reads are always re-resolved and checked against
that root, so a tampered row cannot escape the directory.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import cv2

from app.core.config import get_settings
from app.ingest.frame import Frame, Image

log = logging.getLogger(__name__)
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def write_snapshot(
    image: Image,
    incident_id: str,
    *,
    when: datetime | None = None,
    quality: int | None = None,
) -> str:
    settings = get_settings()
    day = (when or datetime.now(UTC)).strftime("%Y-%m-%d")
    relative = Path("incidents") / day / f"{incident_id}.jpg"
    target = settings.evidence_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)

    ok, buffer = cv2.imencode(
        ".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality or settings.snapshot_quality]
    )
    if not ok:
        raise RuntimeError("could not encode incident snapshot")
    target.write_bytes(buffer.tobytes())
    return relative.as_posix()


def _resolve_evidence(relative: str | None) -> Path | None:
    if not relative:
        return None
    root = get_settings().evidence_dir.resolve()
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        return None
    return candidate


def snapshot_file(relative: str | None) -> Path | None:
    """Resolve a stored snapshot path, refusing anything outside the evidence root."""
    return _resolve_evidence(relative)


def clip_file(relative: str | None) -> Path | None:
    """Resolve a stored evidence clip path, refusing anything outside the evidence root."""
    return _resolve_evidence(relative)


def _find_ffmpeg() -> str | None:
    configured = get_settings().ffmpeg_binary
    for candidate in (configured, shutil.which("ffmpeg"), r"C:\ffmpeg\bin\ffmpeg.exe"):
        if candidate and shutil.which(candidate):
            return candidate
    return None


def write_clip(
    frames: Sequence[Frame],
    incident_id: str,
    *,
    fps: float = 8.0,
    when: datetime | None = None,
) -> str | None:
    """Encode buffered rolling frames into a browser-playable MP4 clip."""
    if len(frames) < 2:
        return None

    settings = get_settings()
    day = (when or datetime.now(UTC)).strftime("%Y-%m-%d")
    relative = Path("incidents") / day / f"{incident_id}.mp4"
    target = settings.evidence_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)

    h, w = frames[0].image.shape[:2]
    rate = max(1.0, min(30.0, float(fps)))
    ffmpeg = _find_ffmpeg()

    if ffmpeg:
        cmd = [
            ffmpeg,
            "-y",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{w}x{h}",
            "-r",
            f"{rate:.2f}",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(target),
        ]
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=_CREATE_NO_WINDOW,
            )
            assert proc.stdin is not None
            for frame in frames:
                img = frame.image
                if img.shape[0] != h or img.shape[1] != w:
                    img = cv2.resize(img, (w, h))
                proc.stdin.write(img.tobytes())
            proc.stdin.close()
            if proc.wait(timeout=15) == 0 and target.is_file() and target.stat().st_size > 0:
                return relative.as_posix()
        except Exception as exc:  # noqa: BLE001 - fall back to OpenCV writer
            log.warning("ffmpeg clip encode failed (%s); falling back to OpenCV", exc)

    writer = cv2.VideoWriter(
        str(target),
        cv2.VideoWriter_fourcc(*"mp4v"),
        rate,
        (w, h),
    )
    if not writer.isOpened():
        return None
    try:
        for frame in frames:
            img = frame.image
            if img.shape[0] != h or img.shape[1] != w:
                img = cv2.resize(img, (w, h))
            writer.write(img)
    finally:
        writer.release()

    if target.is_file() and target.stat().st_size > 0:
        return relative.as_posix()
    return None
