# PROJECT INSTRUCTIONS — AI-Based Emergency Situation Detection from CCTV

## 1. Project Identity

Project: AI-Based Emergency Situation Detection from CCTV

Project directory: `emergency_detector_cctv`

Objective: Develop an AI-powered CCTV monitoring and emergency detection web application that detects dangerous situations from live CCTV streams and uploaded videos, verifies potential incidents, generates evidence and alerts control-room operators.

This is a real software engineering project, not just an AI model demonstration.

## 2. Core Detection Modules

Implement these detection modules:

1. Fire and smoke detection.
2. Human fall and collapse detection.
3. Physical violence and fight detection.
4. Road traffic accident detection.
5. Abnormal crowd movement and panic detection.

Support:
- Live CCTV streams using RTSP/IP cameras.
- Uploaded video analysis.
- Multiple simultaneous camera feeds.
- Detection event history.
- Incident verification.
- Evidence snapshots and video clips.

## 3. Technology Stack

### Frontend
- React
- TypeScript
- Vite
- Material UI
- Recharts
- Leaflet
- Axios
- WebSockets

### Backend
- Python
- FastAPI
- SQLAlchemy
- Pydantic
- PostgreSQL
- Alembic

### Computer Vision and AI
- PyTorch
- Ultralytics YOLO
- OpenCV
- YOLO Pose
- ByteTrack
- VideoMAE/X3D where appropriate
- Optical flow and temporal motion analysis

### Background Processing
- Redis
- Celery
- FFmpeg
- MediaMTX

### AI Agent Workflow
- LangGraph
- LLM-based incident summarisation and assistance
- Tool-based incident retrieval and reporting

### Infrastructure
- Docker
- MinIO or AWS S3
- NGINX
- Prometheus/Grafana where appropriate

## 4. Architecture

Use a modular monolith architecture with asynchronous AI workers.

Pipeline:

CCTV / Uploaded Video
→ Video Ingestion
→ Frame Extraction
→ Detection Plugin Registry
→ AI Detection Models
→ Temporal Verification
→ Incident Creation
→ Evidence Generation
→ Notification Service
→ Control Room Dashboard

Use separate detection plugins for each emergency category.

Each plugin should expose a consistent interface for loading its model, detecting objects/events, verifying detections and returning normalised results.

Do not couple all detection modules into one large script.

## 5. Detection Responsibilities

### Fire and Smoke
Use a fire/smoke detection model or a clearly labelled heuristic prototype.
Support confidence thresholds and temporal verification.

### Fall Detection
Use human pose estimation and temporal body-position analysis.
Do not classify every person lying or sitting on the floor as a fall.

### Violence Detection
Use video-based action recognition and temporal verification.
Do not classify normal sports or friendly interactions as violence.

### Accident Detection
Combine vehicle detection, tracking, trajectory analysis and abnormal stopping/collision logic.
YOLO object detection alone is not sufficient to identify a road accident.

### Crowd Anomaly
Use optical flow, tracking and collective movement analysis.
Distinguish panic-like movement from normal jogging and organised sports.

## 6. LangGraph Responsibilities

Do not run an LLM on every video frame.

Computer vision models perform continuous detection.

LangGraph should process candidate incidents and assist with:
- Incident summarisation.
- Context retrieval.
- Severity recommendations.
- Incident routing suggestions.
- Human-approved notification workflows.
- Incident reporting.

Never allow an LLM to invent detections or independently make high-impact emergency dispatch decisions.

## 7. Web Application Pages

Build a professional control-room web application with:

1. Login and authentication.
2. Main dashboard.
3. Live camera monitoring.
4. Camera management.
5. Camera health monitoring.
6. Incident management.
7. Incident detail and evidence viewer.
8. Responder management.
9. Incident assignment and escalation.
10. Analytics and reports.
11. Model management.
12. Detection configuration.
13. User and role management.
14. Audit logs.
15. System health and monitoring.

Use role-based access:
- Admin
- Control Room Operator
- Responder

## 8. UI/UX Direction

Create a professional emergency control-room interface.

Design preferences:
- Light theme.
- Dark sidebar.
- Restrained red emergency accent.
- Clear incident severity indicators.
- High information density without clutter.
- Responsive layouts.
- Realistic CCTV video panels.
- Camera status indicators.
- Live incident updates.
- Readable charts and analytics.

Prioritise usability and operational clarity over decorative visuals.

## 9. Data and Evidence Management

Maintain separate records for:
- Detection events.
- Verified incidents.
- Evidence.
- Incident assignments.
- Notifications.
- Audit history.
- Camera health.
- Model versions and evaluation results.

Generate evidence snapshots and approximately 10-second incident clips using rolling video buffers where possible.

Use secure evidence storage and controlled access.

## 10. Current Dataset Organisation

Existing video categories in the project:

datasets/
  accident/
  corridor/
  fall/
  fight/
  fire/

Inspect the actual directory before assuming the files or annotations are complete.

Generated CCTV videos are synthetic test/demo footage. Keep them separate from real-world evaluation datasets.

Use positive and negative samples and maintain metadata, including event timestamps.

## 11. Development Rules

IMPORTANT:

- This project already exists. Continue the existing implementation.
- Never rebuild the project from scratch.
- Inspect the current repository before making changes.
- Preserve working code and existing architecture.
- Do not overwrite model weights, datasets, environment files or configuration without approval.
- Do not create duplicate modules or unnecessary dependencies.
- Keep frontend, backend, AI models and workers modular.
- Use environment variables for secrets and connection strings.
- Follow clean coding practices.
- Add tests for important functionality.
- Run relevant tests after modifications.
- Explain important architectural changes.
- Never claim a model is trained or accurate without evaluation evidence.
- Clearly distinguish pretrained models, fine-tuned models and heuristic prototypes.
- Check model and dataset licences before production use.
- Prefer incremental implementation over generating the entire application at once.

## 12. Development Roadmap

Milestone 1: Project setup, authentication, database and architecture.

Milestone 2: Video ingestion, frame processing and camera infrastructure.

Milestone 3: Detection plugin registry, shared YOLO perception, ByteTrack integration, fire/smoke detection and incident state management.

Milestone 4: Fall, violence and accident detection using pretrained models and temporal heuristics, with fine-tuning where justified.

Milestone 5: Crowd anomaly detection and multi-event verification.

Milestone 6: Dashboard, live monitoring and incident management.

Milestone 7: Evidence storage, notifications and incident workflows.

Milestone 8: LangGraph incident assistant and reporting.

Milestone 9: Testing, performance optimisation and deployment.

## 13. Immediate Instructions

First inspect the complete existing repository.

Identify:
- What is implemented.
- What is partially implemented.
- What is missing.
- Which models and model weights are present.
- Which datasets and generated videos are available.
- Existing frontend and backend structure.
- Existing database schema and migrations.
- Existing tests and their status.
- Current milestone and exact next task.

Produce a concise project status report and recommended next steps.

Do not modify any files during the initial inspection.

Wait for approval before implementing the next task.