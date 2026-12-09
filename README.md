# AI-Based Emergency Situation Detection from CCTV

Free-tier implementation of a real-time CCTV emergency detection platform.

**Status:** Milestone 4 - four detector plugins (fire/smoke, fall, violence,
accident) behind one contract, wired to the live perception loop with per-module
cadence, on top of the milestone 1 foundation, milestone 2 ingestion and milestone
3 incidents. No paid services, no AWS. See `docs/` for design and milestone notes.

## Stack

| Layer | Choice |
|---|---|
| Backend | FastAPI + SQLAlchemy 2 + Pydantic v2 |
| Auth | JWT (access 15 min / refresh 7 d) + bcrypt + RBAC |
| DB | SQLite (dev) → PostgreSQL (week 8, Docker); Alembic migrations |
| CV | Fire/smoke YOLO11s, fall D-FINE nano, violence X3D-M, accident YOLO11x behind one plugin contract |
| Frontend | React 19 + TypeScript + Vite + MUI (design system in `docs/DESIGN.md`) |
| Alerts | WebSocket + Telegram + ntfy + SMTP (free tier) |
| Agent | LangGraph + Ollama (milestone 6) |

## Quickstart

```powershell
uv sync
Copy-Item .env.example .env
uv run python -c "import secrets; print('JWT_SECRET=' + secrets.token_urlsafe(48))"
uv run uvicorn app.main:app --reload --app-dir backend --port 8000
```

Open http://localhost:8000/docs.

Seeded users (password from `SEED_PASSWORD`):

| Email | Role |
|---|---|
| admin@demo.local | admin |
| operator@demo.local | operator |
| responder@demo.local | responder |

## Run the console

**Click the `starter.bat` file**

```powershell
# terminal 1 — API
uv run uvicorn app.main:app --reload --app-dir backend --port 8000

# terminal 2 — UI
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` and `/health` to port 8000, so
there is no CORS setup to remember.

### Simulated cameras (no hardware, no downloads)

```powershell
uv run python scripts/make_demo_clips.py     # 5 synthetic clips -> data/samples
uv run python scripts/register_samples.py    # registers CAM-SIM-* file cameras
```

The wall then streams those clips through the real ingestion pipeline. Replace any
`data/samples/<kind>/*.mp4` with recorded footage later; the registry entry keeps
working. See `docs/INGESTION.md` for states, backoff and the preview protocol.

### Detectors

```powershell
# one-time: download the four community checkpoints (~160 MB total)
uv run python scripts/download_detection_models.py --all
uv run python scripts/download_detection_models.py --check   # what is present + licences

# validate a module on a file or a folder
uv run python scripts/run_detector_inference.py --module fire_smoke --source data/samples/fire --save
uv run python scripts/run_detector_inference.py --module fall --source data/samples/fall
uv run python scripts/run_detector_inference.py --module violence --source clip.mp4 --fps 2
uv run python scripts/run_detector_inference.py --module accident --source clip.mp4 --save
```

All four implement `DetectorPlugin` and are lazily loaded, so a missing checkpoint
disables only its module:

| Module | Checkpoint | Licence | Notes |
|---|---|---|---|
| `fire_smoke` | Wildfire Edge Sentinel YOLO11s | AGPL-3.0 | `smoke`, `fire` |
| `fall` | Simuletic D-FINE nano | **CC-BY-NC-4.0** | `fallen_person` only; non-commercial |
| `violence` | X3D-M (RWF-2000) | MIT | 16-frame clip classifier, no localisation |
| `accident` | Enos YOLO11x | MIT | `accident` only; heavy on CPU |

None of these was trained on this platform's CCTV and none has been evaluated on
our cameras. Reported accuracy in each model card is provenance, not our result.
Raw inference and temporal confirmation (3 consecutive hits, 30 s cooldown) are
reported separately.

The plugins are wired to the live loop: enable a module on a camera and a verified
detection opens an incident with a JPEG snapshot. The loop honours each plugin's
`min_interval_seconds`, so a heavy model does not starve the others. Incidents are
served at `/api/v1/incidents` and shown in the dashboard dock and Alerts workspace,
where operators acknowledge, assign, escalate and resolve them. Details, measured
CPU latency and limits: `docs/DETECTION.md`.

> The synthetic sample clips are stylized geometry, not real fire/people/vehicles,
> so they do not reliably trigger these checkpoints. The loop correctly opens no
> incident on them. Real footage is required for a meaningful demo video; this is
> stated in `docs/DETECTION.md` rather than tuned away.

### Incidents

```
GET  /api/v1/incidents?active=true        list
GET  /api/v1/incidents/summary            counters
GET  /api/v1/incidents/{id}               detail + transition history
GET  /api/v1/incidents/{id}/snapshot      JPEG evidence
POST /api/v1/incidents/{id}/ack
POST /api/v1/incidents/{id}/assign        {"assignee": "operator@demo.local"} or {}
POST /api/v1/incidents/{id}/escalate      {"reason": "..."}
POST /api/v1/incidents/{id}/resolve       {"note": "...", "false_alarm": false}
```

Schema changes run through Alembic (`uv run alembic upgrade head`); startup does it
automatically. `MIGRATIONS_ENABLED=false` uses `create_all` for tests only.

## Tests

```powershell
uv run pytest
uv run ruff check backend

cd frontend
npm run typecheck
npm run build
```

## Repository layout

```
backend/app/     FastAPI application (api, core, db, schemas, services)
backend/tests/   unit + integration tests
frontend/        control-room console (React + TypeScript + Vite)
ml/              training + export scripts, weights (gitignored)
data/            runtime data, uploads, evidence (gitignored)
deploy/          Dockerfiles, compose, CI (milestone 8)
docs/            design, milestones and architecture notes
```

## Ethics and limits

Event-focused analysis only — **no face recognition**. Evidence clips are
retained for a configurable period and access is logged. Model performance is
reported only where measured; unmeasured metrics are marked "not evaluated".

## Licence notes

Ultralytics YOLO is AGPL-3.0; several action-recognition checkpoints are
CC BY-NC. Datasets used for evaluation are research-only. See `docs/`.

# To stop server 
> cd E:\projects\emergency_detector_cctv
```
docker compose down
```
