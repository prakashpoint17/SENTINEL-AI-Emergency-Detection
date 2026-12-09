"""Camera registry: CRUD, per-camera module config, encrypted credentials."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import ValidationError
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, require_capability
from app.api.errors import api_error
from app.core.audit import record_audit
from app.core.crypto import decrypt_secret, encrypt_secret, mask_stream_url
from app.db.models import Camera, User
from app.schemas.camera import CameraCreate, CameraOut, CameraUpdate

router = APIRouter(prefix="/cameras", tags=["cameras"])

MUTABLE_FIELDS = (
    "name",
    "location",
    "floor",
    "zone",
    "source_type",
    "origin",
    "loop",
    "fps_target",
    "contact_name",
    "contact_phone",
    "modules",
    "sensitivity",
    "is_enabled",
)


def _serialize(camera: Camera) -> CameraOut:
    return CameraOut(
        id=camera.id,
        name=camera.name,
        location=camera.location,
        floor=camera.floor,
        zone=camera.zone,
        source_type=camera.source_type,
        origin=camera.origin,
        stream_url=mask_stream_url(decrypt_secret(camera.stream_url_enc)),
        has_credentials=bool(camera.stream_url_enc),
        loop=camera.loop,
        fps_target=camera.fps_target,
        contact_name=camera.contact_name,
        contact_phone=camera.contact_phone,
        modules=camera.modules or {},
        sensitivity=camera.sensitivity or {},
        is_enabled=camera.is_enabled,
        last_seen_at=camera.last_seen_at,
        created_at=camera.created_at,
        updated_at=camera.updated_at,
    )


def _get_or_404(db: Session, camera_id: str) -> Camera:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise api_error(404, "camera.not_found", "Camera not found")
    return camera


@router.get("", response_model=list[CameraOut])
def list_cameras(
    q: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("camera:read")),
) -> list[CameraOut]:
    stmt = select(Camera).order_by(Camera.created_at)
    if q:
        needle = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Camera.name.ilike(needle),
                Camera.location.ilike(needle),
                Camera.zone.ilike(needle),
            )
        )
    rows = db.scalars(stmt.limit(limit).offset(offset)).all()
    return [_serialize(camera) for camera in rows]


@router.post("", response_model=CameraOut, status_code=status.HTTP_201_CREATED)
def create_camera(
    payload: CameraCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("camera:write")),
) -> CameraOut:
    camera = Camera(
        name=payload.name,
        location=payload.location,
        floor=payload.floor,
        zone=payload.zone,
        source_type=payload.source_type,
        origin=payload.origin,
        stream_url_enc=encrypt_secret(payload.stream_url),
        loop=payload.loop,
        fps_target=payload.fps_target,
        contact_name=payload.contact_name,
        contact_phone=payload.contact_phone,
        modules=payload.modules,
        sensitivity=payload.sensitivity,
        is_enabled=payload.is_enabled,
    )
    db.add(camera)
    record_audit(
        db,
        action="camera.created",
        actor=user,
        entity="camera",
        entity_id=camera.id,
        meta={"name": camera.name, "source_type": camera.source_type},
        ip=client_ip(request),
    )
    # The unique constraint on Camera.name is the authority. Checking first and
    # inserting afterwards would leave a race window; map the integrity error.
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise api_error(409, "camera.exists", "A camera with this name already exists") from exc
    db.refresh(camera)
    return _serialize(camera)


@router.get("/{camera_id}", response_model=CameraOut)
def get_camera(
    camera_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("camera:read")),
) -> CameraOut:
    return _serialize(_get_or_404(db, camera_id))


@router.patch("/{camera_id}", response_model=CameraOut)
def update_camera(
    camera_id: str,
    payload: CameraUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("camera:write")),
) -> CameraOut:
    camera = _get_or_404(db, camera_id)
    changes = payload.model_dump(exclude_unset=True)

    current = {
        "name": camera.name,
        "location": camera.location,
        "floor": camera.floor,
        "zone": camera.zone,
        "source_type": camera.source_type,
        "origin": camera.origin,
        "stream_url": decrypt_secret(camera.stream_url_enc),
        "loop": camera.loop,
        "fps_target": camera.fps_target,
        "contact_name": camera.contact_name,
        "contact_phone": camera.contact_phone,
        "modules": camera.modules or {},
        "sensitivity": camera.sensitivity or {},
        "is_enabled": camera.is_enabled,
    }

    try:
        merged = CameraCreate(**{**current, **changes})
    except ValidationError as exc:
        raise api_error(422, "camera.invalid", str(exc)) from exc

    for field in MUTABLE_FIELDS:
        setattr(camera, field, getattr(merged, field))
    camera.stream_url_enc = encrypt_secret(merged.stream_url)

    record_audit(
        db,
        action="camera.updated",
        actor=user,
        entity="camera",
        entity_id=camera.id,
        meta={"fields": sorted(changes)},
        ip=client_ip(request),
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise api_error(409, "camera.exists", "A camera with this name already exists") from exc
    db.refresh(camera)
    return _serialize(camera)


@router.delete("/{camera_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_camera(
    camera_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("camera:delete")),
):
    camera = _get_or_404(db, camera_id)
    record_audit(
        db,
        action="camera.deleted",
        actor=user,
        entity="camera",
        entity_id=camera.id,
        meta={"name": camera.name},
        ip=client_ip(request),
    )
    db.delete(camera)
    db.commit()
