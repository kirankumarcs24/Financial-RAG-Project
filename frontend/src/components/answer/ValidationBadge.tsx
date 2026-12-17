import React, { useMemo } from 'react';
import { ShieldCheck, AlertTriangle, ShieldAlert, FileWarning } from 'lucide-react';
import { groupWithdrawnWarningsByDocument, type WithdrawnDocumentNotice } from './citationUtils';
import type { CitationResponse, CitationValidationResponse } from '../../types/api';

interface ValidationBadgeProps {
  isFullyVerified: boolean;
  abstained: boolean;
  validation: CitationValidationResponse | null;
  citations?: CitationResponse[];
  resolvedMode?: 'regulatory_interpretation' | 'general_education';
  modeNotice?: string | null;
}

function WithdrawnNoticeList({ notices }: { notices: WithdrawnDocumentNotice[] }) {
  if (notices.length === 0) return null;
  return (
    <>
      {notices.map((notice) => (
        <div
          key={notice.key}
          role="note"
          className="flex items-start gap-2.5 bg-warning-bg border border-warning-border p-3 rounded-md text-xs"
        >
          <FileWarning className="h-4 w-4 text-warning-text shrink-0 mt-0.5" strokeWidth={2} />
          <div>
            <span className="font-mono font-semibold uppercase tracking-wider text-warning-text block mb-0.5">
              Withdrawn Document Warning — Historical Comparison Only
            </span>
            <p className="text-warning-text/90 leading-relaxed">{notice.message}</p>
          </div>
        </div>
      ))}
    </>
  );
}

export function ValidationBadge({
  isFullyVerified,
  abstained,
  validation,
  citations = [],
  resolvedMode = 'regulatory_interpretation',
  modeNotice = null,
}: ValidationBadgeProps) {
  const withdrawnNotices = useMemo(
    () => groupWithdrawnWarningsByDocument(validation?.withdrawn_warnings ?? [], citations),
    [validation?.withdrawn_warnings, citations],
  );

  if (resolvedMode === 'general_education') {
    return (
      <div className="flex items-start gap-3 bg-olive-wash/40 border border-olive/35 p-3.5 rounded-md">
        <ShieldCheck className="h-4 w-4 text-olive-light mt-0.5 shrink-0" strokeWidth={1.75} />
        <div>
          <span className="text-[11px] font-medium bg-olive-wash border border-olive/40 text-olive-light px-2 py-0.5 rounded-sm">
            General Financial Education
          </span>
          <p className="text-xs text-sage-support mt-1 leading-relaxed">
            {modeNotice ||
              'This is an educational overview of a general financial concept, not a clause-level citation to a binding regulatory circular.'}
          </p>
        </div>
      </div>
    );
  }

  if (abstained) {
    return (
      <div className="flex items-start gap-3 bg-charcoal-elevated border border-charcoal-line p-4 rounded-md">
        <AlertTriangle className="h-4 w-4 text-sage-support mt-0.5 shrink-0" strokeWidth={1.75} />
        <div>
          <p className="text-xs font-medium text-sage-ink">
            Not Enough Information Found
          </p>
          <p className="text-xs text-sage-support mt-1 leading-relaxed">
            The official documents currently loaded do not clearly cover this question, so no
            answer was guessed.
          </p>
        </div>
      </div>
    );
  }

  if (!validation) {
    return (
      <div className="space-y-2.5">
        <div className="flex items-center gap-2 text-sage-dim text-xs px-3 py-2 border border-charcoal-line bg-charcoal-elevated/60 rounded-md">
          <ShieldAlert className="h-3.5 w-3.5 text-sage-dim shrink-0" strokeWidth={1.75} />
          Source check could not be run for this answer.
        </div>
        <WithdrawnNoticeList notices={withdrawnNotices} />
      </div>
    );
  }

  const {
    total_citations,
    valid_citations,
    invalid_citations,
    hallucinated_chunk_ids,
    metadata_mismatches,
  } = validation;

  if (isFullyVerified && hallucinated_chunk_ids.length === 0) {
    return (
      <div className="space-y-2.5">
        <div className="flex items-start gap-3 bg-charcoal-elevated border border-charcoal-line p-3.5 rounded-md">
          <ShieldCheck className="h-4 w-4 text-olive-light mt-0.5 shrink-0" strokeWidth={2} />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-medium bg-olive-wash border border-olive/40 text-olive-light px-2 py-0.5 rounded-sm">
                Verified Against Official Sources
              </span>
              <span className="text-xs text-sage-support">
                {valid_citations} of {total_citations} references matched
              </span>
            </div>
            <p className="text-xs text-sage-dim mt-1 leading-relaxed">
              Every statement points back to real official text and page numbers below.
            </p>
          </div>
        </div>

        <WithdrawnNoticeList notices={withdrawnNotices} />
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

      <WithdrawnNoticeList notices={withdrawnNotices} />
    </div>
  );
}
