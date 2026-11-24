import React from 'react';
import { useHealth } from '../../hooks/useHealth';

/** Compact status pill shown in the navbar. No secrets exposed. */
export function HealthIndicator() {
  const { health, loading, error } = useHealth(60_000);

  if (loading) {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs text-white/40 select-none">
        <span className="h-1.5 w-1.5 rounded-full bg-white/30 animate-pulse" />
        Connecting…
      </span>
    );
  }

  if (error || !health) {
    return (
      <span
        className="inline-flex items-center gap-1.5 text-xs text-red-300 select-none"
        title="Backend unreachable. Is the FastAPI server running on port 8000?"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-red-400" />
        Backend offline
      </span>
    );
  }

  const isOk = health.status === 'ok';
  const tip =
    health.warnings.length > 0 ? health.warnings.join(' · ') : 'All systems operational';

  return (
    <span
      className={`inline-flex items-center gap-1.5 text-xs select-none cursor-default ${
        isOk ? 'text-green-300' : 'text-amber-300'
      }`}
      title={tip}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          isOk ? 'bg-green-400' : 'bg-amber-400 animate-pulse'
        }`}
      />
      {isOk ? 'Systems ready' : 'Degraded'}
      {!health.gemini_configured && (
        <span className="text-white/40 ml-0.5">· No Gemini key</span>
      )}
    </span>
  );
}
