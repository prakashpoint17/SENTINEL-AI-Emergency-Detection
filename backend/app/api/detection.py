"""Detection health and model registry.

`/detection/health` exposes live plugin state. `/detection/models` adds the
provenance and licence of each checkpoint. Accuracy is deliberately absent: this
platform has not evaluated these community checkpoints on its own footage, and
the API must not imply otherwise.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import require_capability
from app.db.models import User
from app.pipeline.perception import get_perception

router = APIRouter(prefix="/detection", tags=["detection"])

MODEL_CATALOG: dict[str, dict] = {
    "fire_smoke": {
        "display_name": "Joint YOLO — fire & smoke",
        "architecture": "YOLO11s",
        "source": "https://huggingface.co/SavithaVijayarangan/wildfire-edge-sentinel-detector",
        "licence": "AGPL-3.0",
        "event_types": ["fire", "smoke"],
        "provenance": "Community pretrained on D-Fire photos and HPWREN lookout-tower footage.",
        "limitations": (
            "Trained for long-range outdoor wildfire smoke; indoor scenes, fog and lamps "
            "can confuse it. Temporal and structural verification filter candidates."
        ),
    },
    "fall": {
        "display_name": "D-FINE Nano — person fall",
        "architecture": "D-FINE Nano",
        "source": "https://github.com/Simuletic/fall-detector",
        "licence": "CC-BY-NC-4.0",
        "event_types": ["fall"],
        "provenance": (
            "Community checkpoint trained on synthetic CCTV-style images and staged fall sets."
        ),
        "limitations": (
            "Non-commercial licence. A still human-shaped object classified as fallen for "
            "several samples can still be a false positive; it skips structural verification."
        ),
    },
    "violence": {
        "display_name": "X3D-M — physical violence",
        "architecture": "X3D-M (16-frame clip)",
        "source": "https://huggingface.co/visionlab-ai/school-violence-detection-models",
        "licence": "MIT",
        "event_types": ["violence"],
        "provenance": "Community clip classifier; author reports F1 0.93 on RWF-2000 validation.",
        "limitations": (
            "Clip-level only, no localisation: the incident box is the full frame. Needs "
            "8 s of buffered video and a classification interval before it can alert."
        ),
    },
    "accident": {
        "display_name": "YOLO11x — traffic accident",
        "architecture": "YOLO11x",
        "source": "https://huggingface.co/Enos-123/traffic-accident-detection-yolo11x",
        "licence": "MIT",
        "event_types": ["accident"],
        "provenance": "Community detector for accident and vehicle classes.",
        "limitations": (
            "Only the 'accident' class opens an incident; 'vehicle' is context. The "
            "heaviest checkpoint here (~1.0–1.7 s/frame on CPU) and runs every 3 s."
        ),
    },
}


@router.get("/health")
def detection_health(_user: User = Depends(require_capability("admin:read"))) -> dict:
    return get_perception().health()


@router.get("/models")
def detection_models(_user: User = Depends(require_capability("admin:read"))) -> dict:
    health = get_perception().health()
    plugins = health.get("plugins", {})
    models = []
    for module_key, meta in MODEL_CATALOG.items():
        state = plugins.get(module_key, {})
        models.append(
            {
                "module_key": module_key,
                **meta,
                "model_name": state.get("model_name"),
                "model_path": state.get("model_path"),
                "model_present": state.get("model_present", False),
                "loaded": state.get("loaded", False),
                "model_version": state.get("model_version"),
                "device": state.get("device"),
                "imgsz": state.get("imgsz"),
                "thresholds": state.get("thresholds", {}),
                "classes": state.get("classes", []),
                "inferences": state.get("inferences", 0),
                "last_latency_ms": state.get("last_latency_ms"),
                "last_error": state.get("last_error"),
                "min_interval_seconds": state.get("min_interval_seconds"),
                "num_frames": state.get("num_frames"),
                "classify_interval_seconds": state.get("classify_interval_seconds"),
                "hold_seconds": state.get("hold_seconds"),
                "evaluated_on_platform": False,
            }
        )
    return {
        "running": bool(health.get("running")),
        "enabled": bool(health.get("enabled")),
        "models": models,
        "evaluation_note": (
            "No checkpoint has been evaluated against a labelled set from this "
            "platform's cameras. Reported author metrics are provenance, not local accuracy."
        ),
    }
