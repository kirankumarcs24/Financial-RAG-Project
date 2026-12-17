import type { CompanyAnalyzeRequest, CompanyAskRequest } from '../../types/company';

/** Format INR Crore or numeric figures honestly; never invent missing values. */
export function formatMetricValue(
  val: number | null | undefined,
  opts?: { suffix?: string; decimals?: number; prefix?: string },
): string {
  if (val === null || val === undefined || Number.isNaN(val)) {
    return 'Not reported';
  }
  const decimals = opts?.decimals ?? 0;
  const formatted = val.toLocaleString('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return `${opts?.prefix ?? ''}${formatted}${opts?.suffix ?? ''}`;
}

export function formatUnitLabel(currencyUnit: string | null | undefined): string {
  if (!currencyUnit) return 'Reported Units';
  if (currencyUnit === 'INR_CRORE') return '₹ Crore';
  if (currencyUnit === 'USD_MILLION') return '$ Million';
  return currencyUnit;
}

/** Validate optional fiscal year strings ('FY2025' or '2025') cleanly before calling API. */
export function normalizeFiscalYearInput(raw: string): string | null {
  const trimmed = raw.trim().toUpperCase().replace(/\s+/g, '');
  if (!trimmed) return null;
  const match = /^(?:FY)?(\d{4})$/.exec(trimmed);
  if (!match) return null;
  const yr = Number(match[1]);
  if (yr < 1990 || yr > 2100) return null;
  return `FY${yr}`;
}

export function validateAnalyzeYearRange(
  startRaw: string,
  endRaw: string,
): { start_year: string | null; end_year: string | null; error: string | null } {
  const sTrim = startRaw.trim();
  const eTrim = endRaw.trim();

  const startNorm = sTrim ? normalizeFiscalYearInput(sTrim) : null;
  const endNorm = eTrim ? normalizeFiscalYearInput(eTrim) : null;

  if (sTrim && !startNorm) {
    return {
      start_year: null,
      end_year: null,
      error: `Invalid start year "${sTrim}". Enter a 4-digit year like FY2021 or 2021.`,
    };
  }
  if (eTrim && !endNorm) {
    return {
      start_year: null,
      end_year: null,
      error: `Invalid end year "${eTrim}". Enter a 4-digit year like FY2025 or 2025.`,
    };
  }
  if (startNorm && endNorm) {
    const sNum = Number(startNorm.replace('FY', ''));
    const eNum = Number(endNorm.replace('FY', ''));
    if (sNum > eNum) {
      return {
        start_year: null,
        end_year: null,
        error: `Start year (${startNorm}) cannot be later than end year (${endNorm}).`,
      };
    }
  }
  return { start_year: startNorm, end_year: endNorm, error: null };
}

export function buildCompanyAskPayload(params: {
  question: string;
  fiscalYear: string;
  docType: string;
  topK?: number;
}): CompanyAskRequest {
  return {
    question: params.question.trim(),
    fiscal_year: params.fiscalYear && params.fiscalYear !== 'ALL' ? params.fiscalYear : null,
    doc_type: params.docType && params.docType !== 'ALL' ? params.docType : null,
    top_k: params.topK ?? 5,
  };
}

export function buildCompanyAnalyzePayload(params: {
  statementType: 'consolidated' | 'standalone';
  startYear: string | null;
  endYear: string | null;
  focusQuestion: string;
  includeAiSummary: boolean;
}): CompanyAnalyzeRequest {
  return {
    statement_type: params.statementType,
    start_year: params.startYear,
    end_year: params.endYear,
    focus_question: params.focusQuestion.trim() ? params.focusQuestion.trim() : null,
    top_k_evidence: 6,
    include_ai_summary: params.includeAiSummary,
  };
}

/**
 * Produce a plain-English year-over-year interpretation strictly when both
 * the latest and previous verified fiscal periods have real numeric values.
 * Never estimates or invents missing changes.
 */
export function describeYearOverYearChange(params: {
  metricLabel: string;
  latestValue: number | null | undefined;
  previousValue: number | null | undefined;
  previousYear?: string | null;
}): string | null {
  const { metricLabel, latestValue, previousValue, previousYear } = params;
  if (
    latestValue === null ||
    latestValue === undefined ||
    Number.isNaN(latestValue) ||
    previousValue === null ||
    previousValue === undefined ||
    Number.isNaN(previousValue) ||
    previousValue === 0
  ) {
    return null;
  }

  const pctChange = ((latestValue - previousValue) / Math.abs(previousValue)) * 100;
  const rounded = Math.abs(pctChange).toFixed(1);
  const vsPeriod = previousYear ? `with ${previousYear}` : 'with the previous year';

  if (pctChange > 1) {
    return `${metricLabel} increased by ${rounded}% compared ${vsPeriod}.`;
  }
  if (pctChange < -1) {
    return `${metricLabel} decreased by ${rounded}% compared ${vsPeriod}.`;
  }
  return `${metricLabel} remained broadly steady compared ${vsPeriod}.`;
}

/** Beginner-friendly label mapping for reporting basis values stored in backend. */
export function formatStatementBasisLabel(basis: 'consolidated' | 'standalone'): string {
  return basis === 'consolidated'
    ? 'Group financial results'
    : 'Individual company results';
}

const RAW_FIELD_LABELS: [RegExp, string][] = [
  [
    /All financial figures come from stored official company filings;\s*missing line items remain null rather than estimated\./gi,
    'All financial figures come from official company filings. Information not found in the reviewed reports has not been estimated.',
  ],
  [
    /missing line items remain null rather than estimated\.?/gi,
    'Information not found in the reviewed reports has not been estimated.',
  ],
  [
    /Only records with validation_status='verified' are used for authoritative ratios and trends\./gi,
    'Only verified figures from official company filings are used to calculate financial ratios and trends.',
  ],
  [
    /Financial ratios and CAGRs are computed deterministically in Python\./gi,
    'Financial ratios and average yearly growth rates (CAGR) are calculated directly from the reported filing numbers.',
  ],
  [/\bINR_CRORE\b/g, '₹ Crore'],
  [/\bUSD_MILLION\b/g, '$ Million'],
  [/\bomitted\/uncomputable ratios\b/gi, 'ratios not calculated'],
  [/\brequires\b/gi, 'needs'],
  [/\bverified capex\b/gi, 'verified capital spending'],
  [
    /\b(?:return_on_equity_pct|return on equity pct)\b/gi,
    'Return on equity — how much profit the company earns from shareholders’ money',
  ],
  [
    /\b(?:cfo_to_pat_ratio|cfo to pat ratio)\b/gi,
    'Cash from operations compared with net profit',
  ],
  [/\b(?:operating_margin_pct|operating margin pct)\b/gi, 'operating profit margin'],
  [/\b(?:net_profit_margin_pct|net profit margin pct)\b/gi, 'net profit margin'],
  [/\b(?:debt_to_equity|debt to equity)\b/gi, 'debt-to-equity ratio'],
  [/\b(?:interest_coverage|interest coverage)\b/gi, 'interest coverage'],
  [/\b(?:current_ratio|current ratio)\b/gi, 'current ratio'],
  [/\bfree_cash_flow\b/g, 'free cash flow'],
  [/\boperating_cash_flow\b/g, 'operating cash flow'],
  [/\btotal_debt\b/g, 'total debt'],
  [/\btotal_equity\b/g, 'shareholders’ equity'],
  [/\btotal_assets\b/g, 'total assets'],
  [/\bnet_interest_income\b/g, 'net interest income'],
  [/\b(?:loan_to_deposit_ratio_pct|loan to deposit ratio pct)\b/gi, 'loan-to-deposit ratio'],
  [/\b(?:roa_pct|roa pct)\b/gi, 'return on assets'],
  [/\b(?:nii_to_assets_pct|nii to assets pct)\b/gi, 'net interest margin relative to total assets'],
  [/\bgross_npa_pct\b/g, 'Gross NPA (%)'],
  [/\bnet_npa_pct\b/g, 'Net NPA (%)'],
  [/\bcapital_adequacy_ratio_pct\b/g, 'capital adequacy ratio (CAR)'],
  [/\bcapex\b/g, 'capital expenditure'],
  [/\bnet_profit\b/g, 'net profit'],
  [/\boperating_profit\b/g, 'operating profit'],
  [/\bfinance_cost\b/g, 'interest charges'],
  [/\bcurrent_assets\b/g, 'short-term assets'],
  [/\bcurrent_liabilities\b/g, 'short-term liabilities'],
];

/** Translate internal snake_case metric identifiers in deterministic fallback messages into plain English. */
export function humanizeFinancialText(text: string): string {
  let out = text;
  for (const [pattern, replacement] of RAW_FIELD_LABELS) {
    out = out.replace(pattern, replacement);
  }
  return out;
}

/** Clamp and normalize a source's cited page bounds so page_start <= page_end and >= 1. */
export function normalizeCitedPageBounds(
  pageStart?: number | null,
  pageEnd?: number | null,
): { minPage: number; maxPage: number } {
  const safeStart =
    typeof pageStart === 'number' && Number.isFinite(pageStart) && pageStart >= 1
      ? Math.floor(pageStart)
      : 1;
  const safeEnd =
    typeof pageEnd === 'number' && Number.isFinite(pageEnd) && pageEnd >= safeStart
      ? Math.floor(pageEnd)
      : safeStart;
  return { minPage: safeStart, maxPage: safeEnd };
}

/** Step current page by -1 or +1 strictly inside [minPage, maxPage]. */
export function stepCitedPage(
  currentPage: number,
  delta: -1 | 1,
  minPage: number,
  maxPage: number,
): number {
  const next = currentPage + delta;
  if (next < minPage) return minPage;
  if (next > maxPage) return maxPage;
  return next;
}

export type CompanyAiErrorCategory =
  | 'quota_exhausted'
  | 'timeout'
  | 'service_unavailable'
  | 'configuration'
  | 'general';

export interface CompanyAiErrorInfo {
  category: CompanyAiErrorCategory;
  headline: string;
  message: string;
  retryable: boolean;
}

/**
 * Inspect Gemini / backend error strings and distinguish quota exhaustion (429),
 * service unavailability (503), and timeout (504) for clear user guidance.
 */
export function categorizeCompanyAiError(rawError: string): CompanyAiErrorInfo {
  const lower = rawError.toLowerCase();

  const segments = lower.split('|').map((s) => s.trim()).filter(Boolean);
  const lastSegment = segments[segments.length - 1] ?? lower;

  const isConfig =
    lower.includes('[config_error]') ||
    lower.includes('missing gemini') ||
    lower.includes('api_key_invalid') ||
    lower.includes('invalid api key') ||
    lower.includes('unauthenticated') ||
    lower.includes('permission_denied') ||
    lower.includes('401') ||
    lower.includes('403');

  if (isConfig) {
    return {
      category: 'configuration',
      headline: 'AI Explanation Unavailable',
      message:
        'The AI service configuration is incomplete right now. No AI summary was generated, and all verified figures and original official report pages remain available below.',
      retryable: false,
    };
  }

  const has429 =
    lastSegment.includes('429') ||
    lastSegment.includes('quota_exhausted') ||
    lastSegment.includes('resource_exhausted') ||
    lastSegment.includes('quota cooldown') ||
    lastSegment.includes('requests per day') ||
    (lower.includes('[429 quota_exhausted]') && !lower.includes('[503') && !lower.includes('[504'));

  if (has429 || lower.includes('quota cooldown active') || lower.includes('paused during quota cooldown')) {
    return {
      category: 'quota_exhausted',
      headline: 'AI Usage Limit Reached Temporarily',
      message:
        'The AI explanation limit was reached, so repeated AI requests are paused briefly. No AI summary was generated, and all verified figures and original official report pages remain available below.',
      retryable: false,
    };
  }

  const has504 =
    lastSegment.includes('[504 timeout]') ||
    lower.includes('504') ||
    lower.includes('deadline_exceeded') ||
    lower.includes('timed out') ||
    lower.includes('timeout');

  if (has504) {
    return {
      category: 'timeout',
      headline: 'AI Explanation Timed Out',
      message:
        'The AI service took too long to respond right now. No AI summary was generated, and all verified figures and original official report pages remain available below.',
      retryable: true,
    };
  }

  const has503 =
    lastSegment.includes('[503 service_unavailable]') ||
    lower.includes('503') ||
    lower.includes('service unavailable') ||
    lower.includes('high demand') ||
    lower.includes('ai plain-english explanation unavailable') ||
    lower.includes('ai explanation unavailable');

  if (has503) {
    return {
      category: 'service_unavailable',
      headline: 'AI Service Temporarily Unavailable',
      message:
        'The AI explanation service is temporarily unavailable due to high demand. No AI summary was generated, and all verified figures and original official report pages remain available below.',
      retryable: true,
    };
  }

  return {
    category: 'general',
    headline: 'Could Not Prepare AI Explanation',
    message: humanizeFinancialText(rawError),
    retryable: true,
  };
}

/** Format verbose Gemini/API status errors in generated reports/answers into approachable language without hiding real errors. */
export function formatFriendlyAiNotice(rawError: string): string {
  return categorizeCompanyAiError(rawError).message;
}
