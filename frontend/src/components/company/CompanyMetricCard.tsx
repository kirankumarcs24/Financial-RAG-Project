import React from 'react';

export interface CompanyMetricCardProps {
  label: string;
  value: string;
  fiscalYear?: string | null;
  unitLabel?: string | null;
  explanation: string;
  isMissing?: boolean;
}

/** Reusable beginner-friendly financial metric card for Company Summary and Financial Performance. */
export function CompanyMetricCard({
  label,
  value,
  fiscalYear,
  unitLabel,
  explanation,
  isMissing = false,
}: CompanyMetricCardProps) {
  return (
    <div className="rounded-xl bg-[#0D0F0B] border border-[#242820] p-4 flex flex-col justify-between gap-2.5">
      <div className="space-y-1">
        <div className="flex items-center justify-between gap-2">
          <p className="text-xs font-medium text-sage-support">{label}</p>
          {fiscalYear && (
            <span className="text-[10px] font-mono text-sage-dim bg-charcoal px-1.5 py-0.5 rounded border border-[#2A2F24] shrink-0">
              {fiscalYear}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-baseline gap-1.5">
          <span
            className={
              isMissing
                ? 'text-sm font-normal italic text-sage-dim'
                : 'text-xl sm:text-[1.35rem] font-serif text-sage-ink tracking-tight'
            }
          >
            {value}
          </span>
          {!isMissing && unitLabel && (
            <span className="text-[11px] font-normal text-sage-dim">{unitLabel}</span>
          )}
        </div>
      </div>

      <p className="text-xs text-sage-dim leading-relaxed">{explanation}</p>
    </div>
  );
}
