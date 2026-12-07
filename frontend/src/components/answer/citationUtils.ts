import type { CitationResponse } from '../../types/api';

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
  return inner
    .split(',')
    .map((part) => part.trim().replace(/^citation\s*:\s*/i, '').trim())
    .filter(Boolean);
}
