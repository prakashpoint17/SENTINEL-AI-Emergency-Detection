---
name: database-design
description: Schema, migration and query conventions for the incident platform. Use when adding models, indexes, migrations, retention jobs or analytics rollups.
---

# database-design

## Engine strategy
- Dev: SQLite (`sqlite:///./data/app.db`) with WAL enabled.
- Prod: PostgreSQL; TimescaleDB hypertables only for `detection_events` and `metrics_rollup`.
- Same SQLAlchemy models for both; avoid SQLite-only types. Use `JSON` (mapped to `JSONB` on Postgres).

## Core tables
`users`, `cameras`, `camera_health`, `camera_config`, `detection_events`, `candidates`,
`incidents`, `incident_transitions`, `evidence`, `notifications`, `audit_log`,
`plugin_registry`, `model_versions`, `feedback`, `metrics_rollup`.

## Rules
- UUID string primary keys for externally exposed entities; integer only for pure join/log tables.
- All timestamps `TIMESTAMP WITH TIME ZONE`, default UTC, never local time.
- Detection rows are append-only. Incidents are the mutable aggregate.
- Many frame detections may map to one incident via `incident_id` FK; never duplicate incidents by frame.
- Soft delete only where audit requires it (`is_active`), otherwise hard delete with FK cascade.
- Every state change writes `incident_transitions` with actor, from, to, reason, timestamp.

## Indexing
- `incidents(state, severity, opened_at)` for dashboard filters.
- `(camera_id, kind, opened_at)` for dedup lookups.
- `detection_events(camera_id, ts)` and a retention index on `ts`.
- Unique `(camera_id, dedup_key)` for active incidents where applicable.

## Integrity
- Enforce dedup with a unique partial index on active incidents, not only in application code.
- Use CHECK constraints for enums where the DB supports it; validate in Pydantic too.
- Never store raw RTSP credentials: encrypt with Fernet before insert.

## Migrations
- Alembic for every schema change; no `create_all` outside tests.
- Migrations must be reversible and safe on a populated table (add nullable, backfill, then constrain).
- Never edit an applied migration; add a new one.

## Retention and analytics
- `metrics_rollup` pre-aggregates per camera/hour; dashboards read rollups, not raw events.
- Retention job: clips per policy, `detection_events` after N days, audit logs kept longer.
- Deleting evidence must leave the incident row intact with `evidence_removed_at`.
