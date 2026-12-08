import { useEffect, useState } from "react";
import type { Health } from "./types";

export function useHealth(intervalMs = 30_000) {
  const [health, setHealth] = useState<Health | null>(null);
  // null means "not checked yet": never show a false alarm while the first poll is in flight.
  const [online, setOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function poll() {
      try {
        const response = await fetch("/health");
        if (!response.ok) throw new Error("health check failed");
        const data = (await response.json()) as Health;
        if (!cancelled) {
          setHealth(data);
          setOnline(data.status === "ok" && data.database);
        }
      } catch {
        if (!cancelled) setOnline(false);
      }
    }

    void poll();
    const id = window.setInterval(poll, intervalMs);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [intervalMs]);

  return { health, online };
}
