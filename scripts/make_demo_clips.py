"""Generate synthetic CCTV clips so the pipeline runs with no camera and no
downloads.

    uv run python scripts/make_demo_clips.py

Output: data/samples/<kind>/<kind>_demo.mp4 (looped by the sample camera
registration script). The scenes are deliberately simple: this is test footage
for plumbing, not an evaluation dataset.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "samples"
W, H, FPS, SECONDS = 960, 540, 25, 10.0

Person = tuple[float, float, float]  # x, hip y, scale

INK = (230, 232, 233)
DIM = (150, 155, 160)


def fourcc() -> int:
    if hasattr(cv2.VideoWriter, "fourcc"):
        return cv2.VideoWriter.fourcc(*"mp4v")
    return cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]


def writer_for(path: Path) -> cv2.VideoWriter:
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(path), fourcc(), FPS, (W, H))
    if not writer.isOpened():
        raise SystemExit(f"could not open video writer for {path}")
    return writer


def chrome(frame: np.ndarray, label: str, t: float) -> None:
    cv2.rectangle(frame, (0, 0), (W, 28), (18, 19, 20), -1)
    cv2.putText(frame, label, (10, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.45, INK, 1, cv2.LINE_AA)
    cv2.putText(
        frame,
        f"T+{t:05.2f}",
        (W - 92, 19),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (120, 200, 140),
        1,
        cv2.LINE_AA,
    )
    cv2.circle(frame, (W - 16, 14), 4, (52, 52, 201), -1)


def stick_figure(
    frame: np.ndarray,
    x: float,
    hip_y: float,
    scale: float,
    *,
    phase: float = 0.0,
    angle: float = 0.0,
    arm: float = 0.0,
    colour: tuple[int, int, int] = INK,
) -> None:
    """A blocky person. `angle` rotates the whole body around the hip."""
    hip = np.array([x, hip_y], dtype=np.float64)
    swing = math.sin(phase) * 26 * scale
    points = {
        "neck": (x, hip_y - 58 * scale),
        "head": (x, hip_y - 76 * scale),
        "lhip": (x - 9 * scale, hip_y),
        "rhip": (x + 9 * scale, hip_y),
        "lfoot": (x - 9 * scale + swing, hip_y + 70 * scale),
        "rfoot": (x + 9 * scale - swing, hip_y + 70 * scale),
        "lhand": (x - 30 * scale - arm, hip_y - 26 * scale),
        "rhand": (x + 30 * scale + arm, hip_y - 26 * scale),
    }
    if angle:
        rad = math.radians(angle)
        rot = np.array([[math.cos(rad), -math.sin(rad)], [math.sin(rad), math.cos(rad)]])
        points = {
            key: tuple((np.array(value) - hip) @ rot.T + hip) for key, value in points.items()
        }

    def p(name: str) -> tuple[int, int]:
        return int(points[name][0]), int(points[name][1])

    cv2.line(frame, p("neck"), p("lhip"), colour, 5, cv2.LINE_AA)
    cv2.line(frame, p("neck"), p("rhip"), colour, 5, cv2.LINE_AA)
    cv2.line(frame, p("lhip"), p("lfoot"), colour, 4, cv2.LINE_AA)
    cv2.line(frame, p("rhip"), p("rfoot"), colour, 4, cv2.LINE_AA)
    cv2.line(frame, p("neck"), p("lhand"), colour, 3, cv2.LINE_AA)
    cv2.line(frame, p("neck"), p("rhand"), colour, 3, cv2.LINE_AA)
    cv2.circle(frame, p("head"), int(11 * scale), colour, -1, cv2.LINE_AA)


def corridor(t: float) -> np.ndarray:
    frame = np.full((H, W, 3), (30, 32, 35), np.uint8)
    horizon = int(H * 0.42)
    cv2.rectangle(frame, (0, horizon), (W, H), (50, 52, 55), -1)
    vp = (W // 2, horizon)
    for x in range(-W, 2 * W, 140):
        cv2.line(frame, (x, H), vp, (68, 71, 75), 1, cv2.LINE_AA)
    for y in range(horizon, H, 54):
        cv2.line(frame, (0, y), (W, y), (44, 46, 49), 1, cv2.LINE_AA)
    cv2.rectangle(frame, (W - 250, horizon - 110), (W - 90, horizon + 120), (24, 25, 27), -1)
    cv2.rectangle(frame, (W - 250, horizon - 110), (W - 90, horizon + 120), (64, 67, 70), 1)
    # A ceiling light that flickers once: a classic source of fire false positives.
    brightness = 60 if 6.0 < t < 6.4 else 255
    cv2.ellipse(
        frame, (W // 3, horizon - 40), (90, 26), 0, 0, 360, (brightness, brightness, 240), -1
    )
    x = 90 + (t / SECONDS) * (W - 260)
    stick_figure(frame, x, H * 0.60, 1.5, phase=t * 7.0)
    return frame


def fall(t: float) -> np.ndarray:
    frame = corridor(t)
    cv2.rectangle(frame, (0, 0), (W, H), (20, 22, 24), -1)
    cv2.rectangle(frame, (0, H - 120), (W, H), (60, 62, 65), -1)
    for x in range(0, W, 90):
        cv2.line(frame, (x, H - 120), (x + 40, H), (48, 50, 52), 1)
    cv2.rectangle(frame, (120, 120), (300, H - 120), (38, 40, 43), -1)
    x = 260 + min(t, 4.0) * 55
    angle = 0.0 if t < 4.0 else min(88.0, (t - 4.0) * 110)
    stick_figure(frame, x, H * 0.55, 1.7, phase=t * 6 if t < 4 else 0, angle=angle)
    if t > 5.2:
        cv2.putText(
            frame, "PERSON DOWN", (30, H - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (60, 60, 210), 2
        )
    return frame


def fight(t: float) -> np.ndarray:
    shake_x = int(math.sin(t * 23) * 2)
    frame = np.full((H, W, 3), (26, 28, 30), np.uint8)
    cv2.rectangle(frame, (0, H - 150), (W, H), (54, 56, 58), -1)
    for y in range(H - 150, H, 30):
        cv2.line(frame, (0, y), (W, y), (44, 46, 48), 1)
    cx = W // 2 + shake_x
    swing = math.sin(t * 9.0) * 40
    stick_figure(frame, cx - 60, H * 0.60, 1.5, arm=swing, phase=0.4)
    stick_figure(frame, cx + 60, H * 0.60, 1.5, arm=-swing, phase=2.2)
    if 2.5 < t < 8.0:
        cv2.circle(frame, (cx, H // 2), 60 + int(8 * math.sin(t * 13)), (40, 40, 170), 2)
    return frame


def fire(t: float) -> np.ndarray:
    rng = random.Random(int(t * 25))
    frame = np.full((H, W, 3), (18, 20, 24), np.uint8)
    cv2.rectangle(frame, (0, H - 90), (W, H), (44, 46, 48), -1)
    base_x, base_y = int(W * 0.62), H - 110
    # smoke
    for i in range(7):
        y = base_y - ((t * 40 + i * 55) % 320)
        radius = 40 + i * 6
        overlay = frame.copy()
        cv2.circle(overlay, (base_x - 30 + i * 8, int(y)), radius, (72, 74, 78), -1)
        cv2.addWeighted(overlay, 0.18, frame, 0.82, 0, frame)
    # flames
    for i in range(9):
        fx = base_x - 70 + i * 16 + rng.randint(-5, 5)
        height = 60 + rng.randint(0, 55)
        tip = (fx, base_y - height)
        left = (fx - 22, base_y)
        right = (fx + 22, base_y)
        cv2.fillPoly(frame, [np.array([tip, left, right])], (30, 120, 230))
        cv2.fillPoly(
            frame,
            [np.array([(fx, base_y - height // 2), (fx - 9, base_y), (fx + 9, base_y)])],
            (40, 190, 250),
        )
    glow = frame.copy()
    cv2.circle(glow, (base_x, base_y - 40), 170, (30, 90, 190), -1)
    cv2.addWeighted(glow, 0.25, frame, 0.75, 0, frame)
    return frame


def accident(t: float) -> np.ndarray:
    frame = np.full((H, W, 3), (38, 40, 42), np.uint8)
    road_top, road_bottom = int(H * 0.30), int(H * 0.80)
    cv2.rectangle(frame, (0, road_top), (W, road_bottom), (60, 62, 64), -1)
    for x in range(-100, W + 100, 120):
        shift = int((t * 60) % 120)
        cv2.rectangle(
            frame, (x + shift, H // 2 - 4), (x + shift + 60, H // 2 + 4), (200, 205, 210), -1
        )
    cv2.line(frame, (0, road_top), (W, road_top), (210, 214, 218), 2)
    cv2.line(frame, (0, road_bottom), (W, road_bottom), (210, 214, 218), 2)
    approach = min(t / 5.5, 1.0)
    left_x = int(120 + approach * (W // 2 - 180))
    right_x = int(W - 160 - approach * (W // 2 - 180))
    cv2.rectangle(frame, (left_x, H // 2 - 44), (left_x + 150, H // 2 + 6), (52, 52, 170), -1)
    angle = 0 if t < 5.6 else min(35.0, (t - 5.6) * 60)
    right = np.array(
        [
            [right_x, H // 2 - 10],
            [right_x + 150, H // 2 - 10],
            [right_x + 150, H // 2 + 40],
            [right_x, H // 2 + 40],
        ],
        dtype=np.float32,
    )
    centre = right.mean(axis=0)
    rot = cv2.getRotationMatrix2D((float(centre[0]), float(centre[1])), -angle, 1.0)
    cv2.fillPoly(
        frame, [np.round(right @ rot[:, :2].T + rot[:, 2]).astype(np.int32)], (40, 150, 200)
    )
    if t > 5.6:
        for _ in range(9):
            cv2.circle(
                frame,
                (int(centre[0]) + rng.randint(-40, 40), int(centre[1]) + rng.randint(-20, 20)),
                rng.randint(1, 3),
                (60, 180, 240),
                -1,
            )
        cv2.putText(
            frame, "COLLISION", (30, H - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (60, 60, 210), 2
        )
    return frame


SCENES: dict[str, Callable[[float], np.ndarray]] = {
    "corridor": corridor,
    "fall": fall,
    "fight": fight,
    "fire": fire,
    "accident": accident,
}

rng = random.Random(7)


def render(kind: str, scene: Callable[[float], np.ndarray]) -> Path:
    path = OUT / kind / f"{kind}_demo.mp4"
    writer = writer_for(path)
    total = int(FPS * SECONDS)
    try:
        for index in range(total):
            t = index / FPS
            frame = scene(t)
            chrome(frame, f"CAM-SIM/{kind.upper()}", t)
            writer.write(frame)
    finally:
        writer.release()
    return path


def main() -> None:
    for kind, scene in SCENES.items():
        path = render(kind, scene)
        size_mb = path.stat().st_size / (1024 * 1024)
        print(f"{kind:9s} {path.relative_to(ROOT)}  {size_mb:.1f} MB")


if __name__ == "__main__":
    main()
