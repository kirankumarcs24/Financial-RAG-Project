import type { CitationResponse } from '../../types/api';
import {
  extractCitationIds,
  parseMarkdownBlocks,
  type MarkdownListItem,
} from '../markdown/markdownParser.ts';

/**
 * Deduplicate backend citations by chunk_id while preserving first-appearance order
 * and merging any validation errors across occurrences.
 */
export function deduplicateCitations(citations: CitationResponse[]): CitationResponse[] {
  const seen = new Map<string, CitationResponse>();
  for (const cit of citations) {
    const key = cit.chunk_id.trim().toLowerCase();
    const existing = seen.get(key);
    if (!existing) {
      seen.set(key, { ...cit, validation_errors: [...cit.validation_errors] });
    } else {
      const mergedErrors = Array.from(
        new Set([...existing.validation_errors, ...cit.validation_errors]),
      );
      seen.set(key, {
        ...existing,
        is_valid: existing.is_valid && cit.is_valid,
        validation_errors: mergedErrors,
      });
    }
  }
  return Array.from(seen.values());
}

/**
 * Extract one or more chunk IDs from inside a [Citation: ...] tag,
 * handling both single tags and accidental comma-separated lists.
 */
export function parseTagChunkIds(inner: string): string[] {
  return extractCitationIds(inner);
}

export const SUPPRESSED_INTRO_HEADINGS = new Set(['simple answer', 'what this means']);

