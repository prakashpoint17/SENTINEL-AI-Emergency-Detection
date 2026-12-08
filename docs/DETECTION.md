# Fire & smoke detection

The first detection plugin. It is the template every later module (fall, fight,
accident) follows, so the contract matters more than this one model.

## Model provenance — read this before quoting accuracy

| | |
|---|---|
| Name | Wildfire Edge Sentinel — YOLO11s |
| Checkpoint | `joint_yolo.pt` |
| Source | https://huggingface.co/SavithaVijayarangan/wildfire-edge-sentinel-detector |
| Licence | **AGPL-3.0** (copyleft — check before redistributing the platform) |
| Classes | `smoke`, `fire` (read from `model.names`, never hard-coded) |
| Training data | D-Fire photos + HPWREN / pyro-sdis lookout-tower footage |
| Published mAP50 | 0.718 tower validation, 0.748 D-Fire test |

**This is a community pretrained model, not a model trained on our CCTV.** It was
built for wildfire lookout towers: long-range smoke against sky, not indoor rooms,
corridors or car parks. It has **not** been evaluated on this platform's footage,
and no precision/recall/false-alarm numbers for our scenes exist yet. Any accuracy
claim in the final report must come from week 11 evaluation on recorded CCTV, not
from the model card.

Known confusion sources, per the model card: fog, low cloud and dust. Treat this
plugin as a candidate generator; the temporal filter and (later) stage-2
verification are what turn candidates into incidents.

## Getting the checkpoint

```powershell
uv run python scripts/run_fire_inference.py --download
```

That fetches `joint_yolo.pt` into `backend/models/fire/` (git-ignored — `*.pt` is
excluded from the repository, so the checkpoint is never redistributed) and
compares its SHA-256 against the repo's `SHA256SUMS` manifest.

The path is configurable:

```
FIRE_MODEL_PATH=backend/models/fire/joint_yolo.pt
FIRE_MODEL_NAME=wildfire-edge-sentinel/joint_yolo
FIRE_IMGSZ=960
FIRE_CONFIDENCE=0.40
SMOKE_CONFIDENCE=0.40
DETECTION_DEVICE=cpu
```

To swap checkpoints, point `FIRE_MODEL_PATH` at the new file and call
`FireSmokeDetector.reload()` (or restart the API). The model version reported in
every result is the first 12 hex characters of the checkpoint's SHA-256, so an
incident can always be traced to the exact weights that produced it.

## Plugin contract

`backend/app/detection/base.py`

```python
class DetectorPlugin(Protocol):
    module_key: str
    name: str
    @property
    def version(self) -> str: ...
    def detect(self, frame: Frame, *, observed_at: datetime | None = None) -> list[Detection]: ...
    def health(self) -> dict: ...
```

A plugin owns one emergency type. It must not decode video, touch the database or
send alerts — the ingestion layer and the alert layer stay independent of it.

Detections are **grouped per event type per frame**: one `Detection` per class,
`confidence` is the best box, `bounding_boxes` holds every instance. Boxes are
normalized to 0..1 so downstream code never depends on resolution.

```json
{
  "camera_id": "b4a95158-536f-4d8c-8d15-4920f5bc787f",
  "event_type": "fire",
  "confidence": 0.7124,
  "bounding_boxes": [{"x1": 0.41, "y1": 0.52, "x2": 0.63, "y2": 0.88}],
  "timestamp": "2026-12-08T09:14:02.113000+00:00",
  "model_name": "wildfire-edge-sentinel/joint_yolo",
  "model_version": "b02da05a3dad",
  "label": "fire"
}
```

`model_version` is the checkpoint hash, not a guess.

## Temporal verification is separate

`backend/app/detection/temporal.py` knows nothing about YOLO or pixels. It
consumes `Detection` values and confirms an event only when the signal appears in
`min_hits` **consecutive** sampled frames, then applies a cooldown.

