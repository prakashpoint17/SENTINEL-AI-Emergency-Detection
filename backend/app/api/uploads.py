"""Video upload for analysis.

The browser cannot hand the worker a filesystem path, so an uploaded clip is
written under `DATA_DIR/uploads` first and the returned relative path is stored
as the camera `stream_url`. The existing `upload` source adapter then reads it
like any other file source, which keeps ingestion, detection and evidence
handling identical to live cameras.
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, require_capability
from app.api.errors import api_error
from app.core.audit import record_audit
from app.core.config import BASE_DIR, get_settings
from app.db.models import User

router = APIRouter(prefix="/uploads", tags=["uploads"])

VIDEO_SUFFIXES = frozenset({".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v", ".mpg", ".mpeg"})
MAX_UPLOAD_BYTES = 512 * 1024 * 1024  # 512 MiB, comfortably above demo clips
_CHUNK = 1024 * 1024


def _safe_name(filename: str) -> str:
    stem = Path(filename or "clip").stem
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-._") or "clip"
    suffix = Path(filename or "").suffix.lower()
    return f"{stem[:60]}-{uuid.uuid4().hex[:8]}{suffix}"


@router.post("/video", status_code=status.HTTP_201_CREATED)
async def upload_video(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("camera:write")),
) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in VIDEO_SUFFIXES:
        raise api_error(
            415,
            "upload.unsupported_type",
            f"Unsupported video type '{suffix or 'unknown'}'. "
            f"Allowed: {', '.join(sorted(VIDEO_SUFFIXES))}",
        )

    settings = get_settings()
    uploads_dir = settings.data_dir / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    target = uploads_dir / _safe_name(file.filename or "clip")
    written = 0

    try:
        with target.open("wb") as sink:
            while chunk := await file.read(_CHUNK):
                written += len(chunk)
                if written > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail={
                            "code": "upload.too_large",
                            "message": f"Video exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MiB",
                        },
                    )
                sink.write(chunk)
    except HTTPException:
        target.unlink(missing_ok=True)
        raise
    except OSError as exc:
        target.unlink(missing_ok=True)
        raise api_error(500, "upload.failed", f"Could not store the upload: {exc}") from exc
    finally:
        await file.close()

    if written == 0:
        target.unlink(missing_ok=True)
        raise api_error(422, "upload.empty", "The uploaded file is empty")

    try:
        relative = target.resolve().relative_to(BASE_DIR.resolve()).as_posix()
    except ValueError:
        relative = target.as_posix()

    record_audit(
        db,
        action="upload.video",
        actor=user,
        entity="upload",
        entity_id=target.name,
        meta={"filename": file.filename, "bytes": written, "path": relative},
        ip=client_ip(request),
    )
    db.commit()

    return {
        "filename": file.filename,
        "stored_name": target.name,
        "path": relative,
        "size_bytes": written,
        "media_type": file.content_type or "application/octet-stream",
    }
