import React from 'react';
import { CheckCircle2, XCircle, AlertTriangle, ExternalLink } from 'lucide-react';
import { Badge } from '../ui/Badge';
import type { CitationResponse } from '../../types/api';

interface CitationListProps {
  citations: CitationResponse[];
  /** Called when a citation is clicked — scroll evidence panel to that chunk */
  onCitationClick?: (chunkId: string) => void;
  /** Currently highlighted chunk ID */
  activeChunkId?: string | null;
}

function CitationStatus({ citation }: { citation: CitationResponse }) {
  if (citation.status === 'withdrawn') {
    return (
      <span className="inline-flex items-center gap-1 text-[10px] text-amber-700 font-medium">
        <AlertTriangle className="h-3 w-3" strokeWidth={2} />
        Withdrawn — historical reference only
      </span>
    );
  }
  if (citation.is_valid) {
    return (
      <span className="inline-flex items-center gap-1 text-[10px] text-green-700 font-medium">
        <CheckCircle2 className="h-3 w-3" strokeWidth={2} />
        Citation verified against chunk metadata
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 text-[10px] text-red-700 font-medium">
      <XCircle className="h-3 w-3" strokeWidth={2} />
      Citation unverified / metadata mismatch
    </span>
  );
}

const REGULATOR_BADGE: Record<string, 'blue' | 'green' | 'navy'> = {
  RBI: 'blue',
  SEBI: 'green',
  IRDAI: 'navy',
};

export function CitationList({ citations, onCitationClick, activeChunkId }: CitationListProps) {
  if (citations.length === 0) return null;

  return (
    <div className="mt-6">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider">
          Evidence Citations ({citations.length})
        </h3>
        <span className="text-[10px] text-gray-400">
          Click any citation to view provision text in explorer
        </span>
      </div>
      <ol className="space-y-2.5">
        {citations.map((cit, idx) => {
          const isActive = activeChunkId?.trim().toLowerCase() === cit.chunk_id.trim().toLowerCase();
          const isWithdrawn = cit.status === 'withdrawn';

          return (
            <li key={cit.chunk_id}>
              <button
                type="button"
                onClick={() => onCitationClick?.(cit.chunk_id)}
                className={`
                  w-full text-left rounded-lg border p-3.5 transition-all duration-150
                  ${isWithdrawn
                    ? 'bg-amber-50/70 border-amber-300 hover:border-amber-400'
                    : isActive
                    ? 'bg-navy-50/60 border-navy/30 ring-2 ring-gold/40 shadow-card'
                    : 'bg-white border-gray-200 hover:border-gray-300 hover:shadow-card'}
                `}
              >
                <div className="flex items-start gap-3">
                  {/* Citation number */}
                  <span
                    className={`
                      flex-none h-5 w-5 rounded-full flex items-center justify-center
                      text-[10px] font-bold mt-0.5
                      ${isWithdrawn ? 'bg-amber-200 text-amber-800' : 'bg-navy text-white'}
                    `}
                  >
                    {idx + 1}
                  </span>

                  <div className="flex-1 min-w-0">
                    {/* Title */}
                    <div className="flex items-start justify-between gap-2">
                      <p
                        className={`text-sm font-semibold leading-snug ${
                          isWithdrawn ? 'text-amber-900' : 'text-navy'
                        }`}
                      >
                        {isWithdrawn ? (
                          <span>
                            <span className="withdrawn-title">{cit.title}</span>
                            <span className="ml-1.5 text-amber-700 font-bold text-[10px] not-italic">
                              [WITHDRAWN]
                            </span>
                          </span>
                        ) : (
                          cit.title
                        )}
                      </p>
                      <ExternalLink className="h-3.5 w-3.5 text-gray-400 shrink-0 mt-0.5" strokeWidth={1.5} />
                    </div>

                    {/* Meta row */}
                    <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
                      <Badge variant={REGULATOR_BADGE[cit.regulator] ?? 'gray'} size="xs">
                        {cit.regulator}
                      </Badge>
                      {cit.reference_number && (
                        <span className="text-[10px] text-gray-500 font-mono bg-gray-50 px-1 rounded">
                          {cit.reference_number}
                        </span>
                      )}
                      <span className="text-[10px] text-gray-400">
                        pp. {cit.page_start}–{cit.page_end}
                      </span>
                    </div>

                    {/* Section path */}
                    <p className="text-[11px] text-gray-600 mt-1 leading-snug font-medium">
                      {cit.section_path}
                      {cit.clause && <span className="ml-1 text-gray-400">· Clause {cit.clause}</span>}
                    </p>

                    {/* Validation status */}
                    <div className="mt-2">
                      <CitationStatus citation={cit} />
                    </div>

                    {/* Validation errors */}
                    {cit.validation_errors.length > 0 && (
                      <ul className="mt-1.5 space-y-0.5 bg-red-50 p-2 rounded border border-red-200">
                        {cit.validation_errors.map((err, i) => (
                          <li key={i} className="text-[10px] text-red-700">
                            • {err}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              </button>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
