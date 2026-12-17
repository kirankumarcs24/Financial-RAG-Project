import React, { useState } from 'react';
import { BookOpen, ChevronDown, ChevronUp, ExternalLink, FileText, ShieldCheck } from 'lucide-react';
import { getInsurancePolicyPdfUrl } from '../../api/insuranceClient';
import type { InsuranceEvidenceChunk } from '../../types/insurance';

interface InsuranceEvidenceCardProps {
  chunk: InsuranceEvidenceChunk;
  index: number;
  anchorId: string;
  isExpanded: boolean;
  isHighlighted?: boolean;
  onToggle: () => void;
}

export function InsuranceEvidenceCard({
  chunk,
  index,
  anchorId,
  isExpanded,
  isHighlighted = false,
  onToggle,
}: InsuranceEvidenceCardProps) {
  const [showPdfPreview, setShowPdfPreview] = useState(false);

  const isIrdai = chunk.source_type === 'irdai_regulation';
  const pageLabel =
    chunk.page_end && chunk.page_end !== chunk.page_start
      ? `Pages ${chunk.page_start}–${chunk.page_end}`
      : `Page ${chunk.page_start}`;
  const pdfUrl = !isIrdai ? getInsurancePolicyPdfUrl(chunk.doc_id, chunk.page_start) : '';

  return (
    <div
      id={anchorId}
      className={`min-w-0 rounded-xl border transition-colors ${
        isHighlighted ? 'bg-olive-wash border-olive' : 'bg-obsidian border-[#242820]'
      }`}
    >
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={isExpanded}
        className="w-full text-left px-4 py-3 flex items-start justify-between gap-3 min-w-0"
      >
        <div className="space-y-1 min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2 text-xs sm:text-sm font-medium text-sage-ink">
            <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-charcoal border border-[#303629] text-[11px] font-mono text-olive-light">
              [{index}] · {pageLabel}
            </span>
            {isIrdai ? (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#1C2217] border border-[#323D27] text-[10px] font-mono uppercase tracking-wider text-olive-light">
                <ShieldCheck className="w-3 h-3" aria-hidden="true" />
                IRDAI Official Rule
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-charcoal border border-charcoal-line text-[10px] font-mono uppercase tracking-wider text-sage-support">
                <FileText className="w-3 h-3" aria-hidden="true" />
                Uploaded Policy
              </span>
            )}
            <span className="truncate">{chunk.section_path || chunk.title}</span>
          </div>
          <p className="text-[11px] text-sage-dim truncate">
            {chunk.title}
            {chunk.clause ? ` · ${chunk.clause}` : ''}
          </p>
        </div>

        <span className="inline-flex items-center gap-1 text-[11px] font-mono text-sage-dim shrink-0 pt-0.5">
          <span className="hidden sm:inline">{isExpanded ? 'Hide' : 'Read Wording'}</span>
          {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </span>
      </button>

      {isExpanded && (
        <div className="px-4 pb-4 pt-2 border-t border-charcoal-line/60 space-y-3">
          <div className="rounded-lg bg-charcoal p-3 border border-charcoal-line/80">
            <p className="text-[10px] font-mono uppercase tracking-widest text-olive-light mb-1.5 flex items-center gap-1.5">
              <BookOpen className="w-3.5 h-3.5" aria-hidden="true" />
              Original Excerpt ({pageLabel})
            </p>
            <p className="text-xs sm:text-sm text-sage-support whitespace-pre-wrap leading-relaxed">
              {chunk.text}
            </p>
          </div>

          {!isIrdai && pdfUrl && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setShowPdfPreview((p) => !p)}
                  className="btn-olive-secondary px-3 py-1.5 text-[11px]"
                >
                  {showPdfPreview ? 'Hide PDF Page Preview' : `View Original PDF (Page ${chunk.page_start})`}
                </button>
                <a
                  href={pdfUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-olive-secondary px-3 py-1.5 text-[11px] inline-flex items-center gap-1.5"
                >
                  <span>Open Page {chunk.page_start} in New Tab</span>
                  <ExternalLink className="w-3 h-3" aria-hidden="true" />
                </a>
              </div>

              {showPdfPreview && (
                <div className="rounded-lg overflow-hidden border border-charcoal-line bg-obsidian">
                  <iframe
                    src={pdfUrl}
                    title={`${chunk.title} — ${pageLabel}`}
                    className="w-full h-[420px] bg-white"
                  />
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
