import { useEffect, useState } from "react";
import { api, describeError } from "./client";

export interface DetectorHealth {
  module: string;
  name: string;
  model_name: string;
  model_path: string;
  model_present: boolean;
  loaded: boolean;
  model_version: string;
  device: string;
  imgsz: number;
  thresholds: Record<string, number>;
  classes: string[];
  inferences: number;
  last_latency_ms: number | null;
  last_error: string | null;
  min_interval_seconds?: number;
  structural_verification?: boolean;
  num_frames?: number;
  classify_interval_seconds?: number;
  hold_seconds?: number;
}

interface DetectionHealth {
  enabled: boolean;
  running: boolean;
  detection_fps: number;
  verification: boolean;
  ticks: number;
  cameras: Record<string, { name: string; frames: number; confirmed: number; incidents: number }>;
  plugins: Record<string, DetectorHealth>;
}

export function useDetectionHealth(intervalMs = 15_000) {
  const [health, setHealth] = useState<DetectionHealth | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function poll() {
      try {
        const data = await api.get<DetectionHealth>("/detection/health");
        if (!cancelled) {
          setHealth(data);
          setError(null);
        }
      } catch (caught) {
        if (!cancelled) setError(describeError(caught));
      }
    }

    void poll();
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") void poll();
    }, intervalMs);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [intervalMs]);

  return { health, error };
}
