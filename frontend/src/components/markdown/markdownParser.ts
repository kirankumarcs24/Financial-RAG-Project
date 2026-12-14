/**
 * Safe, zero-HTML Markdown parser for ReguLens AI answers and summaries.
 *
 * Parses headings, paragraphs, ordered/unordered (and nested) lists, blockquotes,
 * links (strictly http/https), bold, italic, inline code, and inline [Citation: ...]
 * markers into typed AST nodes without ever parsing or injecting raw HTML.
 */

export type InlineNode =
  | { type: 'text'; text: string }
  | { type: 'citation'; rawTag: string; chunkIds: string[] }
  | { type: 'strong'; children: InlineNode[] }
  | { type: 'em'; children: InlineNode[] }
  | { type: 'code'; text: string }
  | { type: 'link'; label: InlineNode[]; href: string };

export interface MarkdownListItem {
  text: string;
  sublist?: { ordered: boolean; items: MarkdownListItem[] };
}

export type MarkdownBlock =
  | { type: 'heading'; level: number; text: string }
  | { type: 'paragraph'; text: string }
  | { type: 'list'; ordered: boolean; items: MarkdownListItem[] }
  | { type: 'blockquote'; text: string };

export interface ParseMarkdownOptions {
  /** Lowercased normalized headings to omit while keeping the paragraphs below them. */
  suppressIntroHeadings?: ReadonlySet<string>;
}

/** Extract one or more chunk IDs from inside a [Citation: ...] tag. */
export function extractCitationIds(inner: string): string[] {
  return inner
    .split(',')
    .map((part) => part.trim().replace(/^citation\s*:\s*/i, '').trim())
    .filter(Boolean);
}

/** Validate link URLs strictly so only safe http(s) URLs become clickable links. */
export function isSafeHttpUrl(rawUrl: string): boolean {
  const trimmed = rawUrl.trim();
  if (!trimmed) return false;
  try {
    const parsed = new URL(trimmed);
    return parsed.protocol === 'http:' || parsed.protocol === 'https:';
  } catch {
    return false;
  }
}

