import React, { useEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronUp, FileText, AlertTriangle, Copy, Check, BookOpen } from 'lucide-react';
import { formatPageRangeLabel, resolveSourceExpansion } from '../answer/citationUtils';
import type { ChunkMetadata } from '../../types/api';

interface EvidencePanelProps {
  chunks: ChunkMetadata[];
  activeChunkId?: string | null;
  onChunkFocused?: (id: string | null) => void;
}

function SourceCard({
  chunk,
  index,
  isActive,
  onExpand,
}: {
  chunk: ChunkMetadata;
  index: number;
  isActive: boolean;
  onExpand: () => void;
}) {
  // Collapse cards by default so supporting sources remain secondary expandable evidence
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const cardRef = useRef<HTMLDivElement>(null);
  const st = (chunk.status || 'active').toLowerCase();
  const isWithdrawn = st === 'withdrawn' || st === 'superseded';
  const isProposed = st === 'proposed';
  const isUserDoc = chunk.source_origin === 'user_uploaded' || st === 'user_provided';

  useEffect(() => {
    setExpanded((prev) =>
      resolveSourceExpansion({
        currentlyExpanded: prev,
        isCitationActivated: isActive,
      }),
    );
    if (isActive) {
      setTimeout(() => {
        cardRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        cardRef.current?.classList.add('source-highlighted');
        setTimeout(() => cardRef.current?.classList.remove('source-highlighted'), 1300);
      }, 60);
    }
  }, [isActive]);

  const handleCopy = (e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard
      .writeText(chunk.text)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      })
      .catch(() => {});
  };

  const pageLabel = formatPageRangeLabel(chunk.page_start, chunk.page_end);

  return (
    <div
      ref={cardRef}
      id={`source-${chunk.chunk_id}`}
      className={`rounded-md border transition-colors duration-150 ${
        isWithdrawn
          ? isActive
            ? 'bg-warning-bg border-warning-text/70'
            : 'bg-warning-bg/50 border-warning-border'
          : isActive
          ? 'bg-charcoal-elevated border-olive'
          : 'bg-obsidian-soft border-charcoal-line hover:border-charcoal-ink'
      }`}
    >
      <button
        type="button"
        onClick={() => {
          setExpanded((e) => !e);
          onExpand();
        }}
        className="w-full text-left p-3.5 sm:p-4 flex items-start gap-3"
        aria-expanded={expanded}
      >
        <span
          className={`flex-none h-6 w-6 rounded-sm border text-[11px] font-mono font-semibold flex items-center justify-center mt-0.5 ${
            isWithdrawn
              ? 'border-warning-border text-warning-text bg-obsidian'
              : isActive
              ? 'border-olive bg-olive text-obsidian'
              : 'border-charcoal-line bg-charcoal text-sage-support'
          }`}
        >
          {index + 1}
        </span>

        <div className="flex-1 min-w-0">
          {isWithdrawn && (
            <div className="flex items-center gap-1.5 mb-1.5 text-warning-text text-xs font-medium">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" strokeWidth={2} />
              <span>Replaced / Old Rule — Historical Comparison Only (Not Active Today)</span>
            </div>
          )}

          <p className={`text-xs sm:text-sm font-serif font-medium leading-snug ${isWithdrawn ? 'text-warning-text' : 'text-sage-ink'}`}>
            {chunk.title}
          </p>

          <div className="flex flex-wrap items-center gap-1.5 mt-2 text-[11px]">
            <span className="px-1.5 py-0.5 rounded-sm border border-charcoal-line bg-charcoal text-sage-support font-semibold">
              {chunk.regulator}
            </span>
            <span
              className={`px-1.5 py-0.5 rounded-sm border ${
                isWithdrawn
                  ? 'bg-obsidian border-warning-border text-warning-text'
                  : isUserDoc
                  ? 'bg-charcoal border-olive/40 text-olive-light'
                  : isProposed
                  ? 'bg-charcoal border-charcoal-line text-sage-support'
                  : 'bg-olive-wash border-olive/40 text-olive-light'
              }`}
            >
              {isWithdrawn
                ? 'Old / Withdrawn Rule'
                : isUserDoc
                ? 'User-Provided PDF (Unverified)'
                : isProposed
                ? 'Proposed / Draft Rule'
                : 'Current Active Rule'}
            </span>
            {chunk.publication_date && (
              <span className="text-sage-dim font-mono text-[10px]">
                Issued {chunk.publication_date}
              </span>
            )}
            {chunk.reference_number && (
              <span className="text-sage-dim font-mono text-[10px] truncate max-w-[220px]">
                {chunk.reference_number}
              </span>
            )}
          </div>

          <p className="text-xs text-sage-dim mt-2 leading-snug">
            <span className="text-sage-support">{chunk.section_path}</span>
            {chunk.clause && <span className="ml-1 text-sage-dim">· Clause {chunk.clause}</span>}
            <span className="ml-2 font-medium text-sage-body">· {pageLabel}</span>
          </p>
        </div>

        <span className="text-sage-dim mt-1 shrink-0 inline-flex items-center gap-1 text-[11px]">
          <span className="hidden sm:inline">{expanded ? 'Hide text' : 'Original wording'}</span>
          {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </span>
      </button>

      {expanded && (
        <div className="px-4 pb-4 border-t border-charcoal-line/70 pt-3 space-y-2.5">
          <div className="flex items-center justify-between text-xs text-sage-dim">
            <span className="flex items-center gap-1.5 text-sage-support font-medium">
              <FileText className="h-3.5 w-3.5" /> Original wording from official document
            </span>
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1 text-[10px] text-sage-dim hover:text-sage-ink border border-charcoal-line px-2 py-0.5 rounded-sm bg-charcoal transition-colors"
              title="Copy excerpt text"
            >
              {copied ? <Check className="h-3 w-3 text-olive-light" /> : <Copy className="h-3 w-3" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
          </div>
          <div className="bg-obsidian border border-charcoal-line rounded-sm p-3.5 text-xs text-sage-body leading-relaxed whitespace-pre-wrap max-h-72 overflow-y-auto">
            {chunk.text}
          </div>
        </div>
      )}
    </div>
  );
}

export function EvidencePanel({ chunks, activeChunkId, onChunkFocused }: EvidencePanelProps) {
  if (chunks.length === 0) {
    return (
      <div className="surface-panel p-7 text-center">
        <BookOpen className="h-7 w-7 text-charcoal-ink mx-auto mb-2.5" strokeWidth={1.25} />
        <p className="text-sm text-sage-support font-serif">
          No matching regulatory passages were found for this query.
        </p>
      </div>
    );
  }

  return (
    <div className="surface-panel p-5 sm:p-6 flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between pb-2 gap-2">
        <h3 className="font-serif text-lg sm:text-xl font-normal text-sage-ink">
          Official Sources — Original Wording ({chunks.length})
        </h3>
        <span className="text-xs text-sage-dim">
          Click any item to read the exact wording from the official PDF
        </span>
      </div>

      <div className="space-y-2.5">
        {chunks.map((chunk, idx) => (
          <SourceCard
            key={`${chunk.chunk_id}-${idx}`}
            chunk={chunk}
            index={idx}
            isActive={activeChunkId?.trim().toLowerCase() === chunk.chunk_id.trim().toLowerCase()}
            onExpand={() => onChunkFocused?.(chunk.chunk_id)}
          />
        ))}
      </div>
    </div>
  );
}
