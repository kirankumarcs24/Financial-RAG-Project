import type {
  CalculatedRatios,
  CompanyIntelligenceReport,
  CompanyRetrievedChunk,
  FinancialStatementRecord,
} from '../../types/company';
import {
  describeYearOverYearChange,
  formatFriendlyAiNotice,
  formatMetricValue,
  formatUnitLabel,
  humanizeFinancialText,
} from './companyUtils.ts';

export interface SummaryMetricSpec {
  key: string;
  label: string;
  value: string;
  fiscalYear: string | null;
  unitLabel?: string | null;
  explanation: string;
  isMissing: boolean;
}

export interface SummaryRiskCardSpec {
  chunkId: string;
  heading: string;
  explanation: string;
  reportTitle: string;
  fiscalYear: string;
  pageLabel: string;
}

export interface SummaryMissingInfoData {
  items: string[];
  technicalDetails: string[];
}

const NOT_REPORTED_TEXT = 'Not reported';
const MISSING_EXPLANATION = 'This figure was not reported in the reviewed annual report.';

function formatCurrencyCardValue(
  val: number | null | undefined,
  currencyUnit: string | null | undefined,
): { value: string; unitLabel: string | null; isMissing: boolean } {
  if (val == null || Number.isNaN(val)) {
    return { value: NOT_REPORTED_TEXT, unitLabel: null, isMissing: true };
  }
  const unit = formatUnitLabel(currencyUnit);
  const formatted = formatMetricValue(val, {
    prefix: unit.startsWith('₹') ? '₹ ' : unit.startsWith('$') ? '$ ' : '',
    decimals: Math.abs(val) < 100 && val % 1 !== 0 ? 2 : 0,
  });
  const wordUnit = unit.replace(/^[₹$]\s*/, '');
  return { value: formatted, unitLabel: wordUnit, isMissing: false };
}

function formatRatioCardValue(
  val: number | null | undefined,
  suffix: '%' | 'x',
  decimals = 1,
): { value: string; unitLabel: string | null; isMissing: boolean } {
  if (val == null || Number.isNaN(val)) {
    return { value: NOT_REPORTED_TEXT, unitLabel: null, isMissing: true };
  }
  return {
    value: formatMetricValue(val, { suffix, decimals }),
    unitLabel: null,
    isMissing: false,
  };
}

