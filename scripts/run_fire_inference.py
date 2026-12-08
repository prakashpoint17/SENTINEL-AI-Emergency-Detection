"""Run the fire/smoke detector on images or videos and report what it found.

    uv run python scripts/run_fire_inference.py --download
    uv run python scripts/run_fire_inference.py --source data/samples/fire
    uv run python scripts/run_fire_inference.py --source clip.mp4 --stride 5 --save

Raw model output and temporal verification are reported separately on purpose:
a frame can be "fire 0.71" and still never become an incident if it does not
persist.

Exit codes: 0 ok, 2 model unavailable, 3 inference error, 4 bad source.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.detection.base import Detection, DetectorUnavailable, InferenceError  # noqa: E402
from app.detection.fire import FireSmokeDetector  # noqa: E402
from app.detection.temporal import TemporalFilter, TemporalPolicy  # noqa: E402
from app.ingest.frame import Frame  # noqa: E402

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv", ".m4v"}
REPO_ID = "SavithaVijayarangan/wildfire-edge-sentinel-detector"
CHECKPOINT = "joint_yolo.pt"


# -- checkpoint acquisition -------------------------------------------------


def download_checkpoint(target: Path) -> int:
    """Fetch the checkpoint (and checksum manifest) from Hugging Face."""
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        print("huggingface_hub is missing; run: uv add huggingface_hub", file=sys.stderr)
        return 2

    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {REPO_ID}/{CHECKPOINT} -> {target.parent}")
    try:
        path = Path(
            hf_hub_download(repo_id=REPO_ID, filename=CHECKPOINT, local_dir=str(target.parent))
        )
    except Exception as exc:  # noqa: BLE001 - network/auth/timeouts all surface here
        print(f"download failed: {exc}", file=sys.stderr)
        return 2

    if path.resolve() != target.resolve():
        path.replace(target)
    print(f"saved {target} ({target.stat().st_size / 1e6:.1f} MB)")

    verify_checksum(target)
    return 0


def verify_checksum(target: Path) -> bool:
    """Compare the checkpoint against the repo's SHA256SUMS when reachable."""
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        return False
    try:
        manifest = Path(
            hf_hub_download(repo_id=REPO_ID, filename="SHA256SUMS", local_dir=str(target.parent))
        )
        expected = None
        for line in manifest.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[-1].lstrip("*") == CHECKPOINT:
                expected = parts[0].lower()
                break
    except Exception:  # noqa: BLE001 - checksum is a bonus, not a gate
        return False

    if not expected:
        print("checksum: no entry for the checkpoint in SHA256SUMS")
        return False

    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    matches = digest == expected
    print(f"checksum: {'match' if matches else 'MISMATCH'} ({digest[:12]}…)")
    return matches


# -- source walking ---------------------------------------------------------


def expand_source(raw: Path) -> tuple[list[Path], list[Path]]:
    if raw.is_file():
        suffix = raw.suffix.lower()
        if suffix in IMAGE_SUFFIXES:
            return [raw], []
        if suffix in VIDEO_SUFFIXES:
            return [], [raw]
        raise SystemExit(f"unsupported file type: {raw.suffix}")
    if raw.is_dir():
        files = sorted(path for path in raw.rglob("*") if path.is_file())
        images = [path for path in files if path.suffix.lower() in IMAGE_SUFFIXES]
        videos = [path for path in files if path.suffix.lower() in VIDEO_SUFFIXES]
        return images, videos
    raise SystemExit(f"source not found: {raw}")


# -- annotation -------------------------------------------------------------


