# Ingestion pipeline

Every enabled camera gets **one reader thread** and **one ring buffer**. Downstream
detectors will read the newest frame from the same buffer, so a single decode
feeds every module (no per-module decoding).

```
camera row (encrypted URL)
        │  reconcile every 3 s
        ▼
IngestionSupervisor ──► CameraWorker (thread) ──► FrameRing (60 frames)
        │                      │                        │
        │                      └─ state / fps            ├─► WebSocket preview
        └─ health, last_seen                             └─► detectors (milestone 3)
```

## Sources

| `source_type` | Behaviour |
|---|---|
| `rtsp` | FFmpeg backend, TCP transport, 5 s open/read timeouts, exponential reconnect |
| `file` / `upload` | Decoded from disk, optional `loop` for simulation |
| `webcam` | Local device index (`stream_url` may hold `0`) |
| `screen` | Rejected in the headless build; use a file instead |

Relative file paths resolve against the project root, so the registry survives a
move. Credentials stay Fernet-encrypted at rest; the worker only ever sees the
decrypted URL in memory.

## Worker states

`starting → live → reconnecting → live` for streams. A non-looping file ends in
`ended`. A missing file or bad URL ends in `error` and is retried with backoff.
`stopped` is the shutdown state. `disabled` is reported by the API for cameras
with `is_enabled = false`, and `idle` means no worker is running yet.

Backoff: 1, 2, 4 … up to `RECONNECT_MAX_SECONDS` (20 s default), reset on the
first decoded frame. A decoder that falls more than one second behind resyncs its
pacing instead of bursting frames.

## Preview

`WS /api/v1/cameras/{id}/preview`

The first message must be `{"type":"auth","token":"<access token>"}`. Sending the
token in the body keeps it out of URLs and proxy logs. The server then alternates
binary JPEG frames (max `PREVIEW_FPS`) with `{"type":"status", ...}` messages.
`GET /api/v1/cameras/{id}/frame` is the snapshot fallback and returns 503 until a
frame exists.

## Simulated footage

No camera or network is required:

```powershell
uv run python scripts/make_demo_clips.py     # writes data/samples/*/*.mp4
uv run python scripts/register_samples.py    # registers CAM-SIM-* cameras
```

The clips are synthetic scenes (corridor, fall, fight, fire, accident) with a
burned-in timecode. They exercise the plumbing; they are **not** an evaluation
dataset and must never be used to report model accuracy.

## Adding a real camera

Registry UI → Add camera → `rtsp`, then e.g.
`rtsp://user:pass@192.168.1.20:554/Streaming/Channels/101`. The URL is encrypted
on write and returned masked. A file source can be used to replay recorded
footage through the same pipeline.
