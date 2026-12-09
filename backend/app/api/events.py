"""WebSocket event stream for real-time incident alerts.

Clients connect to `/api/v1/ws/incidents` with a bearer token and receive
JSON event messages whenever a new incident is confirmed or an existing
incident is updated.

Authentication: bearer access token (same as REST API). Only users with
`incident:read` capability may connect.

Message format:
  { "type": "new_incident", "incident": { ... } }
  { "type": "update_incident", "incident_id": "...", "incident": { ... } }
  { "type": "ack_incident", "incident_id": "...", "by": "email" }
  { "type": "resolve_incident", "incident_id": "...", "false_alarm": bool }

The connection is kept alive; missed messages are not queued (best-effort
real-time only). Clients should re-read `/api/v1/incidents` on reconnect
for state recovery.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.rbac import has_capability
from app.core.security import TokenError, decode_token
from app.db.models import Incident, User
from app.db.session import SessionLocal

router = APIRouter(tags=["events"])

logger = logging.getLogger(__name__)

# Global set of connected WebSocket connections
_WS_CONNECTIONS: set[WebSocket] = set()

# Broadcast function and the app event loop it must run on. Incidents are
# created in the perception worker thread, so pushes have to be handed back to
# the server loop safely instead of calling asyncio.get_running_loop() there.
_broadcast_fn: Callable[[str], Awaitable[None]] | None = None
_loop: asyncio.AbstractEventLoop | None = None


def set_broadcast_function(fn: Callable[[str], Awaitable[None]]) -> None:
    """Set the async broadcast function (initialized during app startup)."""
    global _broadcast_fn
    _broadcast_fn = fn


def incident_event(
    incident_id: str,
    event_type: str,
    incident_data: dict[str, Any] | None = None,
) -> None:
    """Publish an incident event to all connected WebSocket clients.

    Called from the incident service after create/update/transition. Safe from
    any thread: if a loop is running here we schedule on it, otherwise the
    coroutine is handed to the server loop captured at startup.
    """
    fn = _broadcast_fn
    if fn is None:
        return
    message = json.dumps(
        {"type": event_type, "incident_id": incident_id, "incident": incident_data or {}},
        default=str,
    )
    coro = fn(message)

    try:
        running = asyncio.get_running_loop()
    except RuntimeError:
        running = None

    if running is not None:
        running.create_task(coro)
        return

    loop = _loop
    if loop is not None and loop.is_running():
        asyncio.run_coroutine_threadsafe(coro, loop)
    else:  # nothing can deliver it - close to avoid "never awaited"
        coro.close()


# ---------------------------------------------------------------------------
# WebSocket endpoint
# ---------------------------------------------------------------------------


async def _broadcast_to_all(message: str) -> None:
    """Send a JSON message to every connected WS client; drop dead connections."""
    dead: list[WebSocket] = []
    for ws in _WS_CONNECTIONS:
        try:
            await ws.send_text(message)
        except Exception:  # noqa: BLE001 - network errors are non-fatal
            dead.append(ws)
    for ws in dead:
        _WS_CONNECTIONS.discard(ws)


@router.websocket("/ws/incidents")
async def incident_ws(websocket: WebSocket) -> None:
    """WebSocket endpoint for real-time incident alerts.

    Authenticates with a bearer access token sent as the first JSON message:
    {"token": "<access-token>"}.

    After authentication the client receives any currently-active incidents
    as "catch-up", then lives on new broadcasts.
    """
    await websocket.accept()

    # --- Authentication ---
    try:
        handshake = await asyncio.wait_for(websocket.receive_json(), timeout=5.0)
    except (TimeoutError, WebSocketDisconnect):
        await websocket.close(code=4401)
        return

    token = handshake.get("token") if isinstance(handshake, dict) else None
    db = SessionLocal()
    try:
        if not isinstance(token, str):
            raise TokenError("missing token")
        payload = decode_token(token, expected_type="access")
        user = db.get(User, payload["sub"])
    except (TokenError, KeyError):
        await websocket.close(code=4401)
        db.close()
        return

    if user is None or not user.is_active:
        await websocket.close(code=4401)
        db.close()
        return

    if not has_capability(user.role, "incident:read"):
        await websocket.close(code=4401)
        db.close()
        return

    # Add to global connection set
    _WS_CONNECTIONS.add(websocket)

    # --- Send catch-up: recent unresolved incidents so a fresh client is not blank ---
    try:
        recent = db.scalars(
            select(Incident)
            .where(Incident.status != "resolved")
            .order_by(Incident.last_seen_at.desc())
            .limit(10)
        ).all()
        for inc in recent:
            msg = json.dumps(
                {
                    "type": "new_incident",
                    "incident_id": inc.id,
                    "incident": {
                        "incident_id": inc.id,
                        "camera_id": inc.camera_id,
                        "camera_name": inc.camera_name,
                        "event_type": inc.event_type,
                        "severity": inc.severity,
                        "status": inc.status,
                        "confidence": round(inc.confidence, 4),
                        "detection_count": inc.detection_count,
                        "first_seen_at": inc.first_seen_at.isoformat()
                        if inc.first_seen_at
                        else None,
                        "last_seen_at": inc.last_seen_at.isoformat()
                        if inc.last_seen_at
                        else None,
                        "box": inc.box,
                    },
                },
                default=str,
            )
            await websocket.send_text(msg)
    except Exception:  # noqa: BLE001 - catch-up is best effort
        logger.exception("incident WebSocket catch-up failed")

    # --- Keep connection alive, waiting for broadcasts ---
    try:
        while True:
            # Poll at a low rate; real pushes come via _broadcast_fn.
            await asyncio.sleep(3600)  # effectively run forever
    except (asyncio.CancelledError, WebSocketDisconnect):
        pass
    finally:
        _WS_CONNECTIONS.discard(websocket)
        db.close()


# ---------------------------------------------------------------------------
# Startup: register a per-incident broadcast hook
# ---------------------------------------------------------------------------


def init_incident_ws_bridge(app) -> None:
    """Wire incident events to WebSocket broadcast during FastAPI startup.

    This is called from `app.main:app.lifespan` (or equivalent), where an event
    loop is already running; capture it so worker threads can hand pushes back.
    """
    global _loop
    _loop = asyncio.get_running_loop()

    async def _publish_incident(message: str) -> None:
        """Send a JSON incident event to all connected WS clients."""
        await _broadcast_to_all(message)

    # Set the module-level broadcast function so `incident_event()` can use it.
    set_broadcast_function(_publish_incident)

    # No-op persistence for WS connections across restarts (in-memory only).
