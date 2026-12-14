/**
 * Typed API client for Deep Company Analysis (/company/*) endpoints.
 * Keeps all company requests isolated from the existing regulatory API client.
 */
import {
  buildBackendUnavailableMessage,
  readApiError,
  resolveApiBase,
} from './apiConfig';
import type {
  CompanyAnalyzeRequest,
  CompanyAskRequest,
  CompanyDocumentUploadResponse,
  CompanyFinancialsResponse,
  CompanyIntelligenceReport,
  CompanyManualPdfUploadRequest,
  CompanyProfileResponse,
  CompanyRAGAnswer,
  CompanySearchResponse,
} from '../types/company';

const API_BASE: string = resolveApiBase();

async function companyFetch<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = 20_000,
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

  try {
    const response = await fetch(url, {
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
          `Request timed out after ${Math.round(timeoutMs / 1000)}s — the company analysis service took too long to respond.`,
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

export interface CompanySearchParams {
  q?: string;
  limit?: number;
  offset?: number;
  sector?: string;
}

export function searchCompanies(
  queryOrParams: string | CompanySearchParams = {},
  limitOrSignal?: number | AbortSignal,
  maybeSignal?: AbortSignal,
): Promise<CompanySearchResponse> {
  const params = new URLSearchParams();
  let signal: AbortSignal | undefined = maybeSignal;

  if (typeof queryOrParams === 'string') {
    const trimmed = queryOrParams.trim();
    if (trimmed) params.set('q', trimmed);
    const limit = typeof limitOrSignal === 'number' ? limitOrSignal : 20;
    params.set('limit', String(limit));
  } else {
    const trimmed = queryOrParams.q?.trim();
    if (trimmed) params.set('q', trimmed);
    params.set('limit', String(queryOrParams.limit ?? 20));
    params.set('offset', String(queryOrParams.offset ?? 0));
    if (queryOrParams.sector && queryOrParams.sector !== 'ALL') {
      params.set('sector', queryOrParams.sector);
    }
    if (limitOrSignal && typeof limitOrSignal !== 'number') {
      signal = limitOrSignal;
    }
  }

  return companyFetch<CompanySearchResponse>(
    `/company/search?${params.toString()}`,
    undefined,
    15_000,
    signal,
  );
}

export function getCompanyProfile(
  symbol: string,
  signal?: AbortSignal,
): Promise<CompanyProfileResponse> {
  return companyFetch<CompanyProfileResponse>(
    `/company/${encodeURIComponent(symbol.trim().toUpperCase())}/profile`,
    undefined,
    15_000,
    signal,
  );
}

export function getCompanyFinancials(
  symbol: string,
  options?: {
    statement_type?: 'consolidated' | 'standalone';
    start_year?: string;
    end_year?: string;
    years?: number;
  },
  signal?: AbortSignal,
): Promise<CompanyFinancialsResponse> {
  const params = new URLSearchParams();
  if (options?.statement_type) params.set('statement_type', options.statement_type);
  if (options?.start_year) params.set('start_year', options.start_year);
  if (options?.end_year) params.set('end_year', options.end_year);
  if (options?.years != null) params.set('years', String(options.years));
  const qs = params.toString();
  const suffix = qs ? `?${qs}` : '';
  return companyFetch<CompanyFinancialsResponse>(
    `/company/${encodeURIComponent(symbol.trim().toUpperCase())}/financials${suffix}`,
    undefined,
    15_000,
    signal,
  );
}

export function askCompanyDocuments(
  symbol: string,
  req: CompanyAskRequest,
  signal?: AbortSignal,
): Promise<CompanyRAGAnswer> {
  return companyFetch<CompanyRAGAnswer>(
    `/company/${encodeURIComponent(symbol.trim().toUpperCase())}/ask`,
    {
      method: 'POST',
      body: JSON.stringify(req),
    },
    65_000,
    signal,
  );
}

export function analyzeCompany(
  symbol: string,
  req: CompanyAnalyzeRequest = {},
  signal?: AbortSignal,
): Promise<CompanyIntelligenceReport> {
  return companyFetch<CompanyIntelligenceReport>(
    `/company/${encodeURIComponent(symbol.trim().toUpperCase())}/analyze`,
    {
      method: 'POST',
      body: JSON.stringify(req),
    },
    75_000,
    signal,
  );
}

export function uploadCompanyDocument(
  symbol: string,
  req: CompanyManualPdfUploadRequest,
  signal?: AbortSignal,
): Promise<CompanyDocumentUploadResponse> {
  return companyFetch<CompanyDocumentUploadResponse>(
    `/company/${encodeURIComponent(symbol.trim().toUpperCase())}/documents/upload`,
    {
      method: 'POST',
      body: JSON.stringify(req),
    },
    120_000,
    signal,
  );
}

/** Build URL for the full registered company PDF, optionally anchored at a 1-based page. */
export function getCompanyDocumentPdfUrl(docId: string, page?: number): string {
  const encoded = encodeURIComponent(docId.trim());
  const hash = typeof page === 'number' && page >= 1 ? `#page=${Math.floor(page)}` : '';
  return `${API_BASE}/company/documents/${encoded}/pdf${hash}`;
}

/** Build URL for a single-page embedded PDF frame limited to that cited page. */
export function getCompanyDocumentPdfPageFrameUrl(docId: string, page: number): string {
  const encoded = encodeURIComponent(docId.trim());
  const safePage = Math.max(1, Math.floor(page));
  return `${API_BASE}/company/documents/${encoded}/pdf?page=${safePage}#view=FitH&toolbar=0&navpanes=0`;
}

/** Build URL for a high-resolution PNG render of the exact original PDF page. */
export function getCompanyDocumentPagePreviewUrl(docId: string, page: number): string {
  const encoded = encodeURIComponent(docId.trim());
  const safePage = Math.max(1, Math.floor(page));
  return `${API_BASE}/company/documents/${encoded}/pages/${safePage}/preview`;
}
