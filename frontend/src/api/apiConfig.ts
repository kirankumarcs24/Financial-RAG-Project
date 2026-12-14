/**
 * Shared frontend backend-URL resolution and HTTP error formatting.
 *
 * Avoids duplicating fetch/proxy/CORS handling across client.ts and companyClient.ts,
 * surfaces genuine FastAPI JSON errors untouched, and translates unreachable-backend
 * or proxy connection-refused failures into clear instructions.
 */

export interface ResolveApiBaseOptions {
  envBaseUrl?: string;
  isDev?: boolean;
  locationPort?: string;
}

/** Resolve the backend base URL safely without hardcoding mismatched hosts in dev/preview. */
export function resolveApiBase(opts: ResolveApiBaseOptions = {}): string {
  const metaEnv =
    typeof import.meta !== 'undefined'
      ? (import.meta as { env?: Record<string, unknown> }).env
      : undefined;

  const rawEnv =
    opts.envBaseUrl !== undefined
      ? opts.envBaseUrl
      : typeof metaEnv?.VITE_API_BASE_URL === 'string'
        ? metaEnv.VITE_API_BASE_URL
        : '';

  const trimmed = rawEnv.trim().replace(/\/+$/, '');
  if (trimmed) {
    return trimmed;
  }

  const isDev =
    opts.isDev !== undefined ? opts.isDev : Boolean(metaEnv?.DEV);
  const port =
    opts.locationPort !== undefined
      ? opts.locationPort
      : typeof window !== 'undefined'
        ? window.location.port
        : '';

  // In Vite dev (5173) or Vite preview (4173), use same-origin relative URLs so
  // Vite's proxy forwards API requests without localhost vs 127.0.0.1 CORS failures.
  if (isDev || port === '5173' || port === '4173') {
    return '';
  }

  return 'http://localhost:8000';
}

export function buildBackendUnavailableMessage(apiBase: string): string {
  const targetLabel = apiBase || 'the local server';
  return (
    `Could not connect to the ReguLens backend service (${targetLabel}). ` +
    'Please check that the backend server is running and try again.'
  );
}

/** Extract real API error details when present, or diagnose proxy/network failures cleanly. */
export async function readApiError(response: Response, apiBase: string): Promise<Error> {
  const rawText = await response.text().catch(() => '');
  if (rawText) {
    try {
      const parsed = JSON.parse(rawText) as { detail?: unknown; message?: unknown };
      if (typeof parsed.detail === 'string' && parsed.detail.trim()) {
        return new Error(parsed.detail.trim());
      }
      if (typeof parsed.message === 'string' && parsed.message.trim()) {
        return new Error(parsed.message.trim());
      }
    } catch {
      // Non-JSON body (e.g. proxy gateway error or plain text)
    }
  }

  // Vite returns an empty 500/502/503/504 when proxying to an offline backend on port 8000.
  const looksLikeDownProxy =
    !rawText.trim() &&
    (response.status === 500 ||
      response.status === 502 ||
      response.status === 503 ||
      response.status === 504);

  if (looksLikeDownProxy) {
    return new Error(buildBackendUnavailableMessage(apiBase));
  }

  return new Error(`Request failed (HTTP ${response.status}${response.statusText ? ` ${response.statusText}` : ''}).`);
}
