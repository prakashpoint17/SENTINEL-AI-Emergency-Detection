"""Traffic-accident detection with a pretrained YOLO11x checkpoint.

Model: *Enos traffic-accident-detection-yolo11x*
(https://huggingface.co/Enos-123/traffic-accident-detection-yolo11x). Fine-tuned
on a Roboflow traffic-accident dataset; classes `accident` and `vehicle`; the
model card reports mAP@0.5 0.826 and accident recall 0.855. Licence: MIT.
It has not been evaluated on this platform's cameras. See `docs/DETECTION.md`.

Only the `accident` class becomes an incident. `vehicle` is read and ignored: it
is useful context, not an emergency. The class order of a community checkpoint is
not guaranteed, so classes are resolved through `model.names`, never hard-coded.

YOLO11x is heavy on CPU (measured ~0.7-1.0 s/frame), so the plugin declares a
3-second minimum interval. The shared perception loop honours it and keeps
processing the other cameras in between.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.detection.base import BoundingBox, Detection, DetectorUnavailable, InferenceError
from app.detection.checkpoint import as_list, class_names_of, file_digest
from app.ingest.frame import Frame

log = logging.getLogger(__name__)

MODULE_KEY = "accident"
DEFAULT_MODEL_NAME = "enos/traffic-accident-yolo11x"
DEFAULT_CLASS_MAP: Mapping[str, str] = {"accident": "accident"}

ModelLoader = Callable[[Path], Any]


def _load_ultralytics_model(path: Path) -> Any:
    try:
        from ultralytics import YOLO
    except ImportError as exc:  # pragma: no cover - environment problem, not logic
        raise DetectorUnavailable("ultralytics is not installed; run: uv add ultralytics") from exc
    return YOLO(str(path))


class AccidentDetector:
    """YOLO11x traffic-accident plugin."""

    module_key = MODULE_KEY
    name = "Accident (YOLO11x)"
    # A collision can leave a static wreck; persistence is the temporal check.
    structural_verification = False
    min_interval_seconds = 3.0

    def __init__(
        self,
        model_path: str | Path,
        *,
        model_name: str = DEFAULT_MODEL_NAME,
        imgsz: int = 640,
        confidence: float = 0.35,
        device: str = "cpu",
        class_map: Mapping[str, str] | None = None,
        model_loader: ModelLoader | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        self.model_name = model_name
        self.imgsz = max(64, int(imgsz))
        self.confidence = min(1.0, max(0.0, float(confidence)))
        self.device = device
        self.class_map = {
            str(key).strip().lower(): value
            for key, value in (class_map or DEFAULT_CLASS_MAP).items()
        }
        self._loader = model_loader or _load_ultralytics_model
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
    def from_settings(cls, settings: Settings | None = None) -> AccidentDetector:
        settings = settings or get_settings()
        detector = cls(
            settings.accident_model_path,
            model_name=settings.accident_model_name,
            imgsz=settings.accident_imgsz,
            confidence=settings.accident_confidence,
            device=settings.detection_device,
        )
        detector.min_interval_seconds = max(0.0, float(settings.accident_min_interval_seconds))
        return detector

    # -- model lifecycle ---------------------------------------------------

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

            if not self.model_path.is_file():
                raise DetectorUnavailable(
                    f"accident checkpoint not found: {self.model_path}. Download it with: "
                    "uv run python scripts/download_detection_models.py --accident"
                )

            try:
                model = self._loader(self.model_path)
            except DetectorUnavailable:
                raise
            except Exception as exc:  # noqa: BLE001 - any loader failure is reportable
                raise DetectorUnavailable(
                    f"cannot load accident checkpoint {self.model_path.name}: {exc}"
                ) from exc

            names = class_names_of(model)
            lowered = {name.strip().lower() for name in names.values()}
            if not lowered & set(self.class_map):
                raise DetectorUnavailable(
                    f"accident checkpoint exposes {sorted(names.values())}; "
                    f"none of the expected classes {sorted(self.class_map)}"
                )

            self._class_names = names
            self._model = model
            self._model_version = file_digest(self.model_path)[:12]
            log.info(
                "loaded %s (%s, version=%s)",
                self.model_name,
                self.model_path.name,
                self._model_version,
            )
            return model

    def reload(self, model_path: str | Path | None = None) -> None:
        with self._load_lock:
            if model_path is not None:
                self.model_path = Path(model_path)
            self._model = None
            self._model_version = None
            self._class_names = {}

    # -- inference ---------------------------------------------------------

    def detect(self, frame: Frame, *, observed_at: datetime | None = None) -> list[Detection]:
        model = self._load()
        started = time.perf_counter()
        with self._predict_lock:
            try:
                results = model.predict(
                    frame.image,
                    imgsz=self.imgsz,
                    conf=self.confidence,
                    device=self.device,
                    verbose=False,
                )
            except Exception as exc:  # noqa: BLE001 - a bad frame must not kill the loop
                self._last_error = str(exc)
                raise InferenceError(
                    f"accident inference failed for camera {frame.camera_id}: {exc}"
                ) from exc
        self._last_latency_ms = round((time.perf_counter() - started) * 1000, 1)
        self._inferences += 1
        self._last_error = None

        return self._to_detections(results, frame, observed_at or datetime.now(UTC))

    def _to_detections(
        self, results: Sequence[Any] | None, frame: Frame, observed_at: datetime
    ) -> list[Detection]:
        best: dict[str, float] = {}
        boxes_by_event: dict[str, list[BoundingBox]] = {}
        labels: dict[str, str] = {}

        for result in results or []:
            boxes = getattr(result, "boxes", None)
            if boxes is None:
                continue
            try:
                rows = zip(
                    as_list(boxes.xyxy),
                    as_list(boxes.conf),
                    as_list(boxes.cls),
                    strict=False,
                )
            except AttributeError:
                continue

            for raw_box, raw_conf, raw_class in rows:
                class_id = int(raw_class)
                label = self._class_names.get(class_id, "").strip().lower()
                event_type = self.class_map.get(label)
                if event_type is None:
                    continue
                confidence = float(raw_conf)
                if confidence < self.confidence:
                    continue
                x1, y1, x2, y2 = (float(value) for value in raw_box)
                box = BoundingBox.from_absolute(
                    x1, y1, x2, y2, width=frame.width, height=frame.height
                )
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
            "model_path": str(self.model_path),
            "model_present": self.model_path.is_file(),
            "loaded": self.loaded,
            "model_version": self.version,
            "device": self.device,
            "imgsz": self.imgsz,
            "thresholds": {"accident": self.confidence},
            "class_map": dict(self.class_map),
            "classes": [self._class_names[key] for key in sorted(self._class_names)],
            "inferences": self._inferences,
            "last_latency_ms": self._last_latency_ms,
            "last_error": self._last_error,
            "min_interval_seconds": self.min_interval_seconds,
        }
