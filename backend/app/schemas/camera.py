"""Camera registry schemas.

`stream_url` is accepted in plaintext on write and is always returned masked.
The stored value is Fernet-encrypted at rest.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SourceType = Literal["rtsp", "file", "webcam", "screen", "upload"]
CameraOrigin = Literal["physical", "simulated"]

URL_REQUIRED_TYPES = frozenset({"rtsp", "file", "upload", "screen"})


class CameraCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    location: str = Field(default="", max_length=160)
    floor: str = Field(default="", max_length=40)
    zone: str = Field(default="", max_length=80)
    source_type: SourceType = "rtsp"
    origin: CameraOrigin = "physical"
    stream_url: str | None = Field(default=None, max_length=1024)
    loop: bool = False
    fps_target: int = Field(default=10, ge=1, le=30)
    contact_name: str = Field(default="", max_length=120)
    contact_phone: str = Field(default="", max_length=40)
    modules: dict[str, bool] = Field(default_factory=dict)
    sensitivity: dict[str, float] = Field(default_factory=dict)
    is_enabled: bool = True

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("camera name must not be empty")
        return name

    @model_validator(mode="after")
    def _validate_source(self) -> CameraCreate:
        if self.source_type in URL_REQUIRED_TYPES and not self.stream_url:
            raise ValueError(f"stream_url is required for source_type={self.source_type}")
        if self.source_type == "rtsp" and not self.stream_url.startswith(("rtsp://", "rtsps://")):
            raise ValueError("rtsp source must start with rtsp:// or rtsps://")
        return self


class CameraUpdate(BaseModel):
    """Partial update. The route merges with current state and re-validates."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    location: str | None = Field(default=None, max_length=160)
    floor: str | None = Field(default=None, max_length=40)
    zone: str | None = Field(default=None, max_length=80)
    source_type: SourceType | None = None
    origin: CameraOrigin | None = None
    stream_url: str | None = Field(default=None, max_length=1024)
    loop: bool | None = None
    fps_target: int | None = Field(default=None, ge=1, le=30)
    contact_name: str | None = Field(default=None, max_length=120)
    contact_phone: str | None = Field(default=None, max_length=40)
    modules: dict[str, bool] | None = None
    sensitivity: dict[str, float] | None = None
    is_enabled: bool | None = None


class CameraOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    location: str
    floor: str
    zone: str
    source_type: str
    origin: str
    stream_url: str | None
    has_credentials: bool
    loop: bool
    fps_target: int
    contact_name: str
    contact_phone: str
    modules: dict
    sensitivity: dict
    is_enabled: bool
    last_seen_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
