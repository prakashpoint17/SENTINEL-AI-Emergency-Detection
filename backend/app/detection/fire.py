"""Fire and smoke detection with a pretrained YOLO11s checkpoint.

Model: *Wildfire Edge Sentinel* `joint_yolo.pt`
(https://huggingface.co/SavithaVijayarangan/wildfire-edge-sentinel-detector).
Classes: `smoke`, `fire`. Licence: AGPL-3.0.

This is a **community pretrained model trained on D-Fire plus lookout-tower
footage**, not a model trained on this platform's CCTV. Its published mAP50 is
0.718 on the authors' tower validation set and 0.748 on the D-Fire test split.
See `docs/DETECTION.md`.

Two rules keep the plugin honest:

* class ids are resolved through `model.names`, never hard-coded, because the
  class order of a community checkpoint is not guaranteed;
* the model is loaded lazily, so the API, the test suite and every non-fire
  camera keep working when the checkpoint is absent.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import BASE_DIR, Settings, get_settings
from app.detection.base import (
    BoundingBox,
    Detection,
    DetectorUnavailable,
    InferenceError,
)
from app.ingest.frame import Frame

log = logging.getLogger(__name__)

MODULE_KEY = "fire_smoke"
DEFAULT_MODEL_NAME = "wildfire-edge-sentinel/joint_yolo"
DEFAULT_CLASS_MAP: Mapping[str, str] = {"fire": "fire", "smoke": "smoke"}

ModelLoader = Callable[[Path], Any]


def _load_ultralytics_model(path: Path) -> Any:
    try:
        from ultralytics import YOLO
    except ImportError as exc:  # pragma: no cover - environment problem, not logic
        raise DetectorUnavailable(
            "ultralytics is not installed; run: uv add ultralytics huggingface_hub"
        ) from exc
    return YOLO(str(path))


def file_digest(path: Path, *, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def _as_list(value: Any) -> list[Any]:
    """Accept a torch tensor, a numpy array or a plain list."""
    if value is None:
        return []
    if hasattr(value, "tolist"):
        return list(value.tolist())
    if isinstance(value, Sequence):
        return list(value)
    return list(value)


class FireSmokeDetector:
    """YOLO11s fire/smoke plugin.

    Inference is serialized behind a lock: one checkpoint instance shared by
    several camera threads is not guaranteed to be thread-safe, and on a
    CPU-only host parallel inference would only thrash the cache.
    """

    module_key = MODULE_KEY
    name = "Fire / smoke (YOLO11s)"

    def __init__(
        self,
        model_path: str | Path,
        *,
        model_name: str = DEFAULT_MODEL_NAME,
        imgsz: int = 960,
        thresholds: Mapping[str, float] | None = None,
        device: str = "cpu",
        class_map: Mapping[str, str] | None = None,
        model_loader: ModelLoader | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        self.model_name = model_name
        self.imgsz = max(64, int(imgsz))
        self.device = device
        self.thresholds = {
            event: min(1.0, max(0.0, float(value)))
            for event, value in (thresholds or {"fire": 0.40, "smoke": 0.40}).items()
        }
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
    def from_settings(cls, settings: Settings | None = None) -> FireSmokeDetector:
        settings = settings or get_settings()
        return cls(
            settings.fire_model_path,
            model_name=settings.fire_model_name,
            imgsz=settings.fire_imgsz,
            thresholds={"fire": settings.fire_confidence, "smoke": settings.smoke_confidence},
            device=settings.detection_device,
        )

    # -- model lifecycle ---------------------------------------------------

    @property
    def version(self) -> str:
        """Checkpoint identity: the first 12 hex chars of its SHA-256."""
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
                    f"fire checkpoint not found: {self.model_path}. Download it with: "
                    "uv run python scripts/run_fire_inference.py --download"
                )

            try:
                model = self._loader(self.model_path)
            except DetectorUnavailable:
                raise
            except Exception as exc:  # noqa: BLE001 - any loader failure is reportable
                raise DetectorUnavailable(
                    f"cannot load fire/smoke checkpoint {self.model_path.name}: {exc}"
                ) from exc

            names = _class_names_of(model)
            if not names:
                raise DetectorUnavailable(
                    f"checkpoint {self.model_path.name} exposes no class names; "
                    "it is not a usable object detector"
                )

            lowered = {name.strip().lower(): name for name in names.values()}
            mapped = set(lowered) & set(self.class_map)
            if not mapped:
                raise DetectorUnavailable(
                    f"checkpoint {self.model_path.name} exposes {sorted(names.values())}; "
                    f"none of the expected classes {sorted(self.class_map)}"
                )

            unmapped = sorted(lowered[key] for key in set(lowered) - set(self.class_map))
            if unmapped:
                log.info("fire/smoke model classes ignored: %s", ", ".join(unmapped))

            self._class_names = names
            self._model = model
            self._model_version = file_digest(self.model_path)[:12]
            log.info(
                "loaded %s (%s, classes=%s, version=%s)",
                self.model_name,
                self.model_path.name,
                sorted(mapped),
                self._model_version,
            )
            return model

    def reload(self, model_path: str | Path | None = None) -> None:
        """Drop the checkpoint so the next frame loads a replacement."""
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
                    conf=self._floor_confidence(),
                    device=self.device,
                    verbose=False,
                )
            except Exception as exc:  # noqa: BLE001 - a bad frame must not kill the loop
                self._last_error = str(exc)
                raise InferenceError(
                    f"fire/smoke inference failed for camera {frame.camera_id}: {exc}"
                ) from exc
        self._last_latency_ms = round((time.perf_counter() - started) * 1000, 1)
        self._inferences += 1
        self._last_error = None

        return self._to_detections(results, frame, observed_at or datetime.now(UTC))

    def _floor_confidence(self) -> float:
        return min(self.thresholds.values(), default=0.25)

    def _to_detections(
        self, results: Sequence[Any] | None, frame: Frame, observed_at: datetime
    ) -> list[Detection]:
        best: dict[str, float] = {}
        boxes_by_event: dict[str, list[BoundingBox]] = {}
        labels: dict[str, str] = {}
        version = self.version

        for result in results or []:
            boxes = getattr(result, "boxes", None)
            if boxes is None:
                continue
            try:
                rows = zip(
                    _as_list(boxes.xyxy),
                    _as_list(boxes.conf),
                    _as_list(boxes.cls),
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
                if confidence < self.thresholds.get(event_type, self._floor_confidence()):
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
                    model_version=version,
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
            "thresholds": dict(self.thresholds),
            "class_map": dict(self.class_map),
            "classes": [self._class_names[key] for key in sorted(self._class_names)],
            "inferences": self._inferences,
            "last_latency_ms": self._last_latency_ms,
            "last_error": self._last_error,
        }


def _class_names_of(model: Any) -> dict[int, str]:
    """Read `model.names` as {id: name}, tolerating dict, list and missing."""
    names = getattr(model, "names", None)
    if not names:
        return {}
    if isinstance(names, Mapping):
        return {int(key): str(value) for key, value in names.items()}
    if isinstance(names, Sequence) and not isinstance(names, str):
        return {index: str(value) for index, value in enumerate(names)}
    return {}


DEFAULT_MODEL_PATH = BASE_DIR / "backend" / "models" / "fire" / "joint_yolo.pt"
