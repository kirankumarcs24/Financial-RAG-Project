import { useCallback, useEffect, useState } from 'react';
import { getHealth } from '../api/client';
import type { HealthResponse } from '../types/api';

interface UseHealthResult {
  health: HealthResponse | null;
  loading: boolean;
  error: string | null;
  refresh: () => void;
}

interface SharedHealthSnapshot {
  health: HealthResponse | null;
  error: string | null;
  fetchedAt: number;
}

let sharedSnapshot: SharedHealthSnapshot | null = null;
let inFlightHealthCheck: Promise<SharedHealthSnapshot> | null = null;
const subscribers = new Set<(snap: SharedHealthSnapshot) => void>();

function notifySubscribers(snap: SharedHealthSnapshot) {
  subscribers.forEach((cb) => cb(snap));
}

async function runSingleHealthFetch(force = false): Promise<SharedHealthSnapshot> {
  if (!force && sharedSnapshot) {
    return sharedSnapshot;
  }
  if (inFlightHealthCheck) {
    return inFlightHealthCheck;
  }

  inFlightHealthCheck = (async () => {
    try {
      const data = await getHealth();
      sharedSnapshot = { health: data, error: null, fetchedAt: Date.now() };
    } catch (err) {
      sharedSnapshot = {
        health: null,
        error: (err as Error).message || 'Backend unreachable',
        fetchedAt: Date.now(),
      };
    } finally {
      inFlightHealthCheck = null;
    }
    notifySubscribers(sharedSnapshot);
    return sharedSnapshot;
  })();

  return inFlightHealthCheck;
}

/**
 * Checks GET /health once per session (shared across all mounted components)
 * without background polling timers. Call `refresh()` for explicit on-demand checks.
 */
export function useHealth(): UseHealthResult {
  const [health, setHealth] = useState<HealthResponse | null>(() => sharedSnapshot?.health ?? null);
  const [loading, setLoading] = useState(() => sharedSnapshot === null);
  const [error, setError] = useState<string | null>(() => sharedSnapshot?.error ?? null);

  const refresh = useCallback(() => {
    setLoading(true);
    void runSingleHealthFetch(true).finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    let active = true;
    const onUpdate = (snap: SharedHealthSnapshot) => {
      if (!active) return;
      setHealth(snap.health);
      setError(snap.error);
      setLoading(false);
    };
    subscribers.add(onUpdate);

    if (sharedSnapshot) {
      onUpdate(sharedSnapshot);
    } else {
      void runSingleHealthFetch(false).then(onUpdate);
    }

    return () => {
      active = false;
      subscribers.delete(onUpdate);
    };
  }, []);

  return { health, loading, error, refresh };
}
