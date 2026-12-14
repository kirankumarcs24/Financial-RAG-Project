import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildCompanyAnalyzePayload,
  buildCompanyAskPayload,
  describeYearOverYearChange,
  formatFriendlyAiNotice,
  formatMetricValue,
  formatStatementBasisLabel,
  formatUnitLabel,
  humanizeFinancialText,
  normalizeCitedPageBounds,
  normalizeFiscalYearInput,
  stepCitedPage,
  validateAnalyzeYearRange,
} from './companyUtils.ts';
import { readApiError, resolveApiBase } from '../../api/apiConfig.ts';

test('formatMetricValue displays missing numbers honestly as Not reported', () => {
  assert.equal(formatMetricValue(null), 'Not reported');
  assert.equal(formatMetricValue(undefined), 'Not reported');
  assert.equal(formatMetricValue(Number.NaN), 'Not reported');
  assert.equal(formatMetricValue(163047), '1,63,047');
  assert.equal(formatMetricValue(21.1, { suffix: '%', decimals: 1 }), '21.1%');
  assert.equal(formatMetricValue(24500, { prefix: '₹ ' }), '₹ 24,500');
});

test('formatUnitLabel formats standard backend currency units', () => {
  assert.equal(formatUnitLabel('INR_CRORE'), '₹ Crore');
  assert.equal(formatUnitLabel('USD_MILLION'), '$ Million');
  assert.equal(formatUnitLabel(null), 'Reported Units');
});

test('normalizeFiscalYearInput normalizes 4-digit or FY-prefixed years cleanly', () => {
  assert.equal(normalizeFiscalYearInput('2025'), 'FY2025');
  assert.equal(normalizeFiscalYearInput(' fy 2021 '), 'FY2021');
  assert.equal(normalizeFiscalYearInput(''), null);
  assert.equal(normalizeFiscalYearInput('FY99'), null);
});

test('validateAnalyzeYearRange rejects reversed or malformed year bounds', () => {
  assert.deepEqual(validateAnalyzeYearRange('', ''), {
    start_year: null,
    end_year: null,
    error: null,
  });
  assert.deepEqual(validateAnalyzeYearRange('2021', 'FY2025'), {
    start_year: 'FY2021',
    end_year: 'FY2025',
    error: null,
  });

  const reversed = validateAnalyzeYearRange('FY2025', 'FY2022');
  assert.match(reversed.error ?? '', /cannot be later/i);

  const malformed = validateAnalyzeYearRange('abc', 'FY2025');
  assert.match(malformed.error ?? '', /Invalid start year/i);
});

test('buildCompanyAskPayload maps ALL filters to null to match FastAPI schema', () => {
  assert.deepEqual(
    buildCompanyAskPayload({
      question: '  What are key risks? ',
      fiscalYear: 'ALL',
      docType: 'ALL',
    }),
    {
      question: 'What are key risks?',
      fiscal_year: null,
      doc_type: null,
      top_k: 5,
    },
  );

  assert.deepEqual(
    buildCompanyAskPayload({
      question: 'Revenue outlook',
      fiscalYear: 'FY2025',
      docType: 'annual_report',
      topK: 4,
    }),
    {
      question: 'Revenue outlook',
      fiscal_year: 'FY2025',
      doc_type: 'annual_report',
      top_k: 4,
    },
  );
});

test('buildCompanyAnalyzePayload produces valid CompanyAnalyzeRequest payload', () => {
  assert.deepEqual(
    buildCompanyAnalyzePayload({
      statementType: 'consolidated',
      startYear: 'FY2021',
      endYear: 'FY2025',
      focusQuestion: '  ',
      includeAiSummary: false,
    }),
    {
      statement_type: 'consolidated',
      start_year: 'FY2021',
      end_year: 'FY2025',
      focus_question: null,
      top_k_evidence: 6,
      include_ai_summary: false,
    },
  );
});

test('describeYearOverYearChange produces honest plain-English statements only from real values', () => {
  assert.equal(
    describeYearOverYearChange({
      metricLabel: 'Revenue',
      latestValue: 163047,
      previousValue: 153670,
      previousYear: 'FY2024',
    }),
    'Revenue increased by 6.1% compared with FY2024.',
  );
  assert.equal(
    describeYearOverYearChange({
      metricLabel: 'Net profit',
      latestValue: 900,
      previousValue: 1000,
      previousYear: 'FY2024',
    }),
    'Net profit decreased by 10.0% compared with FY2024.',
  );
  assert.equal(
    describeYearOverYearChange({
      metricLabel: 'Revenue',
      latestValue: null,
      previousValue: 1000,
    }),
    null,
  );
});

