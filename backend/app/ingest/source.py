"""Video sources: RTSP, recorded file, webcam.

`opencv-python-headless` is used deliberately: the platform decodes frames in
the backend, so no GUI libraries are needed (and the wheel is smaller).
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

import cv2

from app.core.config import BASE_DIR
from app.ingest.frame import Image

# Keep RTSP over TCP: UDP packet loss on Wi-Fi looks like "camera offline".
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")

OPEN_TIMEOUT_MS = 5_000
READ_TIMEOUT_MS = 5_000


class SourceError(RuntimeError):
    """The source cannot be opened at all (bad URL, missing file, no device)."""


_CREDENTIALS = re.compile(r"(?P<scheme>\w+://)(?P<user>[^:/@\s]+):(?P<secret>[^@/\s]+)@")


def redact(text: str) -> str:
    """Strip passwords from URLs before they reach logs or the status API.

    OpenCV echoes the capture target back in its own error strings, so the
    decrypted password would otherwise leak to every camera:read client.
    """
    return _CREDENTIALS.sub(lambda m: f"{m['scheme']}{m['user']}:***@", text)


class FrameSource(Protocol):
    def read(self) -> Image | None: ...

    def close(self) -> None: ...


SourceFactory = Callable[..., FrameSource]


def resolve_file_path(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else BASE_DIR / path


def _open_capture(target: str | int, *, rtsp: bool) -> cv2.VideoCapture:
    if rtsp:
        params = [
            cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
            OPEN_TIMEOUT_MS,
            cv2.CAP_PROP_READ_TIMEOUT_MSEC,
            READ_TIMEOUT_MS,
        ]
        try:
            capture = cv2.VideoCapture(target, cv2.CAP_FFMPEG, params)
        except (TypeError, cv2.error):  # older builds without the params overload
            capture = cv2.VideoCapture(target, cv2.CAP_FFMPEG)
    else:
        capture = cv2.VideoCapture(target)
    if not capture.isOpened():
        capture.release()
        raise SourceError(f"cannot open source: {redact(str(target))}")
    return capture


class VideoSource:
    """A `cv2.VideoCapture` that can loop files and never raises on EOF."""

    def __init__(self, target: str | int, *, loop: bool = False, is_file: bool = False) -> None:
        self._target = target
        self._loop = loop
        self._is_file = is_file
        rtsp = isinstance(target, str) and target.lower().startswith(("rtsp://", "rtsps://"))
        try:
            self._capture = _open_capture(target, rtsp=rtsp)
        except cv2.error as exc:
            raise SourceError(redact(str(exc))) from exc

    def read(self) -> Image | None:
        ok, frame = self._capture.read()
        if ok:
            return frame
        if self._is_file and self._loop:
            self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self._capture.read()
            if ok:
                return frame
        return None

    def close(self) -> None:
        self._capture.release()


def build_source(
    source_type: str,
    url: str | None,
    *,
    loop: bool = False,
) -> FrameSource:
    """Open the source described by a camera row.

    Relative file paths resolve against the project root so the registry stays
    portable between machines.
    """
    if source_type == "webcam":
        index = int(url) if url and url.isdigit() else 0
        return VideoSource(index)

    if source_type == "screen":
        raise SourceError(
            "screen capture is not available in the headless build; "
            "use a file or RTSP source instead"
        )

    if not url:
        raise SourceError(f"source_type={source_type} requires a stream_url")

    if source_type in {"file", "upload"}:
        path = resolve_file_path(url)
        if not path.is_file():
            raise SourceError(f"video file not found: {path}")
        return VideoSource(str(path), loop=loop, is_file=True)

    return VideoSource(url)
