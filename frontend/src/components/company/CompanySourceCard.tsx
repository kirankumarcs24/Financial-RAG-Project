import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  BookOpen,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  ExternalLink,
  FileText,
} from 'lucide-react';
import {
  getCompanyDocumentPagePreviewUrl,
  getCompanyDocumentPdfPageFrameUrl,
  getCompanyDocumentPdfUrl,
} from '../../api/companyClient';
import type { CompanyRetrievedChunk } from '../../types/company';
import { normalizeCitedPageBounds, stepCitedPage } from './companyUtils';
import { Spinner } from '../ui/Spinner';

interface CompanySourceCardProps {
  chunk: CompanyRetrievedChunk;
  anchorId: string;
  citationLabel?: string;
  isExpanded: boolean;
  isHighlighted?: boolean;
  onToggle: () => void;
}

export function CompanySourceCard({
  chunk,
  anchorId,
  citationLabel,
  isExpanded,
  isHighlighted = false,
  onToggle,
}: CompanySourceCardProps) {
  const { minPage, maxPage } = normalizeCitedPageBounds(chunk.page_start, chunk.page_end);
  const totalInRange = maxPage - minPage + 1;

  const [currentPage, setCurrentPage] = useState<number>(minPage);
  const [viewerMode, setViewerMode] = useState<'image' | 'pdf'>('image');
  const [pageLoading, setPageLoading] = useState<boolean>(false);
  const [pdfUnavailable, setPdfUnavailable] = useState<boolean>(false);
  const [showExtractedText, setShowExtractedText] = useState<boolean>(false);
  const [showTechDetails, setShowTechDetails] = useState<boolean>(false);
  const imgRef = useRef<HTMLImageElement | null>(null);

  // Sync bounded starting page cleanly when a new chunk renders
  useEffect(() => {
    setCurrentPage(minPage);
    setPdfUnavailable(false);
    setShowExtractedText(false);
  }, [chunk.chunk_id, minPage]);

  useEffect(() => {
    if (!isExpanded || pdfUnavailable) {
      setPageLoading(false);
      return;
    }
    if (viewerMode === 'image' && imgRef.current?.complete && imgRef.current.naturalWidth > 0) {
      setPageLoading(false);
    } else {
      setPageLoading(true);
    }
  }, [isExpanded, currentPage, viewerMode, pdfUnavailable]);

  const hasDocId = Boolean(chunk.doc_id && chunk.doc_id.trim().length > 0);
  const fullPdfUrl = hasDocId ? getCompanyDocumentPdfUrl(chunk.doc_id, currentPage) : '';
  const pagePreviewUrl = hasDocId ? getCompanyDocumentPagePreviewUrl(chunk.doc_id, currentPage) : '';
  const pageFrameUrl = hasDocId ? getCompanyDocumentPdfPageFrameUrl(chunk.doc_id, currentPage) : '';

  const handleStep = (delta: -1 | 1) => {
    setCurrentPage((prev) => stepCitedPage(prev, delta, minPage, maxPage));
  };

  const handlePreviewError = () => {
    setPageLoading(false);
    setPdfUnavailable(true);
    setShowExtractedText(true);
  };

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
        <div className="space-y-0.5 min-w-0 flex-1">
          <p className="text-xs sm:text-sm font-medium text-sage-ink flex flex-wrap items-center gap-x-2 gap-y-1">
            {citationLabel && (
              <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-charcoal border border-[#303629] text-[11px] font-mono text-olive-light">
                {citationLabel}
              </span>
            )}
            <span>{chunk.title}</span>
            <span className="font-normal text-olive-light">
              · {chunk.fiscal_year}, {minPage === maxPage ? `page ${minPage}` : `pages ${minPage}–${maxPage}`}
            </span>
          </p>
          <p className="text-xs text-sage-dim truncate">
            {chunk.section_path || chunk.context_header || 'Official report excerpt'}
          </p>
        </div>
        {isExpanded ? (
          <ChevronUp className="w-4 h-4 text-sage-dim shrink-0 mt-1" aria-hidden="true" />
        ) : (
          <ChevronDown className="w-4 h-4 text-sage-dim shrink-0 mt-1" aria-hidden="true" />
        )}
      </button>

      {isExpanded && (
        <div className="px-3 sm:px-4 pb-4 pt-3 border-t border-[#242820] space-y-3 text-xs sm:text-sm">
          {/* PDF Controls Bar */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-charcoal/80 border border-[#2A3024] px-3 py-2">
            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex items-center gap-1" role="group" aria-label="Cited page navigation">
                <button
                  type="button"
                  onClick={() => handleStep(-1)}
                  disabled={currentPage <= minPage}
                  aria-label="Previous cited page"
                  className="inline-flex items-center gap-1 px-2 py-1 rounded border border-[#303629] bg-obsidian text-xs text-sage-support hover:text-sage-ink hover:border-olive disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
                  <span className="hidden sm:inline">Prev</span>
                </button>

                <span
                  className="px-2.5 py-1 text-xs font-mono text-sage-ink bg-obsidian-soft border border-[#262B21] rounded"
                  data-testid="pdf-current-page"
                >
                  Page {currentPage}
                </span>

                <button
                  type="button"
                  onClick={() => handleStep(1)}
                  disabled={currentPage >= maxPage}
                  aria-label="Next cited page"
                  className="inline-flex items-center gap-1 px-2 py-1 rounded border border-[#303629] bg-obsidian text-xs text-sage-support hover:text-sage-ink hover:border-olive disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  <span className="hidden sm:inline">Next</span>
                  <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </div>

              <span className="text-[11px] text-sage-dim">
                {minPage === maxPage
                  ? `Cited page ${minPage}`
                  : `Cited range: pp. ${minPage}–${maxPage} (${totalInRange} pages)`}
              </span>
            </div>

            {hasDocId && !pdfUnavailable && (
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setViewerMode((m) => (m === 'image' ? 'pdf' : 'image'))}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#303629] bg-obsidian text-[11px] text-sage-support hover:text-olive-light hover:border-olive transition-colors"
                >
                  <FileText className="w-3 h-3" aria-hidden="true" />
                  <span>{viewerMode === 'image' ? 'Embedded PDF' : 'Page Preview'}</span>
                </button>

                <a
                  href={fullPdfUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-olive/40 bg-olive-wash text-[11px] text-olive-light hover:border-olive transition-colors"
                >
                  <span>Open full PDF</span>
                  <ExternalLink className="w-3 h-3" aria-hidden="true" />
                </a>
              </div>
            )}
          </div>

          {/* Primary Visual Preview: Original Annual Report PDF Page */}
          {!hasDocId || pdfUnavailable ? (
            <div
              role="note"
              className="rounded-lg bg-warning-bg border border-warning-border px-3.5 py-3 text-xs text-warning-text flex items-start gap-2"
            >
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-medium">Original PDF page preview unavailable for this source</p>
                <p className="text-warning-text/90">
                  The archived PDF file for this entry could not be loaded locally, so the extracted
                  text from page {currentPage} is shown below instead.
                </p>
              </div>
            </div>
          ) : viewerMode === 'pdf' ? (
            <div className="relative rounded-lg border border-[#2A3024] bg-[#0B0D0A] overflow-hidden">
              {pageLoading && (
                <div className="flex items-center justify-center gap-2 py-3 text-xs text-sage-dim border-b border-[#242820]">
                  <Spinner className="w-3.5 h-3.5" />
                  <span>Loading PDF page {currentPage}…</span>
                </div>
              )}
              <iframe
                key={`${chunk.doc_id}-${currentPage}`}
                src={pageFrameUrl}
                title={`${chunk.title} — Page ${currentPage}`}
                onLoad={() => setPageLoading(false)}
                onError={handlePreviewError}
                className="w-full h-[460px] sm:h-[640px] bg-white"
              />
            </div>
          ) : (
            <div className="relative rounded-lg border border-[#2A3024] bg-[#0B0D0A] p-2 sm:p-3 overflow-x-auto">
              {pageLoading && (
                <div className="flex items-center justify-center gap-2 py-2.5 mb-2 text-xs text-sage-dim">
                  <Spinner className="w-3.5 h-3.5" />
                  <span>Loading original report page {currentPage}…</span>
                </div>
              )}
              <img
                ref={imgRef}
                src={pagePreviewUrl}
                alt={`${chunk.title} (${chunk.fiscal_year}) — Original Page ${currentPage}`}
                onLoad={() => setPageLoading(false)}
                onError={handlePreviewError}
                className="mx-auto w-full max-w-[820px] h-auto rounded border border-[#2A3024] bg-white shadow-sm block"
              />
            </div>
          )}

          {/* Source provenance & Secondary Expandables */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <span className="text-xs text-sage-dim flex items-center gap-1.5">
              <BookOpen className="w-3.5 h-3.5" aria-hidden="true" />
              Source: {chunk.source_name} ({chunk.fiscal_year})
            </span>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => setShowExtractedText((prev) => !prev)}
                className="text-[11px] text-sage-support hover:text-olive-light underline-offset-2 hover:underline"
              >
                {showExtractedText ? 'Hide extracted text' : 'Text extracted from this page'}
              </button>

              <button
                type="button"
                onClick={() => setShowTechDetails((prev) => !prev)}
                className="text-[11px] text-sage-dim hover:text-olive-light"
              >
                {showTechDetails ? 'Hide technical details' : 'Show technical details'}
              </button>
            </div>
          </div>

          {showExtractedText && (
            <div className="rounded-lg bg-[#11140E] border border-[#262B21] p-3.5 space-y-1.5">
              <p className="text-[11px] font-medium text-sage-dim">
                Text extracted from page{minPage === maxPage ? ` ${minPage}` : `s ${minPage}–${maxPage}`}
              </p>
              <div className="text-xs text-sage-body leading-relaxed whitespace-pre-line max-h-72 overflow-y-auto pr-1">
                {chunk.parent_context || chunk.text}
              </div>
            </div>
          )}

          {showTechDetails && (
            <div className="rounded-lg bg-charcoal p-3 space-y-2 text-[11px] text-sage-dim">
              <p className="font-mono break-all">
                Document ID: {chunk.doc_id} · Reference: {chunk.document_reference} · Passage ID:{' '}
                {chunk.chunk_id}
              </p>
              {chunk.kv_evidence.length > 0 && (
                <ul className="flex flex-wrap gap-1.5">
                  {chunk.kv_evidence.map((kv, i) => (
                    <li
                      key={i}
                      className="px-2 py-0.5 rounded bg-obsidian border border-[#303629] font-mono text-sage-support break-words max-w-full"
                    >
                      {kv}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
