# Detection plugins

Four plugins share one contract: fire/smoke, fall, violence and accident. Fire was
the first and is still the reference implementation, so the contract in this
document matters more than any one checkpoint. Milestone 4 adds the other three;
their provenance, cadence and limitations are in
[Milestone 4: fall, violence and accident](#milestone-4-fall-violence-and-accident).

## Fire/smoke model provenance — read this before quoting accuracy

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

## Getting the fire checkpoint

```powershell
uv run python scripts/download_detection_models.py --fire
```

That fetches `joint_yolo.pt` into `backend/models/fire/` (git-ignored — `*.pt` is
excluded from the repository, so the checkpoint is never redistributed) and
compares its SHA-256 against the repo's `SHA256SUMS` manifest. `--all` fetches the
other three milestone-4 checkpoints too; `--check` prints what is present.

The path is configurable:

```
FIRE_MODEL_PATH=backend/models/fire/joint_yolo.pt
FIRE_MODEL_NAME=wildfire-edge-sentinel/joint_yolo
FIRE_IMGSZ=640
FIRE_CONFIDENCE=0.40
SMOKE_CONFIDENCE=0.40
DETECTION_DEVICE=cpu
```

`FIRE_IMGSZ` defaults to 640 for the free-CPU profile. Set it to 960 for the
checkpoint's published evaluation size if you have the CPU headroom; that is
roughly twice as slow per frame (measured below).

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

## Milestone 4: fall, violence and accident

All three are **community pretrained checkpoints**, downloaded by
`scripts/download_detection_models.py`. None was trained on this platform's CCTV,
and none has been evaluated here against a labelled incident set. The numbers
below are the authors' reported numbers; treat them as provenance, not as this
platform's accuracy.

| Module | Checkpoint | Licence | Classes | Author-reported result |
|---|---|---|---|---|
| Fall | `Simuletic/fall-detector`, D-FINE nano (`nano/model.safetensors`) | **CC-BY-NC-4.0** (non-commercial) | `person`, `fallen_person` | 94.5% / 99.3% recall on two real staged sets (author) |
| Violence | `visionlab-ai/school-violence-detection-models`, `final_x3d_realtime.pt` (X3D-M) | MIT | `non_violence`, `violence` | F1 0.93 on RWF-2000 validation (author) |
| Accident | `Enos-123/traffic-accident-detection-yolo11x`, `epoch61.pt` (YOLO11x) | MIT | `accident`, `vehicle` | mAP@0.5 0.826, accident recall 0.855 (author) |

### Fall

The checkpoint finds a person **on the floor** and separates them from someone
standing, sitting, bending, kneeling or crouching. Only `fallen_person` becomes a
`fall` event; `person` is ignored. The model was trained on synthetic CCTV-style
images and tested by its authors on real staged footage (GMDCSA-24, CAUCAFall); it
has not seen this platform's cameras.

Fall deliberately **skips the fire-specific structural-motion check**. A person
who is already lying still is the emergency itself, so "nothing is moving" must
not suppress the alert. Persistence (three hits in the shared temporal filter) is
the confirmation step. A static human-shaped object that the model classifies as
`fallen_person` for several seconds can still be a false positive; that is what
threshold tuning and the labelled evaluation week are for.

Configuration: `FALL_MODEL_DIR`, `FALL_CONFIDENCE` (default 0.50),
`FALL_MIN_INTERVAL_SECONDS` (default 1.0). The `fall-detector` Python package is
installed from its Git repository and pinned by commit in `uv.lock`; the weights are
downloaded separately by the model script, not by `uv sync`.

### Violence

X3D-M is a **16-frame clip classifier**, not a frame detector. It needs a clip
before it can score anything, and it does not localise the fight, so the plugin
emits a full-frame box. Each camera has its own ring of the last 16 sampled frames;
the plugin classifies on `VIOLENCE_CLASSIFY_INTERVAL_SECONDS` (default 6 s) and
holds a positive decision for `VIOLENCE_HOLD_SECONDS` (default 10 s), which lets
the shared temporal filter confirm it without running the 3D CNN on every frame.

At 2 sampled fps the buffer spans 8 seconds, so the earliest possible alert is
about 8 s after the first frame of a fight, plus up to one classification
interval. On this 4-thread CPU one 16-frame clip takes ~0.85 s, and the live loop
may process a camera slower than 2 fps when other modules are active; expect
10–25 s in the current all-camera demo configuration. A deployment that needs
faster violence alerts should run the violence camera alone, raise
`DETECTION_FPS`, or export the model to ONNX INT8.

The synthetic `fight_demo.mp4` scores about 0.29 (`< 0.40`) and opens no incident.
Real fight footage is required for a meaningful demo; this is a footage problem,
not a pipeline problem, and the threshold is not lowered to force it.

Config: `VIOLENCE_MODEL_PATH`, `VIOLENCE_CONFIDENCE` (0.40), `VIOLENCE_NUM_FRAMES`
(16), `VIOLENCE_FRAME_SIZE` (224), `VIOLENCE_CLASSIFY_INTERVAL_SECONDS` (6),
`VIOLENCE_HOLD_SECONDS` (10).

### Accident

YOLO11x localises two classes: `accident` and `vehicle`. Only `accident` opens an
incident; `vehicle` is context and is ignored. It is a 114 MB model and costs
~1.0–1.7 s per frame on this CPU, so the plugin declares
`ACCIDENT_MIN_INTERVAL_SECONDS=3.0` and the perception loop skips it between runs.
The synthetic `accident_demo.mp4` produces no detection; real collision footage is
required for the demo.

Config: `ACCIDENT_MODEL_PATH`, `ACCIDENT_CONFIDENCE` (0.35), `ACCIDENT_IMGSZ`
(640), `ACCIDENT_MIN_INTERVAL_SECONDS` (3.0).

### Per-module cadence

The perception loop asks every plugin how often it wants to run
(`min_interval_seconds`). This is how one slow model does not starve the others:

| Module | Runs | Measured on this CPU |
|---|---|---|
| Fire/smoke | every 0.5 s per camera | 0.17–0.30 s/frame at 640 |
| Fall | every 1 s per camera | 0.25–0.43 s/frame |
| Violence | every sampled frame to fill the ring; classifier every 6 s | 0.85 s per 16-frame clip |
| Accident | every 3 s per camera | 1.0–1.7 s/frame |

With all five synthetic cameras enabled, the loop falls behind 2 fps; it samples
by deadline and drops frames instead of queueing them. That is intentional: a
4-thread CPU cannot run every module on every camera in real time. For a live
demo, enable one or two cameras at a time. ONNX INT8 export and per-camera
sampling policy are the documented path to more throughput.

### Licences and redistribution

- Fall: **CC-BY-NC-4.0**, non-commercial. Do not ship this checkpoint in a
  commercial product without a separate licence.
- Fire: **AGPL-3.0**, copyleft. Check the obligations before redistributing the
  platform with the checkpoint.
- Violence and accident: **MIT**.

All checkpoints are git-ignored; only download scripts, hashes and documentation
are committed. Re-check each model card before deployment: licences can change,
and a model card is not a warranty.

## Running it

```powershell
# fire, the original harness
uv run python scripts/run_fire_inference.py --source data/samples/fire

# any module, on an image or video
uv run python scripts/run_detector_inference.py --module fall --source data/samples/fall
uv run python scripts/run_detector_inference.py --module violence --source clip.mp4 --fps 2
uv run python scripts/run_detector_inference.py --module accident --source clip.mp4 --save

# every module in sequence
uv run python scripts/run_detector_inference.py --module all --source data/samples
```

The generic script prints raw per-frame detections and confirmed temporal events
separately, then a JSON summary with model identity, latency and boxes. For
violence, `--violence-interval 0` classifies on every frame after the 16-frame
buffer is full (slow, useful for validation); the live default is 6 s. Output goes
to `data/out/detector_inference/` unless `--out` is given.

Exit codes: `0` ok, `2` model unavailable, `3` inference error, `4` bad source.

## Live pipeline

`backend/app/pipeline/perception.py` runs one shared loop:

1. read the latest frame from each camera's ring (never the whole buffer, so a
   slow CPU loses frames instead of queueing them);
