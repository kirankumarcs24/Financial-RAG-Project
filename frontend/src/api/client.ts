/**
 * Typed API client for the FastAPI backend.
 * Reads VITE_API_BASE_URL from the Vite environment; falls back to localhost:8000.
 * The Gemini API key is never referenced here — it lives only in the backend.
 */
import {
  buildBackendUnavailableMessage,
  readApiError,
  resolveApiBase,
} from './apiConfig';
import type {
  AdminImportUrlRequest,
  AskRequest,
  AskResponse,
  GenerateRequest,
  HealthResponse,
  RegulatorySourcesResponse,
  RetrieveRequest,
  RetrieveResponse,
  UserRegDocUploadResponse,
} from '../types/api';

const API_BASE: string = resolveApiBase();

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
      throw await readApiError(response, API_BASE);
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
      throw new Error(buildBackendUnavailableMessage(API_BASE));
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

export function fetchPublicRegulatorySources(params?: {
  regulator?: string;
  status?: string;
  doc_type?: string;
}): Promise<RegulatorySourcesResponse> {
  const sp = new URLSearchParams();
  if (params?.regulator) sp.set('regulator', params.regulator);
  if (params?.status) sp.set('status', params.status);
  if (params?.doc_type) sp.set('doc_type', params.doc_type);
  const qs = sp.toString();
  return apiFetch<RegulatorySourcesResponse>(`/regulatory/sources${qs ? `?${qs}` : ''}`, undefined, 15_000);
}

export async function uploadUserRegulatoryPdf(
  file: File,
  title?: string,
): Promise<UserRegDocUploadResponse> {
  const form = new FormData();
  form.append('file', file);
  if (title?.trim()) form.append('title', title.trim());

  const response = await fetch(`${API_BASE}/regulatory/user-docs/upload`, {
    method: 'POST',
    body: form,
  });
  if (!response.ok) {
    throw await readApiError(response, API_BASE);
  }
  return (await response.json()) as UserRegDocUploadResponse;
}

export function deleteUserRegulatoryPdf(userDocId: string): Promise<{ success: boolean; deleted: boolean }> {
  return apiFetch<{ success: boolean; deleted: boolean }>(
    `/regulatory/user-docs/${encodeURIComponent(userDocId)}`,
    { method: 'DELETE' },
    10_000,
  );
}

export function fetchAdminRegulatorySources(adminKey: string): Promise<RegulatorySourcesResponse> {
  return apiFetch<RegulatorySourcesResponse>(
    '/regulatory/admin/sources',
    {
      headers: {
        'Content-Type': 'application/json',
        'X-Admin-Key': adminKey,
      },
    },
    20_000,
  );
}

export async function adminUploadOfficialPdf(
  adminKey: string,
  payload: {
    file: File;
    title: string;
    regulator: string;
    doc_type: string;
    reference_number?: string;
    publication_date?: string;
    effective_date?: string;
    version?: string;
    status?: string;
  },
): Promise<Record<string, unknown>> {
  const form = new FormData();
  form.append('file', payload.file);
  form.append('title', payload.title);
  form.append('regulator', payload.regulator);
  form.append('doc_type', payload.doc_type);
  if (payload.reference_number) form.append('reference_number', payload.reference_number);
  if (payload.publication_date) form.append('publication_date', payload.publication_date);
  if (payload.effective_date) form.append('effective_date', payload.effective_date);
  if (payload.version) form.append('version', payload.version);
  if (payload.status) form.append('status', payload.status);

  const response = await fetch(`${API_BASE}/regulatory/admin/upload-pdf`, {
    method: 'POST',
    headers: { 'X-Admin-Key': adminKey },
    body: form,
  });
  if (!response.ok) {
    throw await readApiError(response, API_BASE);
  }
  return (await response.json()) as Record<string, unknown>;
}

export function adminImportOfficialUrl(
  adminKey: string,
  req: AdminImportUrlRequest,
): Promise<Record<string, unknown>> {
  return apiFetch<Record<string, unknown>>(
    '/regulatory/admin/import-url',
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Admin-Key': adminKey,
      },
      body: JSON.stringify(req),
    },
    180_000,
  );
}

export function adminRetryRegulatorySource(
  adminKey: string,
  docId: string,
): Promise<Record<string, unknown>> {
  return apiFetch<Record<string, unknown>>(
    `/regulatory/admin/sources/${encodeURIComponent(docId)}/retry`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Admin-Key': adminKey,
      },
    },
    180_000,
  );
}