Defaults (configurable): 3 consecutive hits inside a 5-frame window, minimum
confidence 0.40, 30 s cooldown. That mirrors the checkpoint author's own rule
("smoke persists for 3 frames at confidence ≥ 0.4") without copying their code.

Why separate: raw inference can be swapped, tuned or replaced and the
confirmation logic stays testable with fabricated data — no GPU, no model, no
video. `backend/tests/test_detection.py` proves the confirmation, cooldown,
per-camera isolation and noise rejection paths.

Temporal smoothing rejects flicker, headlights and welding arcs, but it cannot
reject a **static** fire-coloured object (a red wall, a sunset). That is what the
colour/motion check and stage 2 will address in the next milestone.

## Running it

```powershell
# a whole directory of clips, no annotated output
uv run python scripts/run_fire_inference.py --source data/samples/fire

# one video, sample every 5th frame, write an annotated mp4
uv run python scripts/run_fire_inference.py --source clip.mp4 --stride 5 --save

# photos
uv run python scripts/run_fire_inference.py --source evidence.jpg --save

# stricter thresholds
uv run python scripts/run_fire_inference.py --source fire_demo.mp4 --conf 0.55
```

The script prints raw per-frame detections and confirmed temporal events
separately, then a JSON summary with model identity, latency and boxes. Output
goes to `data/out/fire_inference/` by default.

Exit codes: `0` ok, `2` model unavailable, `3` inference error, `4` bad source.

## Failure handling

| Situation | Behaviour |
|---|---|
| Checkpoint missing | `DetectorUnavailable` with the exact download command; non-fire cameras unaffected |
| Checkpoint corrupt / not a detector | `DetectorUnavailable` naming the file; no partial load |
| Checkpoint has no `fire`/`smoke` class | `DetectorUnavailable` listing what it *does* expose |
| `ultralytics` not installed | `DetectorUnavailable` with the install command |
| One bad frame / OOM / decoder error | `InferenceError` with the cause, recorded in `health()["last_error"]`; the caller decides whether to continue |

Loading is lazy and serialized: the API, the test suite and every non-fire camera
work with no checkpoint and no Torch import. Inference is serialized behind a lock
because one shared YOLO instance is not guaranteed thread-safe, and parallel CPU
inference would only thrash the cache.

## Measured on this machine (CPU only)

Host: 8 GB RAM, CPU-only `torch 2.15.0+cpu`, no GPU. Numbers are steady-state
after warm-up, sampled from the synthetic fire clip:

| `imgsz` | Mean inference | Notes |
|---|---|---|
| 960 (default) | **0.55 s/frame** | matches the checkpoint's published evaluation size |
| 640 | **0.27 s/frame** | ~2× faster, accuracy not re-evaluated on our footage |

At 0.27–0.55 s/frame, one camera can be checked 2–4 times per second, which is
enough for a fire check on a sampled stream (the pipeline samples rather than
decoding every frame). It is **not** enough for every module on one CPU at once;
that is what ONNX INT8 export and per-camera sampling policy are for.

## Measured false positive — why stage 2 exists

Running the plugin on `data/samples/corridor/corridor_demo.mp4` — a corridor with a
bright overhead light that flickers once — the model produced `smoke` at **0.64 for
three consecutive sampled frames**, so the temporal filter **confirmed it**. That
is exactly the look-alike the model card warns about (fog, low cloud, dust), and it
is why the spec calls for a colour/motion/flicker check before an incident is
raised.

This is recorded as a real result, not a bug to hide: temporal persistence alone
does not reject a *static* bright region. Stage 2 (motion + colour + optional
operator confirmation) is the fix, and it is not implemented yet.

## Current integration status

- Plugin, registry, result contract, temporal filter and CLI: **done**.
- Not yet wired to the camera loop: no detector thread consumes the ring buffer
  yet, so the dashboard does not show fire incidents. That wiring plus the
  incident table and FSM is the next milestone-3 step.
- `GET /api/v1/detection/health` does **not** exist yet; use
  `registry.health()` or the CLI summary until the API route lands.
