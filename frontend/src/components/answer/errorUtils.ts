export type ErrorCategory =
  | 'quota_exhausted'
  | 'transient_availability'
  | 'configuration'
  | 'general';

export function categorizeError(err: string): ErrorCategory {
  const lower = err.toLowerCase();
  if (
    lower.includes('api_key') ||
    lower.includes('missing gemini') ||
    lower.includes('unauthenticated') ||
    lower.includes('permission_denied') ||
    lower.includes('invalid api key') ||
    lower.includes('model not found') ||
    lower.includes('not_found') ||
    lower.includes('invalid_argument') ||
    lower.includes('401') ||
    lower.includes('403') ||
    lower.includes('404')
  ) {
    return 'configuration';
  }
  if (
    lower.includes('429') ||
    lower.includes('resource_exhausted') ||
    lower.includes('quota') ||
    lower.includes('rate limit') ||
    lower.includes('free tier') ||
    lower.includes('requests per day')
  ) {
    return 'quota_exhausted';
  }
  if (
    lower.includes('503') ||
    lower.includes('unavailable') ||
    lower.includes('high demand') ||
    lower.includes('temporarily unavailable') ||
    lower.includes('timeout') ||
    lower.includes('timed out') ||
    lower.includes('deadline exceeded') ||
    lower.includes('deadline_exceeded') ||
    lower.includes('502') ||
    lower.includes('504') ||
    lower.includes('network error')
  ) {
    return 'transient_availability';
  }
  return 'general';
}

export function summarizeErrorDetail(err: string): string {
  const compact = err.replace(/\s+/g, ' ').trim();
  return compact.length > 260 ? `${compact.slice(0, 259)}…` : compact;
}
