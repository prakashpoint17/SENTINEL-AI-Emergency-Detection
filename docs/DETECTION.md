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

## Stage 2: structural motion

Temporal persistence rejects flicker, but it cannot reject a **static**
fire-coloured object (a red wall, a sunset, a lamp), because that object persists
too. `backend/app/detection/verify.py` compares the image patch inside the
detected box across frames and asks whether its **structure** changes:

* a static object (wall, sunset, lamp) is pixel-identical apart from brightness;
* a flame or smoke plume changes shape every frame.

Patches are mean/std normalized before comparison, so a light that flickers
brightness still scores near zero. It can only **reject**; it never raises
confidence, and it runs on the same frame with no extra model.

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

## Live pipeline

`backend/app/pipeline/perception.py` runs one shared loop:

1. read the latest frame from each camera's ring (never the whole buffer, so a
   slow CPU loses frames instead of queueing them);
2. run only the detectors that camera has switched on (`camera.modules`);
3. feed detections to the temporal filter;
4. for each confirmation, run the structural check inside the detected box;
5. open or merge an incident and write a JPEG snapshot to `data/evidence`.

Sampling is `DETECTION_FPS` per camera (default 2/s), sequential on purpose: on
CPU-only hardware parallel YOLO passes thrash the cache. Error strings from a
plugin are stored in `health()` and never stop the loop.

Configured thresholds: `DETECTION_CONFIRM_HITS=3`, `DETECTION_WINDOW=5`,
`DETECTION_COOLDOWN_SECONDS=30`, `VERIFICATION_MIN_CHANGE=0.035`. All are
environment variables (`.env.example`).

Incidents are queryable at `/api/v1/incidents`, with `ack`, `assign`, `escalate`
and `resolve` endpoints behind the matching RBAC capability. `/health` reports
aggregate detection counters; `/api/v1/detection/health` (admin) reports the
plugin, its checkpoint version, latency and last error.

## Measured false positive — why stage 2 exists

Running the plugin on `data/samples/corridor/corridor_demo.mp4` — a corridor with a
bright overhead light that flickers once — the model produced `smoke` at **0.64 for
three consecutive sampled frames**, so the temporal filter **confirmed it**. That
is exactly the look-alike the model card warns about (fog, low cloud, dust).

Stage 2 now handles this case: the patch inside the box is byte-identical apart
from brightness, so its normalized structural change is ~0 and the confirmation is
rejected (`rejected_static` in `/api/v1/detection/health`). That is a unit-tested
behaviour, not a claim made from no data.

## Honest limitation of the synthetic demo clip

The generated `data/samples/fire/fire_demo.mp4` is stylized geometry (triangles and
glows), not real fire texture. The checkpoint is a real-fire detector trained on
D-Fire and tower footage, so on this clip it fires only occasionally and never for
three consecutive 2 fps samples: the live loop correctly opens **no** incident.
`scripts/run_fire_inference.py` does produce detections and one confirmed event on
the clip when sampling every second frame, which is how the model was validated.

This is a footage problem, not a pipeline problem. Do not lower the confidence
threshold to force the synthetic clip through: that would trade a real precision
guarantee for a visual.

## Using real footage in the demo

1. Put a clip in `data/samples/fire/` — `.mp4`, `.avi`, `.mkv`, `.mov` or `.m4v`,
   any name. `data/` is gitignored, so the video never enters the repository.
2. Run `uv run python scripts/register_samples.py`. It re-points `CAM-SIM-FIRE` at
   that file and leaves the other sample cameras untouched.
3. Restart the API (`uv run uvicorn app.main:app --app-dir backend --port 8000`).
   The wall preview shows the clip within a few seconds.
4. Expect the first incident after three consecutive sampled hits — roughly two
   seconds of clear fire or smoke — with the snapshot written under
   `data/evidence/incidents/<date>/`.

Use footage you may redistribute or show: your own recording, a written-permission
clip, or a stock clip whose licence permits it. Record the source and licence in
your report; this repository cannot grant rights to third-party video.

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
decoding every frame). Under load — API, browser previews and one inference
thread on the same four CPU threads — the live loop reports 0.6–0.9 s/frame, so
the effective rate is about 1 detection/s. That is why the loop samples by
deadline instead of queueing every frame. It is **not** enough for every module on
one CPU at once; that is what ONNX INT8 export and per-camera sampling policy are
for.

## Current integration status

- Plugin, registry, result contract, temporal filter, stage-2 verifier, perception
  loop, incidents (table, FSM, API, snapshot evidence) and CLI: **done**.
- The live loop is wired: `/api/v1/incidents` and `/api/v1/detection/health` show
  real state; the dashboard dock and alerts workspace consume them.
- Only the fire/smoke module is implemented. Cameras that enable `fall`,
  `violence` or `accident` are reported as having unregistered modules and are not
  inferred — that is milestone 4.
- No real fire footage is committed. See the synthetic-clip limitation above.

