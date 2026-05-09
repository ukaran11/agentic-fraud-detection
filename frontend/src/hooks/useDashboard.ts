import { useEffect, useRef, useState } from "react";
import type { AnalyticsSummary, HealthResponse, InvestigationQueueItem } from "@/types/api";
import {
  getAnalyticsSummary,
  getHealth,
  getInvestigationQueue,
} from "@/services/api";

// ─── useAnalytics ─────────────────────────────────────────────────────────

export function useAnalytics(refreshMs = 30_000) {
  const [data, setData] = useState<AnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      setError(null);
      const result = await getAnalyticsSummary();
      setData(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load analytics");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, refreshMs);
    return () => clearInterval(id);
  }, [refreshMs]);

  return { data, loading, error, refresh };
}

// ─── useInvestigationQueue ────────────────────────────────────────────────

export function useInvestigationQueue(refreshMs = 15_000) {
  const [queue, setQueue] = useState<InvestigationQueueItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      setError(null);
      const result = await getInvestigationQueue();
      setQueue(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load queue");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, refreshMs);
    return () => clearInterval(id);
  }, [refreshMs]);

  return { queue, loading, error, refresh };
}

// ─── useHealth ────────────────────────────────────────────────────────────

export function useHealth(refreshMs = 60_000) {
  const [health, setHealth] = useState<HealthResponse | null>(null);

  async function check() {
    try {
      const result = await getHealth();
      setHealth(result);
    } catch {
      setHealth(null);
    }
  }

  useEffect(() => {
    check();
    const id = setInterval(check, refreshMs);
    return () => clearInterval(id);
  }, [refreshMs]);

  return health;
}
