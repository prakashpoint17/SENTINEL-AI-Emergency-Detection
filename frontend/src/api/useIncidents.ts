import { useCallback, useEffect, useState } from "react";
import { api, describeError } from "./client";
import type { Incident, IncidentSummary } from "./types";

interface Options {
  active?: boolean;
  limit?: number;
  pollMs?: number;
  /** Pause polling while the console is in the background. */
  enabled?: boolean;
}

/**
 * Incident list plus the summary counters. The dock and the alerts page both use
 * this hook; polling is intentionally simple and cheap (one indexed query each).
 */
export function useIncidents({
  active = true,
  limit = 50,
  pollMs = 5000,
  enabled = true,
}: Options = {}) {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [summary, setSummary] = useState<IncidentSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!enabled) return;
    try {
      const query = new URLSearchParams({
        active: String(active),
        limit: String(limit),
      });
      const [rows, counts] = await Promise.all([
        api.get<Incident[]>(`/incidents?${query.toString()}`),
        api.get<IncidentSummary>("/incidents/summary"),
      ]);
      setIncidents(rows);
      setSummary(counts);
      setError(null);
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setLoading(false);
    }
  }, [active, enabled, limit]);

  useEffect(() => {
    void reload();
    if (!enabled) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") void reload();
    }, pollMs);
    return () => window.clearInterval(id);
  }, [enabled, pollMs, reload]);

  return { incidents, summary, loading, error, reload };
}
