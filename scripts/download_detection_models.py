"""Download the pretrained detector checkpoints used by the platform.

    uv run python scripts/download_detection_models.py --all
    uv run python scripts/download_detection_models.py --fall --violence
    uv run python scripts/download_detection_models.py --check

Weights are **not** committed to git (`backend/models/**` is ignored). Every file
is fetched from its public Hugging Face repository and hashed locally; the
SHA-256 manifest in each model folder is the identity shown as `model_version` in
the console.

Licences differ by model and matter:

* fire/smoke `joint_yolo.pt`  - AGPL-3.0 (community pretrained)
* fall `model.safetensors`    - CC-BY-NC-4.0 (non-commercial)
* violence `final_x3d_realtime.pt` - MIT
* accident `epoch61.pt`       - MIT

None of these checkpoints was trained on this platform's CCTV data. See
`docs/DETECTION.md` before deploying.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402

MODELS = ROOT / "backend" / "models"


def _hf_download(repo_id: str, filename: str, target: Path, *, force: bool) -> int:
    if target.is_file() and target.stat().st_size > 0 and not force:
        print(f"skip {target.relative_to(ROOT)} (already present)")
        return 0

    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        print("huggingface_hub is missing; run: uv add huggingface_hub", file=sys.stderr)
        return 2

    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {repo_id}/{filename}")
    try:
        cached = Path(hf_hub_download(repo_id=repo_id, filename=filename))
    except Exception as exc:  # noqa: BLE001 - network/auth/timeouts all surface here
        print(f"download failed: {exc}", file=sys.stderr)
        return 2

    if cached.resolve() != target.resolve():
        shutil.copy2(cached, target)
    print(f"saved {target.relative_to(ROOT)} ({target.stat().st_size / 1e6:.1f} MB)")
    return 0


def _write_manifest(folder: Path) -> None:
    lines = []
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS":
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"{digest}  {path.relative_to(folder).as_posix()}")
    if lines:
        (folder / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"wrote {folder.relative_to(ROOT)}/SHA256SUMS")


def download_fire(settings, *, force: bool) -> int:
    target = settings.fire_model_path
    if target.is_file() and not force:
        print(f"skip {target.relative_to(ROOT)} (already present)")
        return 0
    from run_fire_inference import download_checkpoint

    code = download_checkpoint(target)
    if code == 0:
        _write_manifest(target.parent)
    return code


def download_fall(settings, *, force: bool) -> int:
    """The fall package needs config.json, preprocessor_config.json and weights."""
    repo = "Simuletic/fall-detector"
    folder = settings.fall_model_dir
    files = ["config.json", "preprocessor_config.json", "model.safetensors"]
    code = 0
    for name in files:
        code = _hf_download(repo, f"nano/{name}", folder / name, force=force) or code
    if code == 0:
        _write_manifest(folder)
    print("licence: CC-BY-NC-4.0 - non-commercial use only")
    return code


def download_violence(settings, *, force: bool) -> int:
    repo = "visionlab-ai/school-violence-detection-models"
    code = _hf_download(
        repo,
        "final/final_x3d_realtime.pt",
        settings.violence_model_path,
        force=force,
    )
    if code == 0:
        _write_manifest(settings.violence_model_path.parent)
    print("licence: MIT")
    return code


def download_accident(settings, *, force: bool) -> int:
    repo = "Enos-123/traffic-accident-detection-yolo11x"
    code = _hf_download(repo, "weights/epoch61.pt", settings.accident_model_path, force=force)
    if code == 0:
        _write_manifest(settings.accident_model_path.parent)
    print("licence: MIT")
    return code


def check(settings) -> int:
    rows = [
        ("fire_smoke", settings.fire_model_path, "AGPL-3.0"),
        ("fall", settings.fall_model_dir / "model.safetensors", "CC-BY-NC-4.0"),
        ("violence", settings.violence_model_path, "MIT"),
        ("accident", settings.accident_model_path, "MIT"),
    ]
    missing = 0
    for module, path, licence in rows:
        state = "present" if path.is_file() else "MISSING"
        missing += 0 if path.is_file() else 1
        size = f"{path.stat().st_size / 1e6:.1f} MB" if path.is_file() else "-"
        print(f"{module:12s} {state:8s} {size:>10s}  {licence:15s} {path}")
    return 0 if missing == 0 else 1


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fire", action="store_true")
    parser.add_argument("--fall", action="store_true")
    parser.add_argument("--violence", action="store_true")
    parser.add_argument("--accident", action="store_true")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--force", action="store_true", help="re-download existing files")
    args = parser.parse_args(argv)

    if args.check:
        return check(settings)

    selected = {
        "fire": args.fire or args.all,
        "fall": args.fall or args.all,
        "violence": args.violence or args.all,
        "accident": args.accident or args.all,
    }
    if not any(selected.values()):
        parser.error("choose at least one of --fire --fall --violence --accident --all --check")

    code = 0
    if selected["fire"]:
        code = download_fire(settings, force=args.force) or code
    if selected["fall"]:
        code = download_fall(settings, force=args.force) or code
    if selected["violence"]:
        code = download_violence(settings, force=args.force) or code
    if selected["accident"]:
        code = download_accident(settings, force=args.force) or code
    print()
    check(settings)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
