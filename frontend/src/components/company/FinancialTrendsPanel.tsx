import React, { useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  BookOpen,
  ChevronDown,
  ChevronUp,
  HelpCircle,
  Info,
  Table2,
} from 'lucide-react';
import type { CompanyFinancialsResponse } from '../../types/company';
import {
  describeYearOverYearChange,
  formatMetricValue,
  formatStatementBasisLabel,
  formatUnitLabel,
  humanizeFinancialText,
} from './companyUtils';
import { Spinner } from '../ui/Spinner';

interface FinancialTrendsPanelProps {
  financials: CompanyFinancialsResponse | null;
  loading: boolean;
  error: string | null;
  statementType: 'consolidated' | 'standalone';
  onChangeStatementType: (statementType: 'consolidated' | 'standalone') => void;
}

interface RatioGuideItem {
  key: string;
  label: string;
  shortExplain: string;
  suffix?: string;
  decimals?: number;
  unitPrefix?: boolean;
  featured?: boolean;
}

const INDUSTRIAL_METRICS: RatioGuideItem[] = [
  {
    key: 'operating_margin_pct',
    label: 'Business Profit Margin',
    shortExplain: 'Profit earned per ₹100 of sales before interest and taxes.',
    suffix: '%',
    decimals: 1,
    featured: true,
  },
  {
    key: 'net_profit_margin_pct',
    label: 'Final Profit Margin',
    shortExplain: 'Final profit kept out of every ₹100 of sales after all costs.',
    suffix: '%',
    decimals: 1,
    featured: true,
  },
  {
    key: 'debt_to_equity',
    label: 'Debt vs. Own Capital',
    shortExplain: 'Borrowed money compared to shareholders’ equity. Lower means less debt.',
    suffix: 'x',
    decimals: 2,
    featured: true,
  },
  {
    key: 'cfo_to_pat_ratio',
    label: 'Cash Backing Profit',
    shortExplain: 'Shows whether reported profit actually arrived as real operating cash.',
    suffix: 'x',
    decimals: 2,
    featured: true,
  },
  {
    key: 'return_on_equity_pct',
    label: 'Return on Equity (ROE)',
    shortExplain: 'Profit earned for every ₹100 invested by shareholders.',
    suffix: '%',
    decimals: 1,
  },
  {
    key: 'interest_coverage',
    label: 'Interest Comfort',
    shortExplain: 'How many times operating profit can cover annual interest bills.',
    suffix: 'x',
    decimals: 1,
  },
  {
    key: 'current_ratio',
    label: 'Short-Term Cushion',
    shortExplain: 'Short-term assets divided by short-term bills due within a year.',
    suffix: 'x',
    decimals: 2,
  },
  {
    key: 'free_cash_flow',
    label: 'Free Cash Flow',
    shortExplain: 'Cash left over after paying for day-to-day operations and equipment.',
    decimals: 0,
    unitPrefix: true,
  },
];

const BANK_METRICS: RatioGuideItem[] = [
  {
    key: 'loan_to_deposit_ratio_pct',
    label: 'Loans vs. Deposits',
    shortExplain: 'Share of customer deposits lent out as loans.',
    suffix: '%',
    decimals: 1,
    featured: true,
  },
  {
    key: 'roa_pct',
    label: 'Return on Assets (ROA)',
    shortExplain: 'Profit earned per ₹100 of total bank assets.',
    suffix: '%',
    decimals: 2,
    featured: true,
  },
  {
    key: 'reported_gross_npa_pct',
    label: 'Problem Loans (Gross NPA)',
    shortExplain: 'Share of loans overdue before safety provisions. Lower is healthier.',
    suffix: '%',
    decimals: 2,
    featured: true,
  },
  {
    key: 'reported_car_pct',
    label: 'Bank Safety Capital (CAR)',
    shortExplain: 'Financial safety cushion required by RBI rules against loan risks.',
    suffix: '%',
    decimals: 1,
    featured: true,
  },
  {
    key: 'nii_to_assets_pct',
    label: 'Lending Spread / Assets',
    shortExplain: 'Core lending margin earned relative to total banking assets.',
    suffix: '%',
    decimals: 2,
  },
  {
    key: 'return_on_equity_pct',
    label: 'Return on Equity (ROE)',
    shortExplain: 'Net profit generated on shareholders’ capital and reserves.',
    suffix: '%',
    decimals: 1,
  },
  {
    key: 'reported_net_npa_pct',
    label: 'Unprovided Bad Loans (Net NPA)',
    shortExplain: 'Overdue loans remaining after deducting bank provisions.',
    suffix: '%',
    decimals: 2,
  },
];

