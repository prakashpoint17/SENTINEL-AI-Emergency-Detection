# Milestones

Free-tier build, no AWS. One milestone at a time: implement, test, report.

## Status

| # | Milestone | Scope | Status |
|---|---|---|---|
| 0 | Bootstrap | uv env, config, repo layout, skills, `.env` | ✅ done |
| 1 | Foundation | JWT auth, RBAC, audit trail, camera registry, encrypted credentials, tests | ✅ done |
| 2 | Ingestion | RTSP/file/webcam adapters, ring buffer, reconnect, health, frame preview over WS | ⏳ next |
| 3 | Detection core | plugin registry, shared perception (YOLOv8n + pose + ByteTrack), fire/smoke plugin, incident FSM | ⏳ |
| 4 | Detectors | fall, accident, panic, violence baseline; stage-2/3 verification; dedup | ⏳ |
| 5 | Alerts & evidence | severity routing, Telegram/ntfy/email, 10 s clip, acknowledge/escalate workflow | ⏳ |
| 6 | Dashboard | camera wall, incident drawer, map, history, analytics, PDF reports | ⏳ |
| 7 | Admin & agents | plugin/model registry, health panel, LangGraph triage, copilot (Ollama) | ⏳ |
| 8 | Ship | Docker Compose, CI, docs, demo video, `v1.0.0` | ⏳ |

## Milestone 1 — what is implemented

- FastAPI app factory with lifespan (dirs → schema → seed), CORS, `/health`.
- JWT auth: access 15 min / refresh 7 days, rotation on refresh, bcrypt hashing.
- Roles `admin | operator | responder | viewer` with an explicit capability map.
- Audit log for login success/failure, logout, camera create/update/delete (actor, IP, meta).
- Camera registry: RTSP/file/webcam/screen/upload, zone/floor/contact, module and
  sensitivity JSON, per-camera enable flag.
- RTSP URLs encrypted at rest (Fernet) and returned masked (`rtsp://user:***@host/...`).
- 29 tests: auth lifecycle, RBAC matrix, credential encryption, validation, pagination.

## Free-tier substitutions

| Original | Used here | Why |
|---|---|---|
| AWS S3 | local `data/evidence` behind a storage interface | no cost |
| AWS EC2 / GPU | local machine; Colab/Kaggle for training | no GPU, no billing |
| Twilio SMS/voice | Telegram Bot + ntfy + dashboard siren | no free telephony |
| WhatsApp Business | Telegram | no Meta approval/fees |
| SendGrid | SMTP (Mailpit locally) | free |
| Managed Postgres | SQLite now, Postgres via Docker at milestone 8 | no install yet |

## Next actions

1. Milestone 2: source adapters + ring buffer + MediaMTX demo stream.
2. Install `ultralytics` + `onnxruntime` and export `yolov8n` / `yolov8n-pose` to ONNX INT8.
3. Decide the demo video inventory (4 clips: fire, fall, crash, fight).
