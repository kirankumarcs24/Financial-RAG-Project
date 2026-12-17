/**
 * Typed API client for the isolated Insurance Analysis (/insurance/*) module.
 */
import {
  buildBackendUnavailableMessage,
  readApiError,
  resolveApiBase,
} from './apiConfig';
import type {
  GeneralInsuranceAnswerResponse,
  GeneralInsuranceQuestionRequest,
  InsuranceChatClearResponse,
  InsuranceChatRequest,
  InsuranceChatResponse,
  InsurancePolicyDeleteResponse,
  InsurancePolicyUploadResponse,
  PolicyAnalysisReport,
  PolicySuitabilityRequest,
  PolicySuitabilityResponse,
  UploadedPolicySummary,
} from '../types/insurance';

const API_BASE: string = resolveApiBase();

async function insuranceFetch<T>(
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
          `Request timed out after ${Math.round(timeoutMs / 1000)}s — the insurance service took too long to respond.`,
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

export function askGeneralInsurance(
  req: GeneralInsuranceQuestionRequest,
  signal?: AbortSignal,
): Promise<GeneralInsuranceAnswerResponse> {
  return insuranceFetch<GeneralInsuranceAnswerResponse>(
    '/insurance/ask-general',
    {
      method: 'POST',
      body: JSON.stringify(req),
    },
    90_000,
    signal,
  );
}

async function fileToBase64(file: File): Promise<string> {
  const buffer = await file.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  const chunkSize = 0x8000;
  let binary = '';
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}

export async function uploadInsurancePolicy(
  file: File,
  opts?: { policyName?: string; insurerName?: string; policyType?: string },
  signal?: AbortSignal,
): Promise<InsurancePolicyUploadResponse> {
  const content_base64 = await fileToBase64(file);
  return insuranceFetch<InsurancePolicyUploadResponse>(
    '/insurance/upload',
    {
      method: 'POST',
      body: JSON.stringify({
        filename: file.name,
        content_base64,
        policy_name: opts?.policyName?.trim() || undefined,
        insurer_name: opts?.insurerName?.trim() || undefined,
        policy_type: opts?.policyType?.trim() || undefined,
      }),
    },
    60_000,
    signal,
  );
}

export function getInsurancePolicy(
  policyId: string,
  signal?: AbortSignal,
): Promise<UploadedPolicySummary> {
  return insuranceFetch<UploadedPolicySummary>(
    `/insurance/policy/${encodeURIComponent(policyId)}`,
    undefined,
    15_000,
    signal,
  );
}

export function analyzeInsurancePolicy(
  policyId: string,
  useAi = true,
  signal?: AbortSignal,
): Promise<PolicyAnalysisReport> {
  return insuranceFetch<PolicyAnalysisReport>(
    `/insurance/policy/${encodeURIComponent(policyId)}/analyze`,
    {
      method: 'POST',
      body: JSON.stringify({ use_ai: useAi }),
    },
    60_000,
    signal,
  );
}

export function askInsurancePolicy(
  policyId: string,
  req: PolicySuitabilityRequest,
  signal?: AbortSignal,
): Promise<PolicySuitabilityResponse> {
  return insuranceFetch<PolicySuitabilityResponse>(
    `/insurance/policy/${encodeURIComponent(policyId)}/ask`,
    {
      method: 'POST',
      body: JSON.stringify(req),
    },
    60_000,
    signal,
  );
}

export function getInsurancePolicyPdfUrl(policyId: string, pageNumber?: number): string {
  const base = `${API_BASE}/insurance/policy/${encodeURIComponent(policyId)}/pdf`;
  return pageNumber && pageNumber >= 1 ? `${base}#page=${pageNumber}` : base;
}

export function deleteInsurancePolicy(
  policyId: string,
  signal?: AbortSignal,
): Promise<InsurancePolicyDeleteResponse> {
  return insuranceFetch<InsurancePolicyDeleteResponse>(
    `/insurance/policy/${encodeURIComponent(policyId)}`,
    {
      method: 'DELETE',
    },
    15_000,
    signal,
  );
}

export function chatInsuranceAssistant(
  req: InsuranceChatRequest,
  signal?: AbortSignal,
): Promise<InsuranceChatResponse> {
  return insuranceFetch<InsuranceChatResponse>(
    '/insurance/chat',
    {
      method: 'POST',
      body: JSON.stringify(req),
    },
    90_000,
    signal,
  );
}

export function clearInsuranceChat(
  sessionId: string,
  signal?: AbortSignal,
): Promise<InsuranceChatClearResponse> {
  return insuranceFetch<InsuranceChatClearResponse>(
    `/insurance/chat/${encodeURIComponent(sessionId)}`,
    {
      method: 'DELETE',
    },
    15_000,
    signal,
  );
}
