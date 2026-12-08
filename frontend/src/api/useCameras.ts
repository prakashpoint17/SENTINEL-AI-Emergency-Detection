import { useCallback, useEffect, useState } from "react";
import { api, describeError } from "./client";
import type { Camera } from "./types";

export function useCameras() {
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      const rows = await api.get<Camera[]>("/cameras");
      setCameras(rows);
      setError(null);
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { cameras, loading, error, reload };
}
