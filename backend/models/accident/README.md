# Accident checkpoint

`epoch61.pt` is **not committed** — `*.pt` is git-ignored. Fetch it once per
machine:

```powershell
uv run python scripts/download_detection_models.py --accident
```

- Repository: https://huggingface.co/Enos-123/traffic-accident-detection-yolo11x
- File: `weights/epoch61.pt` (YOLO11x, 114 MB)
- Classes: `accident`, `vehicle` (read from `model.names`, not hard-coded)
- Licence: MIT
- Provenance: fine-tuned on a Roboflow traffic-accident dataset. The model card
  reports mAP@0.5 0.826 and accident recall 0.855. **Not** evaluated on this
  platform's CCTV. See `docs/DETECTION.md`.

Only `accident` opens an incident; `vehicle` is ignored. YOLO11x is heavy on CPU
(~1.0–1.7 s/frame here), so the plugin runs at most every
`ACCIDENT_MIN_INTERVAL_SECONDS` (default 3 s). To use different weights, point
`ACCIDENT_MODEL_PATH` at a compatible Ultralytics checkpoint and restart the API.
