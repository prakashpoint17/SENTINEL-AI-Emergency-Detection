# Fire / smoke checkpoint

`joint_yolo.pt` is **not committed** — `*.pt` is git-ignored, and the checkpoint is
AGPL-3.0 licenced. Fetch it once per machine:

```powershell
uv run python scripts/download_detection_models.py --fire
```

That places `joint_yolo.pt` here and verifies it against the repository's
`SHA256SUMS`. `scripts/run_fire_inference.py --download` does the same for fire
alone.

- Repository: https://huggingface.co/SavithaVijayarangan/wildfire-edge-sentinel-detector
- Classes: `smoke`, `fire` (read from the checkpoint, not hard-coded)
- Licence: AGPL-3.0
- Provenance: community model trained on D-Fire + lookout-tower footage, **not** on
  this platform's CCTV. See `docs/DETECTION.md`.

To use a different checkpoint, point `FIRE_MODEL_PATH` at it and restart the API
(or call `FireSmokeDetector.reload()`).