/** Return true if a heading should be omitted so its paragraphs open the answer naturally. */
export function shouldSuppressIntroHeading(headingText: string): boolean {
  const normalized = headingText
    .replace(/[*_`]/g, '')
    .replace(/[:\-–—]+$/, '')
    .trim()
    .toLowerCase();
  return SUPPRESSED_INTRO_HEADINGS.has(normalized);
}

export type AnswerBlockSpec =
  | { type: 'heading'; level: number; text: string }
  | { type: 'paragraph'; text: string }
  | { type: 'list'; ordered: boolean; items: string[] };

function flattenListItems(items: MarkdownListItem[]): string[] {
  const out: string[] = [];
  for (const item of items) {
    out.push(item.text);
    if (item.sublist) {
      out.push(...flattenListItems(item.sublist.items));
    }
  }
  return out;
}

/** Parse consolidated regulatory Markdown into display blocks while suppressing intro headings. */
export function parseRegulatoryAnswerBlocks(answerText: string): AnswerBlockSpec[] {
  const parsed = parseMarkdownBlocks(answerText, {
    suppressIntroHeadings: SUPPRESSED_INTRO_HEADINGS,
  });
  const result: AnswerBlockSpec[] = [];
  for (const b of parsed) {
    if (b.type === 'heading') {
      result.push({ type: 'heading', level: b.level, text: b.text });
    } else if (b.type === 'list') {
      result.push({ type: 'list', ordered: b.ordered, items: flattenListItems(b.items) });
    } else {
      result.push({ type: 'paragraph', text: b.text });
    }
  }
  return result;
}

/** Identify whether a Markdown heading introduces an illustrative (non-binding) example section. */
export function isExampleHeading(headingText: string): boolean {
  return headingText.trim().toLowerCase().startsWith('example');
}

/** Format single or multi-page source references consistently in plain language. */
export function formatPageRangeLabel(pageStart: number, pageEnd: number): string {
  return pageStart === pageEnd ? `Page ${pageStart}` : `Pages ${pageStart}–${pageEnd}`;
}

/** Determine whether a source card should expand when a user clicks an inline citation or header. */
export function resolveSourceExpansion(params: {
  currentlyExpanded: boolean;
  isCitationActivated: boolean;
}): boolean {
  return params.isCitationActivated ? true : params.currentlyExpanded;
}

export interface WithdrawnDocumentNotice {
  key: string;
  title: string;
  referenceNumber?: string;
  docId?: string;
  count: number;
  message: string;
}

const WITHDRAWN_MSG_RE =
  /belongs to WITHDRAWN document:\s*'([^']+)'(?:\s*\(([^,)]+)(?:,\s*Ref:\s*([^)]+))?\))?/i;

/** Return true when a warning string is a per-chunk withdrawn-document safeguard message. */
export function isWithdrawnChunkWarning(warning: string): boolean {
  return (
    /\bWITHDRAWN document\b/i.test(warning) ||
    /historical rule.*not an active regulation/i.test(warning) ||
    /historical comparison only.*not a current regulation/i.test(warning)
  );
}

function buildWithdrawnDocKey(
  title: string,
  docId?: string | null,
  referenceNumber?: string | null,
): string {
  const normDoc = docId?.trim().toLowerCase();
  if (normDoc) return normDoc;
  return `${title.trim().toLowerCase()}|${(referenceNumber ?? '').trim().toLowerCase()}`;
}

/**
 * Group per-chunk withdrawn-document warnings into one clear warning per distinct
 * withdrawn document, preserving title, reference number, and historical status.
 */
export function groupWithdrawnWarningsByDocument(
  withdrawnWarnings: string[],
  citations: CitationResponse[] = [],
): WithdrawnDocumentNotice[] {
  const withdrawnCits = citations.filter((c) => c.status === 'withdrawn');
  if (withdrawnWarnings.length === 0 && withdrawnCits.length === 0) {
    return [];
  }

  const citByChunkId = new Map<string, CitationResponse>();
  for (const cit of deduplicateCitations(withdrawnCits)) {
    citByChunkId.set(cit.chunk_id.trim().toLowerCase(), cit);
  }

  const byDoc = new Map<
    string,
    { title: string; docId?: string; referenceNumber?: string; count: number }
  >();
  const fallbackMessages: string[] = [];

  for (const raw of withdrawnWarnings) {
    const match = raw.match(WITHDRAWN_MSG_RE);
    if (match) {
      const title = match[1].trim();
      const docId = match[2]?.trim() || undefined;
      const ref = match[3]?.trim() || undefined;
      const key = buildWithdrawnDocKey(title, docId, ref);
      const existing = byDoc.get(key);
      if (existing) {
        existing.count += 1;
        if (!existing.referenceNumber && ref) existing.referenceNumber = ref;
      } else {
        byDoc.set(key, { title, docId, referenceNumber: ref, count: 1 });
      }
    } else if (raw.trim()) {
      fallbackMessages.push(raw.trim());
    }
  }

  // Enrich or populate from withdrawn citations if warnings lacked metadata
  for (const cit of citByChunkId.values()) {
    const key = buildWithdrawnDocKey(cit.title, cit.doc_id, cit.reference_number);
    const existing = byDoc.get(key);
    if (!existing) {
      if (byDoc.size === 0 || withdrawnWarnings.length === 0) {
        byDoc.set(key, {
          title: cit.title.trim(),
          docId: cit.doc_id?.trim() || undefined,
          referenceNumber: cit.reference_number?.trim() || undefined,
          count: 1,
        });
      }
    } else if (!existing.referenceNumber && cit.reference_number) {
      existing.referenceNumber = cit.reference_number.trim();
    }
  }

  const hasActiveCits = citations.some((c) => c.status !== 'withdrawn');
  const notices: WithdrawnDocumentNotice[] = [];

  for (const [key, doc] of byDoc.entries()) {
    const refPart = doc.referenceNumber ? ` (Ref: ${doc.referenceNumber})` : '';
    const comparisonSuffix = hasActiveCits
      ? ' Shown for historical comparison only alongside active rules — it is not a current regulation. Check the citation cards below for exact sections and pages.'
      : ' Shown for historical comparison only — it is not a current regulation. Check the citation cards below for exact sections and pages.';
    notices.push({
      key,
      title: doc.title,
      referenceNumber: doc.referenceNumber,
      docId: doc.docId,
      count: doc.count,
      message: `${doc.title}${refPart} · Status: Withdrawn / Historical.${comparisonSuffix}`,
    });
  }

  if (notices.length === 0 && fallbackMessages.length > 0) {
    const uniqueFallbacks = Array.from(new Set(fallbackMessages));
    uniqueFallbacks.forEach((msg, idx) => {
      notices.push({
        key: `fallback-${idx}`,
        title: 'Historical Regulation',
        count: 1,
        message: `${msg} Shown for historical comparison only — it is not a current regulation.`,
      });
    });
  }

  return notices;
}

/**
 * Filter general answer warnings so withdrawn-chunk notices never repeat per chunk
 * or duplicate the ValidationBadge withdrawn warning cards.
 */
export function filterAnswerGeneralWarnings(
  warnings: string[],
  options: { error?: string | null; hasValidationBanner: boolean },
): string[] {
  const seenGeneral = new Set<string>();
  const seenWithdrawnDocs = new Set<string>();
  const filtered: string[] = [];

  for (const raw of warnings) {
    const trimmed = raw.trim();
    if (!trimmed) continue;
    if (options.error && trimmed.toLowerCase().includes('answer generation')) {
      continue;
    }

    if (isWithdrawnChunkWarning(trimmed)) {
      // ValidationBadge renders one warning per withdrawn document when present
      if (options.hasValidationBanner) continue;
      const match = trimmed.match(WITHDRAWN_MSG_RE);
      const docKey = match
        ? buildWithdrawnDocKey(match[1], match[2], match[3])
        : trimmed.toLowerCase();
      if (seenWithdrawnDocs.has(docKey)) continue;
      seenWithdrawnDocs.add(docKey);
      filtered.push(trimmed);
      continue;
    }

    const key = trimmed.toLowerCase();
    if (seenGeneral.has(key)) continue;
    seenGeneral.add(key);
    filtered.push(trimmed);
  }

  return filtered;
}
