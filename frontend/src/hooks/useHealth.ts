import { useCallback, useEffect, useRef, useState } from 'react';
import { getHealth } from '../api/client';
import type { HealthResponse } from '../types/api';

interface UseHealthResult {
  health: HealthResponse | null;
  loading: boolean;
  error: string | null;
  refresh: () => void;
}

/** Polls GET /health every `pollIntervalMs` milliseconds. */
export function useHealth(pollIntervalMs = 60_000): UseHealthResult {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const doFetch = useCallback(async () => {
    try {
      const data = await getHealth();
      setHealth(data);
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void doFetch();
    intervalRef.current = setInterval(() => void doFetch(), pollIntervalMs);
    return () => {
      if (intervalRef.current !== null) clearInterval(intervalRef.current);
    };
  }, [doFetch, pollIntervalMs]);

  return { health, loading, error, refresh: doFetch };
}
