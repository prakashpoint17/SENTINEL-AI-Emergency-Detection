---
name: fastapi-backend
description: API conventions for the emergency detection backend. Use when adding routers, dependencies, auth, validation, error handling or WebSocket endpoints.
---

# fastapi-backend

## Layout
- `backend/app/main.py` builds the app; routers live in `backend/app/api/` and are mounted under `/api/v1`.
- Business logic goes in `backend/app/services/`, not in route functions.
- Pydantic schemas in `backend/app/schemas/`, one module per domain.

## Auth and RBAC
- JWT access token 15 min, refresh token 7 days. Include `sub`, `role`, `typ`, `jti`, `iat`, `exp`.
- `get_current_user` dependency validates signature, expiry and `is_active`.
- `require_roles(...)` dependency raises 403 with a stable error code.
- Roles: `admin`, `operator`, `responder`, `viewer`. Deny by default; whitelist per route.
- Store password hashes with bcrypt; never log tokens, passwords or raw RTSP URLs.

## Request/response rules
- All errors use `{"detail": {"code": "...", "message": "..."}}` so the frontend can branch on `code`.
- Pagination via `limit`/`offset` with sane caps (max 200). Filtering via query params.
- Timestamps are timezone-aware UTC; serialize as ISO 8601 with `Z`.
- Never return secrets. Camera URLs are returned masked (`rtsp://user:***@host/...`).

## Database access
- Sync SQLAlchemy 2.0 `Session` per request via `get_db`; long jobs use their own session.
- Commit at the service boundary, roll back on exception.
- Use explicit transactions for incident state transitions.

## WebSockets
- Authenticate the handshake (token query param or first message), reject unauthenticated with 4401.
- Maintain a connection manager; filter broadcasts by role and authorised location.
- Send periodic ping; drop connections that miss two pongs.

## Operational
- `/health` returns status, version and DB connectivity; never 500 on a degraded dependency.
- Log with structured fields (`camera_id`, `incident_id`, `request_id`), never PII.
- Startup must be idempotent: create dirs, init DB, seed only if empty.

## Testing
- Use `TestClient` with dependency overrides and a temp SQLite file.
- Every endpoint gets at least one happy path and one authorization-failure test.
