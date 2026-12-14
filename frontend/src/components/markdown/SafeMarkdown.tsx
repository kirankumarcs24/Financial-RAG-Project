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
  /** Optional custom style matcher for headings. */
  isHighlightedHeading?: (headingText: string) => boolean;
  /** Compact mode slightly tightens vertical margins (for nested AI note boxes). */
  compact?: boolean;
}

function renderInlineNodes(
  nodes: InlineNode[],
  renderCitation?: (chunkId: string, key: string) => React.ReactNode,
  keyPrefix = 'in',
): React.ReactNode[] {
  return nodes.map((node, idx) => {
    const k = `${keyPrefix}-${idx}`;
    if (node.type === 'text') {
      return node.text;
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
          {renderInlineNodes(node.children, renderCitation, `${k}-s`)}
        </strong>
      );
    }
    if (node.type === 'em') {
      return (
        <em key={k} className="italic text-sage-support">
          {renderInlineNodes(node.children, renderCitation, `${k}-e`)}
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
          {renderInlineNodes(node.label, renderCitation, `${k}-a`)}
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
            {renderInlineNodes(parseInlineMarkdown(item.text), renderCitation, `${itemKey}-in`)}
            {item.sublist &&
              renderListItems(
                item.sublist.items,
                item.sublist.ordered,
                renderCitation,
                `${itemKey}-sub`,
                true,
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
}: SafeMarkdownProps) {
  const blocks = parseMarkdownBlocks(content, { suppressIntroHeadings });

  return (
    <div className="answer-prose">
      {blocks.map((block, idx) => {
        const bKey = `blk-${idx}`;
        if (block.type === 'heading') {
          const highlighted = isHighlightedHeading?.(block.text) ?? false;
          const cls =
            block.level <= 2
              ? `font-serif ${compact ? 'text-lg' : 'text-xl'} font-medium text-sage-ink mt-5 mb-2 first:mt-0`
              : highlighted
              ? 'font-serif text-base sm:text-lg font-medium text-olive-light mt-5 mb-2 first:mt-0'
              : `font-serif ${compact ? 'text-base' : 'text-lg'} font-medium text-sage-ink mt-4 mb-2 first:mt-0`;

          return (
            <h4 key={bKey} className={cls}>
              {renderInlineNodes(parseInlineMarkdown(block.text), renderCitation, `${bKey}-h`)}
              {renderHeadingBadge?.(block.text)}
            </h4>
          );
        }

        if (block.type === 'blockquote') {
          return (
            <blockquote
              key={bKey}
              className="my-3 border-l-2 border-olive/60 pl-4 text-sage-support italic leading-relaxed"
            >
              {renderInlineNodes(parseInlineMarkdown(block.text), renderCitation, `${bKey}-q`)}
            </blockquote>
          );
        }

        if (block.type === 'list') {
          return renderListItems(block.items, block.ordered, renderCitation, bKey, compact);
        }

        return (
          <p
            key={bKey}
            className={`${compact ? 'mb-2.5' : 'mb-3.5'} last:mb-0 leading-relaxed text-sage-body`}
          >
            {renderInlineNodes(parseInlineMarkdown(block.text), renderCitation, `${bKey}-p`)}
          </p>
        );
      })}
    </div>
  );
}