/** Build Section 2 (Sales and earnings) cards and YoY comparisons strictly from verified statements. */
export function buildSalesAndEarningsData(report: CompanyIntelligenceReport): {
  isBank: boolean;
  cards: SummaryMetricSpec[];
  comparisons: string[];
  emptyMessage: string | null;
} {
  const stmts = report.verified_financial_facts ?? [];
  const ratios = report.calculated_metrics?.yearly_ratios ?? [];
  const isBank = Boolean(ratios[ratios.length - 1]?.is_banking_entity);

  if (stmts.length === 0) {
    return {
      isBank,
      cards: [],
      comparisons: [],
      emptyMessage: `No verified financial statements have been loaded for ${report.company_name} yet.`,
    };
  }

  const latest: FinancialStatementRecord = stmts[stmts.length - 1];
  const previous: FinancialStatementRecord | null =
    stmts.length > 1 ? stmts[stmts.length - 2] : null;
  const fy = latest.fiscal_year;

  if (isBank) {
    const nii = formatCurrencyCardValue(latest.net_interest_income, latest.currency_unit);
    const pat = formatCurrencyCardValue(latest.net_profit, latest.currency_unit);
    const dep = formatCurrencyCardValue(latest.total_deposits, latest.currency_unit);

    const cards: SummaryMetricSpec[] = [
      {
        key: 'nii',
        label: 'Net Interest Income',
        value: nii.value,
        fiscalYear: fy,
        unitLabel: nii.unitLabel,
        isMissing: nii.isMissing,
        explanation: nii.isMissing
          ? MISSING_EXPLANATION
          : 'Core lending income earned after paying interest on customer deposits.',
      },
      {
        key: 'net_profit',
        label: 'Net Profit',
        value: pat.value,
        fiscalYear: fy,
        unitLabel: pat.unitLabel,
        isMissing: pat.isMissing,
        explanation: pat.isMissing
          ? MISSING_EXPLANATION
          : 'Final profit kept after operating expenses, bad-loan provisions, and taxes.',
      },
      {
        key: 'deposits',
        label: 'Customer Deposits',
        value: dep.value,
        fiscalYear: fy,
        unitLabel: dep.unitLabel,
        isMissing: dep.isMissing,
        explanation: dep.isMissing
          ? MISSING_EXPLANATION
          : 'Total money held with the bank by retail and corporate depositors.',
      },
    ];

    const comparisons: string[] = [];
    if (previous) {
      const c1 = describeYearOverYearChange({
        metricLabel: 'Net interest income',
        latestValue: latest.net_interest_income,
        previousValue: previous.net_interest_income,
        previousYear: previous.fiscal_year,
      });
      const c2 = describeYearOverYearChange({
        metricLabel: 'Net profit',
        latestValue: latest.net_profit,
        previousValue: previous.net_profit,
        previousYear: previous.fiscal_year,
      });
      if (c1) comparisons.push(c1);
      if (c2) comparisons.push(c2);
    } else {
      comparisons.push(`Only ${fy} verified results are currently loaded, so no previous-year comparison is shown.`);
    }

    return { isBank, cards, comparisons, emptyMessage: null };
  }

  const rev = formatCurrencyCardValue(latest.revenue, latest.currency_unit);
  const op = formatCurrencyCardValue(latest.operating_profit, latest.currency_unit);
  const pat = formatCurrencyCardValue(latest.net_profit, latest.currency_unit);

  const cards: SummaryMetricSpec[] = [
    {
      key: 'revenue',
      label: 'Revenue',
      value: rev.value,
      fiscalYear: fy,
      unitLabel: rev.unitLabel,
      isMissing: rev.isMissing,
      explanation: rev.isMissing
        ? MISSING_EXPLANATION
        : 'Total sales earned from the company’s products and services.',
    },
    {
      key: 'operating_profit',
      label: 'Operating Profit',
      value: op.value,
      fiscalYear: fy,
      unitLabel: op.unitLabel,
      isMissing: op.isMissing,
      explanation: op.isMissing
        ? MISSING_EXPLANATION
        : 'Profit earned from everyday business operations before interest and tax.',
    },
    {
      key: 'net_profit',
      label: 'Net Profit',
      value: pat.value,
      fiscalYear: fy,
      unitLabel: pat.unitLabel,
      isMissing: pat.isMissing,
      explanation: pat.isMissing
        ? MISSING_EXPLANATION
        : 'Final profit remaining after subtracting all costs, interest, and taxes.',
    },
  ];

  const comparisons: string[] = [];
  if (previous) {
    const revYoY = describeYearOverYearChange({
      metricLabel: 'Revenue',
      latestValue: latest.revenue,
      previousValue: previous.revenue,
      previousYear: previous.fiscal_year,
    });
    const opYoY = describeYearOverYearChange({
      metricLabel: 'Operating profit',
      latestValue: latest.operating_profit,
      previousValue: previous.operating_profit,
      previousYear: previous.fiscal_year,
    });
    const patYoY = describeYearOverYearChange({
      metricLabel: 'Net profit',
      latestValue: latest.net_profit,
      previousValue: previous.net_profit,
      previousYear: previous.fiscal_year,
    });
    if (revYoY) comparisons.push(revYoY);
    if (opYoY) comparisons.push(opYoY);
    if (patYoY) comparisons.push(patYoY);
  } else {
    comparisons.push(`Only ${fy} verified results are currently loaded, so no previous-year comparison is shown.`);
  }

  if (stmts.length >= 2 && report.calculated_metrics.revenue_cagr_pct != null) {
    comparisons.push(
      `Across ${stmts[0].fiscal_year}–${fy}, average yearly revenue growth (CAGR) was ${report.calculated_metrics.revenue_cagr_pct.toFixed(1)}%.`,
    );
  }

  return { isBank, cards, comparisons, emptyMessage: null };
}