const BASIS_OPTIONS: {
  value: 'consolidated' | 'standalone';
  label: string;
  tooltip: string;
}[] = [
  {
    value: 'consolidated',
    label: 'Group financial results',
    tooltip: 'Combined results of the main company and all subsidiaries.',
  },
  {
    value: 'standalone',
    label: 'Individual company results',
    tooltip: 'Results of the parent company on its own, without subsidiaries.',
  },
];

export function FinancialTrendsPanel({
  financials,
  loading,
  error,
  statementType,
  onChangeStatementType,
}: FinancialTrendsPanelProps) {
  const [showAllRatios, setShowAllRatios] = useState(false);
  const [showNumbersTable, setShowNumbersTable] = useState(false);
  const [showProvenance, setShowProvenance] = useState(false);

  const statements = financials?.statements ?? [];
  const needsReviewStatements = financials?.needs_review_statements ?? [];
  const yearlyRatios = financials?.trends.yearly_ratios ?? [];
  const latest = statements.length > 0 ? statements[statements.length - 1] : null;
  const previous = statements.length > 1 ? statements[statements.length - 2] : null;
  const latestRatio =
    yearlyRatios.length > 0 ? yearlyRatios[yearlyRatios.length - 1] : null;
  const isBank = Boolean(latestRatio?.is_banking_entity);

  const primaryUnitLabel = formatUnitLabel(statements[0]?.currency_unit ?? 'INR_CRORE');
  const basisLabel = formatStatementBasisLabel(statementType);

  const maxBarValue = statements.reduce((maxVal, st) => {
    const primaryMetric = isBank
      ? st.net_interest_income ?? st.total_deposits ?? 0
      : st.revenue ?? 0;
    const pat = st.net_profit ?? 0;
    return Math.max(maxVal, primaryMetric, pat);
  }, 1);

  const revenueInterpretation =
    latest && previous
      ? describeYearOverYearChange({
          metricLabel: isBank ? 'Net interest income' : 'Revenue',
          latestValue: isBank ? latest.net_interest_income : latest.revenue,
          previousValue: isBank ? previous.net_interest_income : previous.revenue,
          previousYear: previous.fiscal_year,
        })
      : null;

  const profitInterpretation =
    latest && previous
      ? describeYearOverYearChange({
          metricLabel: 'Net profit',
          latestValue: latest.net_profit,
          previousValue: previous.net_profit,
          previousYear: previous.fiscal_year,
        })
      : null;

  const depositsInterpretation =
    isBank && latest && previous
      ? describeYearOverYearChange({
          metricLabel: 'Customer deposits',
          latestValue: latest.total_deposits,
          previousValue: previous.total_deposits,
          previousYear: previous.fiscal_year,
        })
      : null;

  const activeMetricGuide = isBank ? BANK_METRICS : INDUSTRIAL_METRICS;
  const displayedMetricGuide = showAllRatios
    ? activeMetricGuide
    : activeMetricGuide.filter((m) => m.featured);

  return (
    <section
      id="financial-performance"
      aria-labelledby="financial-trends-heading"
      className="surface-panel p-6 sm:p-8 space-y-6 scroll-mt-[88px]"
    >
      {/* Header + Beginner-Friendly Basis Switcher */}
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-olive-light">
            Step 3 · Financial Performance
          </p>
          <h2
            id="financial-trends-heading"
            className="font-serif text-2xl sm:text-[1.65rem] font-normal text-sage-ink"
          >
            Financial Performance
          </h2>
          <p className="text-sm text-sage-support max-w-2xl">
            Verified numbers in <span className="text-sage-ink">{primaryUnitLabel}</span> (
            <span className="text-sage-ink">{basisLabel.toLowerCase()}</span>). Figures missing
            from filings appear as &ldquo;Not reported&rdquo;.
          </p>
        </div>

        <div className="space-y-1.5 self-start">
          <div
            className="inline-flex flex-wrap rounded-xl bg-obsidian border border-[#303629] p-1 gap-1"
            role="group"
            aria-label="Choose Group or Individual company financial results"
          >
            {BASIS_OPTIONS.map((opt) => {
              const active = statementType === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  title={opt.tooltip}
                  onClick={() => onChangeStatementType(opt.value)}
                  className={`px-3.5 py-2 rounded-lg text-xs font-medium transition-colors ${
                    active
                      ? 'bg-olive text-obsidian'
                      : 'text-sage-support hover:text-sage-ink'
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
          <p className="text-[11px] text-sage-dim flex items-center gap-1">
            <HelpCircle className="w-3 h-3 shrink-0" aria-hidden="true" />
            <span>
              {statementType === 'consolidated'
                ? 'Showing parent company + subsidiaries combined.'
                : 'Showing the main company on its own.'}
            </span>
          </p>
        </div>
      </div>

      {loading && (
        <div className="py-10 flex flex-col items-center justify-center gap-3 text-sage-support">
          <Spinner size="md" label="Loading verified financial performance" />
          <p className="text-xs">Loading verified numbers...</p>
        </div>
      )}

      {!loading && error && (
        <div
          role="alert"
          className="rounded-xl bg-warning-bg border border-warning-border px-4 py-3 text-xs sm:text-sm text-warning-text flex items-start gap-2.5"
        >
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {!loading && !error && needsReviewStatements.length > 0 && (
        <div
          role="status"
          className="rounded-xl bg-warning-bg border border-warning-border px-4 py-3 text-xs text-warning-text flex items-start gap-2.5"
        >
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            {needsReviewStatements.length} uploaded statement(s) are still being verified and are excluded from summary ratios.
          </span>
        </div>
      )}

      {!loading && !error && financials && statements.length === 0 && (
        <div className="rounded-xl bg-obsidian border border-[#242820] px-5 py-7 text-center space-y-2.5">
          <BarChart3 className="w-5 h-5 text-sage-dim mx-auto" aria-hidden="true" />
          <p className="text-sm sm:text-base text-sage-ink">
            No {basisLabel.toLowerCase()} have been added for {financials.company_name} yet.
          </p>
          <p className="text-xs sm:text-sm text-sage-support max-w-xl mx-auto">
            This company currently has profile details only, or figures for this reporting basis are
            not available. Switch between <span className="text-sage-ink">Group financial results</span> and{' '}
            <span className="text-sage-ink">Individual company results</span> above, or check Official Sources below.
          </p>
        </div>
      )}

      {!loading && !error && financials && latest && (
        <>
          {/* Headline Summary Cards with Plain-English Explanations */}
          {!isBank ? (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
              <div className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-2">
                <p className="text-xs text-sage-dim">
                  Latest Sales / Revenue ({latest.fiscal_year})
                </p>
                <p className="text-2xl font-serif text-sage-ink">
                  {formatMetricValue(latest.revenue, { prefix: '₹ ' })}{' '}
                  {latest.revenue !== null && (
                    <span className="text-xs font-sans text-sage-dim">
                      {primaryUnitLabel.replace('₹ ', '')}
                    </span>
                  )}
                </p>
                <p className="text-xs text-sage-support leading-relaxed">
                  {revenueInterpretation ?? 'Total money earned from core business operations.'}
                </p>
              </div>

              <div className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-2">
                <p className="text-xs text-sage-dim">
                  Latest Net Profit ({latest.fiscal_year})
                </p>
                <p className="text-2xl font-serif text-sage-ink">
                  {formatMetricValue(latest.net_profit, { prefix: '₹ ' })}{' '}
                  {latest.net_profit !== null && (
                    <span className="text-xs font-sans text-sage-dim">
                      {primaryUnitLabel.replace('₹ ', '')}
                    </span>
                  )}
                </p>
                <p className="text-xs text-sage-support leading-relaxed">
                  {profitInterpretation ?? 'Final profit left after all expenses and taxes.'}
                </p>
              </div>

              <div className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-2">
                <p className="text-xs text-sage-dim">
                  {financials.trends.revenue_cagr_pct !== null
                    ? `Annual Sales Growth (${financials.trends.years_covered[0]} → ${financials.trends.latest_fiscal_year})`
                    : `Profit Margin (${latest.fiscal_year})`}
                </p>
                <p className="text-2xl font-serif text-sage-ink">
                  {financials.trends.revenue_cagr_pct !== null
                    ? formatMetricValue(financials.trends.revenue_cagr_pct, {
                        suffix: '% / yr',
                        decimals: 1,
                      })
                    : formatMetricValue(latestRatio?.net_profit_margin_pct, {
                        suffix: '%',
                        decimals: 1,
                      })}
                </p>
                <p className="text-xs text-sage-support leading-relaxed">
                  {financials.trends.revenue_cagr_pct !== null
                    ? 'Average yearly growth in company sales over the recorded period.'
                    : 'Share of sales kept as final net profit.'}
                </p>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
              <div className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-2">
                <p className="text-xs text-sage-dim">
                  Core Lending Income ({latest.fiscal_year})
                </p>
                <p className="text-2xl font-serif text-sage-ink">
                  {formatMetricValue(latest.net_interest_income, { prefix: '₹ ' })}{' '}
                  {latest.net_interest_income !== null && (
                    <span className="text-xs font-sans text-sage-dim">
                      {primaryUnitLabel.replace('₹ ', '')}
                    </span>
                  )}
                </p>
                <p className="text-xs text-sage-support leading-relaxed">
                  {revenueInterpretation ?? 'Net interest income earned from lending after paying deposit interest.'}
                </p>
              </div>

              <div className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-2">
                <p className="text-xs text-sage-dim">
                  Latest Net Profit ({latest.fiscal_year})
                </p>
                <p className="text-2xl font-serif text-sage-ink">
                  {formatMetricValue(latest.net_profit, { prefix: '₹ ' })}{' '}
                  {latest.net_profit !== null && (
                    <span className="text-xs font-sans text-sage-dim">
                      {primaryUnitLabel.replace('₹ ', '')}
                    </span>
                  )}
                </p>
                <p className="text-xs text-sage-support leading-relaxed">
                  {profitInterpretation ?? 'Final bank profit after loan provisions and taxes.'}
                </p>
              </div>

              <div className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-2">
                <p className="text-xs text-sage-dim">
                  Customer Deposits ({latest.fiscal_year})
                </p>
                <p className="text-2xl font-serif text-sage-ink">
                  {formatMetricValue(latest.total_deposits, { prefix: '₹ ' })}{' '}
                  {latest.total_deposits !== null && (
                    <span className="text-xs font-sans text-sage-dim">
                      {primaryUnitLabel.replace('₹ ', '')}
                    </span>
                  )}
                </p>
                <p className="text-xs text-sage-support leading-relaxed">
                  {depositsInterpretation ?? 'Total savings and deposits held with the bank.'}
                </p>
              </div>
            </div>
          )}

          {/* Simple Year-by-Year Bar Chart */}
          <div className="rounded-xl bg-obsidian border border-[#242820] p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm sm:text-base font-medium text-sage-ink flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-olive-light" aria-hidden="true" />
                  {isBank
                    ? `${statements.some((s) => s.net_interest_income !== null) ? 'Lending Income' : 'Deposits'} vs. Net Profit (${primaryUnitLabel})`
                    : `Sales vs. Net Profit (${primaryUnitLabel})`}
                </h3>
                <p className="text-xs text-sage-dim mt-0.5">
                  Visual comparison across available {basisLabel.toLowerCase()}.
                </p>
              </div>
              <div className="flex items-center gap-4 text-xs">
                <span className="inline-flex items-center gap-1.5 text-sage-body">
                  <span className="w-2.5 h-2.5 rounded-sm bg-olive inline-block" />
                  {isBank
                    ? statements.some((s) => s.net_interest_income !== null)
                      ? 'Lending Income'
                      : 'Deposits'
                    : 'Sales'}
                </span>
                <span className="inline-flex items-center gap-1.5 text-sage-body">
                  <span className="w-2.5 h-2.5 rounded-sm bg-[#5B6841] border border-olive-light inline-block" />
                  Net Profit
                </span>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4 pt-2 items-end">
              {statements.map((st) => {
                const primaryVal: number | null = isBank
                  ? st.net_interest_income ?? st.total_deposits ?? null
                  : st.revenue ?? null;
                const primaryPct =
                  primaryVal !== null && primaryVal > 0
                    ? Math.max(4, Math.round((primaryVal / maxBarValue) * 100))
                    : 0;
                const patPct =
                  st.net_profit !== null && st.net_profit > 0
                    ? Math.max(4, Math.round((st.net_profit / maxBarValue) * 100))
                    : 0;

                return (
                  <div key={st.fiscal_year} className="space-y-2">
                    <div className="h-36 flex items-end justify-center gap-2 px-2 border-b border-[#242820]">
                      <div className="flex flex-col items-center justify-end h-full w-7">
                        <div
                          className="w-full rounded-t bg-olive transition-all duration-300"
                          style={{ height: `${primaryPct}%` }}
                          title={`${isBank ? 'Income / Deposits' : 'Sales'} ${st.fiscal_year}: ${formatMetricValue(primaryVal)}`}
                        />
                      </div>
                      <div className="flex flex-col items-center justify-end h-full w-7">
                        <div
                          className="w-full rounded-t bg-[#5B6841] border border-olive-light/50 transition-all duration-300"
                          style={{ height: `${patPct}%` }}
                          title={`Net Profit ${st.fiscal_year}: ${formatMetricValue(st.net_profit)}`}
                        />
                      </div>
                    </div>
                    <div className="text-center space-y-0.5">
                      <p className="text-xs font-mono font-medium text-sage-ink">
                        {st.fiscal_year}
                      </p>
                      <p className="text-[11px] text-sage-support">
                        {isBank ? (st.net_interest_income !== null ? 'NII' : 'Dep') : 'Sales'}:{' '}
                        {formatMetricValue(primaryVal)}
                      </p>
                      <p className="text-[11px] text-sage-dim">
                        Profit: {formatMetricValue(st.net_profit)}
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Plain-English Health Indicators (Essential 4 first, full list expandable) */}
          {latestRatio && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm sm:text-base font-medium text-sage-ink">
                    Key Health Metrics ({latestRatio.fiscal_year})
                  </h3>
                  <p className="text-xs text-sage-dim mt-0.5">
                    Calculated directly from verified filing figures — with a plain-English note on what each means.
                  </p>
                </div>

                {activeMetricGuide.length > displayedMetricGuide.length || showAllRatios ? (
                  <button
                    type="button"
                    onClick={() => setShowAllRatios((prev) => !prev)}
                    className="inline-flex items-center gap-1.5 text-xs text-olive-light hover:underline"
                  >
                    <span>
                      {showAllRatios ? 'Show fewer metrics' : `Show all ${activeMetricGuide.length} metrics`}
                    </span>
                    {showAllRatios ? (
                      <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
                    ) : (
                      <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                    )}
                  </button>
                ) : null}
              </div>

              {isBank && (
                <p className="text-xs text-sage-dim">
                  Note: Because customer deposits are normal bank funding rather than corporate borrowing, regular manufacturing ratios like Debt-to-Equity are replaced with banking health checks.
                </p>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {displayedMetricGuide.map((item) => {
                  const rawVal = (latestRatio as unknown as Record<string, number | null | undefined>)[
                    item.key
                  ] ?? null;
                  const display = formatMetricValue(rawVal, {
                    suffix: item.suffix,
                    decimals: item.decimals,
                    prefix: item.unitPrefix ? '₹ ' : undefined,
                  });
                  return (
                    <div
                      key={item.key}
                      className="rounded-xl bg-obsidian border border-[#242820] p-4 flex flex-col justify-between gap-2"
                    >
                      <div>
                        <p className="text-xs font-medium text-sage-support">{item.label}</p>
                        <p
                          className={`text-xl font-serif mt-1 ${
                            rawVal === null ? 'text-sage-muted italic text-sm' : 'text-sage-ink'
                          }`}
                        >
                          {display}
                        </p>
                      </div>
                      <p className="text-xs text-sage-dim leading-relaxed">
                        {item.shortExplain}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Progressive Disclosure Controls: Full Numbers Table + Source Notes */}
          <div className="space-y-3 pt-1">
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => setShowNumbersTable((prev) => !prev)}
                className="btn-olive-secondary px-4 py-2 text-xs"
              >
                <Table2 className="w-3.5 h-3.5" aria-hidden="true" />
                <span>
                  {showNumbersTable ? 'Hide year-by-year numbers table' : 'View year-by-year numbers table'}
                </span>
                {showNumbersTable ? (
                  <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
                ) : (
                  <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                )}
              </button>

              {(financials.missing_data_warnings.length > 0 ||
                financials.source_limitations.length > 0 ||
                financials.trends.data_provenance_notes.length > 0) && (
                <button
                  type="button"
                  onClick={() => setShowProvenance((prev) => !prev)}
                  className="btn-olive-secondary px-4 py-2 text-xs"
                >
                  <Info className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>
                    {showProvenance
                      ? 'Hide data sources & missing-figure notes'
                      : `Data sources & missing-figure notes (${
                          financials.missing_data_warnings.length +
                          financials.source_limitations.length
                        })`}
                  </span>
                </button>
              )}
            </div>

            {showNumbersTable && (
              <div className="space-y-4 pt-2">
                {isBank ? (
                  <div className="overflow-x-auto rounded-xl border border-[#242820] bg-obsidian">
                    <table className="w-full text-left border-collapse text-xs">
                      <thead>
                        <tr className="border-b border-[#242820] text-[11px] font-mono uppercase tracking-wider text-sage-dim">
                          <th className="py-3 px-4">Year</th>
                          <th className="py-3 px-3 text-right">Net Interest Inc.</th>
                          <th className="py-3 px-3 text-right">Net Profit</th>
                          <th className="py-3 px-3 text-right">Deposits</th>
                          <th className="py-3 px-3 text-right">Loans / Advances</th>
                          <th className="py-3 px-3 text-right">Total Assets</th>
                          <th className="py-3 px-3 text-right">Total Equity</th>
                          <th className="py-3 px-3 text-right">Gross NPA</th>
                          <th className="py-3 px-3 text-right">Basel III CAR</th>
                          <th className="py-3 px-4">Source</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#1C2018]">
                        {statements.map((st) => (
                          <tr key={`${st.fiscal_year}-${st.statement_type}`} className="hover:bg-[#11140E]">
                            <td className="py-3 px-4 font-mono text-sage-ink whitespace-nowrap">
                              <div>{st.fiscal_year}</div>
                              <div className="text-[10px] text-sage-dim">{st.reporting_period}</div>
                            </td>
                            <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                              {formatMetricValue(st.net_interest_income)}
                            </td>
                            <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                              {formatMetricValue(st.net_profit)}
                            </td>
                            <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                              {formatMetricValue(st.total_deposits)}
                            </td>
                            <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                              {formatMetricValue(st.total_advances)}
                            </td>
                            <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                              {formatMetricValue(st.total_assets)}
                            </td>
                            <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                              {formatMetricValue(st.total_equity, { decimals: 2 })}
                            </td>
                            <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                              {formatMetricValue(st.gross_npa_pct, { suffix: '%', decimals: 2 })}
                            </td>
                            <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                              {formatMetricValue(st.capital_adequacy_ratio_pct, { suffix: '%', decimals: 1 })}
                            </td>
                            <td className="py-3 px-4 text-[11px] text-sage-support min-w-[200px]">
                              <div className="text-sage-body">{st.source_name}</div>
                              <div className="text-[10px] font-mono text-sage-dim">
                                {st.document_reference}
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="space-y-4">
                    <div className="overflow-x-auto rounded-xl border border-[#242820] bg-obsidian">
                      <table className="w-full text-left border-collapse text-xs">
                        <thead>
                          <tr className="border-b border-[#242820] text-[11px] font-mono uppercase tracking-wider text-sage-dim">
                            <th className="py-3 px-4">Year</th>
                            <th className="py-3 px-3 text-right">Sales</th>
                            <th className="py-3 px-3 text-right">Operating Profit</th>
                            <th className="py-3 px-3 text-right">Net Profit</th>
                            <th className="py-3 px-3 text-right">Total Assets</th>
                            <th className="py-3 px-3 text-right">Total Equity</th>
                            <th className="py-3 px-3 text-right">Total Debt</th>
                            <th className="py-3 px-3 text-right">Operating Cash Flow</th>
                            <th className="py-3 px-3 text-right">CapEx</th>
                            <th className="py-3 px-4">Source</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#1C2018]">
                          {statements.map((st) => (
                            <tr key={`${st.fiscal_year}-${st.statement_type}`} className="hover:bg-[#11140E]">
                              <td className="py-3 px-4 font-mono text-sage-ink whitespace-nowrap">
                                <div>{st.fiscal_year}</div>
                                <div className="text-[10px] text-sage-dim">{st.reporting_period}</div>
                              </td>
                              <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                                {formatMetricValue(st.revenue)}
                              </td>
                              <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                                {formatMetricValue(st.operating_profit)}
                              </td>
                              <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                                {formatMetricValue(st.net_profit)}
                              </td>
                              <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                                {formatMetricValue(st.total_assets)}
                              </td>
                              <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                                {formatMetricValue(st.total_equity)}
                              </td>
                              <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                                {formatMetricValue(st.total_debt)}
                              </td>
                              <td className="py-3 px-3 text-right font-mono text-sage-body whitespace-nowrap">
                                {formatMetricValue(st.operating_cash_flow)}
                              </td>
                              <td className="py-3 px-3 text-right font-mono text-sage-dim whitespace-nowrap">
                                {formatMetricValue(st.capex)}
                              </td>
                              <td className="py-3 px-4 text-[11px] text-sage-support min-w-[210px]">
                                <div className="text-sage-body">{st.source_name}</div>
                                <div className="text-[10px] font-mono text-sage-dim">
                                  {st.document_reference}
                                  {st.source_page ? ` · p.${st.source_page}` : ''}
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    {yearlyRatios.length > 0 && (
                      <div className="overflow-x-auto rounded-xl border border-[#242820] bg-obsidian">
                        <table className="w-full text-left border-collapse text-xs">
                          <thead>
                            <tr className="border-b border-[#242820] text-[10px] font-mono uppercase tracking-wider text-sage-dim">
                              <th className="py-2.5 px-4">Year</th>
                              <th className="py-2.5 px-3 text-right">Sales Growth</th>
                              <th className="py-2.5 px-3 text-right">Profit Growth</th>
                              <th className="py-2.5 px-3 text-right">Business Margin</th>
                              <th className="py-2.5 px-3 text-right">Final Margin</th>
                              <th className="py-2.5 px-3 text-right">ROE</th>
                              <th className="py-2.5 px-3 text-right">Debt / Equity</th>
                              <th className="py-2.5 px-3 text-right">Short-Term Cushion</th>
                              <th className="py-2.5 px-3 text-right">Cash / Profit</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#1C2018]">
                            {yearlyRatios.map((r) => (
                              <tr key={r.fiscal_year} className="hover:bg-[#11140E]">
                                <td className="py-2.5 px-4 font-mono text-sage-ink">{r.fiscal_year}</td>
                                <td className="py-2.5 px-3 text-right font-mono text-sage-body">
                                  {formatMetricValue(r.revenue_yoy_growth_pct, { suffix: '%', decimals: 1 })}
                                </td>
                                <td className="py-2.5 px-3 text-right font-mono text-sage-body">
                                  {formatMetricValue(r.net_profit_yoy_growth_pct, { suffix: '%', decimals: 1 })}
                                </td>
                                <td className="py-2.5 px-3 text-right font-mono text-sage-body">
                                  {formatMetricValue(r.operating_margin_pct, { suffix: '%', decimals: 1 })}
                                </td>
                                <td className="py-2.5 px-3 text-right font-mono text-sage-body">
                                  {formatMetricValue(r.net_profit_margin_pct, { suffix: '%', decimals: 1 })}
                                </td>
                                <td className="py-2.5 px-3 text-right font-mono text-sage-body">
                                  {formatMetricValue(r.return_on_equity_pct, { suffix: '%', decimals: 1 })}
                                </td>
                                <td className="py-2.5 px-3 text-right font-mono text-sage-body">
                                  {formatMetricValue(r.debt_to_equity, { suffix: 'x', decimals: 2 })}
                                </td>
                                <td className="py-2.5 px-3 text-right font-mono text-sage-body">
                                  {formatMetricValue(r.current_ratio, { suffix: 'x', decimals: 2 })}
                                </td>
                                <td className="py-2.5 px-3 text-right font-mono text-sage-body">
                                  {formatMetricValue(r.cfo_to_pat_ratio, { suffix: 'x', decimals: 2 })}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {showProvenance && (
              <div className="rounded-xl bg-obsidian border border-[#242820] p-4 space-y-3 text-xs">
                {financials.missing_data_warnings.length > 0 && (
                  <div>
                    <p className="font-medium text-warning-text mb-1">Missing Figures Noted</p>
                    <ul className="list-disc pl-5 space-y-1 text-sage-support">
                      {financials.missing_data_warnings.map((w, i) => (
                        <li key={i}>{humanizeFinancialText(w)}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {financials.source_limitations.length > 0 && (
                  <div>
                    <p className="font-medium text-sage-dim mb-1">Reporting Scope Notes</p>
                    <ul className="list-disc pl-5 space-y-1 text-sage-support">
                      {financials.source_limitations.map((lim, i) => (
                        <li key={i}>{humanizeFinancialText(lim)}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {financials.trends.data_provenance_notes.length > 0 && (
                  <div>
                    <p className="font-medium text-olive-light mb-1 flex items-center gap-1.5">
                      <BookOpen className="w-3.5 h-3.5" aria-hidden="true" />
                      Where These Numbers Came From
                    </p>
                    <ul className="list-disc pl-5 space-y-1 text-sage-dim">
                      {financials.trends.data_provenance_notes.map((n, i) => (
                        <li key={i}>{n}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        </>
      )}
    </section>
  );
}
