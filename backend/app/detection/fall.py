"""Fall detection with the Simuletic D-FINE nano checkpoint.

Model: *Simuletic fall-detector*, nano variant
(https://huggingface.co/Simuletic/fall-detector). It separates a person lying on
the floor (`fallen_person`) from an upright person who is standing, sitting,
bending, kneeling or crouching (`person`). Licence: **CC-BY-NC-4.0**, so this
checkpoint is for evaluation/non-commercial use only.

The model was trained on **synthetic CCTV-style images** and tested by its authors
on real staged footage (GMDCSA-24, CAUCAFall). It has not been evaluated on this
platform's cameras. See `docs/DETECTION.md`.

Two rules keep the plugin honest:

* only `fallen_person` becomes a `fall` event; the `person` class is ignored;
* the checkpoint is loaded lazily, so the API, the test suite and every camera
  without the `fall` module keep working when the weights are absent.

Persistence is handled by the shared `TemporalFilter`, not by this plugin. A
person who is already lying still when the loop starts is still an emergency, so
fall deliberately skips the fire-specific structural-motion rejection.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import Settings, get_settings
from app.detection.base import (
    BoundingBox,
    Detection,
    DetectorUnavailable,
    InferenceError,
)
from app.detection.checkpoint import class_names_of, file_digest
from app.ingest.frame import Frame

log = logging.getLogger(__name__)

MODULE_KEY = "fall"
DEFAULT_MODEL_NAME = "simuletic/fall-detector-dfine-nano"
DEFAULT_CLASS_MAP: Mapping[str, str] = {"fallen_person": "fall"}
MODEL_FILE = "model.safetensors"

ModelLoader = Callable[[Path, str], Any]


def _load_fall_model(model_dir: Path, device: str) -> Any:
    try:
        from fall_detector import FallDetector as SimuleticFallDetector
    except ImportError as exc:  # pragma: no cover - environment problem, not logic
        raise DetectorUnavailable(
            "fall-detector is not installed; run: uv add fall-detector"
        ) from exc
    return SimuleticFallDetector(weights=model_dir, onnx=False, device=device)


class FallDetector:
    """D-FINE nano person-down plugin."""

    module_key = MODULE_KEY
    name = "Fall (D-FINE nano)"
    # A static fallen person is the emergency itself, not a look-alike.
    structural_verification = False
    min_interval_seconds = 1.0

    def __init__(
        self,
        model_dir: str | Path,
        *,
        model_name: str = DEFAULT_MODEL_NAME,
        confidence: float = 0.50,
        device: str = "cpu",
        class_map: Mapping[str, str] | None = None,
        model_loader: ModelLoader | None = None,
    ) -> None:
        self.model_dir = Path(model_dir)
        self.model_name = model_name
        self.confidence = min(1.0, max(0.0, float(confidence)))
        self.device = device
        self.class_map = {
            str(key).strip().lower(): value
            for key, value in (class_map or DEFAULT_CLASS_MAP).items()
        }
        self._loader = model_loader or _load_fall_model
        self._model: Any | None = None
        self._model_version: str | None = None
        self._class_names: dict[int, str] = {}
        self._load_lock = threading.RLock()
        self._predict_lock = threading.Lock()
        self._last_error: str | None = None
        self._last_latency_ms: float | None = None
        self._inferences = 0

    # -- construction ------------------------------------------------------

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> FallDetector:
        settings = settings or get_settings()
        detector = cls(
            settings.fall_model_dir,
            model_name=settings.fall_model_name,
            confidence=settings.fall_confidence,
            device=settings.detection_device,
        )
        detector.min_interval_seconds = max(0.0, float(settings.fall_min_interval_seconds))
        return detector

    # -- model lifecycle ---------------------------------------------------

    @property
    def weights_path(self) -> Path:
        return self.model_dir / MODEL_FILE

    @property
    def version(self) -> str:
        if self._model_version is None:
            return "unloaded"
        return self._model_version

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def _load(self) -> Any:
        with self._load_lock:
            if self._model is not None:
                return self._model

            if not self.weights_path.is_file():
                raise DetectorUnavailable(
                    f"fall checkpoint not found: {self.weights_path}. Download it with: "
                    "uv run python scripts/download_detection_models.py --fall"
                )

            try:
                model = self._loader(self.model_dir, self.device)
            except DetectorUnavailable:
                raise
            except Exception as exc:  # noqa: BLE001 - any loader failure is reportable
                raise DetectorUnavailable(
                    f"cannot load fall checkpoint {self.model_dir}: {exc}"
                ) from exc

            names = class_names_of(model) or {0: "person", 1: "fallen_person"}
            lowered = {name.strip().lower() for name in names.values()}
            if not lowered & set(self.class_map):
                raise DetectorUnavailable(
                    f"fall checkpoint exposes {sorted(names.values())}; "
                    f"none of the expected classes {sorted(self.class_map)}"
                )

            self._class_names = names
            self._model = model
            self._model_version = file_digest(self.weights_path)[:12]
            log.info(
                "loaded %s (%s, classes=%s, version=%s)",
                self.model_name,
                self.model_dir,
                sorted(lowered),
                self._model_version,
            )
            return model

    def reload(self, model_dir: str | Path | None = None) -> None:
        with self._load_lock:
            if model_dir is not None:
                self.model_dir = Path(model_dir)
            self._model = None
            self._model_version = None
            self._class_names = {}

    # -- inference ---------------------------------------------------------

    def detect(self, frame: Frame, *, observed_at: datetime | None = None) -> list[Detection]:
        model = self._load()
        started = time.perf_counter()
        try:
            from PIL import Image

            rgb = np.ascontiguousarray(frame.image[:, :, ::-1])
            with self._predict_lock:
                found = model(Image.fromarray(rgb), threshold=self.confidence)
        except Exception as exc:  # noqa: BLE001 - a bad frame must not kill the loop
            self._last_error = str(exc)
            raise InferenceError(
                f"fall inference failed for camera {frame.camera_id}: {exc}"
            ) from exc
        self._last_latency_ms = round((time.perf_counter() - started) * 1000, 1)
        self._inferences += 1
        self._last_error = None

        return self._to_detections(found, frame, observed_at or datetime.now(UTC))

    def _to_detections(
        self, found: list[Any] | None, frame: Frame, observed_at: datetime
    ) -> list[Detection]:
        best: dict[str, float] = {}
        boxes_by_event: dict[str, list[BoundingBox]] = {}
        labels: dict[str, str] = {}

        for item in found or []:
            label = str(getattr(item, "label", "")).strip().lower()
            event_type = self.class_map.get(label)
            if event_type is None:
                continue
            confidence = float(getattr(item, "score", 0.0))
            if confidence < self.confidence:
                continue
            raw_box = getattr(item, "box", None)
            if raw_box is None or len(raw_box) != 4:
                continue
            x1, y1, x2, y2 = (float(value) for value in raw_box)
            box = BoundingBox.from_absolute(x1, y1, x2, y2, width=frame.width, height=frame.height)
            if box.area <= 0.0:
                continue
            boxes_by_event.setdefault(event_type, []).append(box)
            if confidence > best.get(event_type, 0.0):
                best[event_type] = confidence
                labels[event_type] = label

        detections: list[Detection] = []
        for event_type in sorted(boxes_by_event):
            boxes_found = sorted(boxes_by_event[event_type], key=lambda b: (b.y1, b.x1))
            detections.append(
                Detection(
                    camera_id=frame.camera_id,
                    event_type=event_type,
                    confidence=best[event_type],
                    bounding_boxes=tuple(boxes_found),
                    timestamp=observed_at,
                    model_name=self.model_name,
                    model_version=self.version,
                    label=labels[event_type],
                )
            )
        return detections

    # -- introspection -----------------------------------------------------

    def health(self) -> dict[str, Any]:
        return {
            "module": self.module_key,
            "name": self.name,
            "model_name": self.model_name,
            "model_path": str(self.model_dir),
            "model_present": self.weights_path.is_file(),
            "loaded": self.loaded,
            "model_version": self.version,
            "device": self.device,
            "imgsz": 640,
            "thresholds": {"fall": self.confidence},
            "class_map": dict(self.class_map),
            "classes": [self._class_names[key] for key in sorted(self._class_names)],
            "inferences": self._inferences,
            "last_latency_ms": self._last_latency_ms,
            "last_error": self._last_error,
            "min_interval_seconds": self.min_interval_seconds,
        }
