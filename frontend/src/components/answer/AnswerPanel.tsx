import React, { useMemo, useState } from 'react';
import { AlertCircle, Cpu, Copy, Check } from 'lucide-react';
import { ValidationBadge } from './ValidationBadge';
import { CitationList } from './CitationList';
import type { AskResponse } from '../../types/api';

interface AnswerPanelProps {
  response: AskResponse;
  onCitationClick?: (chunkId: string) => void;
  activeChunkId?: string | null;
}

/**
 * Format markdown bold **text** and italic *text* into React elements.
 */
function formatInlineMarkdown(text: string, keyPrefix: string): React.ReactNode[] {
  const tokenRegex = /(\*\*[^*]+\*\*|\*[^*]+\*)/g;
  const parts = text.split(tokenRegex);

  return parts.map((part, idx) => {
    const key = `${keyPrefix}-${idx}`;
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={key} className="font-semibold text-navy">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={key} className="italic text-gray-700">
          {part.slice(1, -1)}
        </em>
      );
    }
    return part;
  });
}

/**
 * Parses answer text that may contain [Citation: chunk_id] tags.
 * Returns an array of React nodes: plain text segments interleaved with
 * clickable citation buttons.
 */
function parseAnswerWithCitations(
  text: string,
  citations: AskResponse['citations'],
  onCitationClick?: (id: string) => void,
  activeChunkId?: string | null,
): React.ReactNode[] {
  const CITATION_RE = /\[Citation:\s*([^\]]+)\]/gi;
  const nodes: React.ReactNode[] = [];
  let lastIndex = 0;

  // Build an index number map: chunk_id -> position in citations array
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
        className={`citation-tag ${isActive ? 'highlighted ring-2 ring-gold/60' : ''} ${
          isWithdrawn ? '!bg-amber-100 !border-amber-300 !text-amber-800' : ''
        }`}
        title={
          isWithdrawn
            ? `[${citNum}] WITHDRAWN document - historical reference only`
            : `[${citNum}] ${chunkId} - click to view in evidence explorer`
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

/** Render multi-paragraph text with inline markdown formatting. */
function renderParagraphs(nodes: React.ReactNode[]): React.ReactNode[] {
  const result: React.ReactNode[] = [];
  let currentGroup: React.ReactNode[] = [];

  const flushCurrent = (idx: number) => {
    if (currentGroup.length === 0) return;
    result.push(
      <p key={`para-${idx}`} className="mb-3.5 leading-relaxed text-gray-700">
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

export function AnswerPanel({ response, onCitationClick, activeChunkId }: AnswerPanelProps) {
  const {
    answer,
    citations,
    abstained,
    abstention_reason,
    is_fully_verified,
    citation_validation,
    warnings,
    model_name,
    error,
  } = response;

  const [copied, setCopied] = useState(false);

  // Parse answer with clickable citation tags
  const parsedNodes = useMemo(
    () => parseAnswerWithCitations(answer, citations, onCitationClick, activeChunkId),
    [answer, citations, onCitationClick, activeChunkId],
  );
  const paragraphs = useMemo(() => renderParagraphs(parsedNodes), [parsedNodes]);

  const handleCopyAnswer = () => {
    if (!answer) return;
    navigator.clipboard.writeText(answer).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }).catch(() => {});
  };

  return (
    <div className="card p-6 flex flex-col gap-5">
      {/* Configuration / network error banner */}
      {error && (
        <div className="flex items-start gap-2.5 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          <AlertCircle className="h-4 w-4 text-red-600 mt-0.5 shrink-0" strokeWidth={2} />
          <div>
            <p className="text-sm font-semibold text-red-800">Configuration Error</p>
            <p className="text-xs text-red-700 mt-0.5 leading-relaxed font-mono break-all">{error}</p>
          </div>
        </div>
      )}

      {/* General warnings (e.g. withdrawn document included) */}
      {warnings.length > 0 && (
        <div className="space-y-1.5">
          {warnings.map((w, i) => (
            <div
              key={i}
              className="flex items-start gap-2 bg-amber-50 border border-amber-200 rounded px-3 py-2"
            >
              <span className="text-amber-600 text-xs font-bold mt-0.5">⚠️</span>
              <p className="text-xs text-amber-800 leading-relaxed">{w}</p>
            </div>
          ))}
        </div>
      )}

      {/* Validation status */}
      <ValidationBadge
        isFullyVerified={is_fully_verified}
        abstained={abstained}
        validation={citation_validation}
      />

      {/* Answer body */}
      {!abstained && answer && (
        <div>
          <div className="flex items-center justify-between mb-3">
            <h2 className="section-heading text-lg">Grounded Answer</h2>
            <button
              type="button"
              onClick={handleCopyAnswer}
              className="inline-flex items-center gap-1 text-xs text-navy/70 hover:text-navy border border-navy/15 rounded px-2.5 py-1 hover:bg-navy/5 transition-colors"
              title="Copy complete answer text"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-green-600" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? 'Copied' : 'Copy Answer'}
            </button>
          </div>
          <div className="answer-prose text-gray-800 text-[0.95rem] bg-white rounded-lg p-1">
            {paragraphs}
          </div>
        </div>
      )}

      {/* Abstention message when no inline answer */}
      {abstained && abstention_reason && !answer && (
        <div className="text-sm text-gray-600 italic bg-amber-50/50 p-4 rounded border border-amber-100">
          {abstention_reason}
        </div>
      )}

      {/* Citations */}
      <CitationList
        citations={citations}
        onCitationClick={onCitationClick}
        activeChunkId={activeChunkId}
      />

      {/* Model attribution */}
      {model_name && (
        <div className="pt-3 border-t border-gray-100 flex items-center gap-1.5 text-[10px] text-gray-400">
          <Cpu className="h-3 w-3" strokeWidth={1.5} />
          Model: {model_name} · Answers grounded in indexed regulatory provisions · Verify against official gazettes.
        </div>
      )}
    </div>
  );
}
