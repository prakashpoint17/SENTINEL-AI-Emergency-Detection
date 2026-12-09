export type Role = "admin" | "operator" | "responder" | "viewer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export type SourceType = "rtsp" | "file" | "webcam" | "screen" | "upload";
export type CameraOrigin = "physical" | "simulated";

export interface Camera {
  id: string;
  name: string;
  location: string;
  floor: string;
  zone: string;
  source_type: SourceType;
  origin: CameraOrigin;
  stream_url: string | null;
  has_credentials: boolean;
  loop: boolean;
  fps_target: number;
  contact_name: string;
  contact_phone: string;
  modules: Record<string, boolean>;
  sensitivity: Record<string, number>;
  is_enabled: boolean;
  last_seen_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CameraInput {
  name: string;
  location: string;
  floor: string;
  zone: string;
  source_type: SourceType;
  stream_url: string | null;
  loop: boolean;
  fps_target: number;
  contact_name: string;
  contact_phone: string;
  modules: Record<string, boolean>;
  is_enabled: boolean;
}

export interface Health {
  status: string;
  version: string;
  environment: string;
  database: boolean;
  ingestion?: { workers: number; live: number };
  detection?: { enabled: boolean; running: boolean; cameras: number; incidents: number };
}

export type IncidentStatus = "open" | "acknowledged" | "assigned" | "escalated" | "resolved";
export type IncidentSeverity = "info" | "warning" | "critical";

export interface Incident {
  id: string;
  camera_id: string | null;
  camera_name: string;
  event_type: string;
  severity: IncidentSeverity;
  status: IncidentStatus;
  confidence: number;
  model_name: string;
  model_version: string;
  detection_count: number;
  box: Record<string, number> | null;
  snapshot_url: string | null;
  clip_url?: string | null;
  first_seen_at: string;
  last_seen_at: string;
  acked_at: string | null;
  acked_by: string | null;
  assigned_to: string | null;
  assigned_at: string | null;
  escalated_at: string | null;
  escalation_reason: string | null;
  resolved_at: string | null;
  resolved_by: string | null;
  resolution_note: string | null;
  created_at: string;
  updated_at: string;
}

export interface IncidentTransition {
  from_status: string;
  to_status: string;
  actor: string;
  reason: string | null;
  created_at: string;
}

export interface NotificationDelivery {
  channel: string;
  success: boolean;
  detail: string | null;
  created_at: string;
}

export interface IncidentDetail extends Incident {
  history: IncidentTransition[];
  notifications: NotificationDelivery[];
  false_alarm: boolean;
}

export interface IncidentSummary {
  active: number;
  by_status: Record<IncidentStatus, number>;
  open_by_severity: Record<IncidentSeverity, number>;
}

export interface CameraStatus {
  camera_id: string;
  name: string;
  state: string;
  source_type: string;
  frames: number;
  reconnects: number;
  measured_fps: number;
  last_frame_age_seconds: number | null;
  error: string | null;
  last_seen_at?: string | null;
}

export interface UserInput {
  email: string;
  full_name: string;
  role: Role;
  password: string;
  is_active: boolean;
}

export interface UserUpdate {
  full_name?: string;
  role?: Role;
  is_active?: boolean;
  password?: string;
}

export interface UserList {
  items: User[];
  total: number;
}

export interface AuditEntry {
  id: number;
  actor_id: string | null;
  actor_email: string | null;
  action: string;
  entity: string;
  entity_id: string | null;
  meta: Record<string, unknown>;
  ip: string | null;
  created_at: string;
}

export interface AuditList {
  items: AuditEntry[];
  total: number;
}

export type ResponderAvailability = "available" | "engaged" | "busy" | "offline";

export interface Responder {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  last_login_at: string | null;
  open_assigned: number;
  total_assigned: number;
  availability: ResponderAvailability;
}

export interface ResponderList {
  items: Responder[];
  generated_at: string;
}

export interface AnalyticsTotals {
  incidents: number;
  detections: number;
  critical: number;
  active: number;
  resolved: number;
  false_alarms: number;
}

export interface AnalyticsCameraRow {
  camera_id: string | null;
  camera_name: string;
  count: number;
  critical: number;
  resolved: number;
}

export interface AnalyticsTrendRow {
  date: string;
  fire: number;
  smoke: number;
  fall: number;
  violence: number;
  accident: number;
  panic: number;
  other: number;
}

export interface AnalyticsOverview {
  window_days: number;
  generated_at: string;
  totals: AnalyticsTotals;
  by_type: Record<string, number>;
  by_severity: Record<string, number>;
  by_status: Record<string, number>;
  by_camera: AnalyticsCameraRow[];
  trend: AnalyticsTrendRow[];
  response: {
    avg_ack_seconds: number | null;
    avg_resolution_seconds: number | null;
    ack_sample: number;
    resolution_sample: number;
  };
  notifications: Record<string, { delivered: number; failed: number }>;
  cameras: { total: number; enabled: number; live: number };
}

export interface DetectionModel {
  module_key: string;
  display_name: string;
  architecture: string;
  source: string;
  licence: string;
  event_types: string[];
  provenance: string;
  limitations: string;
  model_name: string | null;
  model_path: string | null;
  model_present: boolean;
  loaded: boolean;
  model_version: string | null;
  device: string | null;
  imgsz: number | null;
  thresholds: Record<string, number>;
  classes: string[];
  inferences: number;
  last_latency_ms: number | null;
  last_error: string | null;
  min_interval_seconds?: number;
  num_frames?: number;
  classify_interval_seconds?: number;
  hold_seconds?: number;
  evaluated_on_platform: boolean;
}

export interface ModelCatalogue {
  running: boolean;
  enabled: boolean;
  models: DetectionModel[];
  evaluation_note: string;
}

export interface ChannelStatus {
  name: string;
  configured: boolean;
  detail: string;
}

export interface NotificationConfig {
  channels: ChannelStatus[];
  severity_routing: Record<string, string[]>;
  retry_attempts: number;
  delivery_log_retention_days: number;
}

export interface MetricValue {
  percent: number | null;
  used_bytes: number | null;
  total_bytes: number | null;
  detail: string | null;
}

export interface SystemMetrics {
  generated_at: string;
  process_uptime_seconds: number;
  cpu: MetricValue;
  memory: MetricValue;
  disk: MetricValue;
  database: Record<string, unknown>;
  redis: Record<string, unknown>;
  workers: Record<string, unknown>;
  ingestion: {
    workers: number;
    live: number;
    cameras: Array<Record<string, unknown>>;
  };
  detection: Record<string, unknown>;
  notifications: ChannelStatus[];
}
