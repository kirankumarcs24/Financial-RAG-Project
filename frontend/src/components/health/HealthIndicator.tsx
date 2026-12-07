import React from 'react';
import { useHealth } from '../../hooks/useHealth';

/** Subtle non-technical service readiness indicator. */
export function HealthIndicator() {
  const { health, loading, error, refresh } = useHealth();

  if (loading) {
    return (
      <span className="inline-flex items-center gap-1.5 text-[11px] font-mono text-sage-dim select-none">
        <span className="h-1.5 w-1.5 rounded-full bg-charcoal-ink animate-pulse" />
        Connecting
      </span>
    );
  }

  if (error || !health) {
    return (
      <button
        type="button"
        onClick={refresh}
        className="inline-flex items-center gap-1.5 text-[11px] font-mono text-warning-text/90 hover:text-warning-text select-none cursor-pointer"
        title="The regulatory query service is currently unreachable. Click to re-check."
      >
        <span className="h-1.5 w-1.5 rounded-full bg-warning-text/80" />
        Offline
      </button>
    );
  }

  const isOk = health.status === 'ok';

  return (
    <span
      className="inline-flex items-center gap-1.5 text-[11px] font-mono text-sage-dim select-none cursor-default"
      title={isOk ? 'Regulatory intelligence service is online' : 'Service operating with limited availability'}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          isOk ? 'bg-olive-light' : 'bg-sage-dim animate-pulse'
        }`}
      />
      {isOk ? 'Online' : 'Limited'}
    </span>
  );
}
