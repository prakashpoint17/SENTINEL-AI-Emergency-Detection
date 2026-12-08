# Violence checkpoint

`final_x3d_realtime.pt` is **not committed** — `*.pt` is git-ignored. Fetch it once
per machine:

```powershell
uv run python scripts/download_detection_models.py --violence
```

- Repository: https://huggingface.co/visionlab-ai/school-violence-detection-models
- File: `final/final_x3d_realtime.pt` (X3D-M, 16-frame clip classifier)
- Classes: `non_violence`, `violence` (binary head; output index 1 is violence)
- Licence: MIT
- Provenance: fine-tuned on RWF-2000. The model card reports F1 0.93 on the
  RWF-2000 validation split. **Not** evaluated on this platform's CCTV. See
  `docs/DETECTION.md`.

The checkpoint's state dict keys are prefixed with `backbone.`; the loader strips
that prefix before `load_state_dict(..., strict=True)`. To use different weights,
point `VIOLENCE_MODEL_PATH` at a compatible X3D-M checkpoint and restart the API.
