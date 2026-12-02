import React, { useMemo, useState } from 'react';
import { AlertCircle, Copy, Check, Clock, RefreshCw } from 'lucide-react';
import { ValidationBadge } from './ValidationBadge';
import { CitationList } from './CitationList';
import type { AskResponse } from '../../types/api';

interface AnswerPanelProps {
  response: AskResponse;
  onCitationClick?: (chunkId: string) => void;
  activeChunkId?: string | null;
  onRetry?: () => void;
}

type ErrorCategory = 'transient_availability' | 'configuration' | 'general';

function categorizeError(err: string): ErrorCategory {
  const lower = err.toLowerCase();
  if (
    lower.includes('api_key') ||
    lower.includes('missing gemini') ||
    lower.includes('unauthenticated') ||
    lower.includes('permission_denied') ||
    lower.includes('invalid api key') ||
    lower.includes('401') ||
    lower.includes('403')
  ) {
    return 'configuration';
  }
  if (
    lower.includes('503') ||
    lower.includes('unavailable') ||
    lower.includes('high demand') ||
    lower.includes('429') ||
    lower.includes('rate limit') ||
    lower.includes('resource_exhausted') ||
    lower.includes('quota') ||
    lower.includes('temporarily unavailable') ||
    lower.includes('timeout') ||
    lower.includes('deadline exceeded')
  ) {
    return 'transient_availability';
  }
  return 'general';
}

function formatInlineMarkdown(text: string, keyPrefix: string): React.ReactNode[] {
  const tokenRegex = /(\*\*[^*]+\*\*|\*[^*]+\*)/g;
  const parts = text.split(tokenRegex);

  return parts.map((part, idx) => {
    const key = `${keyPrefix}-${idx}`;
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={key} className="font-semibold text-sage-ink">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={key} className="italic text-sage-support">
          {part.slice(1, -1)}
        </em>
      );
    }
    return part;
  });
}

function parseAnswerWithCitations(
  text: string,
  citations: AskResponse['citations'],
  onCitationClick?: (id: string) => void,
  activeChunkId?: string | null,
): React.ReactNode[] {
  const CITATION_RE = /\[Citation:\s*([^\]]+)\]/gi;
  const nodes: React.ReactNode[] = [];
  let lastIndex = 0;

  const indexMap = new Map<string, number>();
  citations.forEach((c, i) => {
    indexMap.set(c.chunk_id.trim().toLowerCase(), i + 1);
  });

  let match: RegExpExecArray | null;
  while ((match = CITATION_RE.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }

    const chunkIdRaw = match[1].trim();
    const chunkId = chunkIdRaw.split(',')[0].trim();
    const citNum = indexMap.get(chunkId.toLowerCase()) ?? '?';
    const citation = citations.find(
      (c) => c.chunk_id.trim().toLowerCase() === chunkId.toLowerCase(),
    );
    const isWithdrawn = citation?.status === 'withdrawn';
    const isActive = activeChunkId?.trim().toLowerCase() === chunkId.toLowerCase();

    nodes.push(
      <button
        key={`${chunkId}-${match.index}`}
        type="button"
        onClick={() => onCitationClick?.(citation?.chunk_id ?? chunkId)}
        className={`citation-tag ${isActive ? 'highlighted' : ''} ${
          isWithdrawn ? 'withdrawn-cit' : ''
        }`}
        title={
          isWithdrawn
            ? `[${citNum}] Withdrawn regulation — historical reference only`
            : `[${citNum}] Click to inspect source passage`
        }
      >
        [{citNum}]
      </button>,
    );

    lastIndex = match.index + match[0].length;
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }

  return nodes;
}

function renderParagraphs(nodes: React.ReactNode[]): React.ReactNode[] {
  const result: React.ReactNode[] = [];
  let currentGroup: React.ReactNode[] = [];

  const flushCurrent = (idx: number) => {
    if (currentGroup.length === 0) return;
    result.push(
      <p key={`para-${idx}`} className="mb-4 leading-relaxed text-sage-body">
        {currentGroup}
      </p>,
    );
    currentGroup = [];
  };

  nodes.forEach((node, nodeIdx) => {
    if (typeof node === 'string') {
      const paragraphs = node.split(/\n\s*\n/);
      paragraphs.forEach((pText, pIdx) => {
        if (pIdx > 0) {
          flushCurrent(nodeIdx * 100 + pIdx);
        }
        if (pText.trim()) {
          const formatted = formatInlineMarkdown(pText, `inline-${nodeIdx}-${pIdx}`);
          currentGroup.push(...formatted);
        }
      });
    } else {
      currentGroup.push(node);
    }
  });

  flushCurrent(99999);
  return result;
}

export function AnswerPanel({ response, onCitationClick, activeChunkId, onRetry }: AnswerPanelProps) {
  const {
    answer,
    citations,
    abstained,
    abstention_reason,
    is_fully_verified,
    citation_validation,
    warnings,
    error,
  } = response;

  const [copied, setCopied] = useState(false);
  const errorCategory = useMemo(() => (error ? categorizeError(error) : null), [error]);

  const parsedNodes = useMemo(
    () => parseAnswerWithCitations(answer, citations, onCitationClick, activeChunkId),
    [answer, citations, onCitationClick, activeChunkId],
  );
  const paragraphs = useMemo(() => renderParagraphs(parsedNodes), [parsedNodes]);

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
          <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-sage-support">
            Regulatory Answer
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
        <div className="flex flex-col gap-3 p-4 rounded-md border bg-warning-bg border-warning-border text-warning-text">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-start gap-2.5">
              {errorCategory === 'transient_availability' ? (
                <Clock className="h-4 w-4 text-warning-text mt-0.5 shrink-0" strokeWidth={1.75} />
              ) : (
                <AlertCircle className="h-4 w-4 text-warning-text mt-0.5 shrink-0" strokeWidth={1.75} />
              )}
              <div>
                <p className="text-sm font-serif font-semibold text-sage-ink">
                  {errorCategory === 'transient_availability'
                    ? 'Answer Service Temporarily Busy'
                    : errorCategory === 'configuration'
                    ? 'Answer Generation Unavailable'
                    : 'Unable to Prepare Synthesized Answer'}
                </p>
                <p className="text-xs mt-1 leading-relaxed text-warning-text/90">
                  {errorCategory === 'transient_availability'
                    ? 'The regulatory answer service is currently experiencing high demand. Please retry in a moment. Relevant source passages from official documents remain available alongside this panel.'
                    : 'A synthesized answer could not be generated right now. The relevant source passages retrieved from official documents remain visible for your review.'}
                </p>
              </div>
            </div>

            {onRetry && (
              <button
                type="button"
                onClick={onRetry}
                className="btn-olive-secondary px-3 py-1.5 text-[11px] shrink-0"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Retry
              </button>
            )}
          </div>
        </div>
      )}

      {/* General warnings */}
      {warnings.length > 0 && (
        <div className="space-y-2">
          {warnings.map((w, i) => (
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

      {/* Grounded Answer Prose */}
      {!abstained && answer && (
        <div className="answer-prose bg-obsidian-soft/80 border border-charcoal-line rounded-md p-4 sm:p-5">
          {paragraphs}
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

      {/* Simple User Disclaimer */}
      <div className="pt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-sage-dim">
        <span>Answers are synthesized solely from retrieved regulatory passages.</span>
        <span>Always verify against official regulator publications.</span>
      </div>
    </div>
  );
}
