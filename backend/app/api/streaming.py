"""Per-camera streaming: status, JPEG snapshot and WebSocket preview.

The preview socket authenticates with the first message instead of a query
string, so access tokens never land in request logs or browser history.
"""

from __future__ import annotations

import asyncio
import contextlib
import time

import cv2
from fastapi import APIRouter, Depends, Response, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_capability
from app.api.errors import api_error
from app.core.config import get_settings
from app.core.rbac import has_capability
from app.core.security import TokenError, decode_token
from app.db.models import Camera, User
from app.db.session import SessionLocal
from app.ingest.supervisor import get_supervisor

router = APIRouter(prefix="/cameras", tags=["streaming"])

JPEG_QUALITY = 72
AUTH_TIMEOUT_SECONDS = 5.0


def _camera_or_404(db: Session, camera_id: str) -> Camera:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise api_error(404, "camera.not_found", "Camera not found")
    return camera


@router.get("/{camera_id}/status")
def camera_status(
    camera_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("camera:read")),
) -> dict:
    camera = _camera_or_404(db, camera_id)
    supervisor = get_supervisor()
    status = supervisor.status(camera_id)
    if not camera.is_enabled:
        status["state"] = "disabled"
    status["last_seen_at"] = camera.last_seen_at.isoformat() if camera.last_seen_at else None
    return status


@router.get("/{camera_id}/frame")
def camera_frame(
    camera_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("camera:read")),
) -> Response:
    """Latest decoded frame as JPEG. Used as the no-WebSocket fallback."""
    _camera_or_404(db, camera_id)
    ring = get_supervisor().ring(camera_id)
    frame = ring.latest() if ring is not None else None
    if frame is None:
        raise api_error(503, "camera.no_frame", "No frame is available for this camera yet")
    ok, buffer = cv2.imencode(".jpg", frame.image, [cv2.IMWRITE_JPEG_QUALITY, 75])
    if not ok:
        raise api_error(500, "camera.encode_failed", "Could not encode the frame")
    return Response(
        content=buffer.tobytes(),
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


def _authorize(token: str) -> bool:
    try:
        payload = decode_token(token, expected_type="access")
    except TokenError:
        return False
    with SessionLocal() as db:
        user = db.get(User, payload["sub"])
        if user is None or not user.is_active:
            return False
        return has_capability(user.role, "camera:read")


async def _close_quietly(websocket: WebSocket, code: int = 4401) -> None:
    """Close a socket that may already be gone; page navigation aborts are normal."""
    with contextlib.suppress(WebSocketDisconnect, RuntimeError):
        await websocket.close(code=code)


@router.websocket("/{camera_id}/preview")
async def camera_preview(websocket: WebSocket, camera_id: str) -> None:
    await websocket.accept()
    try:
        handshake = await asyncio.wait_for(websocket.receive_json(), timeout=AUTH_TIMEOUT_SECONDS)
    except TimeoutError:
        await _close_quietly(websocket)
        return
    except WebSocketDisconnect:
        # The tab was closed or navigated away before authenticating.
        return

    token = handshake.get("token") if isinstance(handshake, dict) else None
    if not isinstance(token, str) or not _authorize(token):
        await _close_quietly(websocket)
        return

    supervisor = get_supervisor()
    if supervisor.ring(camera_id) is None and supervisor.status(camera_id)["state"] == "idle":
        # The worker may start a second later; keep the socket open and report it.
        await websocket.send_json({"type": "status", "camera_id": camera_id, "state": "idle"})

    period = 1.0 / max(1, get_settings().preview_fps)
    last_index = -1
    last_state: str | None = None
    last_status_at = 0.0

    try:
        while True:
            status = supervisor.status(camera_id)
            ring = supervisor.ring(camera_id)
            frame = ring.latest() if ring is not None else None

            if frame is not None and frame.index != last_index:
                ok, buffer = cv2.imencode(
                    ".jpg", frame.image, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
                )
                if ok:
                    await websocket.send_bytes(buffer.tobytes())
                    last_index = frame.index

            now = time.monotonic()
            if status["state"] != last_state or now - last_status_at > 2.0:
                await websocket.send_json({"type": "status", **status})
                last_state = status["state"]
                last_status_at = now

            await asyncio.sleep(period)
    except (WebSocketDisconnect, RuntimeError):
        return
