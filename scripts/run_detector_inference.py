"""Run one detector plugin on an image or video and report what it found.

    uv run python scripts/run_detector_inference.py --module fall --source data/samples/fall
    uv run python scripts/run_detector_inference.py --module violence --source clip.mp4 --fps 4
    uv run python scripts/run_detector_inference.py --module accident --source clip.mp4 --save

This is the validation harness, not the live pipeline: it feeds the plugin at a
requested sampling rate and reports raw detections separately from temporal
confirmation, exactly like `run_fire_inference.py` does for fire.

Exit codes: 0 ok, 2 model unavailable, 3 inference error, 4 bad source.
"""

from __future__ import annotations

import argparse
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
from app.detection.accident import AccidentDetector  # noqa: E402
from app.detection.base import Detection, DetectorUnavailable, InferenceError  # noqa: E402
from app.detection.fall import FallDetector  # noqa: E402
from app.detection.fire import FireSmokeDetector  # noqa: E402
from app.detection.temporal import TemporalFilter, TemporalPolicy  # noqa: E402
from app.detection.violence import ViolenceDetector  # noqa: E402
from app.ingest.frame import Frame  # noqa: E402

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv", ".m4v"}
MODULES = ("fire_smoke", "fall", "violence", "accident")
COLOURS = {
    "fire": (60, 60, 220),
    "smoke": (170, 180, 190),
    "fall": (40, 170, 240),
    "violence": (60, 60, 230),
    "accident": (40, 200, 240),
}


def build(module: str, settings, args) -> object:
    if module == "fire_smoke":
        return FireSmokeDetector.from_settings(settings)
    if module == "fall":
        return FallDetector(
            args.model or settings.fall_model_dir,
            model_name=settings.fall_model_name,
            confidence=args.conf if args.conf is not None else settings.fall_confidence,
            device=settings.detection_device,
        )
    if module == "violence":
        return ViolenceDetector(
            args.model or settings.violence_model_path,
            model_name=settings.violence_model_name,
            confidence=args.conf if args.conf is not None else settings.violence_confidence,
            num_frames=settings.violence_num_frames,
            frame_size=settings.violence_frame_size,
            classify_interval_seconds=(
                args.violence_interval
                if args.violence_interval is not None
                else settings.violence_classify_interval_seconds
            ),
            hold_seconds=settings.violence_hold_seconds,
            device=settings.detection_device,
        )
    if module == "accident":
        return AccidentDetector(
            args.model or settings.accident_model_path,
            model_name=settings.accident_model_name,
            imgsz=settings.accident_imgsz,
            confidence=args.conf if args.conf is not None else settings.accident_confidence,
            device=settings.detection_device,
        )
    raise ValueError(module)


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


def annotate(image: np.ndarray, detections: list[Detection], confirmed: set[str]) -> np.ndarray:
    canvas = image.copy()
    height, width = canvas.shape[:2]
    for detection in detections:
        colour = COLOURS.get(detection.event_type, (200, 200, 200))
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
            canvas,
            banner,
            (10, 21),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (240, 242, 244),
            1,
            cv2.LINE_AA,
        )
    return canvas


def report(path: Path, detections: list[Detection], latency_ms: float, index: int) -> None:
    if not detections:
        return
    for detection in detections:
        print(
            f"  {path.name} frame={index} {detection.event_type} "
            f"conf={detection.confidence:.3f} boxes={len(detection.bounding_boxes)} "
            f"latency={latency_ms:.0f}ms"
        )


def run_image(
    detector, path: Path, out_dir: Path, save: bool
) -> tuple[list[Detection], list[float]]:
    image = cv2.imread(str(path))
    if image is None:
        raise InferenceError(f"cannot read image {path}")
    frame = Frame(camera_id=path.stem, index=1, captured_at=time.monotonic(), image=image)
    started = time.perf_counter()
    found = detector.detect(frame, observed_at=datetime.now(UTC))
    elapsed = (time.perf_counter() - started) * 1000
    report(path, found, elapsed, 1)
    if save:
        out_dir.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out_dir / f"{path.stem}_annotated.jpg"), annotate(image, found, set()))
    return found, [elapsed]


