import { useCallback, useEffect, useState } from "react";
import { api, describeError } from "./client";
import type { AuditList, ResponderList, Role, UserList } from "./types";

interface UserQuery {
  q?: string;
  role?: Role | "";
  active?: boolean;
}

export function useUsers(query: UserQuery = {}, pollMs = 0) {
  const [users, setUsers] = useState<UserList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const key = JSON.stringify(query);

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      const { q, role, active } = query;
      if (q) params.set("q", q);
      if (role) params.set("role", role);
      if (active !== undefined) params.set("active", String(active));
      const search = params.toString();
      setUsers(await api.get<UserList>(`/users${search ? `?${search}` : ""}`));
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

  return { users, loading, error, reload };
}

interface AuditQuery {
  action?: string;
  actor?: string;
  entity?: string;
  limit?: number;
  offset?: number;
}

export function useAudit(query: AuditQuery = {}, pollMs = 0) {
  const [audit, setAudit] = useState<AuditList | null>(null);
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
      setAudit(await api.get<AuditList>(`/audit${search ? `?${search}` : ""}`));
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

  return { audit, loading, error, reload };
}

export function useResponders(includeInactive = true, pollMs = 15000) {
  const [data, setData] = useState<ResponderList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setData(
        await api.get<ResponderList>(
          `/responders?include_inactive=${includeInactive ? "true" : "false"}`,
        ),
      );
      setError(null);
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setLoading(false);
    }
  }, [includeInactive]);

  useEffect(() => {
    void reload();
    if (pollMs <= 0) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") void reload();
    }, pollMs);
    return () => window.clearInterval(id);
  }, [pollMs, reload]);

  return { responders: data, loading, error, reload };
}
