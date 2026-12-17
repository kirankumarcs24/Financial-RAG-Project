import React, { useMemo } from 'react';
import { ShieldCheck, FileWarning, ArrowUpRight } from 'lucide-react';
import { deduplicateCitations } from './citationUtils';
import type { CitationResponse } from '../../types/api';

interface CitationListProps {
  citations: CitationResponse[];
  onCitationClick?: (chunkId: string) => void;
  activeChunkId?: string | null;
}

export function CitationList({ citations, onCitationClick, activeChunkId }: CitationListProps) {
  const uniqueCitations = useMemo(() => deduplicateCitations(citations), [citations]);

  if (uniqueCitations.length === 0) return null;

  return (
    <div className="mt-5 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3.5">
        <h4 className="text-sm font-medium text-sage-ink">
          Official Sources &amp; Page References ({uniqueCitations.length})
        </h4>
        <span className="text-xs text-sage-dim">
          Click any source to expand its original wording below
        </span>
      </div>

      <ol className="space-y-2.5">
        {uniqueCitations.map((cit, idx) => {
          const isActive = activeChunkId?.trim().toLowerCase() === cit.chunk_id.trim().toLowerCase();
          const st = (cit.status || 'active').toLowerCase();
          const isWithdrawn = st === 'withdrawn' || st === 'superseded';
          const isProposed = st === 'proposed';
          const isUserDoc = cit.source_origin === 'user_uploaded' || st === 'user_provided';

          return (
            <li key={`${cit.chunk_id}-${idx}`}>
              <button
                type="button"
                onClick={() => onCitationClick?.(cit.chunk_id)}
                className={`w-full text-left p-3.5 rounded-md border transition-all duration-150 ${
                  isWithdrawn
                    ? isActive
                      ? 'bg-warning-bg border-warning-text/70'
                      : 'bg-warning-bg/60 border-warning-border hover:border-warning-text/60'
                    : isActive
                    ? 'bg-charcoal-elevated border-olive'
                    : 'bg-obsidian-soft border-charcoal-line hover:border-charcoal-ink hover:bg-charcoal-elevated'
                }`}
              >
                <div className="flex items-start gap-3">
                  <span
                    className={`flex-none h-6 w-6 rounded-sm border text-[11px] font-mono font-semibold flex items-center justify-center mt-0.5 ${
                      isWithdrawn
                        ? 'border-warning-border text-warning-text bg-obsidian'
                        : isActive
                        ? 'border-olive bg-olive text-obsidian'
                        : 'border-charcoal-line bg-charcoal text-sage-support'
                    }`}
                  >
                    [{idx + 1}]
                  </span>

                  <div className="flex-1 min-w-0">
                    <div className="flex items-start justify-between gap-2">
                      <p
                        className={`text-sm font-serif font-medium leading-snug ${
                          isWithdrawn ? 'text-warning-text' : 'text-sage-ink'
                        }`}
                      >
                        {cit.title}
                        {isWithdrawn && (
                          <span className="ml-2 inline-block text-[10px] font-mono uppercase tracking-wider px-1.5 py-0.5 rounded-sm bg-obsidian border border-warning-border text-warning-text">
                            Replaced Rule (Historical)
                          </span>
                        )}
                        {isProposed && (
                          <span className="ml-2 inline-block text-[10px] font-mono uppercase tracking-wider px-1.5 py-0.5 rounded-sm bg-charcoal border border-charcoal-line text-sage-support">
                            Proposed / Draft
                          </span>
                        )}
                        {isUserDoc && (
                          <span className="ml-2 inline-block text-[10px] font-mono uppercase tracking-wider px-1.5 py-0.5 rounded-sm bg-charcoal border border-olive/40 text-olive-light">
                            User-Provided PDF (Unverified)
                          </span>
                        )}
                      </p>
                      <ArrowUpRight className="h-3.5 w-3.5 text-sage-dim shrink-0 mt-0.5" strokeWidth={1.5} />
                    </div>

                    <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 mt-1.5 text-[11px] font-mono text-sage-dim">
                      <span className="px-1.5 py-0.5 rounded-sm border border-charcoal-line bg-charcoal text-sage-support font-semibold">
                        {cit.regulator}
                      </span>
                      {cit.reference_number && (
                        <span className="text-sage-support truncate max-w-[260px]">
                          {cit.reference_number}
                        </span>
                      )}
                      <span>·</span>
                      <span className="text-sage-body font-medium">
                        {cit.page_start === cit.page_end
                          ? `Page ${cit.page_start}`
                          : `Pages ${cit.page_start}–${cit.page_end}`}
                      </span>
                    </div>

                    <p className="text-xs text-sage-dim mt-1.5 leading-snug">
                      <span className="text-sage-support font-mono mr-1">§</span>
                      {cit.section_path}
                      {cit.clause && <span className="ml-1.5 text-sage-support">· Clause {cit.clause}</span>}
                    </p>

                    <div className="mt-2 text-[10px] font-mono">
                      {isWithdrawn ? (
                        <span className="inline-flex items-center gap-1 text-warning-text">
                          <FileWarning className="h-3 w-3" strokeWidth={1.75} />
                          Replaced rule — no longer active today
                        </span>
                      ) : isUserDoc ? (
                        <span className="inline-flex items-center gap-1 text-sage-support">
                          <FileWarning className="h-3 w-3" strokeWidth={1.75} />
                          User-uploaded document — not part of the verified official corpus
                        </span>
                      ) : isProposed ? (
                        <span className="inline-flex items-center gap-1 text-sage-support">
                          <FileWarning className="h-3 w-3" strokeWidth={1.75} />
                          Proposed consultation / draft — not yet final binding law
                        </span>
                      ) : cit.is_valid ? (
                        <span className="inline-flex items-center gap-1 text-olive-light">
                          <ShieldCheck className="h-3 w-3" strokeWidth={1.75} />
                          Active rule · Source verified
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-warning-text">
                          <FileWarning className="h-3 w-3" strokeWidth={1.75} />
                          Check original wording below
                        </span>
                      )}
                    </div>

                    {cit.validation_errors.length > 0 && (
                      <ul className="mt-2 space-y-0.5 bg-obsidian/70 p-2 border border-warning-border/70 rounded-sm">
                        {cit.validation_errors.map((err, i) => (
                          <li key={i} className="text-[10px] font-mono text-warning-text">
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
