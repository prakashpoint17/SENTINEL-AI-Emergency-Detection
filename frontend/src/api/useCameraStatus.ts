import { useCallback, useEffect, useState } from "react";
import { api, describeError } from "./client";
import type { CameraStatus } from "./types";

export function useCameraStatus(cameraId: string | null, pollMs = 5000) {
  const [status, setStatus] = useState<CameraStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!cameraId) return;
    try {
      setStatus(await api.get<CameraStatus>(`/cameras/${cameraId}/status`));
      setError(null);
    } catch (caught) {
      setError(describeError(caught));
    }
  }, [cameraId]);

  useEffect(() => {
    void reload();
    if (!cameraId || pollMs <= 0) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") void reload();
    }, pollMs);
    return () => window.clearInterval(id);
  }, [cameraId, pollMs, reload]);

  return { status, error, reload };
}

/** Status for every registered camera, keyed by camera id. */
export function useCameraStatuses(cameraIds: string[], pollMs = 8000) {
  const [statuses, setStatuses] = useState<Record<string, CameraStatus>>({});
  const [error, setError] = useState<string | null>(null);
  const key = cameraIds.join(",");

  const reload = useCallback(async () => {
    if (cameraIds.length === 0) {
      setStatuses({});
      return;
    }
    try {
      const rows = await Promise.all(
        cameraIds.map((id) => api.get<CameraStatus>(`/cameras/${id}/status`)),
      );
      setStatuses(Object.fromEntries(rows.map((row) => [row.camera_id, row])));
      setError(null);
    } catch (caught) {
      setError(describeError(caught));
    }
    // key captures the serialisable id list.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  useEffect(() => {
    void reload();
    if (pollMs <= 0) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") void reload();
    }, pollMs);
    return () => window.clearInterval(id);
  }, [pollMs, reload]);

  return { statuses, error, reload };
}
