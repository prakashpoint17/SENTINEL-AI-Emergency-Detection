# Fall checkpoint

`nano/model.safetensors` is **not committed** — `*.safetensors` is git-ignored.
Fetch the three files once per machine:

```powershell
uv run python scripts/download_detection_models.py --fall
```

That writes `config.json`, `preprocessor_config.json` and `model.safetensors` here
and records their SHA-256 in `nano/SHA256SUMS`.

- Repository: https://huggingface.co/Simuletic/fall-detector
- Variant: D-FINE nano (15 MB, CPU-friendly)
- Classes: `person`, `fallen_person` (read from the checkpoint, not hard-coded)
- Licence: **CC-BY-NC-4.0 — non-commercial use only**
- Provenance: community model trained on synthetic CCTV-style images, tested by
  its authors on real staged footage (GMDCSA-24, CAUCAFall). **Not** trained or
  evaluated on this platform's CCTV. See `docs/DETECTION.md`.

Only `fallen_person` produces a `fall` event. To use different weights, point
`FALL_MODEL_DIR` at a folder with the same layout and restart the API.
