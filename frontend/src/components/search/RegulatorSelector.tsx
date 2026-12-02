import React from 'react';
import type { RegulatorFilter } from '../../types/api';

const OPTIONS: { value: RegulatorFilter; label: string }[] = [
  { value: 'ALL', label: 'All Authorities' },
  { value: 'RBI', label: 'RBI' },
  { value: 'SEBI', label: 'SEBI' },
  { value: 'IRDAI', label: 'IRDAI' },
];

interface RegulatorSelectorProps {
  value: RegulatorFilter;
  onChange: (v: RegulatorFilter) => void;
}

export function RegulatorSelector({ value, onChange }: RegulatorSelectorProps) {
  return (
    <fieldset>
      <legend className="sr-only">Filter by regulatory authority</legend>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[11px] font-mono uppercase tracking-wider text-sage-dim mr-1">
          Authority:
        </span>
        {OPTIONS.map((opt) => {
          const isActive = value === opt.value;
          return (
            <button
              key={opt.value}
              type="button"
              onClick={() => onChange(opt.value)}
              aria-pressed={isActive}
              className={`px-3 py-1.5 text-xs font-medium rounded-md border transition-colors duration-150 ${
                isActive
                  ? 'bg-charcoal-elevated border-olive text-sage-ink'
                  : 'bg-obsidian border-charcoal-line text-sage-dim hover:border-charcoal-ink hover:text-sage-support'
              }`}
            >
              {opt.label}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