function normalizeHeadingForSuppression(headingText: string): string {
  return headingText
    .replace(/[*_`]/g, '')
    .replace(/[:\-–—]+$/, '')
    .trim()
    .toLowerCase();
}

function isWordChar(ch: string | undefined): boolean {
  return Boolean(ch && /[A-Za-z0-9]/.test(ch));
}

function findClosingDelimiter(
  text: string,
  startAt: number,
  delimiter: string,
  requireBoundary = false,
): number {
  let idx = startAt;
  while (idx < text.length) {
    const found = text.indexOf(delimiter, idx);
    if (found === -1) return -1;
    // Must not match a doubled delimiter when searching for single '*' or '_'
    if (delimiter.length === 1 && text[found + 1] === delimiter) {
      idx = found + 2;
      continue;
    }
    // Disallow whitespace right before closing delimiter
    const prev = text[found - 1];
    if (prev && /\s/.test(prev)) {
      idx = found + delimiter.length;
      continue;
    }
    if (requireBoundary && delimiter === '_') {
      const next = text[found + 1];
      if (isWordChar(next)) {
        idx = found + 1;
        continue;
      }
    }
    return found;
  }
  return -1;
}

/**
 * Parse inline Markdown formatting into a safe structured node tree, preserving
 * [Citation: ...] tags anywhere (including inside bold text or links).
 */
export function parseInlineMarkdown(text: string, depth = 0): InlineNode[] {
  if (!text) return [];
  if (depth >= 4) {
    return [{ type: 'text', text }];
  }

  const nodes: InlineNode[] = [];
  let plainBuffer = '';
  let i = 0;

  const flushPlain = () => {
    if (plainBuffer) {
      nodes.push({ type: 'text', text: plainBuffer });
      plainBuffer = '';
    }
  };

  while (i < text.length) {
    // 1. Inline [Citation: ...] marker (case-insensitive)
    if (text[i] === '[') {
      const citSub = text.slice(i);
      const citMatch = /^\[Citation:\s*([^\]]+)\]/i.exec(citSub);
      if (citMatch) {
        flushPlain();
        const rawTag = citMatch[0];
        const chunkIds = extractCitationIds(citMatch[1]);
        if (chunkIds.length > 0) {
          nodes.push({ type: 'citation', rawTag, chunkIds });
        } else {
          nodes.push({ type: 'text', text: rawTag });
        }
        i += rawTag.length;
        continue;
      }

      // 2. Markdown link: [label](https://...)
      const linkMatch = /^\[([^\]]+)\]\(([^)\s]+)\)/.exec(citSub);
      if (linkMatch) {
        flushPlain();
        const labelNodes = parseInlineMarkdown(linkMatch[1], depth + 1);
        const href = linkMatch[2].trim();
        if (isSafeHttpUrl(href)) {
          nodes.push({ type: 'link', label: labelNodes, href });
        } else {
          nodes.push(...labelNodes);
        }
        i += linkMatch[0].length;
        continue;
      }
    }

    // 3. Inline code: `code`
    if (text[i] === '`') {
      const end = text.indexOf('`', i + 1);
      if (end > i + 1) {
        flushPlain();
        nodes.push({ type: 'code', text: text.slice(i + 1, end) });
        i = end + 1;
        continue;
      }
    }

    // 4. Triple emphasis ***bold italic***
    if (text.startsWith('***', i) && text[i + 3] && !/\s/.test(text[i + 3])) {
      const end = text.indexOf('***', i + 3);
      if (end > i + 3 && !/\s/.test(text[end - 1])) {
        flushPlain();
        nodes.push({
          type: 'strong',
          children: [{ type: 'em', children: parseInlineMarkdown(text.slice(i + 3, end), depth + 1) }],
        });
        i = end + 3;
        continue;
      }
    }

    // 5. Bold: **...** or __...__
    if (text.startsWith('**', i) && text[i + 2] && !/\s/.test(text[i + 2])) {
      const end = findClosingDelimiter(text, i + 2, '**');
      if (end > i + 2) {
        flushPlain();
        nodes.push({
          type: 'strong',
          children: parseInlineMarkdown(text.slice(i + 2, end), depth + 1),
        });
        i = end + 2;
        continue;
      }
    }
    if (
      text.startsWith('__', i) &&
      !isWordChar(text[i - 1]) &&
      text[i + 2] &&
      !/\s/.test(text[i + 2])
    ) {
      const end = findClosingDelimiter(text, i + 2, '__');
      if (end > i + 2 && !isWordChar(text[end + 2])) {
        flushPlain();
        nodes.push({
          type: 'strong',
          children: parseInlineMarkdown(text.slice(i + 2, end), depth + 1),
        });
        i = end + 2;
        continue;
      }
    }

    // 6. Italic: *...* or _..._
    if (text[i] === '*' && text[i + 1] !== '*' && text[i + 1] && !/\s/.test(text[i + 1])) {
      const end = findClosingDelimiter(text, i + 1, '*');
      if (end > i + 1) {
        flushPlain();
        nodes.push({
          type: 'em',
          children: parseInlineMarkdown(text.slice(i + 1, end), depth + 1),
        });
        i = end + 1;
        continue;
      }
    }
    if (
      text[i] === '_' &&
      text[i + 1] !== '_' &&
      !isWordChar(text[i - 1]) &&
      text[i + 1] &&
      !/\s/.test(text[i + 1])
    ) {
      const end = findClosingDelimiter(text, i + 1, '_', true);
      if (end > i + 1) {
        flushPlain();
        nodes.push({
          type: 'em',
          children: parseInlineMarkdown(text.slice(i + 1, end), depth + 1),
        });
        i = end + 1;
        continue;
      }
    }

    plainBuffer += text[i];
    i += 1;
  }

  flushPlain();
  return nodes;
}

/**
 * Parse Markdown response text into structured block nodes (headings h1–h6,
 * ordered and unordered lists with optional nested sub-lists, blockquotes,
 * and paragraphs).
 */