def annotate(image: np.ndarray, detections: list[Detection], confirmed: set[str]) -> np.ndarray:
    canvas = image.copy()
    height, width = canvas.shape[:2]
    for detection in detections:
        colour = (60, 60, 220) if detection.event_type == "fire" else (180, 190, 200)
        for box in detection.bounding_boxes:
            p1 = (int(box.x1 * width), int(box.y1 * height))
            p2 = (int(box.x2 * width), int(box.y2 * height))
            cv2.rectangle(canvas, p1, p2, colour, 2)
            caption = f"{detection.event_type} {detection.confidence:.2f}"
            cv2.putText(
                canvas,
                caption,
                (p1[0], max(14, p1[1] - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                colour,
                2,
                cv2.LINE_AA,
            )
    if detections:
        present = {item.event_type for item in detections}
        banner = " / ".join(sorted(present)).upper()
        if present & confirmed:
            banner += "  CONFIRMED"
        cv2.rectangle(canvas, (0, 0), (width, 30), (18, 19, 20), -1)
        cv2.putText(
            canvas, banner, (10, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (240, 242, 244), 1, cv2.LINE_AA
        )
    return canvas


def summarise(detections: list[Detection], elapsed_ms: list[float]) -> dict:
    per_event: dict[str, dict[str, float]] = {}
    for detection in detections:
        bucket = per_event.setdefault(
            detection.event_type, {"detections": 0, "max_confidence": 0.0, "boxes": 0}
        )
        bucket["detections"] += 1
        bucket["max_confidence"] = round(max(bucket["max_confidence"], detection.confidence), 4)
        bucket["boxes"] += len(detection.bounding_boxes)
    return {
        "events": per_event,
        "frames_with_detection": len({(d.camera_id, d.timestamp) for d in detections}),
        "avg_latency_ms": round(sum(elapsed_ms) / len(elapsed_ms), 1) if elapsed_ms else None,
    }


# -- runs -------------------------------------------------------------------


def run_image(
    detector: FireSmokeDetector, path: Path, out_dir: Path, save: bool
) -> tuple[list[Detection], list[float]]:
    image = cv2.imread(str(path))
    if image is None:
        raise InferenceError(f"cannot read image {path}")
    frame = Frame(camera_id=path.stem, index=1, captured_at=time.monotonic(), image=image)
    started = time.perf_counter()
    detections = detector.detect(frame, observed_at=datetime.now(UTC))
    elapsed = (time.perf_counter() - started) * 1000
    _report(path, detections)
    if save:
        out_dir.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out_dir / f"{path.stem}_annotated.jpg"), annotate(image, detections, set()))
    return detections, [elapsed]


def run_video(
    detector: FireSmokeDetector,
    path: Path,
    out_dir: Path,
    *,
    stride: int,
    save: bool,
    limit: int | None,
    policy: TemporalPolicy,
) -> tuple[list[Detection], list[float], list[dict]]:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise InferenceError(f"cannot open video {path}")

    fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    writer = None
    if save:
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / f"{path.stem}_annotated.mp4"
        output_fps = max(1.0, fps / max(1, stride))
        if width <= 0 or height <= 0:
            print(f"{path.name}: unknown frame size, skipping annotated output")
        else:
            writer = cv2.VideoWriter(
                str(target), cv2.VideoWriter.fourcc(*"mp4v"), output_fps, (width, height)
            )
            print(f"writing {target}")

    filter_ = TemporalFilter(policy)
    collected: list[Detection] = []
    elapsed: list[float] = []
    confirmed: list[dict] = []
    frame_index = 0
    sampled = 0

    try:
        while True:
            ok, image = capture.read()
            if not ok:
                break
            frame_index += 1
            if frame_index % stride != 0:
                continue
            if limit is not None and sampled >= limit:
                break
            sampled += 1

            frame = Frame(
                camera_id=path.stem, index=frame_index, captured_at=time.monotonic(), image=image
            )
            started = time.perf_counter()
            detections = detector.detect(frame, observed_at=datetime.now(UTC))
            elapsed.append((time.perf_counter() - started) * 1000)
            collected.extend(detections)

            events = filter_.update(detections)
            for event in events:
                confirmed.append(event.to_dict())
                print(
                    f"  t={frame_index / fps:6.2f}s  CONFIRMED {event.event_type} "
                    f"conf={event.confidence:.2f} hits={event.hits}"
                )

            if writer is not None:
                names = {item.event_type for item in events}
                writer.write(annotate(image, detections, names))
    finally:
        capture.release()
        if writer is not None:
            writer.release()

    print(f"{path.name}: {sampled} sampled frames of ~{total or '?'} (stride {stride})")
    return collected, elapsed, confirmed


def _report(path: Path, detections: list[Detection]) -> None:
    if not detections:
        print(f"{path.name}: no fire/smoke above threshold")
        return
    for detection in detections:
        print(
            f"{path.name}: {detection.event_type} conf={detection.confidence:.3f} "
            f"boxes={len(detection.bounding_boxes)} "
            f"model={detection.model_name}@{detection.model_version}"
        )


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="image, video or directory")
    parser.add_argument("--model", type=Path, default=settings.fire_model_path)
    parser.add_argument("--imgsz", type=int, default=settings.fire_imgsz)
    parser.add_argument("--conf", type=float, help="override both fire and smoke thresholds")
    parser.add_argument("--device", default=settings.detection_device)
    parser.add_argument("--stride", type=int, default=5, help="sample every Nth video frame")
    parser.add_argument("--limit", type=int, default=None, help="frames per video")
    parser.add_argument("--save", action="store_true", help="write annotated output")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "out" / "fire_inference")
    parser.add_argument("--download", action="store_true", help="fetch the checkpoint and exit")
    args = parser.parse_args(argv)

    if args.download:
        return download_checkpoint(args.model)
    if args.source is None:
        parser.error("--source is required unless --download is used")

    thresholds = (
        {"fire": args.conf, "smoke": args.conf}
        if args.conf is not None
        else {"fire": settings.fire_confidence, "smoke": settings.smoke_confidence}
    )
    detector = FireSmokeDetector(
        args.model,
        model_name=settings.fire_model_name,
        imgsz=args.imgsz,
        thresholds=thresholds,
        device=args.device,
    )

    try:
        images, videos = expand_source(args.source)
    except SystemExit as exc:
        print(exc, file=sys.stderr)
        return 4

    if not images and not videos:
        print(f"no supported media under {args.source}", file=sys.stderr)
        return 4

    policy = TemporalPolicy(
        min_hits=settings.detection_confirm_hits,
        window=settings.detection_window,
        cooldown_seconds=settings.detection_cooldown_seconds,
        min_confidence=min(thresholds.values()),
    )

    all_detections: list[Detection] = []
    latencies: list[float] = []
    confirmed: list[dict] = []
    failures = 0

    try:
        for image in images:
            found, times = run_image(detector, image, args.out, args.save)
            all_detections.extend(found)
            latencies.extend(times)
        for video in videos:
            found, times, events = run_video(
                detector,
                video,
                args.out,
                stride=max(1, args.stride),
                save=args.save,
                limit=args.limit,
                policy=policy,
            )
            all_detections.extend(found)
            latencies.extend(times)
            confirmed.extend(events)
    except DetectorUnavailable as exc:
        print(f"\nmodel unavailable: {exc}", file=sys.stderr)
        print(
            "download it with: uv run python scripts/run_fire_inference.py --download",
            file=sys.stderr,
        )
        return 2
    except InferenceError as exc:
        failures += 1
        print(f"\ninference error: {exc}", file=sys.stderr)
        return 3

    summary = summarise(all_detections, latencies)
    summary["confirmed_events"] = confirmed
    summary["model"] = {
        "name": settings.fire_model_name,
        "version": detector.version,
        "path": str(args.model),
        "license": "AGPL-3.0 (community pretrained checkpoint)",
        "classes": detector.health()["classes"],
    }
    summary["failures"] = failures
    print("\n" + json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
