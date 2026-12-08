# Milestones

Free-tier build, no AWS. One milestone at a time: implement, test, report.

## Status

| # | Milestone | Scope | Status |
|---|---|---|---|
| 0 | Bootstrap | uv env, config, repo layout, skills, `.env` | ✅ done |
| 1 | Foundation | JWT auth, RBAC, audit trail, camera registry, encrypted credentials, tests | ✅ done |
| — | Console shell | design system, login, camera wall, registry UI, alerts, admin | ✅ done (early slice of 6) |
| 2 | Ingestion | RTSP/file/webcam adapters, ring buffer, reconnect, health, frame preview over WS | ✅ done |
| 3 | Detection core | plugin registry, shared perception loop, fire/smoke plugin, incident FSM | ✅ done |
| 4 | Detectors | fall, violence, accident plugins behind the same contract; per-module cadence | ✅ done (panic deferred) |
| 5 | Alerts & evidence | severity routing, Telegram/ntfy/email, 10 s clip, acknowledge/escalate workflow | ⏳ |
| 6 | Dashboard | camera wall, incident drawer, map, history, analytics, PDF reports | ⏳ |
| 7 | Admin & agents | plugin/model registry, health panel, LangGraph triage, copilot (Ollama) | ⏳ |
| 8 | Ship | Docker Compose, CI, docs, demo video, `v1.0.0` | ⏳ |

## Milestone 1 — what is implemented

- FastAPI app factory with lifespan (dirs → schema → seed), CORS, `/health`.
- JWT auth: access 15 min / refresh 7 days, rotation on refresh, bcrypt hashing.
- Roles `admin | operator | responder | viewer` with an explicit capability map.
- Audit log for login success/failure, logout, camera create/update/delete (actor, IP, meta).
- Camera registry: RTSP/file/webcam/screen/upload, zone/floor/contact, module and
  sensitivity JSON, per-camera enable flag.
- RTSP URLs encrypted at rest (Fernet) and returned masked (`rtsp://user:***@host/...`).
- Unique camera name enforced by the DB constraint; `IntegrityError` maps to 409.
- 30 tests: auth lifecycle, RBAC matrix, credential encryption, validation, conflicts.

## Console shell — what is implemented

- Design system recorded in `docs/DESIGN.md` before any component was written.
- React 19 + TypeScript + Vite + MUI; Barlow and IBM Plex Mono bundled locally.
- Login, session restore, transparent token refresh, role-aware navigation.
- Camera wall with tally lamps; registry create/enable/remove gated by capability.
- Admin runtime panel with a live `/health` probe and the capability matrix.
- Browser-verified: create returns 201 with a masked URL, duplicate name shows the
  conflict inline, responder sees a read-only registry, no console errors.

## Milestone 2 — what is implemented

- One reader thread per enabled camera; exactly one decode feeds all consumers.
- Bounded ring buffer per camera (60 frames default), thread-safe, newest-frame read.
- Sources: RTSP (FFmpeg + TCP + timeouts), recorded file with optional loop, webcam.
- Reconnect with capped exponential backoff; a non-looping file ends cleanly.
- Reconcile loop: create / edit / disable / delete in the registry takes effect
  within 3 s without restarting the API.
- Health: per-camera state, measured fps, frame count, reconnects, last frame age;
  `last_seen_at` written at most every 10 s.
- `GET /api/v1/cameras/{id}/status`, `/frame` (JPEG), and a WebSocket preview that
  authenticates with its first message so tokens stay out of URLs.
- Wall tiles now render the live preview; the cameras page still lists the registry.
- 44 tests total (+14): ring eviction, file EOF/loop, missing file, worker pacing and
  stop, supervisor config-change restart, status/gating, WS auth and frame delivery.

## Milestone 3 — fire/smoke end to end

- Plugin contract + registry: `backend/app/detection/`. Detections are grouped per
  event type, boxes normalized to 0..1, and every result names its checkpoint by
  SHA-256 prefix.
- `FireSmokeDetector` loads the community YOLO11s checkpoint `joint_yolo.pt`
  (Wildfire Edge Sentinel, AGPL-3.0) lazily; class names are read from
  `model.names`, thresholds are configurable per class.
- Missing/corrupt checkpoints and inference failures raise typed errors instead of
  killing the loop; `health()` records the last failure and latency.
- `TemporalFilter` confirms only after N consecutive hits with a cooldown,
  independent of any model; stage-2 `StructuralMotionVerifier` rejects static
  look-alikes by comparing normalized patches inside the detected box.
- `PerceptionSupervisor` (`backend/app/pipeline/perception.py`) runs one sequential
  pass over the ring buffers at `DETECTION_FPS`, applies both verification stages
  and writes incidents plus JPEG evidence snapshots.
- Incident tables (`incidents`, `incident_transitions`) and an FSM with
  open → acknowledged/assigned → escalated → resolved. Every transition is written
  to the transition table and the audit log with the acting user.
