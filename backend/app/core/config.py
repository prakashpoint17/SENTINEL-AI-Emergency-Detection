"""Application settings loaded from environment / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Emergency Detector CCTV"
    version: str = "0.1.0"
    environment: str = "dev"
    debug: bool = True
    api_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173"
    frontend_url: str = "http://localhost:5173"

    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    fernet_key: str = ""

    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'app.db').as_posix()}"

    data_dir: Path = BASE_DIR / "data"
    evidence_dir: Path = BASE_DIR / "data" / "evidence"
    evidence_retention_days: int = 14

    seed_password: str = "ChangeMe123!"
    seed_admin_email: str = "admin@demo.local"
    seed_operator_email: str = "operator@demo.local"
    seed_responder_email: str = "responder@demo.local"

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    ntfy_topic: str = ""
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "alerts@demo.local"
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_recipients: str = ""

    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:4b"

    # Ingestion (milestone 2). Disabled in tests so no worker threads run.
    ingest_enabled: bool = True
    ring_capacity: int = 60
    preview_fps: int = 8
    reconnect_max_seconds: int = 20

    # Detection (milestone 3). Checkpoints load lazily on the first frame.
    fire_model_path: Path = BASE_DIR / "backend" / "models" / "fire" / "joint_yolo.pt"
    fire_model_name: str = "wildfire-edge-sentinel/joint_yolo"
    fire_imgsz: int = 640
    fire_confidence: float = 0.40
    smoke_confidence: float = 0.40
    detection_device: str = "cpu"

    # Milestone 4 detectors. All are community pretrained checkpoints downloaded
    # by scripts/download_detection_models.py, never trained in this repository.
    fall_model_dir: Path = BASE_DIR / "backend" / "models" / "fall" / "nano"
    fall_model_name: str = "simuletic/fall-detector-dfine-nano"
    fall_confidence: float = 0.50
    fall_min_interval_seconds: float = 1.0

    violence_model_path: Path = (
        BASE_DIR / "backend" / "models" / "violence" / "final_x3d_realtime.pt"
    )
    violence_model_name: str = "visionlab-ai/school-violence-x3d-m"
    violence_confidence: float = 0.62
    violence_num_frames: int = 16
    violence_frame_size: int = 224
    violence_classify_interval_seconds: float = 6.0
    violence_hold_seconds: float = 10.0

    accident_model_path: Path = BASE_DIR / "backend" / "models" / "accident" / "epoch61.pt"
    accident_model_name: str = "enos/traffic-accident-yolo11x"
    accident_confidence: float = 0.35
    accident_imgsz: int = 640
    accident_min_interval_seconds: float = 3.0

    panic_confidence: float = 0.55
    panic_min_interval_seconds: float = 0.5

    # Temporal verification, separate from inference.
    detection_confirm_hits: int = 3
    detection_window: int = 5
    detection_cooldown_seconds: float = 30.0

    # Stage 2: structural motion check (rejects static look-alikes).
    verification_enabled: bool = True
    verification_patch: int = 24
    verification_min_change: float = 0.035
    verification_samples: int = 2

    # CCTV simulation lab (FFmpeg -> MediaMTX -> normal RTSP ingestion).
    # Only used by the simulation service; a real camera never touches this.
    simulation_enabled: bool = True
    ffmpeg_binary: str = ""
    ffprobe_binary: str = ""
    mediamtx_host: str = "127.0.0.1"
    mediamtx_rtsp_port: int = 8554
    simulation_stream_prefix: str = "sim"
    simulation_start_timeout_seconds: float = 20.0
    simulation_max_streams: int = 16

    # Schema. Dev default runs Alembic; tests switch this off and use create_all.
    migrations_enabled: bool = True

    # Perception loop.
    detection_enabled: bool = True
    detection_fps: float = 2.0
    incident_merge_seconds: int = 120
    snapshot_quality: int = 80

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.evidence_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