/** Build Section 3 (Profitability and performance) cards + data-supported takeaway. */
export function buildProfitabilityPerformanceData(report: CompanyIntelligenceReport): {
  isBank: boolean;
  cards: SummaryMetricSpec[];
  takeaway: string | null;
} {
  const stmts = report.verified_financial_facts ?? [];
  const ratios = report.calculated_metrics?.yearly_ratios ?? [];
  if (stmts.length === 0 || ratios.length === 0) {
    return { isBank: false, cards: [], takeaway: null };
  }

  const latest = stmts[stmts.length - 1];
  const latestRatio: CalculatedRatios = ratios[ratios.length - 1];
  const fy = latest.fiscal_year;
  const isBank = Boolean(latestRatio.is_banking_entity);

  if (isBank) {
    const roa = formatRatioCardValue(latestRatio.roa_pct, '%', 2);
    const roe = formatRatioCardValue(latestRatio.return_on_equity_pct, '%', 1);
    const niiAssets = formatRatioCardValue(latestRatio.nii_to_assets_pct, '%', 2);
    const ldr = formatRatioCardValue(latestRatio.loan_to_deposit_ratio_pct, '%', 1);
    const assets = formatCurrencyCardValue(latest.total_assets, latest.currency_unit);

    const cards: SummaryMetricSpec[] = [
      {
        key: 'roa',
        label: 'Return on Assets (ROA)',
        value: roa.value,
        fiscalYear: fy,
        isMissing: roa.isMissing,
        explanation: roa.isMissing
          ? MISSING_EXPLANATION
          : 'Shows how much net profit the bank earned for every ₹100 of total assets.',
      },
      {
        key: 'roe',
        label: 'Return on Equity',
        value: roe.value,
        fiscalYear: fy,
        isMissing: roe.isMissing,
        explanation: roe.isMissing
          ? MISSING_EXPLANATION
          : 'Shows how much profit the bank generated on shareholders’ capital.',
      },
      {
        key: 'nii_assets',
        label: 'Lending Spread / Assets',
        value: niiAssets.value,
        fiscalYear: fy,
        isMissing: niiAssets.isMissing,
        explanation: niiAssets.isMissing
          ? MISSING_EXPLANATION
          : 'Core lending income earned relative to the bank’s total asset size.',
      },
      {
        key: 'ldr',
        label: 'Loan-to-Deposit Ratio',
        value: ldr.value,
        fiscalYear: fy,
        isMissing: ldr.isMissing,
        explanation: ldr.isMissing
          ? MISSING_EXPLANATION
          : 'Share of customer deposits currently lent out as customer loans.',
      },
      {
        key: 'total_assets',
        label: 'Total Bank Assets',
        value: assets.value,
        fiscalYear: fy,
        unitLabel: assets.unitLabel,
        isMissing: assets.isMissing,
        explanation: assets.isMissing
          ? MISSING_EXPLANATION
          : 'Combined value of loans, investments, and reserves held by the bank.',
      },
    ];

    const parts: string[] = [];
    if (latestRatio.net_profit_yoy_growth_pct != null) {
      const dir = latestRatio.net_profit_yoy_growth_pct >= 0 ? 'grew' : 'declined';
      parts.push(
        `In ${fy}, net profit ${dir} by ${Math.abs(latestRatio.net_profit_yoy_growth_pct).toFixed(1)}% compared with the previous year.`,
      );
    }
    if (latestRatio.roa_pct != null) {
      parts.push(`The bank earned ${latestRatio.roa_pct.toFixed(2)}% on total assets.`);
    }
    return {
      isBank,
      cards,
      takeaway: parts.length > 0 ? parts.join(' ') : null,
    };
  }

  const opm = formatRatioCardValue(latestRatio.operating_margin_pct, '%', 1);
  const npm = formatRatioCardValue(latestRatio.net_profit_margin_pct, '%', 1);
  const roe = formatRatioCardValue(latestRatio.return_on_equity_pct, '%', 1);
  const ocf = formatCurrencyCardValue(latest.operating_cash_flow, latest.currency_unit);
  const fcf = formatCurrencyCardValue(latestRatio.free_cash_flow, latest.currency_unit);

  const cards: SummaryMetricSpec[] = [
    {
      key: 'operating_margin',
      label: 'Operating Margin',
      value: opm.value,
      fiscalYear: fy,
      isMissing: opm.isMissing,
      explanation: opm.isMissing
        ? MISSING_EXPLANATION
        : 'Operating profit kept out of every ₹100 of sales before interest and tax.',
    },
    {
      key: 'net_profit_margin',
      label: 'Net Profit Margin',
      value: npm.value,
      fiscalYear: fy,
      isMissing: npm.isMissing,
      explanation: npm.isMissing
        ? MISSING_EXPLANATION
        : 'Final profit kept out of every ₹100 of sales after paying all expenses and taxes.',
    },
    {
      key: 'return_on_equity',
      label: 'Return on Equity',
      value: roe.value,
      fiscalYear: fy,
      isMissing: roe.isMissing,
      explanation: roe.isMissing
        ? MISSING_EXPLANATION
        : 'Profit generated compared with the money invested by shareholders.',
    },
    {
      key: 'operating_cash_flow',
      label: 'Operating Cash Flow',
      value: ocf.value,
      fiscalYear: fy,
      unitLabel: ocf.unitLabel,
      isMissing: ocf.isMissing,
      explanation: ocf.isMissing
        ? MISSING_EXPLANATION
        : 'Real cash brought in by day-to-day business operations.',
    },
    {
      key: 'free_cash_flow',
      label: 'Free Cash Flow',
      value: fcf.value,
      fiscalYear: fy,
      unitLabel: fcf.unitLabel,
      isMissing: fcf.isMissing,
      explanation: fcf.isMissing
        ? MISSING_EXPLANATION
        : 'Operating cash left over after spending on equipment, property, or technology.',
    },
  ];

  // Construct strictly factual takeaway from available figures only
  const takeawayParts: string[] = [];
  if (latestRatio.net_profit_margin_pct != null) {
    takeawayParts.push(
      `In ${fy}, the company converted ${latestRatio.net_profit_margin_pct.toFixed(1)}% of sales into net profit.`,
    );
  }
  if (latestRatio.cfo_to_pat_ratio != null && latest.net_profit != null && latest.net_profit > 0) {
    if (latestRatio.cfo_to_pat_ratio >= 1.0) {
      takeawayParts.push(
        `Operating cash flow covered ${(latestRatio.cfo_to_pat_ratio * 100).toFixed(0)}% of net profit, showing that reported earnings were backed by real cash inflow.`,
      );
    } else if (latestRatio.cfo_to_pat_ratio >= 0) {
      takeawayParts.push(
        `Operating cash flow was ${(latestRatio.cfo_to_pat_ratio * 100).toFixed(0)}% of net profit.`,
      );
    } else {
      takeawayParts.push('Operating cash flow was negative in this period.');
    }
  } else if (latest.operating_cash_flow != null && latestRatio.free_cash_flow == null) {
    takeawayParts.push('Free cash flow could not be calculated because capital spending was not separately reported.');
  }

  return {
    isBank,
    cards,
    takeaway: takeawayParts.length > 0 ? takeawayParts.join(' ') : null,
  };
}