def run_video(
    detector,
    path: Path,
    out_dir: Path,
    *,
    fps: float,
    limit: int | None,
    save: bool,
    policy: TemporalPolicy,
) -> tuple[list[Detection], list[float], list[dict]]:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise InferenceError(f"cannot open video {path}")

    source_fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, int(round(source_fps / max(0.1, fps))))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))

    writer = None
    if save and width > 0 and height > 0:
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / f"{path.stem}_annotated.mp4"
        writer = cv2.VideoWriter(str(target), cv2.VideoWriter.fourcc(*"mp4v"), fps, (width, height))
        print(f"writing {target}")

    filter_ = TemporalFilter(policy)
    collected: list[Detection] = []
    latencies: list[float] = []
    confirmed: list[dict] = []
    index = 0
    sampled = 0

    try:
        while True:
            ok, image = capture.read()
            if not ok or (limit is not None and sampled >= limit):
                break
            index += 1
            if index % step != 0:
                continue
            sampled += 1
            frame = Frame(
                camera_id=path.stem, index=index, captured_at=time.monotonic(), image=image
            )
            started = time.perf_counter()
            found = detector.detect(frame, observed_at=datetime.now(UTC))
            elapsed = (time.perf_counter() - started) * 1000
            latencies.append(elapsed)
            collected.extend(found)
            report(path, found, elapsed, index)

            events = filter_.update(found)
            for event in events:
                confirmed.append(event.to_dict())
                print(
                    f"  t={index / source_fps:6.2f}s CONFIRMED {event.event_type} "
                    f"conf={event.confidence:.2f} hits={event.hits}"
                )

            if writer is not None:
                writer.write(annotate(image, found, {event.event_type for event in events}))
    finally:
        capture.release()
        if writer is not None:
            writer.release()

    print(f"{path.name}: {sampled} sampled frames at {fps:g}/s (source {source_fps:g} fps)")
    return collected, latencies, confirmed


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", choices=[*MODULES, "all"], default="all")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--model", type=Path, default=None)
    parser.add_argument("--conf", type=float, default=None)
    parser.add_argument("--fps", type=float, default=2.0, help="frames per second to sample")
    parser.add_argument("--limit", type=int, default=None, help="sampled frames per video")
    parser.add_argument(
        "--violence-interval",
        type=float,
        default=None,
        help="seconds between clip classifications (0 = every frame once buffered)",
    )
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "out" / "detector_inference")
    args = parser.parse_args(argv)

    try:
        images, videos = expand_source(args.source)
    except SystemExit as exc:
        print(exc, file=sys.stderr)
        return 4
    if not images and not videos:
        print(f"no supported media under {args.source}", file=sys.stderr)
        return 4

    modules = list(MODULES) if args.module == "all" else [args.module]
    if args.module == "violence" and images:
        print("violence is a 16-frame clip classifier; run it on a video", file=sys.stderr)
        return 4

    summaries: dict[str, dict] = {}
    code = 0
    for module in modules:
        detector = build(module, settings, args)
        policy = TemporalPolicy(
            min_hits=settings.detection_confirm_hits,
            window=settings.detection_window,
            cooldown_seconds=settings.detection_cooldown_seconds,
            min_confidence=detector.confidence
            if hasattr(detector, "confidence")
            else settings.fire_confidence,
        )
        collected: list[Detection] = []
        latencies: list[float] = []
        confirmed: list[dict] = []
        try:
            for image in images:
                found, times = run_image(detector, image, args.out / module, args.save)
                collected.extend(found)
                latencies.extend(times)
            for video in videos:
                found, times, events = run_video(
                    detector,
                    video,
                    args.out / module,
                    fps=args.fps,
                    limit=args.limit,
                    save=args.save,
                    policy=policy,
                )
                collected.extend(found)
                latencies.extend(times)
                confirmed.extend(events)
        except DetectorUnavailable as exc:
            print(f"\n{module}: model unavailable: {exc}", file=sys.stderr)
            code = 2
        except InferenceError as exc:
            print(f"\n{module}: inference error: {exc}", file=sys.stderr)
            code = 3
        summaries[module] = {
            "detections": len(collected),
            "confirmed_events": confirmed,
            "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else None,
            "model": {
                "name": detector.model_name,
                "version": detector.version,
                "path": str(
                    getattr(detector, "model_path", None) or getattr(detector, "weights_path", "")
                ),
                "classes": detector.health()["classes"],
            },
        }

    print("\n" + json.dumps(summaries, indent=2, default=str))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
