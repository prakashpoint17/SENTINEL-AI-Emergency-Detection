# AI-Based Emergency Situation Detection from CCTV

Free-tier implementation of a real-time CCTV emergency detection platform.

**Status:** Milestone 1 — foundation (auth, RBAC, camera registry, audit).
No paid services, no AWS. See `docs/` for architecture notes as they land.

## Stack

| Layer | Choice |
|---|---|
| Backend | FastAPI + SQLAlchemy 2 + Pydantic v2 |
| Auth | JWT (access 15 min / refresh 7 d) + bcrypt + RBAC |
| DB | SQLite (dev) → PostgreSQL (week 8, Docker) |
| CV | YOLOv8n / YOLOv8n-pose + ByteTrack + ONNX INT8 (milestone 2) |
| Frontend | React + TypeScript + Vite (milestone 1b) |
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

## Tests

```powershell
uv run pytest
uv run ruff check backend
```

## Repository layout

```
backend/app/     FastAPI application (api, core, db, schemas, services)
backend/tests/   unit + integration tests
frontend/        control-room dashboard (milestone 1b)
ml/              training + export scripts, weights (gitignored)
data/            runtime data, uploads, evidence (gitignored)
deploy/          Dockerfiles, compose, CI (milestone 7)
```

## Ethics and limits

Event-focused analysis only — **no face recognition**. Evidence clips are
retained for a configurable period and access is logged. Model performance is
reported only where measured; unmeasured metrics are marked "not evaluated".

## Licence notes

Ultralytics YOLO is AGPL-3.0; several action-recognition checkpoints are
CC BY-NC. Datasets used for evaluation are research-only. See `docs/`.
