"""Detection plugins: contract, registry, fire/smoke and temporal verification."""

from app.detection.base import (
    BoundingBox,
    Detection,
    DetectorError,
    DetectorPlugin,
    DetectorUnavailable,
    InferenceError,
)
from app.detection.fire import FireSmokeDetector
from app.detection.registry import PluginRegistry, build_registry
from app.detection.temporal import ConfirmedEvent, TemporalFilter, TemporalPolicy

__all__ = [
    "BoundingBox",
    "ConfirmedEvent",
    "Detection",
    "DetectorError",
    "DetectorPlugin",
    "DetectorUnavailable",
    "FireSmokeDetector",
    "InferenceError",
    "PluginRegistry",
    "TemporalFilter",
    "TemporalPolicy",
    "build_registry",
]