2. run only the detectors that camera has switched on (`camera.modules`), and
   only when that plugin's `min_interval_seconds` has elapsed;
3. feed detections to the temporal filter;
4. for fire/smoke confirmations, run the structural check inside the detected
   box; fall, violence and accident skip it for the reasons above;
5. open or merge an incident and write a JPEG snapshot to `data/evidence`.

Sampling is `DETECTION_FPS` per camera (default 2/s), sequential on purpose: on
CPU-only hardware parallel YOLO passes thrash the cache. Error strings from a
plugin are stored in `health()` and never stop the loop. The effective rate is
lower than the requested rate when heavy modules compete; the loop degrades by
sampling later, not by building a backlog.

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

This is a footage problem, not a pipeline problem. The same is true of the
synthetic fall, fight and accident clips: the community checkpoints were trained
on real (or, for fall, synthetic CCTV-style) people and vehicles, and they do not
recognise the generated geometry. Do not lower the confidence thresholds to force
the synthetic clips through: that would trade a real precision guarantee for a
visual. Use real footage (below) or record the demo with the fire clip only and
state the limitation.

## Using real footage in the demo

1. Put a clip in the matching folder — `.mp4`, `.avi`, `.mkv`, `.mov` or `.m4v`,
   any name. `data/` is gitignored, so the video never enters the repository.
   - `data/samples/fire/` for fire/smoke
   - `data/samples/fall/` for fall
   - `data/samples/fight/` for violence
   - `data/samples/accident/` for accident
