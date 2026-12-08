"""Detection plugins: contract, registry, fire/smoke and temporal verification."""

from app.detection.accident import AccidentDetector
from app.detection.base import (
    BoundingBox,
    Detection,
    DetectorError,
    DetectorPlugin,
    DetectorUnavailable,
    InferenceError,
)
from app.detection.fall import FallDetector
from app.detection.fire import FireSmokeDetector
from app.detection.registry import PluginRegistry, build_registry
from app.detection.temporal import ConfirmedEvent, TemporalFilter, TemporalPolicy
from app.detection.violence import ViolenceDetector

__all__ = [
    "AccidentDetector",
    "BoundingBox",
    "ConfirmedEvent",
    "Detection",
    "DetectorError",
    "DetectorPlugin",
    "DetectorUnavailable",
    "FallDetector",
    "FireSmokeDetector",
    "InferenceError",
    "PluginRegistry",
    "TemporalFilter",
    "TemporalPolicy",
    "ViolenceDetector",
    "build_registry",
]
