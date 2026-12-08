---
name: video-processing
description: Stream ingestion, ring buffers, clip extraction and media plumbing. Use for RTSP/file/webcam adapters, MediaMTX, ffmpeg, evidence clip writing and frame sampling policy.
---

# video-processing

## Source adapters
Every source must implement the same interface so plugins never care where frames came from:

```python
class SourceAdapter(Protocol):
    def open(self) -> None: ...
    def read(self) -> tuple[bool, Frame]: ...
    def close(self) -> None: ...
    @property
    def info(self) -> SourceInfo: ...  # fps, size, type, uri_sanitized
```

Supported types: `rtsp`, `file`, `webcam`, `screen`, `upload`.
- `file` and `upload` honour `loop: bool` for demos and tests.
- `webcam` uses `cv2.VideoCapture(0, cv2.CAP_DSHOW)` on Windows to avoid slow backend probing.

## Reconnection
- Exponential backoff: 1s, 2s, 4s, 8s, capped at 30s.
- Reset backoff after a successful read of N consecutive frames.
- Emit a `camera.offline` / `camera.online` health event on transition only, not every failure.

## Ring buffer
- Per camera, bounded by seconds at target fps, hard-capped in frames (e.g. 300).
- Store `(timestamp, frame_copy)` tuples; copy on insert because OpenCV reuses buffers.
- On overflow, drop the oldest frame; never block the reader.
- Clip writer needs 5 s pre-roll and 5 s post-roll; size the buffer for at least 10 s.

## Evidence clips
- Preferred: `cv2.VideoWriter` with `mp4v`, then optional ffmpeg remux to H.264.
- ffmpeg CLI may be unavailable: fall back to `imageio-ffmpeg` binary path or OpenCV-only output.
- Write clips asynchronously; the alert must fire before the clip finishes.
- Name `data/evidence/{incident_id}.mp4`, write to `.part` then atomic rename.
- Retention job deletes clips older than `EVIDENCE_RETENTION_DAYS`.

## Frame sampling (attention budget)
- Idle camera: 1-2 fps. Motion detected: 5 fps. Active candidate: target fps.
- Never decode faster than needed; skipping is done before inference, not after.
- Under CPU pressure, degrade sampling first, resolution second.

## MediaMTX (optional realism layer)
- Gives real RTSP/HLS/WebRTC without external services.
- Push a local file as a live stream: `ffmpeg -re -stream_loop -1 -i clip.mp4 -c copy -f rtsp rtsp://localhost:8554/cam1`.
- Browsers cannot play RTSP; the dashboard uses WS JPEG preview instead.

## Windows specifics
- Prefer `imageio-ffmpeg` over a system install; no admin rights needed.
- Quote paths containing spaces; never assume `ffmpeg` is on PATH.