export function parseMarkdownBlocks(
  markdownText: string,
  options: ParseMarkdownOptions = {},
): MarkdownBlock[] {
  const suppressSet = options.suppressIntroHeadings;
  const lines = markdownText.replace(/\r\n/g, '\n').split('\n');
  const blocks: MarkdownBlock[] = [];

  let paraBuffer: string[] = [];
  let quoteBuffer: string[] = [];
  let listItems: MarkdownListItem[] = [];
  let listKind: 'ol' | 'ul' | null = null;

  const flushParagraph = () => {
    if (paraBuffer.length === 0) return;
    const joined = paraBuffer.join(' ').trim();
    if (joined) {
      blocks.push({ type: 'paragraph', text: joined });
    }
    paraBuffer = [];
  };

  const flushQuote = () => {
    if (quoteBuffer.length === 0) return;
    const joined = quoteBuffer.join(' ').trim();
    if (joined) {
      blocks.push({ type: 'blockquote', text: joined });
    }
    quoteBuffer = [];
  };

  const flushList = () => {
    if (listItems.length === 0 || !listKind) return;
    blocks.push({
      type: 'list',
      ordered: listKind === 'ol',
      items: listItems,
    });
    listItems = [];
    listKind = null;
  };

  const flushAll = () => {
    flushParagraph();
    flushQuote();
    flushList();
  };

  for (const rawLine of lines) {
    const trimmed = rawLine.trim();

    if (!trimmed) {
      flushAll();
      continue;
    }

    // Ignore pure horizontal rule dividers like --- or *** cleanly
    if (/^(?:[-*_]\s*){3,}$/.test(trimmed)) {
      flushAll();
      continue;
    }

    // Match headings (# through ######), allowing space or ###Heading form when >= 2 hashes
    const headingMatch =
      /^(#{1,6})\s+(.+?)\s*#*$/.exec(trimmed) ??
      /^(#{2,6})([A-Za-z].+?)\s*#*$/.exec(trimmed);
    if (headingMatch) {
      flushAll();
      const level = headingMatch[1].length;
      const headingContent = headingMatch[2].trim();
      if (suppressSet && suppressSet.has(normalizeHeadingForSuppression(headingContent))) {
        continue;
      }
      blocks.push({ type: 'heading', level, text: headingContent });
      continue;
    }

    // Standalone suppressed bold labels like "**Simple answer:**" or "**What this means**"
    if (suppressSet) {
      const standaloneBold = /^\*\*([^*]+)\*\*\s*:?\s*$/.exec(trimmed);
      if (standaloneBold && suppressSet.has(normalizeHeadingForSuppression(standaloneBold[1]))) {
        flushAll();
        continue;
      }
    }

    // Blockquote lines: > text
    const quoteMatch = /^>\s*(.+)$/.exec(trimmed);
    if (quoteMatch) {
      flushParagraph();
      flushList();
      quoteBuffer.push(quoteMatch[1]);
      continue;
    }

    flushQuote();

    const leadingSpaces = /^(\s*)/.exec(rawLine)?.[1].replace(/\t/g, '  ').length ?? 0;
    const olMatch = /^\d+[.)]\s+(.+)$/.exec(trimmed);
    const ulMatch = /^[-*+•]\s+(.+)$/.exec(trimmed);

    // Nested list item (indented 2+ spaces inside an active list)
    if (leadingSpaces >= 2 && listItems.length > 0 && (olMatch || ulMatch)) {
      const parentItem = listItems[listItems.length - 1];
      const childOrdered = Boolean(olMatch);
      const childText = (olMatch ?? ulMatch)![1];
      if (!parentItem.sublist || parentItem.sublist.ordered !== childOrdered) {
        parentItem.sublist = { ordered: childOrdered, items: [] };
      }
      parentItem.sublist.items.push({ text: childText });
      continue;
    }

    if (olMatch) {
      flushParagraph();
      if (listKind !== 'ol') {
        flushList();
        listKind = 'ol';
      }
      listItems.push({ text: olMatch[1] });
      continue;
    }

    if (ulMatch) {
      flushParagraph();
      if (listKind !== 'ul') {
        flushList();
        listKind = 'ul';
      }
      listItems.push({ text: ulMatch[1] });
      continue;
    }

    // Indented continuation line inside an open list item
    if (listKind && leadingSpaces >= 2 && listItems.length > 0) {
      const last = listItems[listItems.length - 1];
      if (last.sublist && last.sublist.items.length > 0) {
        const sub = last.sublist.items[last.sublist.items.length - 1];
        sub.text += ` ${trimmed}`;
      } else {
        last.text += ` ${trimmed}`;
      }
      continue;
    }

    flushList();
    paraBuffer.push(trimmed);
  }

  flushAll();
  return blocks;
}
