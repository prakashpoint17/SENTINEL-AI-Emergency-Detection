"""Schemas for the CCTV simulation lab.

A simulation is *not* an emergency type.  The user picks a video *source*; every
enabled detector then evaluates the resulting stream exactly like a physical
camera.  There is deliberately no `event_type` field here.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class VideoOut(BaseModel):
    name: str
    path: str
    folder: str
    size_bytes: int


class SimulationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    video_path: str = Field(min_length=1, max_length=1024)
    location: str = Field(default="", max_length=160)
    floor: str = Field(default="", max_length=40)
    zone: str = Field(default="", max_length=80)
    fps: int = Field(default=10, ge=1, le=30)
    loop: bool = True
    # Register the RTSP URL as a camera in the same call.
    register_camera: bool = True
    modules: dict[str, bool] = Field(default_factory=dict)
    sensitivity: dict[str, float] = Field(default_factory=dict)


class SimulationOut(BaseModel):
    key: str
    name: str
    video_path: str
    rtsp_url: str
    location: str
    floor: str
    zone: str
    fps: int
    loop: bool
    status: str
    error: str | None = None
    camera_id: str | None = None
    created_at: str
    started_at: str | None = None
    pid: int | None = None


class SimulationList(BaseModel):
    simulations: list[SimulationOut]
    total: int


class VideoList(BaseModel):
    videos: list[VideoOut]
    total: int


class SimulationHealth(BaseModel):
    enabled: bool
    ffmpeg: str | None = None
    ffprobe: str | None = None
    mediamtx_host: str
    mediamtx_rtsp_port: int
    mediamtx_reachable: bool
    active_streams: int
    max_streams: int
