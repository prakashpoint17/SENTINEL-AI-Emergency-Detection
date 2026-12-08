---
name: devops-deployment
description: Local run, containerisation, CI and free-tier deployment. Use when writing Dockerfiles, compose files, GitHub Actions, environment config or demo exposure.
---

# devops-deployment

## Free-tier constraint
- No AWS, no paid services. Infra runs natively or in Docker on the developer machine.
- Demo exposure: Cloudflare Tunnel (`cloudflared tunnel --url http://localhost:5173`), free, no card.
- Optional always-free host: Oracle Cloud ARM VM. GPU work happens on Colab/Kaggle free tiers.

## Local dev (default)
```powershell
uv sync
uv run uvicorn app.main:app --reload --app-dir backend --port 8000
npm.cmd run dev --prefix frontend
```
- SQLite + native workers. No Docker required for milestones 1-7.

## Containers (week 8+)
- `Dockerfile.api` and `Dockerfile.worker` multi-stage, non-root user, pinned base image, `.dockerignore`.
- `docker-compose.yml` for api, worker, postgres, redis, minio, mediamtx.
- Healthchecks on every service; `depends_on: condition: service_healthy`.
- Volumes for `data/` and model weights; never bake evidence into the image.
- One-off infra-only mode: `docker compose up postgres redis minio` while the app runs natively.

## Configuration
- Everything through env vars, documented in `.env.example`; no secrets in images or git.
- Fail fast on missing required config at startup with a clear message.
- Separate profiles: `dev`, `demo`, `prod` (SQLite vs Postgres, local FS vs MinIO).

## CI (GitHub Actions, free for public repos)
- Jobs: `lint` (ruff), `test` (pytest), `api-smoke` (compose config + image build), `docs` (link check).
- Cache uv and npm dependencies; never cache `.venv` across majors.
- Required checks on `main`; weekly tags `v0.x.0` mapped to milestones.

## Reliability
- `restart: unless-stopped`, log rotation, readiness vs liveness split.
- Fail-safe: if the alerting service is down, the incident still persists and the dashboard shows it.
- Backup: nightly `sqlite3 .backup` or `pg_dump` to a local folder, documented and restore-tested.

## Documentation
- README: overview, architecture diagram, quickstart, env vars, dataset provenance, evaluation table, limitations.
- Every deviation (no GPU, no SMS, no AWS) stated explicitly with its free substitute.