test('formatStatementBasisLabel uses beginner-friendly labels', () => {
  assert.equal(formatStatementBasisLabel('consolidated'), 'Group financial results');
  assert.equal(formatStatementBasisLabel('standalone'), 'Individual company results');
});

test('resolveApiBase uses relative same-origin path in Vite dev/preview unless overridden', () => {
  assert.equal(resolveApiBase({ envBaseUrl: '', isDev: true, locationPort: '5173' }), '');
  assert.equal(resolveApiBase({ envBaseUrl: '', isDev: false, locationPort: '4173' }), '');
  assert.equal(
    resolveApiBase({ envBaseUrl: 'http://127.0.0.1:8000/', isDev: true, locationPort: '5173' }),
    'http://127.0.0.1:8000',
  );
});

test('readApiError preserves real JSON FastAPI details and explains unreachable proxy', async () => {
  const realJsonResp = new Response(
    JSON.stringify({ detail: "Company 'XYZ' not found in catalogue." }),
    { status: 404, headers: { 'Content-Type': 'application/json' } },
  );
  const realErr = await readApiError(realJsonResp, '');
  assert.equal(realErr.message, "Company 'XYZ' not found in catalogue.");

  const downProxyResp = new Response('', { status: 500, statusText: 'Internal Server Error' });
  const downErr = await readApiError(downProxyResp, '');
  assert.match(downErr.message, /Could not connect to the ReguLens backend service/i);
});

test('humanizeFinancialText translates raw metric identifiers and developer scope jargon into plain English', () => {
  const raw =
    "All financial figures come from stored official company filings; missing line items remain null rather than estimated. Only records with validation_status='verified' are used for authoritative ratios and trends. Financial ratios and CAGRs are computed deterministically in Python. return_on_equity_pct is 29.3% and cfo_to_pat_ratio is 1.3x; also handle return on equity pct and cfo to pat ratio plus total_debt, net_profit, operating_profit, finance_cost, current_assets, current_liabilities in INR_CRORE.";
  const cleaned = humanizeFinancialText(raw);
  assert.ok(!cleaned.includes('null'));
  assert.ok(!cleaned.includes('validation_status'));
  assert.ok(!cleaned.includes('deterministically in Python'));
  assert.ok(!cleaned.includes('return_on_equity_pct'));
  assert.ok(!cleaned.includes('cfo_to_pat_ratio'));
  assert.ok(!cleaned.includes('return on equity pct'));
  assert.ok(!cleaned.includes('cfo to pat ratio'));
  assert.match(
    cleaned,
    /Information not found in the reviewed reports has not been estimated/i,
  );
  assert.match(cleaned, /Return on equity — how much profit the company earns from shareholders’ money/);
  assert.match(cleaned, /Cash from operations compared with net profit/);
  assert.match(cleaned, /₹ Crore/);
});

test('formatFriendlyAiNotice replaces verbose upstream 503/504 dict noise cleanly without misclassifying missing-data notes', () => {
  assert.match(
    formatFriendlyAiNotice("504 DEADLINE_EXCEEDED {'error': {'code': 504}}"),
    /No AI summary was generated/i,
  );
  assert.match(
    formatFriendlyAiNotice('503 UNAVAILABLE'),
    /temporarily unavailable.*original official report pages remain available below/i,
  );
  assert.equal(
    formatFriendlyAiNotice(
      'When a figure is missing from official filings, it is reported as unavailable rather than estimated.',
    ),
    'When a figure is missing from official filings, it is reported as unavailable rather than estimated.',
  );
  assert.equal(formatFriendlyAiNotice('Missing company data'), 'Missing company data');
});

test('normalizeCitedPageBounds and stepCitedPage strictly constrain navigation inside cited page range', () => {
  assert.deepEqual(normalizeCitedPageBounds(22, 30), { minPage: 22, maxPage: 30 });
  assert.deepEqual(normalizeCitedPageBounds(15, 10), { minPage: 15, maxPage: 15 });
  assert.deepEqual(normalizeCitedPageBounds(0, null), { minPage: 1, maxPage: 1 });

  assert.equal(stepCitedPage(22, -1, 22, 30), 22);
  assert.equal(stepCitedPage(22, 1, 22, 30), 23);
  assert.equal(stepCitedPage(30, 1, 22, 30), 30);
  assert.equal(stepCitedPage(42, 1, 42, 42), 42);
});
