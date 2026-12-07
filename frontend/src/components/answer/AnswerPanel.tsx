import React, { useMemo, useState } from 'react';
import { AlertCircle, Copy, Check, Clock, KeyRound, RefreshCw } from 'lucide-react';
import { ValidationBadge } from './ValidationBadge';
import { CitationList } from './CitationList';
import { deduplicateCitations, parseTagChunkIds } from './citationUtils';
import { categorizeError, summarizeErrorDetail } from './errorUtils';
import type { AskResponse } from '../../types/api';

interface AnswerPanelProps {
  response: AskResponse;
  onCitationClick?: (chunkId: string) => void;
  activeChunkId?: string | null;
  onRetry?: () => void;
  retrying?: boolean;
}

function formatInlineText(
  text: string,
  uniqueCitations: AskResponse['citations'],
  onCitationClick?: (id: string) => void,
  activeChunkId?: string | null,
  keyPrefix = 'seg',
): React.ReactNode[] {
  // Split first on [Citation: ...] tags so citations remain interactive inside bold/italic/lists/headings
  const CITATION_RE = /(\[Citation:\s*[^\]]+\])/gi;
  const segments = text.split(CITATION_RE);

  const indexMap = new Map<string, number>();
  uniqueCitations.forEach((c, i) => {
    indexMap.set(c.chunk_id.trim().toLowerCase(), i + 1);
  });

  const result: React.ReactNode[] = [];
  segments.forEach((seg, segIdx) => {
    if (!seg) return;
    const citMatch = /^\[Citation:\s*([^\]]+)\]$/i.exec(seg);
    if (citMatch) {
      const chunkIds = parseTagChunkIds(citMatch[1]);
      chunkIds.forEach((chunkId, idIdx) => {
        const citNum = indexMap.get(chunkId.toLowerCase()) ?? '?';
        const citation = uniqueCitations.find(
          (c) => c.chunk_id.trim().toLowerCase() === chunkId.toLowerCase(),
        );
        const isWithdrawn = citation?.status === 'withdrawn';
        const isActive = activeChunkId?.trim().toLowerCase() === chunkId.toLowerCase();

        result.push(
          <button
            key={`${keyPrefix}-cit-${segIdx}-${idIdx}-${chunkId}`}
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
          </button>,
        );
      });
      return;
    }

    // Format bold **...** and italic *...* inside plain text segment
    const tokenRegex = /(\*\*[^*]+\*\*|\*[^*]+\*)/g;
    const parts = seg.split(tokenRegex);
    parts.forEach((part, pIdx) => {
      if (!part) return;
      const k = `${keyPrefix}-${segIdx}-${pIdx}`;
      if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
        result.push(
          <strong key={k} className="font-semibold text-sage-ink">
            {part.slice(2, -2)}
          </strong>,
        );
      } else if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
        result.push(
          <em key={k} className="italic text-sage-support">
            {part.slice(1, -1)}
          </em>,
        );
      } else {
        result.push(part);
      }
    });
  });

  return result;
}

/**
 * Render a single consolidated Markdown answer into structured headings,
 * numbered points, bullet lists, and paragraphs with interactive citations.
 */
