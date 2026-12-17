import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildCompanyAnalyzePayload,
  buildCompanyAskPayload,
  categorizeCompanyAiError,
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
import {
  buildFinancialPositionData,
  buildMissingInfoItems,
  buildProfitabilityPerformanceData,
  buildSalesAndEarningsData,
  buildStructuredRiskItems,
} from './companySummaryUtils.ts';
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

test('categorizeCompanyAiError distinguishes 429 quota, 503 busy, and 504 timeout and sets retryability', () => {
  const q429 = categorizeCompanyAiError(
    '[429 QUOTA_EXHAUSTED] Gemini requests are temporarily paused during quota cooldown (~120s remaining).',
  );
  assert.equal(q429.category, 'quota_exhausted');
  assert.equal(q429.retryable, false);
  assert.match(q429.headline, /Limit Reached/i);

  const s503 = categorizeCompanyAiError('gemini-3.5-flash: [503 SERVICE_UNAVAILABLE] High demand');
  assert.equal(s503.category, 'service_unavailable');
  assert.equal(s503.retryable, true);
  assert.match(s503.headline, /Temporarily Unavailable/i);

  const t504 = categorizeCompanyAiError('gemini-3.5-flash: [504 TIMEOUT] Deadline expired');
  assert.equal(t504.category, 'timeout');
  assert.equal(t504.retryable, true);
  assert.match(t504.headline, /Timed Out/i);
});

