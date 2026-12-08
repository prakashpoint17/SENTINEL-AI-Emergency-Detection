"""Frame ingestion: sources, ring buffers and one worker per camera."""

from app.ingest.frame import Frame
from app.ingest.ring import FrameRing
from app.ingest.source import SourceError, build_source
from app.ingest.spec import CameraSpec
from app.ingest.supervisor import IngestionSupervisor, get_supervisor

__all__ = [
    "CameraSpec",
    "Frame",
    "FrameRing",
    "IngestionSupervisor",
    "SourceError",
    "build_source",
    "get_supervisor",
]
