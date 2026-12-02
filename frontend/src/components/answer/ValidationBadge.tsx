import React from 'react';
import { ShieldCheck, AlertTriangle, ShieldAlert, FileWarning } from 'lucide-react';
import type { CitationValidationResponse } from '../../types/api';

interface ValidationBadgeProps {
  isFullyVerified: boolean;
  abstained: boolean;
  validation: CitationValidationResponse | null;
}

export function ValidationBadge({ isFullyVerified, abstained, validation }: ValidationBadgeProps) {
  if (abstained) {
    return (
      <div className="flex items-start gap-3 bg-charcoal-elevated border border-charcoal-line p-4 rounded-md">
        <AlertTriangle className="h-4 w-4 text-sage-support mt-0.5 shrink-0" strokeWidth={1.75} />
        <div>
          <p className="text-xs font-mono font-semibold uppercase tracking-wider text-sage-ink">
            Insufficient Regulatory Evidence
          </p>
          <p className="text-xs text-sage-support mt-1 leading-relaxed">
            The available regulatory documents do not contain enough evidence to provide a verified answer to this
            question. No answer was generated so unsupported claims are avoided.
          </p>
        </div>
      </div>
    );
  }

  if (!validation) {
    return (
      <div className="flex items-center gap-2 text-sage-dim text-xs font-mono px-3 py-2 border border-charcoal-line bg-charcoal-elevated/60 rounded-md">
        <ShieldAlert className="h-3.5 w-3.5 text-sage-dim shrink-0" strokeWidth={1.75} />
        Source verification unavailable for this response.
      </div>
    );
  }

  const {
    total_citations,
    valid_citations,
    invalid_citations,
    hallucinated_chunk_ids,
    metadata_mismatches,
    withdrawn_warnings,
  } = validation;

  if (isFullyVerified && hallucinated_chunk_ids.length === 0) {
    return (
      <div className="space-y-2.5">
        <div className="flex items-start gap-3 bg-charcoal-elevated border border-charcoal-line p-3.5 rounded-md">
          <ShieldCheck className="h-4 w-4 text-olive-light mt-0.5 shrink-0" strokeWidth={2} />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[10px] font-mono font-semibold uppercase tracking-wider bg-olive-wash border border-olive/40 text-olive-light px-1.5 py-0.5 rounded-sm">
                Verified Sources
              </span>
              <span className="text-xs font-mono text-sage-support">
                {valid_citations}/{total_citations} References Matched
              </span>
            </div>
            <p className="text-xs text-sage-dim mt-1 leading-relaxed">
              Every reference cited in this explanation matches the retrieved official regulatory text and page metadata.
            </p>
          </div>
        </div>

        {withdrawn_warnings.map((w, i) => (
          <div
            key={i}
            className="flex items-start gap-2.5 bg-warning-bg border border-warning-border p-3 rounded-md text-xs"
          >
            <FileWarning className="h-4 w-4 text-warning-text shrink-0 mt-0.5" strokeWidth={2} />
            <div>
              <span className="font-mono font-semibold uppercase tracking-wider text-warning-text block mb-0.5">
                Withdrawn Regulation Notice
              </span>
              <p className="text-warning-text/90 leading-relaxed">{w}</p>
            </div>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-2.5">
      {(invalid_citations > 0 || metadata_mismatches.length > 0) && (
        <div className="flex items-start gap-3 bg-warning-bg border border-warning-border p-3.5 rounded-md">
          <FileWarning className="h-4 w-4 text-warning-text mt-0.5 shrink-0" strokeWidth={2} />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[10px] font-mono font-semibold uppercase tracking-wider bg-warning-border text-sage-ink px-1.5 py-0.5 rounded-sm">
                Verification Notice
              </span>
              <span className="text-xs font-mono text-warning-text">
                {valid_citations}/{total_citations} References Verified
              </span>
            </div>
            <p className="text-xs text-warning-text/90 mt-1 leading-relaxed">
              {hallucinated_chunk_ids.length > 0
                ? `${hallucinated_chunk_ids.length} cited reference(s) could not be matched cleanly against the retrieved documents. Please verify directly against the supporting sources.`
                : 'Some reference details did not fully match the retrieved source metadata. Please inspect the supporting sources directly.'}
            </p>
          </div>
        </div>
      )}

      {withdrawn_warnings.map((w, i) => (
        <div
          key={i}
          className="flex items-start gap-2.5 bg-warning-bg border border-warning-border p-3 rounded-md text-xs"
        >
          <FileWarning className="h-4 w-4 text-warning-text shrink-0 mt-0.5" strokeWidth={2} />
          <div>
            <span className="font-mono font-semibold uppercase tracking-wider text-warning-text block mb-0.5">
              Withdrawn Regulation Notice
            </span>
            <p className="text-warning-text/90 leading-relaxed">{w}</p>
          </div>
        </div>
      ))}
    </div>
  );
}