test('companySummaryUtils builds structured cards for industrial, banking, and profile-only companies', () => {
  const baseProfile = {
    symbol: 'INFY',
    name: 'Infosys Limited',
    sector: 'IT',
    industry: 'IT Services',
    headquarters: 'Bengaluru',
    overview: 'Global IT company.',
    source_name: 'Infosys IR',
    document_reference: 'INFY-Profile',
  };

  const infyReport: any = {
    symbol: 'INFY',
    company_name: 'Infosys Limited',
    profile: baseProfile,
    statement_type: 'consolidated',
    fiscal_years_requested: null,
    fiscal_years_analyzed: ['FY2024', 'FY2025'],
    verified_financial_facts: [
      {
        symbol: 'INFY',
        company_name: 'Infosys Limited',
        fiscal_year: 'FY2024',
        reporting_period: 'Year ended March 31, 2024',
        statement_type: 'consolidated',
        currency_unit: 'INR_CRORE',
        revenue: 153670,
        operating_profit: 31747,
        net_profit: 26248,
      },
      {
        symbol: 'INFY',
        company_name: 'Infosys Limited',
        fiscal_year: 'FY2025',
        reporting_period: 'Year ended March 31, 2025',
        statement_type: 'consolidated',
        currency_unit: 'INR_CRORE',
        revenue: 162990,
        operating_profit: 34424,
        net_profit: 26713,
        total_debt: 0,
        operating_cash_flow: 35694,
        capex: 2237,
      },
    ],
    calculated_metrics: {
      symbol: 'INFY',
      years_covered: ['FY2024', 'FY2025'],
      latest_fiscal_year: 'FY2025',
      revenue_cagr_pct: 6.1,
      yearly_ratios: [
        { symbol: 'INFY', fiscal_year: 'FY2024', is_banking_entity: false },
        {
          symbol: 'INFY',
          fiscal_year: 'FY2025',
          is_banking_entity: false,
          operating_margin_pct: 21.1,
          net_profit_margin_pct: 16.4,
          return_on_equity_pct: 27.8,
          free_cash_flow: 33457,
          cfo_to_pat_ratio: 1.34,
          debt_to_equity: 0,
          interest_coverage: 82.7,
          current_ratio: 2.1,
        },
      ],
      data_provenance_notes: ['FY2025 Annual Report'],
    },
    retrieved_evidence: [
      {
        chunk_id: 'infy_r1',
        doc_id: 'INFY_AR',
        symbol: 'INFY',
        company_name: 'Infosys Limited',
        title: 'Infosys Integrated Annual Report 2024-25',
        doc_type: 'Annual Report',
        fiscal_year: 'FY2025',
        section_path: 'Risk Management > Cybersecurity',
        page_start: 122,
        page_end: 124,
        text: 'Cybersecurity threats continue to evolve rapidly across global client networks. Infosys maintains dedicated security controls.',
        kv_evidence: [],
        er_evidence: [],
        source_name: 'Infosys IR',
        document_reference: 'INFY-AR',
        rrf_score: 0.03,
        final_score: 0.9,
      },
    ],
    missing_data_warnings: [],
    source_limitations: ['Information not found in the reviewed reports has not been estimated.'],
  };

  const sales = buildSalesAndEarningsData(infyReport);
  assert.deepEqual(sales.cards.map((c) => c.label), ['Revenue', 'Operating Profit', 'Net Profit']);
  assert.equal(sales.cards[0].value, '₹ 1,62,990');
  assert.ok(sales.comparisons.some((line) => /Revenue increased by 6.1%/.test(line)));

  const prof = buildProfitabilityPerformanceData(infyReport);
  assert.deepEqual(prof.cards.map((c) => c.label), [
    'Operating Margin',
    'Net Profit Margin',
    'Return on Equity',
    'Operating Cash Flow',
    'Free Cash Flow',
  ]);
  assert.match(prof.takeaway ?? '', /backed by real cash inflow/);

  const pos = buildFinancialPositionData(infyReport);
  assert.deepEqual(pos.cards.map((c) => c.label), [
    'Total Debt',
    'Debt-to-Equity Ratio',
    'Interest Coverage',
    'Current Ratio',
  ]);

  const risks = buildStructuredRiskItems(infyReport.retrieved_evidence);
  assert.equal(risks.length, 1);
  assert.equal(risks[0].heading, 'Cybersecurity');
  assert.equal(risks[0].pageLabel, 'Pages 122–124');

  // Banking report (HDFCBANK) uses banking indicators instead of Debt-to-Equity / Current Ratio
  const bankReport: any = {
    ...infyReport,
    symbol: 'HDFCBANK',
    company_name: 'HDFC Bank Limited',
    verified_financial_facts: [
      {
        symbol: 'HDFCBANK',
        fiscal_year: 'FY2025',
        statement_type: 'consolidated',
        currency_unit: 'INR_CRORE',
        net_interest_income: 152473,
        net_profit: 70792,
        total_deposits: 2710898,
        total_advances: 2724938,
        total_assets: 4392417,
        capital_adequacy_ratio_pct: 19.6,
        gross_npa_pct: null,
        net_npa_pct: null,
      },
    ],
    calculated_metrics: {
      symbol: 'HDFCBANK',
      years_covered: ['FY2025'],
      latest_fiscal_year: 'FY2025',
      yearly_ratios: [
        {
          symbol: 'HDFCBANK',
          fiscal_year: 'FY2025',
          is_banking_entity: true,
          roa_pct: 1.61,
          return_on_equity_pct: 13.7,
          nii_to_assets_pct: 3.47,
          loan_to_deposit_ratio_pct: 100.5,
          reported_car_pct: 19.6,
          reported_gross_npa_pct: null,
          reported_net_npa_pct: null,
        },
      ],
      data_provenance_notes: [],
    },
  };

  const bankPos = buildFinancialPositionData(bankReport);
  assert.equal(bankPos.isBank, true);
  assert.deepEqual(bankPos.cards.map((c) => c.label), [
    'Capital Adequacy (CAR)',
    'Total Advances (Loans)',
    'Gross NPA',
    'Net NPA',
  ]);
  assert.equal(bankPos.cards[2].isMissing, true);
  assert.equal(bankPos.cards[2].explanation, 'This figure was not reported in the reviewed annual report.');

  // Empty / profile-only report (WIPRO) handles missing state honestly without inventing values
  const wiproReport: any = {
    ...infyReport,
    symbol: 'WIPRO',
    company_name: 'Wipro Limited',
    verified_financial_facts: [],
    calculated_metrics: { symbol: 'WIPRO', years_covered: [], yearly_ratios: [], data_provenance_notes: [] },
    retrieved_evidence: [],
    missing_data_warnings: ['No verified financial statements are available for this company and period yet.'],
  };
  assert.match(buildSalesAndEarningsData(wiproReport).emptyMessage ?? '', /No verified financial statements/);
  assert.equal(buildStructuredRiskItems(wiproReport.retrieved_evidence).length, 0);
  assert.match(buildMissingInfoItems(wiproReport).items[0], /not loaded/i);
});