function renderStructuredAnswer(
  answerText: string,
  citations: AskResponse['citations'],
  onCitationClick?: (id: string) => void,
  activeChunkId?: string | null,
): React.ReactNode[] {
  const lines = answerText.replace(/\r\n/g, '\n').split('\n');
  const blocks: React.ReactNode[] = [];
  let paraBuffer: string[] = [];
  let listItems: string[] = [];
  let listKind: 'ol' | 'ul' | null = null;
  let blockCounter = 0;

  const flushParagraph = () => {
    if (paraBuffer.length === 0) return;
    const joined = paraBuffer.join(' ').trim();
    if (joined) {
      const id = blockCounter++;
      blocks.push(
        <p key={`p-${id}`} className="mb-3.5 leading-relaxed text-sage-body">
          {formatInlineText(joined, citations, onCitationClick, activeChunkId, `p-${id}`)}
        </p>,
      );
    }
    paraBuffer = [];
  };

  const flushList = () => {
    if (listItems.length === 0 || !listKind) return;
    const id = blockCounter++;
    const Tag = listKind === 'ol' ? 'ol' : 'ul';
    const listClass =
      listKind === 'ol'
        ? 'list-decimal pl-6 space-y-2 my-3 text-sage-body'
        : 'list-disc pl-6 space-y-1.5 my-3 text-sage-body';
    blocks.push(
      <Tag key={`list-${id}`} className={listClass}>
        {listItems.map((itemText, idx) => (
          <li key={`li-${id}-${idx}`} className="leading-relaxed pl-1">
            {formatInlineText(
              itemText,
              citations,
              onCitationClick,
              activeChunkId,
              `li-${id}-${idx}`,
            )}
          </li>
        ))}
      </Tag>,
    );
    listItems = [];
    listKind = null;
  };

  for (const rawLine of lines) {
    const trimmed = rawLine.trim();

    if (!trimmed) {
      flushParagraph();
      flushList();
      continue;
    }

    const headingMatch = /^(#{1,4})\s+(.+)$/.exec(trimmed);
    if (headingMatch) {
      flushParagraph();
      flushList();
      const level = headingMatch[1].length;
      const headingContent = headingMatch[2].trim();
      const id = blockCounter++;
      const cls =
        level <= 2
          ? 'font-serif text-xl font-medium text-sage-ink mt-5 mb-2.5 first:mt-0'
          : 'font-serif text-lg font-medium text-sage-ink mt-4 mb-2 first:mt-0';
      blocks.push(
        <h4 key={`h-${id}`} className={cls}>
          {formatInlineText(headingContent, citations, onCitationClick, activeChunkId, `h-${id}`)}
        </h4>,
      );
      continue;
    }

    const olMatch = /^\d+[.)]\s+(.+)$/.exec(trimmed);
    if (olMatch) {
      flushParagraph();
      if (listKind !== 'ol') {
        flushList();
        listKind = 'ol';
      }
      listItems.push(olMatch[1]);
      continue;
    }

    const ulMatch = /^[-*•]\s+(.+)$/.exec(trimmed);
    if (ulMatch) {
      flushParagraph();
      if (listKind !== 'ul') {
        flushList();
        listKind = 'ul';
      }
      listItems.push(ulMatch[1]);
      continue;
    }

    // Continuation of an open list item if indented
    if (listKind && /^\s{2,}/.test(rawLine) && listItems.length > 0) {
      listItems[listItems.length - 1] += ` ${trimmed}`;
      continue;
    }

    flushList();
    paraBuffer.push(trimmed);
  }

  flushParagraph();
  flushList();
  return blocks;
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
  } = response;

  const [copied, setCopied] = useState(false);
  const errorCategory = useMemo(() => (error ? categorizeError(error) : null), [error]);
  const uniqueCitations = useMemo(() => deduplicateCitations(citations), [citations]);

  const renderedBlocks = useMemo(
    () => renderStructuredAnswer(answer, uniqueCitations, onCitationClick, activeChunkId),
    [answer, uniqueCitations, onCitationClick, activeChunkId],
  );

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
          <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-sage-ink">
            REGULATORY ANSWER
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
                    ? 'AI Answer Quota Temporarily Exhausted'
                    : errorCategory === 'transient_availability'
                    ? 'Answer Service Temporarily Unavailable'
                    : errorCategory === 'configuration'
                    ? 'Answer Generation Configuration Required'
                    : 'Unable to Prepare Synthesized Answer'}
                </p>
                <p className="text-xs mt-1 leading-relaxed text-warning-text/90">
                  {errorCategory === 'quota_exhausted'
                    ? 'Gemini answer generation is currently unavailable because the API quota or rate limit has been reached. Your retrieved regulatory passages remain below for review, and you can retry generation later without repeating search.'
                    : errorCategory === 'transient_availability'
                    ? 'The Gemini answer service is temporarily unavailable due to high demand or a timeout (503/504). Your retrieved regulatory passages remain below for review, and you can retry generation without repeating search.'
                    : errorCategory === 'configuration'
                    ? 'The answer service could not authenticate or access the configured language model. Your retrieved regulatory passages remain available below for direct review.'
                    : 'A synthesized answer could not be generated right now. Your retrieved regulatory passages remain available below for direct review.'}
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

      {/* General warnings (exclude redundant generation failure text if error banner is already shown) */}
      {warnings.filter((w) => !error || !w.toLowerCase().includes('answer generation')).length > 0 && (
        <div className="space-y-2">
          {warnings
            .filter((w) => !error || !w.toLowerCase().includes('answer generation'))
            .map((w, i) => (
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
      )}

      {/* Source verification status */}
      {(!error || answer || abstained) && (
        <ValidationBadge
          isFullyVerified={is_fully_verified}
          abstained={abstained}
          validation={citation_validation}
        />
      )}

      {/* Grounded Consolidated Answer */}
      {!abstained && answer && (
        <div className="answer-prose bg-obsidian-soft/80 border border-charcoal-line rounded-md p-5 sm:p-6">
          {renderedBlocks}
        </div>
      )}

      {/* Abstention explanation */}
      {abstained && abstention_reason && !answer && (
        <div className="text-sm text-sage-support italic bg-obsidian-soft p-4 border border-charcoal-line rounded-md leading-relaxed">
          {abstention_reason}
        </div>
      )}

      {/* Numbered Citations & Document References */}
      <CitationList
        citations={citations}
        onCitationClick={onCitationClick}
        activeChunkId={activeChunkId}
      />

      {/* Simple User Disclaimer & Timing */}
      <div className="pt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-sage-dim">
        <span>Synthesized solely from retrieved regulatory passages.</span>
        <div className="flex flex-wrap items-center gap-3">
          {(retrieval_time_ms != null || generation_time_ms != null) && (
            <span className="font-mono text-[10px] text-sage-dim">
              {retrieval_time_ms != null && `Retrieved ${(retrieval_time_ms / 1000).toFixed(2)}s`}
              {retrieval_time_ms != null && generation_time_ms != null && ' · '}
              {generation_time_ms != null && `Synthesized ${(generation_time_ms / 1000).toFixed(2)}s`}
            </span>
          )}
          <span>Always verify against official regulator publications.</span>
        </div>
      </div>
    </div>
  );
}
