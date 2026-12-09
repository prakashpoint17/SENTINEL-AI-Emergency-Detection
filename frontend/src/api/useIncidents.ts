import { useCallback, useEffect, useRef, useState } from "react";
import { api, describeError } from "./client";
import type {
  Incident,
  IncidentDetail,
  IncidentSeverity,
  IncidentStatus,
  IncidentSummary,
} from "./types";

export interface IncidentQuery {
  status?: IncidentStatus;
  severity?: IncidentSeverity;
  event_type?: string;
  camera_id?: string;
  assigned_to?: string;
  q?: string;
  since?: string;
  until?: string;
  active?: boolean;
  limit?: number;
  offset?: number;
  pollMs?: number;
  /** Pause polling while the console is in the background. */
  enabled?: boolean;
  withSummary?: boolean;
}

function buildQuery(options: IncidentQuery): string {
  const { pollMs, enabled, withSummary, ...filters } = options;
  void pollMs;
  void enabled;
  void withSummary;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value === undefined || value === null || value === "") continue;
    params.set(key, String(value));
  }
  return params.toString();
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
  withSummary = true,
  ...filters
}: IncidentQuery = {}) {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [summary, setSummary] = useState<IncidentSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const filterKey = JSON.stringify(filters);

  const reload = useCallback(async () => {
    if (!enabled) return;
    try {
      const query = buildQuery({ active, limit, ...filters });
      const requests: [Promise<Incident[]>, Promise<IncidentSummary> | null] = [
        api.get<Incident[]>(`/incidents?${query}`),
        withSummary ? api.get<IncidentSummary>("/incidents/summary") : null,
      ];
      const rows = await requests[0];
      setIncidents(rows);
      if (requests[1]) {
        setSummary(await requests[1]);
      }
      setError(null);
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setLoading(false);
    }
    // filterKey captures the serialisable filter object.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, enabled, limit, withSummary, filterKey]);

  const reloadRef = useRef(reload);
  reloadRef.current = reload;

  useEffect(() => {
    void reload();
    if (!enabled || pollMs <= 0) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") void reload();
    }, pollMs);
    return () => window.clearInterval(id);
  }, [enabled, pollMs, reload]);

  return {
    incidents,
    summary,
    loading,
    error,
    reload: () => reloadRef.current(),
  };
}

/** Load one incident including transition history and delivery log. */
export function useIncidentDetail(incidentId: string | null) {
  const [detail, setDetail] = useState<IncidentDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!incidentId) {
      setDetail(null);
      return;
    }
    setLoading(true);
    try {
      const row = await api.get<IncidentDetail>(`/incidents/${incidentId}`);
      setDetail(row);
      setError(null);
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setLoading(false);
    }
  }, [incidentId]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { detail, loading, error, reload };
}
