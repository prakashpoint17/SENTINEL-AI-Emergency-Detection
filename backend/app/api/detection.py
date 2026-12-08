"""Detection health: what the perception loop and its plugins are doing.

Reading this is an admin action: it exposes model paths, versions, thresholds and
per-camera counters. The public `/health` endpoint only carries aggregate counts.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import require_capability
from app.db.models import User
from app.pipeline.perception import get_perception

router = APIRouter(prefix="/detection", tags=["detection"])


@router.get("/health")
def detection_health(_user: User = Depends(require_capability("admin:read"))) -> dict:
    return get_perception().health()