/** Build Section 4 (Debt and financial position) cards + collapsible detailed financial notes. */
export function buildFinancialPositionData(report: CompanyIntelligenceReport): {
  isBank: boolean;
  cards: SummaryMetricSpec[];
  detailedNotes: string[];
} {
  const stmts = report.verified_financial_facts ?? [];
  const ratios = report.calculated_metrics?.yearly_ratios ?? [];
  if (stmts.length === 0 || ratios.length === 0) {
    return { isBank: false, cards: [], detailedNotes: [] };
  }

  const latest = stmts[stmts.length - 1];
  const latestRatio: CalculatedRatios = ratios[ratios.length - 1];
  const fy = latest.fiscal_year;
  const isBank = Boolean(latestRatio.is_banking_entity);

  const detailedNotes: string[] = [];
  if (latest.notes) {
    detailedNotes.push(`Filing note (${fy}): ${humanizeFinancialText(latest.notes)}`);
  }
  detailedNotes.push(
    `Accounting basis: ${
      latest.statement_type === 'consolidated'
        ? 'Group financial results (consolidated)'
        : 'Individual company results (standalone)'
    }, reported in ${formatUnitLabel(latest.currency_unit)}.`,
  );
  if (isBank) {
    detailedNotes.push(
      'Banking accounting note: Customer deposits are standard bank funding, so corporate Debt-to-Equity and Current Ratio are replaced with RBI safety capital (CAR) and loan quality (NPA) figures.',
    );
  }
  for (const prov of report.calculated_metrics.data_provenance_notes ?? []) {
    detailedNotes.push(humanizeFinancialText(prov));
  }

  if (isBank) {
    const car = formatRatioCardValue(latestRatio.reported_car_pct, '%', 1);
    const gnpa = formatRatioCardValue(latestRatio.reported_gross_npa_pct, '%', 2);
    const nnpa = formatRatioCardValue(latestRatio.reported_net_npa_pct, '%', 2);
    const adv = formatCurrencyCardValue(latest.total_advances, latest.currency_unit);

    return {
      isBank,
      detailedNotes,
      cards: [
        {
          key: 'car',
          label: 'Capital Adequacy (CAR)',
          value: car.value,
          fiscalYear: fy,
          isMissing: car.isMissing,
          explanation: car.isMissing
            ? MISSING_EXPLANATION
            : 'Financial safety cushion required under RBI rules against unexpected loan losses.',
        },
        {
          key: 'advances',
          label: 'Total Advances (Loans)',
          value: adv.value,
          fiscalYear: fy,
          unitLabel: adv.unitLabel,
          isMissing: adv.isMissing,
          explanation: adv.isMissing
            ? MISSING_EXPLANATION
            : 'Total loans extended by the bank to retail, small business, and corporate borrowers.',
        },
        {
          key: 'gross_npa',
          label: 'Gross NPA',
          value: gnpa.value,
          fiscalYear: fy,
          isMissing: gnpa.isMissing,
          explanation: gnpa.isMissing
            ? MISSING_EXPLANATION
            : 'Share of total loans overdue before deducting safety provisions. Lower is healthier.',
        },
        {
          key: 'net_npa',
          label: 'Net NPA',
          value: nnpa.value,
          fiscalYear: fy,
          isMissing: nnpa.isMissing,
          explanation: nnpa.isMissing
            ? MISSING_EXPLANATION
            : 'Overdue loans remaining after subtracting provisions set aside by the bank.',
        },
      ],
    };
  }

  const debt = formatCurrencyCardValue(latest.total_debt, latest.currency_unit);
  const de = formatRatioCardValue(latestRatio.debt_to_equity, 'x', 2);
  const ic = formatRatioCardValue(latestRatio.interest_coverage, 'x', 1);
  const cr = formatRatioCardValue(latestRatio.current_ratio, 'x', 2);

  return {
    isBank,
    detailedNotes,
    cards: [
      {
        key: 'total_debt',
        label: 'Total Debt',
        value: debt.value,
        fiscalYear: fy,
        unitLabel: debt.unitLabel,
        isMissing: debt.isMissing,
        explanation: debt.isMissing
          ? MISSING_EXPLANATION
          : 'Combined short-term and long-term borrowings owed by the company.',
      },
      {
        key: 'debt_to_equity',
        label: 'Debt-to-Equity Ratio',
        value: de.value,
        fiscalYear: fy,
        isMissing: de.isMissing,
        explanation: de.isMissing
          ? MISSING_EXPLANATION
          : 'Compares borrowed funds against shareholders’ equity. Lower values mean less debt reliance.',
      },
      {
        key: 'interest_coverage',
        label: 'Interest Coverage',
        value: ic.value,
        fiscalYear: fy,
        isMissing: ic.isMissing,
        explanation: ic.isMissing
          ? MISSING_EXPLANATION
          : 'Shows how many times operating profit covers annual interest payments.',
      },
      {
        key: 'current_ratio',
        label: 'Current Ratio',
        value: cr.value,
        fiscalYear: fy,
        isMissing: cr.isMissing,
        explanation: cr.isMissing
          ? MISSING_EXPLANATION
          : 'Short-term assets divided by bills due within 12 months. Above 1.0x indicates a short-term cushion.',
      },
    ],
  };
}