2. Run `uv run python scripts/register_samples.py`. It re-points the matching
   `CAM-SIM-*` camera at that file and leaves the other sample cameras untouched.
3. Restart the API (`uv run uvicorn app.main:app --app-dir backend --port 8000`).
   The wall preview shows the clip within a few seconds.
4. Fire: expect the first incident after three consecutive sampled hits — roughly
   two seconds of clear fire or smoke. Fall: after three ~1 s samples. Violence:
   after the 16-frame ring fills plus a classification interval. Accident: after
   three ~3 s samples. Snapshots are written under
   `data/evidence/incidents/<date>/`.

For a live demo on this CPU, prefer one camera at a time or disable the sample
cameras you are not demonstrating. Use footage you may redistribute or show: your
own recording, a written-permission clip, or a stock clip whose licence permits
it. Record the source and licence in your report; this repository cannot grant
rights to third-party video.

## Failure handling

| Situation | Behaviour |
|---|---|
| Fire checkpoint missing | `DetectorUnavailable` with the exact download command; other cameras unaffected |
| Fall checkpoint missing | `DetectorUnavailable` naming `model.safetensors` and the `--fall` command |
| Violence checkpoint missing | `DetectorUnavailable` naming the file and the `--violence` command |
| Accident checkpoint missing | `DetectorUnavailable` naming the file and the `--accident` command |
| Checkpoint corrupt / not the expected architecture | `DetectorUnavailable` naming the file; no partial load |
| Checkpoint has none of the mapped classes | `DetectorUnavailable` listing what it *does* expose |
| Runtime package missing (`ultralytics`, `pytorchvideo`, `transformers`, `fall-detector`) | `DetectorUnavailable` with the install command |
| One bad frame / OOM / decoder error | `InferenceError` with the cause, recorded in `health()["last_error"]`; the caller decides whether to continue |

Loading is lazy and serialized: the API, the test suite and every camera that does
not enable a module work with no checkpoint and no Torch/Transformers import.
Inference is serialized behind a lock because one shared model instance is not
guaranteed thread-safe, and parallel CPU inference would only thrash the cache.

## Measured on this machine (CPU only)

Host: 8 GB RAM, CPU-only `torch 2.15.0+cpu`, no GPU. Numbers are steady-state
after warm-up, sampled from the synthetic fire clip:

| `imgsz` | Mean inference | Notes |
|---|---|---|
| 640 (default) | **0.27–0.30 s/frame** | free-CPU profile; accuracy not re-evaluated on our footage |
| 960 | **0.55 s/frame** | matches the checkpoint's published evaluation size, ~2× slower |

The other plugins, measured under the live loop with ingestion and previews on the
same four CPU threads:

| Plugin | Mean inference | Notes |
|---|---|---|
| Fall (D-FINE nano) | 0.25–0.43 s/frame | first inference includes the ~10 s model load |
| Violence (X3D-M, 16 frames) | 0.85 s/clip | plus the 8 s ring fill at 2 fps |
| Accident (YOLO11x, 640) | 1.0–1.7 s/frame | 114 MB checkpoint, the heaviest module |

At 0.27–0.55 s/frame, one fire camera can be checked 2–4 times per second, which is
enough on a sampled stream. With every module on five sample cameras the loop
falls behind and each camera drops to roughly 0.4–0.7 fps; that is expected on a
4-thread CPU and is why the demo enables one or two cameras at a time. ONNX INT8
export and per-camera sampling policy are the path to more throughput.

## Current integration status

- All four plugins (fire/smoke, fall, violence, accident), registry, result
  contract, temporal filter, stage-2 verifier, perception loop with per-module
  cadence, incidents (table, FSM, API, snapshot evidence) and CLI: **done**.
- The live loop is wired: `/api/v1/incidents` and `/api/v1/detection/health` show
  real state; the dashboard dock and alerts workspace consume them.
- Every plugin is registered and lazily loaded. A camera that enables a module
  whose checkpoint is missing reports the error in `health()["last_error"]` and
  keeps the other cameras running.
- No real fire, fall, fight or accident footage is committed. The synthetic clips
  validate plumbing, not model accuracy; see the limitation above and the
  real-footage steps below.