- API: `GET /api/v1/incidents`, `/summary`, `/{id}`, `/{id}/snapshot` and
  `ack`/`assign`/`escalate`/`resolve`, all capability-gated.
  `/api/v1/detection/health` reports plugin state, checkpoint version, latency and
  per-camera counters; `/health` reports aggregates.
- Dashboard: live incident dock, alerts workspace with evidence, history and
  role-gated actions, detector panel on Admin.
- Alembic introduced (`alembic.ini`, `backend/migrations`): schema changes are
  migrations, not `create_all`. Startup stamps pre-Alembic dev databases at the
  baseline revision before upgrading.
- CLI: `scripts/run_fire_inference.py` for images/videos, with checksum-verified
  `--download`.
- Honest limitation: the synthetic fire clip is stylized geometry, so the live
  loop correctly opens no incident on it. Real fire footage is required for the
  recorded demo. This is documented in `docs/DETECTION.md` with the measured
  evidence, not hidden.

## Milestone 3 — remaining

Nothing structural. Follow-ups: real demo footage and ONNX INT8 export for
throughput.

## Milestone 4 — fall, violence and accident

Four plugins now fill one shared contract (`DetectorPlugin`): `fire_smoke`, `fall`,
`violence`, `accident`. Everything is registered in `build_registry()` and lazily
loaded, so the API and the test suite run with no checkpoints and no Torch import
until a module is actually used.

- **Fall** — `FallDetector` wraps the Simuletic D-FINE nano checkpoint
  (`person`, `fallen_person`). Only `fallen_person` becomes a `fall` event.
  Licence **CC-BY-NC-4.0** (non-commercial). Deliberately skips the fire-specific
  structural-motion check: a person already lying still must still alert.
- **Violence** — `ViolenceDetector` builds X3D-M via `pytorchvideo`, loads the
  RWF-2000 checkpoint (stripping the `backbone.` prefix), keeps a per-camera
  16-frame ring, classifies on a configurable interval and holds a positive
  decision so the temporal filter can confirm it without a forward pass per frame.
  No localisation, so the box is the full frame. Licence MIT.
- **Accident** — `AccidentDetector` uses the Enos YOLO11x checkpoint and emits only
  `accident`; `vehicle` is context and ignored. 114 MB, ~1.0–1.7 s/frame on this
  CPU. Licence MIT.
- **Per-module cadence** — plugins declare `min_interval_seconds`; the perception
  loop skips them between runs. Fire 0.5 s, fall 1 s, accident 3 s, violence every
  sampled frame to fill its ring. This keeps one heavy model from starving the
  others; the loop still degrades gracefully under load.
- **Stage 2 is model-specific** — `structural_verification` is `True` only for
  fire/smoke. Fall, violence and accident rely on persistence or clip-level
  evidence instead of patch motion.
- **Tooling** — `scripts/download_detection_models.py` (`--fire --fall --violence
  --accident --all --check`) fetches and hashes the checkpoints;
  `scripts/run_detector_inference.py` runs any module on an image, video or folder
  and reports raw detections, confirmed events, latency and model identity.
- **Admin panel** — the detector panel lists all four plugins with classes, version,
  cadence and last latency; clip plugins also show buffer size, classify interval
  and hold seconds.
- **Tests** — class mapping, threshold filtering, missing/corrupt checkpoints,
  clip buffering and hold expiry, registry registration without loading, and
  per-module interval gating in the perception loop. Full suite: 101 tests.

Honest limitations (also in `docs/DETECTION.md`):

- All checkpoints are community pretrained, **not trained on this platform's
  CCTV**, and none has been evaluated on our footage.
- The synthetic sample clips do not trigger the fall/violence/accident models, so
  real footage is required for the demo and for an honest validation.
- The fall checkpoint is non-commercial (CC-BY-NC-4.0); review before deployment.
- Panic detection is not implemented in this milestone. The sample cameras carry a
  `panic` module flag, but it has no registered plugin and is reported as such.

## Free-tier substitutions

| Original | Used here | Why |
|---|---|---|
| AWS S3 | local `data/evidence` behind a storage interface | no cost |
| AWS EC2 / GPU | local machine; Colab/Kaggle for training | no GPU, no billing |
| Twilio SMS/voice | Telegram Bot + ntfy + dashboard siren | no free telephony |
| WhatsApp Business | Telegram | no Meta approval/fees |
| SendGrid | SMTP (Mailpit locally) | free |
| Managed Postgres | SQLite now, Postgres via Docker at milestone 8 | no install yet |

## Next actions

1. User-supplied footage: drop real fire, fall, fight and accident clips into
   `data/samples/<kind>/` (same layout), then rerun `scripts/register_samples.py`.
   Real clips are required before recording the end-to-end demo.
2. Milestone 5: alert delivery (Telegram, ntfy, SMTP/Mailpit, dashboard siren) and
   the WebSocket event stream.
