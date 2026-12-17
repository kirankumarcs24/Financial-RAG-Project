import React, { useMemo, useState } from 'react';
import { AlertCircle, Copy, Check, Clock, KeyRound, RefreshCw } from 'lucide-react';
import { ValidationBadge } from './ValidationBadge';
import { CitationList } from './CitationList';
import {
  deduplicateCitations,
  filterAnswerGeneralWarnings,
  isExampleHeading,
  SUPPRESSED_INTRO_HEADINGS,
} from './citationUtils';
import { SafeMarkdown } from '../markdown/SafeMarkdown';
import { categorizeError, summarizeErrorDetail } from './errorUtils';
import type { AskResponse } from '../../types/api';

interface AnswerPanelProps {
  response: AskResponse;
  onCitationClick?: (chunkId: string) => void;
  activeChunkId?: string | null;
  onRetry?: () => void;
  retrying?: boolean;
}

export function AnswerPanel({
  response,
  onCitationClick,
  activeChunkId,
  onRetry,
  retrying = false,
}: AnswerPanelProps) {
  const {
    answer,
    citations,
    abstained,
    abstention_reason,
    is_fully_verified,
    citation_validation,
    warnings,
    error,
    retrieval_time_ms,
    generation_time_ms,
    resolved_mode,
    mode_notice,
    effective_query,
  } = response;

  const [copied, setCopied] = useState(false);
  const errorCategory = useMemo(() => (error ? categorizeError(error) : null), [error]);
  const uniqueCitations = useMemo(() => deduplicateCitations(citations), [citations]);

  const citationIndexMap = useMemo(() => {
    const map = new Map<string, number>();
    uniqueCitations.forEach((c, i) => {
      map.set(c.chunk_id.trim().toLowerCase(), i + 1);
    });
    return map;
  }, [uniqueCitations]);

  const renderRegulatoryCitation = (chunkId: string, key: string) => {
    const lowerId = chunkId.trim().toLowerCase();
    const citNum = citationIndexMap.get(lowerId) ?? '?';
    const citation = uniqueCitations.find(
      (c) => c.chunk_id.trim().toLowerCase() === lowerId,
    );
    const isWithdrawn = citation?.status === 'withdrawn';
    const isActive = activeChunkId?.trim().toLowerCase() === lowerId;

    return (
      <button
        key={key}
        type="button"
        onClick={() => onCitationClick?.(citation?.chunk_id ?? chunkId)}
        className={`citation-tag ${isActive ? 'highlighted' : ''} ${
          isWithdrawn ? 'withdrawn-cit' : ''
        }`}
        title={
          isWithdrawn
            ? `[${citNum}] Withdrawn regulation — historical reference only`
            : `[${citNum}] Click to inspect supporting source`
        }
      >
        [{citNum}]
      </button>
    );
  };

  const handleCopyAnswer = () => {
    if (!answer) return;
    navigator.clipboard
      .writeText(answer)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      })
      .catch(() => {});
  };

  return (
    <div className="surface-panel p-5 sm:p-7 flex flex-col gap-5">
      {/* Header label */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-olive-light" />
          <h3 className="font-serif text-lg sm:text-xl font-normal text-sage-ink">
            Simple English Explanation
          </h3>
        </div>

        {!abstained && answer && (
          <button
            type="button"
            onClick={handleCopyAnswer}
            className="inline-flex items-center gap-1.5 text-[11px] font-mono uppercase tracking-wider
                       text-sage-dim hover:text-sage-ink border border-charcoal-line bg-obsidian-soft
                       px-2.5 py-1 rounded-sm transition-colors"
            title="Copy answer text"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-olive-light" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
        )}
      </div>

      {/* Error banner */}
      {error && (
        <div
          role="alert"
          className="flex flex-col gap-3 p-4 rounded-md border bg-warning-bg border-warning-border text-warning-text"
        >
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-start gap-2.5">
              {errorCategory === 'transient_availability' ? (
                <Clock className="h-4 w-4 text-warning-text mt-0.5 shrink-0" strokeWidth={1.75} />
              ) : errorCategory === 'configuration' ? (
                <KeyRound className="h-4 w-4 text-warning-text mt-0.5 shrink-0" strokeWidth={1.75} />
              ) : (
                <AlertCircle className="h-4 w-4 text-warning-text mt-0.5 shrink-0" strokeWidth={1.75} />
              )}
              <div>
                <p className="text-sm font-serif font-semibold text-sage-ink">
                  {errorCategory === 'quota_exhausted'
                    ? 'AI Answer Limit Reached Temporarily'
                    : errorCategory === 'transient_availability'
                    ? 'Answer Service Temporarily Busy'
                    : errorCategory === 'configuration'
                    ? 'Answer Service Unavailable'
                    : 'Could Not Prepare Answer'}
                </p>
                <p className="text-xs mt-1 leading-relaxed text-warning-text/90">
                  {errorCategory === 'quota_exhausted'
                    ? 'The AI explanation service has reached its temporary usage limit. The matching official pages are still shown below, and you can retry in a little while.'
                    : errorCategory === 'transient_availability'
                    ? 'The AI explanation service is temporarily busy or took too long to respond. The matching official pages are still shown below, and you can retry now without searching again.'
                    : errorCategory === 'configuration'
                    ? 'The AI explanation service could not complete this request. You can still read the matching official pages below.'
                    : 'A written summary could not be prepared right now. You can still read the matching official pages below.'}
                </p>
                <p className="text-[11px] font-mono text-warning-muted mt-2 break-words">
                  {summarizeErrorDetail(error)}
                </p>
              </div>
            </div>

            {onRetry && (
              <button
                type="button"
                disabled={retrying}
                onClick={onRetry}
                className="btn-olive-secondary px-3 py-1.5 text-[11px] shrink-0"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${retrying ? 'animate-spin' : ''}`} />
                {retrying ? 'Generating…' : 'Retry Generation'}
              </button>
            )}
          </div>
        </div>
      )}

      {/* General warnings (deduplicated; per-chunk withdrawn notices consolidated in ValidationBadge) */}
      {(() => {
        const showValidationBanner = Boolean(!error || answer || abstained);
        const visibleWarnings = filterAnswerGeneralWarnings(warnings, {
          error,
          hasValidationBanner: showValidationBanner && Boolean(citation_validation),
        });
        if (visibleWarnings.length === 0) return null;
        return (
          <div className="space-y-2">
            {visibleWarnings.map((w, i) => (
              <div
                key={i}
                className="flex items-start gap-2.5 bg-warning-bg/70 border border-warning-border p-3 rounded-md"
              >
                <span className="text-warning-text text-[11px] font-mono font-semibold uppercase tracking-wider shrink-0 mt-0.5">
                  Notice
                </span>
                <p className="text-xs text-warning-text/90 leading-relaxed">{w}</p>
              </div>
            ))}
          </div>
        );
      })()}

      {/* Source verification status */}
      {(!error || answer || abstained) && (
        <ValidationBadge
          isFullyVerified={is_fully_verified}
          abstained={abstained}
          validation={citation_validation}
          citations={uniqueCitations}
          resolvedMode={resolved_mode}
          modeNotice={mode_notice}
        />
      )}

      {effective_query && effective_query !== response.question && (
        <p className="text-[11px] font-mono text-sage-dim bg-obsidian-soft border border-charcoal-line px-3 py-1.5 rounded-sm">
          Interpreted with prior context: {effective_query}
        </p>
      )}

      {/* Grounded Consolidated Answer */}
      {!abstained && answer && (
        <div className="bg-obsidian-soft/80 border border-charcoal-line rounded-md p-5 sm:p-6">
          <SafeMarkdown
            content={answer}
            suppressIntroHeadings={SUPPRESSED_INTRO_HEADINGS}
            renderCitation={renderRegulatoryCitation}
            isHighlightedHeading={isExampleHeading}
            splitLongParagraphs
            highlightKeyFacts
            renderHeadingBadge={(headingText) =>
              isExampleHeading(headingText) ? (
                <span className="ml-2 inline-block align-middle text-[10px] font-sans font-normal px-2 py-0.5 rounded-full bg-olive-wash border border-olive/40 text-olive-light">
                  Example only — not an official rule
                </span>
              ) : null
            }
          />
        </div>
      )}

      {/* Abstention message (show plain honest message clearly even when abstained) */}
      {abstained && (
        <div className="bg-obsidian-soft border border-charcoal-line rounded-md p-5 space-y-2">
          <p className="text-sm sm:text-base text-sage-ink leading-relaxed">
            {answer || 'I could not find enough information in the available official documents to answer this confidently.'}
          </p>
          {abstention_reason && (
            <p className="text-xs text-sage-dim leading-relaxed">{abstention_reason}</p>
          )}
        </div>
      )}

      {/* Numbered Citations & Document References */}
      <CitationList
        citations={citations}
        onCitationClick={onCitationClick}
        activeChunkId={activeChunkId}
      />

      {/* Simple User Disclaimer & Timing */}
      <div className="pt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-sage-dim">
        <span>Based only on official documents · Scroll below to read the original wording.</span>
        <div className="flex flex-wrap items-center gap-3">
          {(retrieval_time_ms != null || generation_time_ms != null) && (
            <span className="font-mono text-[10px] text-sage-dim">
              {retrieval_time_ms != null && `Found ${(retrieval_time_ms / 1000).toFixed(2)}s`}
              {retrieval_time_ms != null && generation_time_ms != null && ' · '}
              {generation_time_ms != null && `Explained ${(generation_time_ms / 1000).toFixed(2)}s`}
            </span>
          )}
          <span>Always check important decisions in the official document.</span>
        </div>
      </div>
    </div>
  );
}
