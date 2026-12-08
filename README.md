# AI-Based Emergency Situation Detection from CCTV

Free-tier implementation of a real-time CCTV emergency detection platform.

**Status:** Milestone 3 - live fire/smoke perception, incidents and operator
workflow, on top of the milestone 1 foundation and milestone 2 ingestion. No paid
services, no AWS. See `docs/` for design and milestone notes.

## Stack

| Layer | Choice |
|---|---|
| Backend | FastAPI + SQLAlchemy 2 + Pydantic v2 |
| Auth | JWT (access 15 min / refresh 7 d) + bcrypt + RBAC |
| DB | SQLite (dev) → PostgreSQL (week 8, Docker); Alembic migrations |
| CV | YOLO11s fire/smoke plugin + shared perception loop (fall/violence next) |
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

### Fire / smoke plugin

```powershell
uv run python scripts/run_fire_inference.py --download      # ~20 MB checkpoint
uv run python scripts/run_fire_inference.py --source data/samples/fire --save
```

Uses the community YOLO11s checkpoint *Wildfire Edge Sentinel* (`smoke`, `fire`),
**AGPL-3.0**, trained on D-Fire and lookout-tower footage - not on this
platform's CCTV. Raw inference and temporal confirmation (3 consecutive hits,
30 s cooldown) are reported separately.

The plugin is wired to the live loop: enable `fire_smoke` on a camera and a
verified detection opens an incident with a JPEG snapshot. Incidents are served at
`/api/v1/incidents` and shown in the dashboard dock and the Alerts workspace, where
operators acknowledge, assign, escalate and resolve them. Details and limits:
`docs/DETECTION.md`.

> The synthetic fire clip is stylized geometry, not real fire texture, so it does
> not reliably trigger the checkpoint at the 2 fps sampling rate. The loop
> correctly opens no incident on it. Real fire footage is required for the demo
> video; this is stated in `docs/DETECTION.md` rather than tuned away.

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
