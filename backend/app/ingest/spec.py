"""Immutable snapshot of a camera's ingestion configuration."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CameraSpec:
    id: str
    name: str
    source_type: str
    url: str | None
    loop: bool
    fps_target: int

    @property
    def config_key(self) -> str:
        """Changes to any of these require a worker restart."""
        return f"{self.source_type}|{self.url}|{self.loop}|{self.fps_target}"
