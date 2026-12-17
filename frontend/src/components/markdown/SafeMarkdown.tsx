import React from 'react';
import {
  parseInlineMarkdown,
  parseMarkdownBlocks,
  type InlineNode,
  type MarkdownListItem,
} from './markdownParser';

export interface SafeMarkdownProps {
  content: string;
  /** Lowercased normalized headings to hide while keeping their body text in place. */
  suppressIntroHeadings?: ReadonlySet<string>;
  /** Custom renderer for inline [Citation: ...] chunk IDs. */
  renderCitation?: (chunkId: string, key: string) => React.ReactNode;
  /** Optional badge rendered after specific headings (e.g. Example callouts). */
  renderHeadingBadge?: (headingText: string) => React.ReactNode;
  /** Optional custom style matcher for headings (also renders the following block inside a distinct callout). */
  isHighlightedHeading?: (headingText: string) => boolean;
  /** Compact mode slightly tightens vertical margins (for nested AI note boxes). */
  compact?: boolean;
  /** Split long >4-sentence prose paragraphs into digestible 2-3 sentence paragraphs. */
  splitLongParagraphs?: boolean;
  /** Subtly highlight currency amounts, percentages, and key dates in body prose. */
  highlightKeyFacts?: boolean;
}

const KEY_FACT_RE =
  /(₹\s?[\d,]+(?:\.\d+)?(?:\s?(?:crore|lakh|million|billion))?|\b\d+(?:\.\d+)?%|\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b|\bFY\d{4}\b)/gi;

function renderHighlightedText(
  text: string,
  keyPrefix: string,
  enabled: boolean,
): React.ReactNode {
  if (!enabled || !text) return text;
  const parts: React.ReactNode[] = [];
  let lastIdx = 0;
  KEY_FACT_RE.lastIndex = 0;
  let m: RegExpExecArray | null;
  let count = 0;
  while ((m = KEY_FACT_RE.exec(text)) !== null) {
    if (m.index > lastIdx) {
      parts.push(text.slice(lastIdx, m.index));
    }
    parts.push(
      <span key={`${keyPrefix}-kf-${count++}`} className="font-medium text-sage-ink">
        {m[0]}
      </span>,
    );
    lastIdx = KEY_FACT_RE.lastIndex;
  }
  if (parts.length === 0) return text;
  if (lastIdx < text.length) parts.push(text.slice(lastIdx));
  return <>{parts}</>;
}

/**
 * Split an overly long uninterrupted paragraph (>4 sentences and >420 chars)
 * into digestible 2-3 sentence paragraphs without altering wording or citations.
 */
