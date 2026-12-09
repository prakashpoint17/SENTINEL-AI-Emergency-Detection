import { useCallback, useEffect, useState } from "react";
import { api, describeError } from "./client";
import type { AnalyticsOverview } from "./types";

interface AnalyticsQuery {
  days?: number;
  camera_id?: string;
  event_type?: string;
  severity?: string;
}

export function useAnalytics(query: AnalyticsQuery = {}, pollMs = 30_000) {
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const key = JSON.stringify(query);

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      for (const [field, value] of Object.entries(query)) {
        if (value !== undefined && value !== "") params.set(field, String(value));
      }
      const search = params.toString();
      setData(await api.get<AnalyticsOverview>(`/analytics/overview${search ? `?${search}` : ""}`));
      setError(null);
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setLoading(false);
    }
    // key captures the serialisable query.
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

  return { analytics: data, loading, error, reload };
}