function cleanRiskChunkSnippet(ev: CompanyRetrievedChunk): { heading: string; explanation: string } {
  const sec = (ev.section_path || ev.context_header || '').trim();
  const cleanHeading =
    sec
      .replace(/^[^A-Za-z0-9]+/, '')
      .replace(/\s*\[Part\s*\d+\]\s*$/i, '')
      .split('>')
      .pop()
      ?.trim() || 'Reported business or financial observation';

  const rawText = (ev.text || ev.parent_context || '')
    .replace(/\r\n/g, '\n')
    .replace(/\s+/g, ' ')
    .trim();

  if (!rawText) {
    return {
      heading: cleanHeading,
      explanation: 'See the linked official report page below for the full passage.',
    };
  }

  // Extract first 2 complete sentences up to ~240 characters so risk cards stay concise
  const sentences = rawText.split(/(?<=[.!?])\s+/).filter(Boolean);
  let excerpt = '';
  for (const s of sentences) {
    if (excerpt.length + s.length > 240 && excerpt.length > 0) break;
    excerpt = excerpt ? `${excerpt} ${s}` : s;
    if (excerpt.length >= 150) break;
  }
  if (!excerpt) excerpt = rawText;
  if (excerpt.length > 250) {
    excerpt = `${excerpt.slice(0, 247).trimEnd()}…`;
  }

  return { heading: cleanHeading, explanation: excerpt };
}

