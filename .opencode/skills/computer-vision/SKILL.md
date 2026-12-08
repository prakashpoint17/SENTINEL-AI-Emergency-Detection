---
name: computer-vision
description: Detection, pose, tracking and verification rules for the CCTV emergency detector. Use when writing YOLO inference, ByteTrack integration, ROI logic, camera health checks, or any OpenCV frame processing.
---

# computer-vision

## Model contract
- Stage 1 uses ONE shared perception pass per sampled frame. Never load a second YOLO inside a plugin.
- Base weights: `yolov8n.pt` (person/vehicle, COCO ids 0 and 2/3/5/7) and `yolov8n-pose.pt` (17 COCO keypoints).
- Fire/smoke uses a fine-tuned `fire_smoke.pt`; if absent, the plugin must return `disabled` and log, never crash the pipeline.
- Run via ONNX Runtime in production paths (`*_int8.onnx`), PyTorch only for training/export.

## Frame handling
- Decode in a dedicated blocking thread per camera (`cap.read()` must never run in the event loop).
- Always set `cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)` to avoid stale-frame lag.
- For RTSP set `OPENCV_FFMPEG_CAPTURE_OPTIONS=rtsp_transport;tcp`.
- Resize to 640 on the long edge for detection, keep a reference to the original for evidence.
- Convert BGR->RGB only at the model boundary; keep BGR everywhere else.

## Tracking
- Use Ultralytics `model.track(..., tracker="bytetrack.yaml", persist=True)`; do not reimplement association.
- Track ids are only stable per camera stream; never join tracks across cameras directly.
- Compute velocity from last N positions with timestamps, not from consecutive frames.

## Verification rules (keep deterministic)
- Fire: bbox luminance FFT, band energy 2-10 Hz vs DC, plus boundary non-rigidity, plus persistence.
- Fall: torso angle from vertical > 60 deg, hip-height ratio, descent velocity, sustained >= 1.2 s.
- Accident: pairwise vehicle overlap + deceleration spike + stationary > 3 s inside lane ROI.
- Violence/panic: dense-flow energy and direction entropy inside person boxes, minus global camera motion.
- Every threshold comes from plugin config, never a hardcoded literal.

## Camera health
- `fps` below target, `Laplacian` variance near zero (blocked lens), frame-diff near zero (frozen feed), low contrast (poor quality).
- Health checks must be cheap: run on the sampled frame, once every few seconds.

## Hygiene
- `cv2.setNumThreads(1)` and `torch.set_num_threads(2)` per worker process to avoid thread thrash.
- Bound every buffer; drop oldest frames under load instead of growing memory.
- Never claim mAP/precision numbers that were not measured on a named, cited dataset.
