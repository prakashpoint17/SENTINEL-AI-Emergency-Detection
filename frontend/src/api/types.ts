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

export interface Camera {
  id: string;
  name: string;
  location: string;
  floor: string;
  zone: string;
  source_type: SourceType;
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

export interface IncidentDetail extends Incident {
  history: IncidentTransition[];
  false_alarm: boolean;
}

export interface IncidentSummary {
  active: number;
  by_status: Record<IncidentStatus, number>;
  open_by_severity: Record<IncidentSeverity, number>;
}