/** Build Section 5 concise risk cards grounded strictly in retrieved annual report passages. */
export function buildStructuredRiskItems(
  evidence: CompanyRetrievedChunk[],
): SummaryRiskCardSpec[] {
  return (evidence ?? []).slice(0, 6).map((ev) => {
    const { heading, explanation } = cleanRiskChunkSnippet(ev);
    const pageLabel =
      ev.page_start === ev.page_end
        ? `Page ${ev.page_start}`
        : `Pages ${ev.page_start}–${ev.page_end}`;

    return {
      chunkId: ev.chunk_id,
      heading,
      explanation,
      reportTitle: ev.title,
      fiscalYear: ev.fiscal_year,
      pageLabel,
    };
  });
}

/** Build Section 6 plain-English missing information list + expandable technical details. */
export function buildMissingInfoItems(report: CompanyIntelligenceReport): SummaryMissingInfoData {
  const items: string[] = [];
  const seen = new Set<string>();

  const stmts = report.verified_financial_facts ?? [];
  if (stmts.length > 0) {
    const latest = stmts[stmts.length - 1];
    const ratios = report.calculated_metrics?.yearly_ratios ?? [];
    const latestRatio = ratios[ratios.length - 1];
    const isBank = Boolean(latestRatio?.is_banking_entity);
    const missingNames: string[] = [];

    if (isBank) {
      if (latest.capital_adequacy_ratio_pct == null) missingNames.push('Capital adequacy (CAR)');
      if (latest.gross_npa_pct == null) missingNames.push('Gross NPA');
      if (latest.net_npa_pct == null) missingNames.push('Net NPA');
    } else {
      if (latest.operating_profit == null) missingNames.push('Operating profit');
      if (latest.total_debt == null) missingNames.push('Total debt');
      if (latest.finance_cost == null) missingNames.push('Interest charges');
      if (latest.current_assets == null || latest.current_liabilities == null) {
        missingNames.push('Short-term assets or liabilities');
      }
      if (latest.operating_cash_flow == null) missingNames.push('Operating cash flow');
      if (latest.capex == null) missingNames.push('Capital expenditure');
    }

    if (missingNames.length > 0) {
      items.push(
        `${latest.fiscal_year}: ${missingNames.join(', ')} — ${MISSING_EXPLANATION}`,
      );
    }
  } else {
    items.push('Verified multi-year financial statements are not loaded for this company yet.');
  }

  for (const w of report.missing_data_warnings ?? []) {
    const clean = humanizeFinancialText(w).trim();
    if (!clean || seen.has(clean.toLowerCase())) continue;
    seen.add(clean.toLowerCase());
    if (items.length < 4 && !stmts.length) {
      items.push(clean);
    }
  }

  if (items.length === 0) {
    items.push('All key financial items needed for the latest reviewed year were reported.');
  }

  const technicalDetails: string[] = [];
  const techSeen = new Set<string>();
  for (const w of report.missing_data_warnings ?? []) {
    const clean = humanizeFinancialText(w).trim();
    if (clean && !techSeen.has(clean.toLowerCase())) {
      techSeen.add(clean.toLowerCase());
      technicalDetails.push(clean);
    }
  }
  for (const lim of report.source_limitations ?? []) {
    const lower = lim.toLowerCase();
    if (
      lower.includes('ai plain-english explanation unavailable') ||
      lower.includes('429 quota_exhausted') ||
      lower.includes('503 service_unavailable')
    ) {
      continue;
    }
    const clean = formatFriendlyAiNotice(lim).trim();
    if (clean && !techSeen.has(clean.toLowerCase())) {
      techSeen.add(clean.toLowerCase());
      technicalDetails.push(clean);
    }
  }

  return { items, technicalDetails };
}
