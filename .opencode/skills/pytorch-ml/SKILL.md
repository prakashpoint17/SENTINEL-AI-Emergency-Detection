---
name: pytorch-ml
description: Training, fine-tuning, ONNX export and evaluation of detection and action-recognition models. Use for YOLO training scripts, X3D/SlowFast/VideoMAE heads, dataset prep and metric reporting.
---

# pytorch-ml

## Hardware reality
- This machine is CPU-only (torch 2.4.1+cpu, 4 threads, 8 GB RAM). Training happens on Colab/Kaggle free GPU.
- Never start a full training run locally. Write the script, run 10 steps as a smoke test, then hand off.
- Export CPU-friendly artefacts: ONNX + dynamic INT8 quantization.

## Training scripts
- Keep each in `ml/train/<module>/train.py` with argparse: `--data`, `--epochs`, `--imgsz`, `--batch`, `--device`, `--seed`.
- Fixed seed and deterministic data order for reproducibility.
- Write `metrics.json` (mAP50, mAP50-95, precision, recall, per-class) next to the weights.
- Save `args.yaml` and dataset version/hash with the run.

## YOLO fine-tuning
- Fire: D-Fire or Roboflow YOLO-format set, `yolov8n`, imgsz 640, ~50 epochs, T4 ≈ 2-3 h.
- Validate with a held-out split; report `false alarms per camera-hour` on continuous footage, not just per-image mAP.
- Keep pretrained COCO weights for person/vehicle; never overwrite them with the fire model.

## Video classifiers
- X3D-M is the CPU-feasible option (~4M params); SlowFast-R50 and VideoMAE are GPU/async-only.
- Input contract: 16 frames, 112x112, normalized with the checkpoint's own stats.
- Fine-tune the classification head only first; unfreeze the backbone only if the head plateaus.
- If the violence dataset is unavailable, ship the motion-energy baseline and label it honestly.

## Export
```bash
yolo export model=ml/weights/fire_smoke.pt format=onnx imgsz=640 opset=12
python -m onnxruntime.quantization.quantize_dynamic --model fire_smoke.onnx --output fire_smoke_int8.onnx --weight_type QInt8
```
- Verify ONNX output against PyTorch on 20 frames; tolerate <= 1e-3 max abs difference before quantization.
- Record artefact path + sha256 in `model_versions`.

## Ethics and licences
- Ultralytics is AGPL-3.0; VideoMAE checkpoints are often CC BY-NC. State this in the README.
- No face recognition, no identity embeddings, no demographic inference.
- Never report fabricated metrics; if a number is not measured, write "not evaluated".
