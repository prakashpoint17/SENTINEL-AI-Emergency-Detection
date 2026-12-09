"""Offline probe: run the real detector plugins directly over sample clips.

Diagnostic only - it does not touch the API, the DB, or any incident state.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.detection.registry import build_registry  # noqa: E402
from app.ingest.frame import Frame  # noqa: E402


def sample_frames(path: Path, every: int, limit: int):
    cap = cv2.VideoCapture(str(path))
    index = 0
    yielded = 0
    try:
        while yielded < limit:
            ok, image = cap.read()
            if not ok:
                break
            if index % every == 0:
                yield Frame(
                    camera_id="probe",
                    index=index,
                    captured_at=float(index),
                    image=image,
                )
                yielded += 1
            index += 1
    finally:
        cap.release()


def probe(video: str, module: str, limit: int = 14) -> None:
    settings = get_settings()
    registry = build_registry(settings)
    plugin = registry.get(module)
    path = Path(video)
    print(f"\n=== {module} over {path.name} ===")
    hits = 0
    peak = 0.0
    for i, frame in enumerate(sample_frames(path, every=5, limit=limit)):
        try:
            detections = plugin.detect(frame)
        except Exception as exc:  # noqa: BLE001 - diagnostic
            print(f"  frame {i}: error {type(exc).__name__}: {exc}")
            continue
        if detections:
            hits += 1
            for det in detections:
                peak = max(peak, det.confidence)
                print(
                    f"  frame {i}: {det.event_type} conf={det.confidence:.3f} "
                    f"boxes={len(det.bounding_boxes)}"
                )
        else:
            print(f"  frame {i}: nothing")
    print(f"  -> {hits}/{min(limit, 12)} frames had detections, peak conf {peak:.3f}")


if __name__ == "__main__":
    probes = [
        ("data/samples/fire/fire_demo_2.mp4", "fire_smoke"),
        ("data/samples/fire/fire_demo_3.mp4", "fire_smoke"),
        ("data/samples/fall/fall_demo.mp4", "fall"),
        ("data/samples/fall/fall_demo_1.mp4", "fall"),
        ("data/samples/accident/accident_demo.mp4", "accident"),
        ("data/samples/accident/accident_demo_1.mp4", "accident"),
        ("data/samples/fight/fight_demo.mp4", "violence"),
    ]
    for video, module in probes:
        if not Path(video).is_file():
            print(f"missing {video}")
            continue
        probe(video, module)