function breakLongParagraph(text: string, maxSentences = 3): string[] {
  if (text.length < 420) return [text];
  // Protect sentence endings that happen immediately before [Citation: ...]
  const protectedText = text.replace(/([.!?])\s+(?=\[Citation:)/gi, '$1\u0000');
  const rawSentences = protectedText
    .split(/(?<=[.!?])\s+(?=[A-Z0-9"“‘(])/)
    .map((s) => s.replace(/\u0000/g, ' ').trim())
    .filter(Boolean);

  if (rawSentences.length <= maxSentences + 1) {
    return [text];
  }

  const chunks: string[] = [];
  for (let i = 0; i < rawSentences.length; i += maxSentences) {
    chunks.push(rawSentences.slice(i, i + maxSentences).join(' '));
  }
  return chunks;
}

function renderInlineNodes(
  nodes: InlineNode[],
  renderCitation?: (chunkId: string, key: string) => React.ReactNode,
  keyPrefix = 'in',
  highlightFacts = false,
): React.ReactNode[] {
  return nodes.map((node, idx) => {
    const k = `${keyPrefix}-${idx}`;
    if (node.type === 'text') {
      return (
        <React.Fragment key={k}>
          {renderHighlightedText(node.text, k, highlightFacts)}
        </React.Fragment>
      );
    }
    if (node.type === 'code') {
      return (
        <code
          key={k}
          className="px-1.5 py-0.5 rounded bg-charcoal border border-charcoal-line font-mono text-[0.86em] text-sage-ink"
        >
          {node.text}
        </code>
      );
    }
    if (node.type === 'strong') {
      return (
        <strong key={k} className="font-semibold text-sage-ink">
          {renderInlineNodes(node.children, renderCitation, `${k}-s`, false)}
        </strong>
      );
    }
    if (node.type === 'em') {
      return (
        <em key={k} className="italic text-sage-support">
          {renderInlineNodes(node.children, renderCitation, `${k}-e`, false)}
        </em>
      );
    }
    if (node.type === 'link') {
      return (
        <a
          key={k}
          href={node.href}
          target="_blank"
          rel="noopener noreferrer"
          className="text-olive-light underline decoration-olive/60 underline-offset-2 hover:text-olive-bright transition-colors"
        >
          {renderInlineNodes(node.label, renderCitation, `${k}-a`, false)}
        </a>
      );
    }
    // node.type === 'citation'
    return (
      <React.Fragment key={k}>
        {node.chunkIds.map((cid, cIdx) => {
          const cKey = `${k}-cit-${cIdx}-${cid}`;
          if (renderCitation) {
            return renderCitation(cid, cKey);
          }
          return (
            <span key={cKey} className="citation-tag cursor-default">
              [{cid}]
            </span>
          );
        })}
      </React.Fragment>
    );
  });
}

function renderListItems(
  items: MarkdownListItem[],
  ordered: boolean,
  renderCitation?: (chunkId: string, key: string) => React.ReactNode,
  keyPrefix = 'list',
  compact = false,
  highlightFacts = false,
): React.ReactNode {
  const Tag = ordered ? 'ol' : 'ul';
  const listClass = ordered
    ? `list-decimal pl-5 sm:pl-6 space-y-1.5 ${compact ? 'my-2' : 'my-3'} text-sage-body`
    : `list-disc pl-5 sm:pl-6 space-y-1.5 ${compact ? 'my-2' : 'my-3'} text-sage-body`;

  return (
    <Tag key={keyPrefix} className={listClass}>
      {items.map((item, idx) => {
        const itemKey = `${keyPrefix}-${idx}`;
        return (
          <li key={itemKey} className="leading-relaxed pl-0.5">
            {renderInlineNodes(
              parseInlineMarkdown(item.text),
              renderCitation,
              `${itemKey}-in`,
              highlightFacts,
            )}
            {item.sublist &&
              renderListItems(
                item.sublist.items,
                item.sublist.ordered,
                renderCitation,
                `${itemKey}-sub`,
                true,
                highlightFacts,
              )}
          </li>
        );
      })}
    </Tag>
  );
}

/**
 * Shared safe React Markdown renderer for Regulatory Query, Company Ask, and Company Summary.
 * Never uses dangerouslySetInnerHTML; untrusted tags remain inert text.
 */
export function SafeMarkdown({
  content,
  suppressIntroHeadings,
  renderCitation,
  renderHeadingBadge,
  isHighlightedHeading,
  compact = false,
  splitLongParagraphs = false,
  highlightKeyFacts = false,
}: SafeMarkdownProps) {
  const blocks = parseMarkdownBlocks(content, { suppressIntroHeadings });

  const rendered: React.ReactNode[] = [];
  let i = 0;

  while (i < blocks.length) {
    const block = blocks[i];
    const bKey = `blk-${i}`;

    if (block.type === 'heading') {
      const highlighted = isHighlightedHeading?.(block.text) ?? false;
      const cls =
        block.level <= 2
          ? `font-serif ${compact ? 'text-lg' : 'text-xl'} font-medium text-sage-ink mt-5 mb-2 first:mt-0`
          : highlighted
          ? 'font-serif text-base sm:text-lg font-medium text-olive-light mt-0 mb-2'
          : `font-serif ${compact ? 'text-base' : 'text-lg'} font-medium text-sage-ink mt-5 mb-2 first:mt-0`;

      if (highlighted) {
        // Group an Example heading and its immediate body blocks into a clearly separated callout
        const calloutBody: React.ReactNode[] = [];
        let j = i + 1;
        while (j < blocks.length && blocks[j].type !== 'heading') {
          const inner = blocks[j];
          const innerKey = `blk-${j}`;
          if (inner.type === 'list') {
            calloutBody.push(
              renderListItems(inner.items, inner.ordered, renderCitation, innerKey, true, highlightKeyFacts),
            );
          } else if (inner.type === 'blockquote') {
            calloutBody.push(
              <blockquote
                key={innerKey}
                className="my-2 border-l-2 border-olive/60 pl-3 text-sage-support italic leading-relaxed"
              >
                {renderInlineNodes(parseInlineMarkdown(inner.text), renderCitation, `${innerKey}-q`, highlightKeyFacts)}
              </blockquote>,
            );
          } else {
            calloutBody.push(
              <p key={innerKey} className="mb-2 last:mb-0 leading-relaxed text-sage-support text-sm">
                {renderInlineNodes(parseInlineMarkdown(inner.text), renderCitation, `${innerKey}-p`, highlightKeyFacts)}
              </p>,
            );
          }
          j += 1;
        }
        rendered.push(
          <div
            key={bKey}
            className="my-4 rounded-lg bg-[#141710] border border-olive/35 px-4 py-3.5"
          >
            <h4 className={cls}>
              {renderInlineNodes(parseInlineMarkdown(block.text), renderCitation, `${bKey}-h`, false)}
              {renderHeadingBadge?.(block.text)}
            </h4>
            {calloutBody}
          </div>,
        );
        i = j;
        continue;
      }

      rendered.push(
        <h4 key={bKey} className={cls}>
          {renderInlineNodes(parseInlineMarkdown(block.text), renderCitation, `${bKey}-h`, false)}
          {renderHeadingBadge?.(block.text)}
        </h4>,
      );
      i += 1;
      continue;
    }

    if (block.type === 'blockquote') {
      rendered.push(
        <blockquote
          key={bKey}
          className="my-3 border-l-2 border-olive/60 pl-4 text-sage-support italic leading-relaxed"
        >
          {renderInlineNodes(parseInlineMarkdown(block.text), renderCitation, `${bKey}-q`, highlightKeyFacts)}
        </blockquote>,
      );
      i += 1;
      continue;
    }

    if (block.type === 'list') {
      rendered.push(
        renderListItems(block.items, block.ordered, renderCitation, bKey, compact, highlightKeyFacts),
      );
      i += 1;
      continue;
    }

    const paragraphs = splitLongParagraphs ? breakLongParagraph(block.text) : [block.text];
    paragraphs.forEach((pText, pIdx) => {
      rendered.push(
        <p
          key={`${bKey}-${pIdx}`}
          className={`${compact ? 'mb-2.5' : 'mb-3.5'} last:mb-0 leading-relaxed text-sage-body`}
        >
          {renderInlineNodes(parseInlineMarkdown(pText), renderCitation, `${bKey}-${pIdx}-p`, highlightKeyFacts)}
        </p>,
      );
    });
    i += 1;
  }

  return <div className="answer-prose">{rendered}</div>;
}
