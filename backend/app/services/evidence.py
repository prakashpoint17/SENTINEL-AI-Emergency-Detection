"""Evidence snapshots on local disk.

Free-tier substitute for S3: the storage interface is one function, so swapping
in MinIO/S3 later touches this file only. Paths stored in the database are
relative to `EVIDENCE_DIR`; reads are always re-resolved and checked against that
root, so a tampered row cannot escape the directory.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import cv2

from app.core.config import get_settings
from app.ingest.frame import Image


def write_snapshot(
    image: Image,
    incident_id: str,
    *,
    when: datetime | None = None,
    quality: int | None = None,
) -> str:
    settings = get_settings()
    day = (when or datetime.now(UTC)).strftime("%Y-%m-%d")
    relative = Path("incidents") / day / f"{incident_id}.jpg"
    target = settings.evidence_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)

    ok, buffer = cv2.imencode(
        ".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality or settings.snapshot_quality]
    )
    if not ok:
        raise RuntimeError("could not encode incident snapshot")
    target.write_bytes(buffer.tobytes())
    return relative.as_posix()


def snapshot_file(relative: str | None) -> Path | None:
    """Resolve a stored snapshot path, refusing anything outside the evidence root."""
    if not relative:
        return None
    root = get_settings().evidence_dir.resolve()
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        return None
    return candidate
