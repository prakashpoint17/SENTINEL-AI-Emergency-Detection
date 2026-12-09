"""Violence detection with the X3D-M RWF-2000 checkpoint.

Model: *visionlab-ai school-violence-detection-models*, `final_x3d_realtime.pt`
(https://huggingface.co/visionlab-ai/school-violence-detection-models).
X3D-M fine-tuned on RWF-2000, 16 frames, binary `non-violence` / `violence`.
The model card reports F1 0.93 on the RWF-2000 validation split. Licence: MIT.
It has not been evaluated on this platform's cameras. See `docs/DETECTION.md`.

This is a **clip classifier**, not a frame detector: it needs 16 frames before it
can score anything and it does not localise the fight, so the detection covers the
whole frame. The plugin keeps a per-camera ring of the last 16 sampled frames,
classifies on a configurable interval, and holds a positive decision for a few
seconds so the shared temporal filter can confirm it without re-running the 3D CNN
on every frame. On CPU a 16-frame clip costs roughly 0.7-0.9 s, which is why the
interval defaults to 6 s rather than every frame.

Licence/source notes and the honest latency/accuracy limitations live in
`docs/DETECTION.md`.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import Settings, get_settings
from app.detection.base import BoundingBox, Detection, DetectorUnavailable, InferenceError
from app.detection.checkpoint import file_digest
from app.ingest.frame import Frame

log = logging.getLogger(__name__)

MODULE_KEY = "violence"
DEFAULT_MODEL_NAME = "visionlab-ai/school-violence-x3d-m"
DEFAULT_CLASS_MAP: Mapping[str, str] = {"violence": "violence"}
MEAN = (0.45, 0.45, 0.45)
STD = (0.225, 0.225, 0.225)
STALE_BUFFER_SECONDS = 5.0
VIOLENCE_LABEL_INDEX = 1

ModelLoader = Callable[[Path, str], Any]


def _load_violence_model(path: Path, device: str) -> Any:
    try:
        import torch
        from pytorchvideo.models.hub import x3d_m
    except ImportError as exc:  # pragma: no cover - environment problem, not logic
        raise DetectorUnavailable(
            "pytorchvideo is not installed; run: uv add pytorchvideo"
        ) from exc

    try:
        model = x3d_m(pretrained=False)
        in_features = model.blocks[-1].proj.in_features
        model.blocks[-1].proj = torch.nn.Sequential(
            torch.nn.Dropout(p=0.5), torch.nn.Linear(in_features, 2)
        )
        checkpoint = torch.load(path, map_location="cpu", weights_only=False)
        if isinstance(checkpoint, dict):
            for key in ("model", "model_state_dict", "state_dict"):
                if key in checkpoint:
                    checkpoint = checkpoint[key]
                    break
        if not isinstance(checkpoint, dict):
            raise ValueError("checkpoint is not a state dict")
        # The authors saved the wrapper's state dict, so every key is prefixed.
        state = {str(key).removeprefix("backbone."): value for key, value in checkpoint.items()}
        model.load_state_dict(state, strict=True)
    except DetectorUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001 - any loader failure is reportable
        raise DetectorUnavailable(f"cannot load violence checkpoint {path.name}: {exc}") from exc

    return model.to(device).eval()


class ViolenceDetector:
    """X3D-M clip classifier plugin."""

    module_key = MODULE_KEY
    name = "Violence (X3D-M)"
    # The clip is already temporal evidence and has no localised box, so the
    # fire-specific static-patch rejection would only add noise here.
    structural_verification = False
    # Must be called on every sampled frame to fill the 16-frame ring.
    min_interval_seconds = 0.0

    def __init__(
        self,
        model_path: str | Path,
        *,
        model_name: str = DEFAULT_MODEL_NAME,
        confidence: float = 0.62,
        num_frames: int = 16,
        frame_size: int = 224,
        classify_interval_seconds: float = 6.0,
        hold_seconds: float = 10.0,
        device: str = "cpu",
        class_map: Mapping[str, str] | None = None,
        model_loader: ModelLoader | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if num_frames < 1:
            raise ValueError("num_frames must be at least 1")
        self.model_path = Path(model_path)
        self.model_name = model_name
        self.confidence = min(1.0, max(0.0, float(confidence)))
        self.num_frames = int(num_frames)
        self.frame_size = max(64, int(frame_size))
        self.classify_interval_seconds = max(0.0, float(classify_interval_seconds))
        self.hold_seconds = max(0.0, float(hold_seconds))
        self.device = device
        self.class_map = {
            str(key).strip().lower(): value
            for key, value in (class_map or DEFAULT_CLASS_MAP).items()
        }
        self._loader = model_loader or _load_violence_model
        self._clock = clock or time.monotonic
        self._model: Any | None = None
        self._model_version: str | None = None
        self._load_lock = threading.RLock()
        self._predict_lock = threading.Lock()
        self._state_lock = threading.RLock()
        self._last_error: str | None = None
        self._last_latency_ms: float | None = None
        self._inferences = 0

        self._buffers: dict[str, deque[np.ndarray]] = {}
        self._last_frame_at: dict[str, float] = {}
        self._last_classify_at: dict[str, float] = {}
        self._active_until: dict[str, datetime] = {}
        self._scores: dict[str, float] = {}
        self._last_scores: dict[str, float] = {}

    # -- construction ------------------------------------------------------

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> ViolenceDetector:
        settings = settings or get_settings()
        return cls(
            settings.violence_model_path,
            model_name=settings.violence_model_name,
            confidence=settings.violence_confidence,
            num_frames=settings.violence_num_frames,
            frame_size=settings.violence_frame_size,
            classify_interval_seconds=settings.violence_classify_interval_seconds,
            hold_seconds=settings.violence_hold_seconds,
            device=settings.detection_device,
        )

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
                    f"violence checkpoint not found: {self.model_path}. Download it with: "
                    "uv run python scripts/download_detection_models.py --violence"
                )

            model = self._loader(self.model_path, self.device)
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

    # -- inference ---------------------------------------------------------

    def detect(self, frame: Frame, *, observed_at: datetime | None = None) -> list[Detection]:
        model = self._load()
        observed_at = observed_at or datetime.now(UTC)
        now = self._clock()

        prepared = _prepare(frame, self.frame_size)
        with self._state_lock:
            buffer = self._buffers.setdefault(frame.camera_id, deque(maxlen=self.num_frames))
            last_frame = self._last_frame_at.get(frame.camera_id)
            if last_frame is not None and now - last_frame > STALE_BUFFER_SECONDS:
                # Do not splice an old scene onto a reconnected camera.
                buffer.clear()
                self._active_until.pop(frame.camera_id, None)
                self._scores.pop(frame.camera_id, None)
            buffer.append(prepared)
            self._last_frame_at[frame.camera_id] = now

            if len(buffer) < self.num_frames:
                return []

            last_classify = self._last_classify_at.get(frame.camera_id)
            due = last_classify is None or now - last_classify >= self.classify_interval_seconds
            if not due:
                return self._held(frame.camera_id, observed_at)

            self._last_classify_at[frame.camera_id] = now
            clip = np.stack(list(buffer))

        started = time.perf_counter()
        try:
            score = self._classify(model, clip)
        except Exception as exc:  # noqa: BLE001 - a bad clip must not kill the loop
            self._last_error = str(exc)
            raise InferenceError(
                f"violence inference failed for camera {frame.camera_id}: {exc}"
            ) from exc
        self._last_latency_ms = round((time.perf_counter() - started) * 1000, 1)
        self._inferences += 1
        self._last_error = None

        with self._state_lock:
            self._last_scores[frame.camera_id] = score
            if score >= self.confidence:
                self._active_until[frame.camera_id] = observed_at + timedelta(
                    seconds=self.hold_seconds
                )
                self._scores[frame.camera_id] = max(score, self._scores.get(frame.camera_id, 0.0))
            return self._held(frame.camera_id, observed_at)

    def _classify(self, model: Any, clip: np.ndarray) -> float:
        import torch

        tensor = torch.from_numpy(clip).float().div(255.0).permute(3, 0, 1, 2)
        mean = torch.tensor(MEAN).view(3, 1, 1, 1)
        std = torch.tensor(STD).view(3, 1, 1, 1)
        tensor = ((tensor - mean) / std).unsqueeze(0)
        with self._predict_lock, torch.no_grad():
            logits = model(tensor)
        probabilities = torch.softmax(logits, dim=1)[0]
        return float(probabilities[VIOLENCE_LABEL_INDEX].item())

    def _held(self, camera_id: str, observed_at: datetime) -> list[Detection]:
        active_until = self._active_until.get(camera_id)
        if active_until is None:
            return []
        if active_until <= observed_at:
            self._active_until.pop(camera_id, None)
            self._scores.pop(camera_id, None)
            return []
        return [
            Detection(
                camera_id=camera_id,
                event_type="violence",
                confidence=self._scores.get(camera_id, 0.0),
                # The clip classifier does not localise the fight.
                bounding_boxes=(BoundingBox(0.0, 0.0, 1.0, 1.0),),
                timestamp=observed_at,
                model_name=self.model_name,
                model_version=self.version,
                label="violence",
            )
        ]

    def reset(self, camera_id: str | None = None) -> None:
        with self._state_lock:
            cameras = [camera_id] if camera_id is not None else list(self._buffers)
            for key in cameras:
                self._buffers.pop(key, None)
                self._last_frame_at.pop(key, None)
                self._last_classify_at.pop(key, None)
                self._active_until.pop(key, None)
                self._scores.pop(key, None)
                self._last_scores.pop(key, None)

    # -- introspection -----------------------------------------------------

    def health(self) -> dict[str, Any]:
        with self._state_lock:
            buffers = {
                camera_id: {
                    "buffered": len(buffer),
                    "needed": self.num_frames,
                    "last_score": round(self._last_scores.get(camera_id, 0.0), 4),
                    "active_until": (
                        self._active_until[camera_id].astimezone(UTC).isoformat()
                        if camera_id in self._active_until
                        else None
                    ),
                }
                for camera_id, buffer in self._buffers.items()
            }
        return {
            "module": self.module_key,
            "name": self.name,
            "model_name": self.model_name,
            "model_path": str(self.model_path),
            "model_present": self.model_path.is_file(),
            "loaded": self.loaded,
            "model_version": self.version,
            "device": self.device,
            "imgsz": self.frame_size,
            "thresholds": {"violence": self.confidence},
            "class_map": dict(self.class_map),
            "classes": ["non_violence", "violence"] if self.loaded else [],
            "inferences": self._inferences,
            "last_latency_ms": self._last_latency_ms,
            "last_error": self._last_error,
            "num_frames": self.num_frames,
            "classify_interval_seconds": self.classify_interval_seconds,
            "hold_seconds": self.hold_seconds,
            "min_interval_seconds": self.min_interval_seconds,
            "buffers": buffers,
        }


def _prepare(frame: Frame, size: int) -> np.ndarray:
    import cv2

    rgb = cv2.cvtColor(frame.image, cv2.COLOR_BGR2RGB)
    return cv2.resize(rgb, (size, size), interpolation=cv2.INTER_LINEAR)
