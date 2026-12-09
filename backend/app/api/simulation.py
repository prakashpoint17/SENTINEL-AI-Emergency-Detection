"""CCTV Simulation Lab API.

A simulated camera is created by publishing a local video file to MediaMTX with
FFmpeg, then registering the generated RTSP URL as a normal camera.  The AI
pipeline is untouched: ingestion, detection, verification, evidence and alerts
all run through the existing code path.

There is no `event_type` anywhere in this module.  A stream is just a stream;
whichever detector matches what happens in the video raises the incident.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, require_capability
from app.api.errors import api_error
from app.core.audit import record_audit
from app.core.crypto import encrypt_secret
from app.db.models import Camera, User
from app.pipeline.perception import get_perception
from app.schemas.simulation import (
    SimulationCreate,
    SimulationHealth,
    SimulationList,
    SimulationOut,
    VideoList,
)
from app.simulation.manager import get_simulation_manager

router = APIRouter(prefix="/simulation", tags=["simulation"])


def _to_out(simulation) -> SimulationOut:
    return SimulationOut(**simulation.public())


def _sync_camera_enabled(db: Session, camera_id: str | None, enabled: bool) -> None:
    if not camera_id:
        return
    camera = db.get(Camera, camera_id)
    if camera is not None and camera.origin == "simulated" and camera.is_enabled != enabled:
        camera.is_enabled = enabled
        db.commit()


@router.get("/health", response_model=SimulationHealth)
def simulation_health(
    _user: User = Depends(require_capability("camera:read")),
) -> SimulationHealth:
    return SimulationHealth(**get_simulation_manager().health())


@router.get("/videos", response_model=VideoList)
def list_videos(
    _user: User = Depends(require_capability("camera:read")),
) -> VideoList:
    videos = get_simulation_manager().list_videos()
    return VideoList(videos=videos, total=len(videos))


@router.get("", response_model=SimulationList)
def list_simulations(
    _user: User = Depends(require_capability("camera:read")),
) -> SimulationList:
    manager = get_simulation_manager()
    manager.refresh()
    rows = [_to_out(simulation) for simulation in manager.list()]
    return SimulationList(simulations=rows, total=len(rows))


@router.get("/{key}", response_model=SimulationOut)
def get_simulation(
    key: str,
    _user: User = Depends(require_capability("camera:read")),
) -> SimulationOut:
    manager = get_simulation_manager()
    manager.refresh()
    simulation = manager.get(key)
    if simulation is None:
        raise api_error(404, "simulation.not_found", "Simulation not found")
    return _to_out(simulation)


@router.post("", response_model=SimulationOut, status_code=status.HTTP_201_CREATED)
def create_simulation(
    payload: SimulationCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("camera:write")),
) -> SimulationOut:
    manager = get_simulation_manager()

    try:
        simulation = manager.create(
            name=payload.name,
            video_path=payload.video_path,
            location=payload.location,
            floor=payload.floor,
            zone=payload.zone,
            fps=payload.fps,
            loop=payload.loop,
        )
    except ValueError as exc:
        raise api_error(422, "simulation.invalid_source", str(exc)) from exc
    except RuntimeError as exc:
        raise api_error(400, "simulation.start_failed", str(exc)) from exc

    if payload.register_camera:
        # Universal detection: a simulated stream is a stream. Unless the caller
        # explicitly selected modules, every registered detector evaluates it —
        # the operator is never asked "what emergency is in this video?".
        modules = dict(payload.modules)
        if not any(modules.values()):
            modules = {key: True for key in get_perception().module_keys()}

        # Simulation state (the publisher processes) resets when the API restarts,
        # but the registered camera survives. Reuse it by name so restarting the
        # same stream re-points the camera instead of failing on the unique name.
        camera = db.scalar(
            select(Camera).where(
                Camera.name == payload.name, Camera.origin == "simulated"
            )
        )
        created = camera is None
        if camera is None:
            camera = Camera(
                name=payload.name,
                location=payload.location,
                floor=payload.floor,
                zone=payload.zone,
                source_type="rtsp",
                origin="simulated",
                stream_url_enc=encrypt_secret(simulation.rtsp_url),
                loop=True,
                fps_target=payload.fps,
                modules=modules,
                sensitivity=payload.sensitivity,
                is_enabled=True,
            )
            db.add(camera)
        else:
            camera.location = payload.location
            camera.floor = payload.floor
            camera.zone = payload.zone
            camera.source_type = "rtsp"
            camera.stream_url_enc = encrypt_secret(simulation.rtsp_url)
            camera.loop = True
            camera.fps_target = payload.fps
            camera.modules = modules
            if payload.sensitivity:
                camera.sensitivity = payload.sensitivity
            camera.is_enabled = True

        record_audit(
            db,
            action="camera.created" if created else "camera.updated",
            actor=user,
            entity="camera",
            entity_id=camera.id,
            meta={
                "name": camera.name,
                "source_type": "rtsp",
                "origin": "simulated",
                "simulation_key": simulation.key,
            },
            ip=client_ip(request),
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            # Do not leave a publisher running for a camera we could not register.
            manager.delete(simulation.key)
            raise api_error(
                409, "camera.exists", "A camera with this name already exists"
            ) from exc
        db.refresh(camera)
        simulation.camera_id = camera.id

    manager.refresh()
    return _to_out(simulation)


@router.post("/{key}/start", response_model=SimulationOut)
def start_simulation(
    key: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("camera:write")),
) -> SimulationOut:
    manager = get_simulation_manager()
    try:
        simulation = manager.start(key)
    except KeyError as exc:
        raise api_error(404, "simulation.not_found", "Simulation not found") from exc
    except (ValueError, RuntimeError) as exc:
        raise api_error(400, "simulation.start_failed", str(exc)) from exc
    _sync_camera_enabled(db, simulation.camera_id, True)
    return _to_out(simulation)


@router.post("/{key}/stop", response_model=SimulationOut)
def stop_simulation(
    key: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("camera:write")),
) -> SimulationOut:
    manager = get_simulation_manager()
    try:
        simulation = manager.stop(key)
    except KeyError as exc:
        raise api_error(404, "simulation.not_found", "Simulation not found") from exc
    _sync_camera_enabled(db, simulation.camera_id, False)
    return _to_out(simulation)


@router.post("/{key}/restart", response_model=SimulationOut)
def restart_simulation(
    key: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("camera:write")),
) -> SimulationOut:
    manager = get_simulation_manager()
    try:
        simulation = manager.restart(key)
    except KeyError as exc:
        raise api_error(404, "simulation.not_found", "Simulation not found") from exc
    except (ValueError, RuntimeError) as exc:
        raise api_error(400, "simulation.start_failed", str(exc)) from exc
    _sync_camera_enabled(db, simulation.camera_id, True)
    return _to_out(simulation)


@router.delete("/{key}", status_code=status.HTTP_204_NO_CONTENT)
def delete_simulation(
    key: str,
    request: Request,
    delete_camera: bool = Query(default=True),
    db: Session = Depends(get_db),
    user: User = Depends(require_capability("camera:write")),
) -> None:
    manager = get_simulation_manager()
    simulation = manager.get(key)
    if simulation is None:
        raise api_error(404, "simulation.not_found", "Simulation not found")

    camera_id = simulation.camera_id
    manager.delete(key)

    if delete_camera and camera_id:
        camera = db.get(Camera, camera_id)
        if camera is not None and camera.origin == "simulated":
            record_audit(
                db,
                action="camera.deleted",
                actor=user,
                entity="camera",
                entity_id=camera.id,
                meta={"name": camera.name, "origin": "simulated", "simulation_key": key},
                ip=client_ip(request),
            )
            db.delete(camera)
            db.commit()
