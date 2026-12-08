"""Register the generated sample clips as cameras.

    uv run python scripts/register_samples.py

Idempotent: re-running updates the existing rows instead of duplicating them.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.crypto import encrypt_secret  # noqa: E402
from app.db.models import Camera  # noqa: E402
from app.db.session import SessionLocal, init_db  # noqa: E402
from sqlalchemy import select  # noqa: E402

SAMPLES = ROOT / "data" / "samples"

MODULES = {
    "corridor": {"fall": True, "violence": True, "panic": True},
    "fall": {"fall": True},
    "fight": {"violence": True, "panic": True},
    "fire": {"fire_smoke": True},
    "accident": {"accident": True},
}

ZONES = {
    "corridor": "Corridor",
    "fall": "Stairwell",
    "fight": "Entrance",
    "fire": "Storage",
    "accident": "Parking",
}


def main() -> None:
    if not SAMPLES.is_dir():
        raise SystemExit("no samples found; run scripts/make_demo_clips.py first")

    init_db()
    registered = 0
    with SessionLocal() as db:
        for kind in MODULES:
            clip = SAMPLES / kind / f"{kind}_demo.mp4"
            if not clip.is_file():
                print(f"skip {kind}: {clip.relative_to(ROOT)} missing")
                continue

            name = f"CAM-SIM-{kind.upper()}"
            relative = clip.relative_to(ROOT).as_posix()
            camera = db.scalar(select(Camera).where(Camera.name == name))
            if camera is None:
                camera = Camera(name=name, location="Simulation", zone=ZONES[kind])
                db.add(camera)

            camera.location = "Simulation"
            camera.floor = "0"
            camera.zone = ZONES[kind]
            camera.source_type = "file"
            camera.stream_url_enc = encrypt_secret(relative)
            camera.loop = True
            camera.fps_target = 10
            camera.modules = MODULES[kind]
            camera.is_enabled = True
            registered += 1
            print(f"{name:18s} <- {relative}")

        db.commit()
    print(f"{registered} sample camera(s) registered")


if __name__ == "__main__":
    main()
