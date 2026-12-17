import React, { useMemo } from 'react';
import type { CompanyAnswerCitation } from '../../types/company';
import { SafeMarkdown } from '../markdown/SafeMarkdown';

interface CompanyProseProps {
  text: string;
  citations?: CompanyAnswerCitation[];
  onCitationClick?: (chunkId: string) => void;
  highlightedChunkId?: string | null;
  compact?: boolean;
  suppressIntroHeadings?: ReadonlySet<string>;
}

/**
 * Cleanly formats Markdown AI answers and explanations into safe headings,
 * paragraphs, lists, links, and clickable company report citations.
 */
export function CompanyProse({
  text,
  citations = [],
  onCitationClick,
  highlightedChunkId,
  compact = false,
  suppressIntroHeadings,
}: CompanyProseProps) {
  const indexMap = useMemo(() => {
    const map = new Map<string, number>();
    citations.forEach((c, i) => {
      map.set(c.chunk_id.trim().toLowerCase(), i + 1);
    });
    return map;
  }, [citations]);

  const renderCompanyCitation = (chunkId: string, key: string) => {
    const lowerId = chunkId.trim().toLowerCase();
    const cit = citations.find(
      (c) => c.chunk_id.trim().toLowerCase() === lowerId,
    );
    const citNum = indexMap.get(lowerId);
    const isActive = highlightedChunkId?.trim().toLowerCase() === lowerId;
    const label =
      cit && cit.is_valid && cit.title
        ? `[${citNum ?? 'Ref'} · p.${cit.page_start}]`
        : citNum
          ? `[${citNum}]`
          : '[Source]';

    if (onCitationClick && cit) {
      return (
        <button
          key={key}
          type="button"
          onClick={() => onCitationClick(cit.chunk_id)}
          className={`citation-tag ${isActive ? 'highlighted' : ''}`}
          title={
            cit.is_valid && cit.title
              ? `${cit.title} (${cit.fiscal_year}, p. ${cit.page_start}) — click to read passage`
              : 'Click to inspect source excerpt'
          }
        >
          {label}
        </button>
      );
    }

    return (
      <span key={key} className="citation-tag cursor-default">
        {label}
      </span>
    );
  };

  return (
    <SafeMarkdown
      content={text}
      suppressIntroHeadings={suppressIntroHeadings}
      renderCitation={renderCompanyCitation}
      compact={compact}
      splitLongParagraphs
      highlightKeyFacts
    />
  );
}
