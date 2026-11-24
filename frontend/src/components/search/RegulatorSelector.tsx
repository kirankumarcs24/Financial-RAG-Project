import React from 'react';
import type { RegulatorFilter } from '../../types/api';

const OPTIONS: { value: RegulatorFilter; label: string }[] = [
  { value: 'ALL',   label: 'All Regulators' },
  { value: 'RBI',   label: 'RBI' },
  { value: 'SEBI',  label: 'SEBI' },
  { value: 'IRDAI', label: 'IRDAI' },
];

const ACTIVE_COLORS: Record<string, string> = {
  ALL:   'bg-navy text-white border-navy',
  RBI:   'bg-blue-700 text-white border-blue-700',
  SEBI:  'bg-emerald-700 text-white border-emerald-700',
  IRDAI: 'bg-violet-700 text-white border-violet-700',
};

interface RegulatorSelectorProps {
  value: RegulatorFilter;
  onChange: (v: RegulatorFilter) => void;
}

export function RegulatorSelector({ value, onChange }: RegulatorSelectorProps) {
  return (
    <fieldset>
      <legend className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">
        Regulator
      </legend>
      <div className="flex flex-wrap gap-2">
        {OPTIONS.map((opt) => {
          const isActive = value === opt.value;
          return (
            <button
              key={opt.value}
              type="button"
              onClick={() => onChange(opt.value)}
              aria-pressed={isActive}
              className={`
                px-3 py-1 rounded text-xs font-semibold border transition-all duration-150
                ${isActive
                  ? ACTIVE_COLORS[opt.value]
                  : 'bg-white text-gray-600 border-gray-200 hover:border-gray-300 hover:text-gray-900'}
              `}
            >
              {opt.label}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
