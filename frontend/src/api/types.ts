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
}
