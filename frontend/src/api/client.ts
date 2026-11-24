/**
 * Typed API client for the FastAPI backend.
 * Reads VITE_API_BASE_URL from the Vite environment; falls back to localhost:8000.
 * The Gemini API key is never referenced here — it lives only in the backend.
 */
import type {
  AskRequest,
  AskResponse,
  HealthResponse,
  RetrieveRequest,
  RetrieveResponse,
} from '../types/api';

const API_BASE: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? 'http://localhost:8000';

/** Generic fetch wrapper with typed response and consistent error handling. */
async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  let response: Response;

  try {
    response = await fetch(url, {
      headers: { 'Content-Type': 'application/json' },
      ...init,
    });
  } catch {
    throw new Error(
      `Network error — cannot reach the backend at ${API_BASE}. ` +
        'Make sure the FastAPI server is running:\n' +
        '  .venv\\Scripts\\python.exe -m uvicorn src.api.main:app --port 8000',
    );
  }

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

  return response.json() as Promise<T>;
}

export function getHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>('/health');
}

export function askQuestion(req: AskRequest): Promise<AskResponse> {
  return apiFetch<AskResponse>('/ask', {
    method: 'POST',
    body: JSON.stringify(req),
  });
}

export function retrieveChunks(req: RetrieveRequest): Promise<RetrieveResponse> {
  return apiFetch<RetrieveResponse>('/retrieve', {
    method: 'POST',
    body: JSON.stringify(req),
  });
}
