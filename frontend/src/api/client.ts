/**
 * Typed API client for the FastAPI backend.
 * Reads VITE_API_BASE_URL from the Vite environment; falls back to localhost:8000.
 * The Gemini API key is never referenced here — it lives only in the backend.
 */
import type {
  AskRequest,
  AskResponse,
  GenerateRequest,
  HealthResponse,
  RetrieveRequest,
  RetrieveResponse,
} from '../types/api';

const API_BASE: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? 'http://localhost:8000';

/** Generic fetch wrapper with typed response, explicit timeout, and optional external AbortSignal. */
async function apiFetch<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = 30_000,
  externalSignal?: AbortSignal,
): Promise<T> {
  const url = `${API_BASE}${path}`;
  const controller = new AbortController();
  let timedOut = false;

  const timer = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      window.clearTimeout(timer);
      throw new DOMException('Request superseded', 'AbortError');
    }
    externalSignal.addEventListener('abort', onExternalAbort, { once: true });
  }

  let response: Response;

  try {
    response = await fetch(url, {
      headers: { 'Content-Type': 'application/json' },
      ...init,
      signal: controller.signal,
    });

    if (!response.ok) {
      let detail = `HTTP ${response.status} ${response.statusText}`;
      try {
        const body = (await response.json()) as { detail?: string };
        if (body?.detail) detail = body.detail;
      } catch {
        // keep the status text
      }
      throw new Error(detail);
    }

    return (await response.json()) as T;
  } catch (err) {
    if ((err as Error)?.name === 'AbortError') {
      if (timedOut) {
        throw new Error(
          `Request timed out after ${Math.round(timeoutMs / 1000)}s — the regulatory service took too long to respond.`,
        );
      }
      throw new DOMException('Request superseded', 'AbortError');
    }
    if (err instanceof TypeError) {
      throw new Error(
        `Network error — cannot reach the backend at ${API_BASE}. Please verify the service is running.`,
      );
    }
    throw err;
  } finally {
    window.clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', onExternalAbort);
    }
  }
}

export function getHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>('/health', undefined, 10_000);
}

export function askQuestion(req: AskRequest, signal?: AbortSignal): Promise<AskResponse> {
  return apiFetch<AskResponse>(
    '/ask',
    {
      method: 'POST',
      body: JSON.stringify(req),
    },
    120_000,
    signal,
  );
}

export function retrieveChunks(req: RetrieveRequest, signal?: AbortSignal): Promise<RetrieveResponse> {
  // Allow up to 90s so the first cold-start request can finish lazy-loading local embedding models.
  return apiFetch<RetrieveResponse>(
    '/retrieve',
    {
      method: 'POST',
      body: JSON.stringify(req),
    },
    90_000,
    signal,
  );
}

export function generateFromChunks(req: GenerateRequest, signal?: AbortSignal): Promise<AskResponse> {
  return apiFetch<AskResponse>(
    '/generate',
    {
      method: 'POST',
      body: JSON.stringify(req),
    },
    75_000,
    signal,
  );
}
