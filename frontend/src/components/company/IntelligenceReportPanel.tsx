import React, { useState } from 'react';
import {
  AlertCircle,
  Building2,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileSpreadsheet,
  FileText,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react';
import { analyzeCompany } from '../../api/companyClient';
import type { CompanyIntelligenceReport } from '../../types/company';
import {
  buildCompanyAnalyzePayload,
  formatStatementBasisLabel,
  validateAnalyzeYearRange,
} from './companyUtils';
import {
  buildFinancialPositionData,
  buildMissingInfoItems,
  buildProfitabilityPerformanceData,
  buildSalesAndEarningsData,
  buildStructuredRiskItems,
} from './companySummaryUtils';
import { CompanyAiNotice } from './CompanyAiNotice';
import { CompanyMetricCard } from './CompanyMetricCard';
import { CompanyProse } from './CompanyProse';
import { CompanySourceCard } from './CompanySourceCard';
import { Spinner } from '../ui/Spinner';

interface IntelligenceReportPanelProps {
  symbol: string;
  companyName: string;
  statementType: 'consolidated' | 'standalone';
  hasSummaryData?: boolean;
  initialReport?: CompanyIntelligenceReport | null;
}

function AiNoteBox({
  label,
  text,
  citations,
  onCitationClick,
  highlightedChunkId,
}: {
  label: string;
  text: string;
  citations: CompanyIntelligenceReport['citations'];
  onCitationClick?: (chunkId: string) => void;
  highlightedChunkId?: string | null;
}) {
  return (
    <div className="rounded-lg bg-[#141710] border border-[#2D3325] px-4 py-3 space-y-1.5">
      <p className="text-xs font-medium text-olive-light flex items-center gap-1.5">
        <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
        {label}
      </p>
      <div className="text-xs sm:text-sm text-sage-support">
        <CompanyProse
          text={text}
          citations={citations}
          onCitationClick={onCitationClick}
          highlightedChunkId={highlightedChunkId}
          compact
        />
      </div>
    </div>
  );
}

export function IntelligenceReportPanel({
  symbol,
  companyName,
  statementType,
  hasSummaryData = true,
  initialReport = null,
}: IntelligenceReportPanelProps) {
  const [startYear, setStartYear] = useState('');
  const [endYear, setEndYear] = useState('');
  const [focusQuestion, setFocusQuestion] = useState('');
  const [includeAiSummary, setIncludeAiSummary] = useState(true);
  const [showOptions, setShowOptions] = useState(false);
  const [showDetailedFinancials, setShowDetailedFinancials] = useState(false);
  const [showMissingDetails, setShowMissingDetails] = useState(false);
  const [expandedEvidenceIds, setExpandedEvidenceIds] = useState<Record<string, boolean>>({});
  const [highlightedChunkId, setHighlightedChunkId] = useState<string | null>(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<CompanyIntelligenceReport | null>(initialReport);

  const toggleEvidenceSource = (chunkId: string) => {
    setExpandedEvidenceIds((prev) => ({ ...prev, [chunkId]: !prev[chunkId] }));
  };

  const focusEvidenceCitation = (chunkId: string) => {
    setExpandedEvidenceIds((prev) => ({ ...prev, [chunkId]: true }));
    setHighlightedChunkId(chunkId);
    const el = document.getElementById(`report-source-${chunkId}`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  };

  const runAnalysis = async () => {
    const validated = validateAnalyzeYearRange(startYear, endYear);
    if (validated.error) {
      setError(validated.error);
      return;
    }

    setLoading(true);
    setError(null);
    setHighlightedChunkId(null);
    try {
      const payload = buildCompanyAnalyzePayload({
        statementType,
        startYear: validated.start_year,
        endYear: validated.end_year,
        focusQuestion,
        includeAiSummary,
      });
      const result = await analyzeCompany(symbol, payload);
      setReport(result);
      setExpandedEvidenceIds({});
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not prepare the Company Summary right now.',
      );
    } finally {
      setLoading(false);
    }
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    await runAnalysis();
  };

  // Build unique official report references combining verified citations, retrieved passages, and statement sources
  const uniqueSourceDocs = report
    ? (() => {
        if (report.citations.length > 0) {
          return report.citations.map((c) => ({
            key: c.chunk_id,
            label:
              c.is_valid && c.title
                ? `${c.title} (${c.fiscal_year}, pp. ${c.page_start}${
                    c.page_end !== c.page_start ? `–${c.page_end}` : ''
                  })`
                : `Unverified citation (${c.chunk_id})`,
          }));
        }
        if (report.retrieved_evidence.length > 0) {
          return report.retrieved_evidence.map((ev) => ({
            key: ev.chunk_id,
            label: `${ev.title} (${ev.fiscal_year}, pp. ${ev.page_start}${
              ev.page_end !== ev.page_start ? `–${ev.page_end}` : ''
            })`,
          }));
        }
        const seen = new Set<string>();
        const fromStatements: { key: string; label: string }[] = [];
        for (const st of report.verified_financial_facts) {
          const k = `${st.fiscal_year}-${st.document_reference}`;
          if (!seen.has(k)) {
            seen.add(k);
            fromStatements.push({
              key: k,
              label: `${st.source_name} — ${st.document_reference} (${st.fiscal_year}${
                st.source_page ? `, p. ${st.source_page}` : ''
              })`,
            });
          }
        }
        return fromStatements;
      })()
    : [];

  return (
    <section
      id="company-summary"
      aria-labelledby="company-report-heading"
      className="surface-panel p-4 sm:p-8 space-y-6 scroll-mt-[88px] min-w-0"
    >
      <div className="space-y-1.5">
        <h2
          id="company-report-heading"
          className="font-serif text-2xl sm:text-[1.65rem] font-normal text-sage-ink"
        >
          Company Summary
        </h2>
        <p className="text-sm text-sage-support max-w-2xl">
          A plain-English summary of {companyName}&rsquo;s business, financial health, risks, and
          sources based on {formatStatementBasisLabel(statementType).toLowerCase()}.
        </p>
      </div>

      {/* Generate CTA + Optional Customization */}
      <form
        onSubmit={handleGenerate}
        className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-4"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-0.5">
            <p className="text-sm font-medium text-sage-ink">
              {hasSummaryData
                ? `Generate a Company Summary for ${companyName}`
                : `No financial data or annual reports added for ${companyName} yet`}
            </p>
            <p className="text-xs text-sage-dim">
              {hasSummaryData
                ? 'Brings together reported financial figures, calculated ratios, and uploaded annual reports.'
                : 'Upload an official PDF under Official Sources below, or pick another company above to view a summary.'}
            </p>
          </div>

          <button
            type="submit"
            disabled={loading || !hasSummaryData}
            className="btn-olive-primary px-6 py-2.5 text-xs sm:text-sm shrink-0"
          >
            {loading ? (
              <>
                <Spinner size="sm" />
                <span>Preparing Summary...</span>
              </>
            ) : (
              <>
                <FileSpreadsheet className="w-4 h-4" aria-hidden="true" />
                <span>{report ? 'Refresh Company Summary' : 'Generate Company Summary'}</span>
              </>
            )}
          </button>
        </div>

        <div className="pt-1 border-t border-[#20241C]">
          <button
            type="button"
            onClick={() => setShowOptions((prev) => !prev)}
            className="inline-flex items-center gap-1.5 text-xs text-sage-dim hover:text-olive-light transition-colors"
          >
            <SlidersHorizontal className="w-3.5 h-3.5" aria-hidden="true" />
            <span>
              {showOptions ? 'Hide custom summary options' : 'Customize years or focus topic (optional)'}
            </span>
          </button>

          {showOptions && (
            <div className="mt-3 space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <label className="block space-y-1">
                  <span className="text-xs text-sage-dim">From Year</span>
                  <input
                    type="text"
                    value={startYear}
                    onChange={(e) => setStartYear(e.target.value)}
                    placeholder="e.g. FY2021"
                    className="w-full bg-charcoal border border-[#303629] focus:border-olive rounded-lg px-3 py-2 text-xs text-sage-ink placeholder:text-sage-muted focus:outline-none font-mono"
                  />
                </label>

                <label className="block space-y-1">
                  <span className="text-xs text-sage-dim">To Year</span>
                  <input
                    type="text"
                    value={endYear}
                    onChange={(e) => setEndYear(e.target.value)}
                    placeholder="e.g. FY2025"
                    className="w-full bg-charcoal border border-[#303629] focus:border-olive rounded-lg px-3 py-2 text-xs text-sage-ink placeholder:text-sage-muted focus:outline-none font-mono"
                  />
                </label>

                <label className="block space-y-1">
                  <span className="text-xs text-sage-dim">Focus Area</span>
                  <input
                    type="text"
                    value={focusQuestion}
                    onChange={(e) => setFocusQuestion(e.target.value)}
                    placeholder="e.g. debt, growth outlook"
                    className="w-full bg-charcoal border border-[#303629] focus:border-olive rounded-lg px-3 py-2 text-xs text-sage-ink placeholder:text-sage-muted focus:outline-none"
                  />
                </label>
              </div>

              <label className="inline-flex items-center gap-2 text-xs text-sage-support cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={includeAiSummary}
                  onChange={(e) => setIncludeAiSummary(e.target.checked)}
                  className="rounded border-[#303629] bg-charcoal text-olive focus:ring-olive"
                />
                <span>
                  Include AI plain-English explanation (reported numbers still load if AI is busy)
                </span>
              </label>
            </div>
          )}
        </div>
      </form>

      {error && (
        <div
          role="alert"
          className="rounded-xl bg-warning-bg border border-warning-border px-4 py-3 text-xs sm:text-sm text-warning-text flex items-start gap-2.5"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {report && (
        <div className="space-y-4 pt-2 border-t border-[#262B21] min-w-0">
          {/* Header Meta Line */}
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-sage-dim">
            <span className="inline-flex items-center gap-1.5 text-olive-light font-medium">
              <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
              Years reviewed:{' '}
              {report.fiscal_years_analyzed.length > 0
                ? report.fiscal_years_analyzed.join(', ')
                : 'Profile & documents only'}
            </span>
            <span>
              {uniqueSourceDocs.length} official source(s) ·{' '}
              {report.ai_available
                ? 'Includes AI plain-English explanation'
                : 'No AI summary generated · Verified figures & official pages below'}
            </span>
          </div>

          {report.error && (
            <CompanyAiNotice
              error={report.error}
              onRetry={() => void runAnalysis()}
              retrying={loading}
              retryLabel="Retry Summary"
            />
          )}

          {/* Optional AI Plain-English Overview Banner (Only rendered when Gemini actually succeeded) */}
          {report.ai_available && report.ai_generated_summary && (
            <div className="rounded-xl bg-[#141710] border border-olive/35 p-5 sm:p-6 space-y-3">
              <span className="inline-flex items-center gap-1.5 text-xs font-medium text-olive-light">
                <Sparkles className="w-4 h-4" aria-hidden="true" />
                Plain-English Overview (AI observation based on the verified figures below)
              </span>
              <CompanyProse
                text={report.ai_generated_summary}
                citations={report.citations}
                onCitationClick={focusEvidenceCitation}
                highlightedChunkId={highlightedChunkId}
              />
            </div>
          )}

          {/* 1. What the company does */}
          <article className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-2.5 min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-serif text-lg text-sage-ink flex items-center gap-2">
                <Building2 className="w-4 h-4 text-olive-light" aria-hidden="true" />
                What the company does
              </h3>
              <span className="text-[11px] text-sage-dim">Company overview</span>
            </div>
            <p className="text-sm text-sage-body leading-relaxed">{report.profile.overview}</p>
            <p className="text-xs text-sage-dim">
              Sector: {report.profile.sector}
              {report.profile.industry ? ` · ${report.profile.industry}` : ''}
              {report.profile.headquarters ? ` · Headquarters: ${report.profile.headquarters}` : ''}
            </p>
          </article>

          {/* 2. Sales and earnings */}
          {(() => {
            const sales = buildSalesAndEarningsData(report);
            return (
              <article className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-4 min-w-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-serif text-lg text-sage-ink">Sales and earnings</h3>
                  <span className="text-[11px] text-sage-dim">Reported in official filings</span>
                </div>

                {sales.emptyMessage ? (
                  <p className="text-sm text-sage-dim leading-relaxed">{sales.emptyMessage}</p>
                ) : (
                  <>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                      {sales.cards.map((card) => (
                        <CompanyMetricCard
                          key={card.key}
                          label={card.label}
                          value={card.value}
                          fiscalYear={card.fiscalYear}
                          unitLabel={card.unitLabel}
                          explanation={card.explanation}
                          isMissing={card.isMissing}
                        />
                      ))}
                    </div>

                    {sales.comparisons.length > 0 && (
                      <div className="rounded-lg bg-[#0D0F0B] border border-[#20241C] px-4 py-3 space-y-1.5">
                        <p className="text-xs font-medium text-olive-light">
                          Year-on-year comparison
                        </p>
                        <ul className="space-y-1 text-xs sm:text-sm text-sage-support">
                          {sales.comparisons.map((line, i) => (
                            <li key={i} className="leading-relaxed">
                              • {line}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </>
                )}

                {report.ai_available && report.growth_analysis.ai_explanation && (
                  <AiNoteBox
                    label="AI observation"
                    text={report.growth_analysis.ai_explanation}
                    citations={report.citations}
                    onCitationClick={focusEvidenceCitation}
                    highlightedChunkId={highlightedChunkId}
                  />
                )}
              </article>
            );
          })()}

          {/* 3. Profitability and performance */}
          {(() => {
            const prof = buildProfitabilityPerformanceData(report);
            return (
              <article className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-4 min-w-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-serif text-lg text-sage-ink">
                    Profitability and performance
                  </h3>
                  <span className="text-[11px] text-sage-dim">Calculated from reported figures</span>
                </div>

                {prof.cards.length === 0 ? (
                  <p className="text-sm text-sage-dim leading-relaxed">
                    Profitability ratios and cash-flow figures are not available yet because no
                    verified financial statements are loaded.
                  </p>
                ) : (
                  <>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                      {prof.cards.map((card) => (
                        <CompanyMetricCard
                          key={card.key}
                          label={card.label}
                          value={card.value}
                          fiscalYear={card.fiscalYear}
                          unitLabel={card.unitLabel}
                          explanation={card.explanation}
                          isMissing={card.isMissing}
                        />
                      ))}
                    </div>

                    {prof.takeaway && (
                      <div className="rounded-lg bg-[#141710] border border-[#2D3325] px-4 py-3">
                        <p className="text-xs font-medium text-olive-light mb-1">Key takeaway</p>
                        <p className="text-xs sm:text-sm text-sage-body leading-relaxed">
                          {prof.takeaway}
                        </p>
                      </div>
                    )}
                  </>
                )}

                {report.ai_available && report.profitability_analysis.ai_explanation && (
                  <AiNoteBox
                    label="AI observation"
                    text={report.profitability_analysis.ai_explanation}
                    citations={report.citations}
                    onCitationClick={focusEvidenceCitation}
                    highlightedChunkId={highlightedChunkId}
                  />
                )}
              </article>
            );
          })()}

          {/* 4. Debt and financial position */}
          {(() => {
            const pos = buildFinancialPositionData(report);
            return (
              <article className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-4 min-w-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-serif text-lg text-sage-ink">
                    {pos.isBank ? 'Banking strength & loan quality' : 'Debt and financial position'}
                  </h3>
                  <span className="text-[11px] text-sage-dim">
                    {pos.isBank ? 'Banking indicators' : 'Calculated from reported figures'}
                  </span>
                </div>

                {pos.cards.length === 0 ? (
                  <p className="text-sm text-sage-dim leading-relaxed">
                    Debt and balance-sheet figures are not available yet because no verified
                    financial statements are loaded.
                  </p>
                ) : (
                  <>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      {pos.cards.map((card) => (
                        <CompanyMetricCard
                          key={card.key}
                          label={card.label}
                          value={card.value}
                          fiscalYear={card.fiscalYear}
                          unitLabel={card.unitLabel}
                          explanation={card.explanation}
                          isMissing={card.isMissing}
                        />
                      ))}
                    </div>

                    {pos.detailedNotes.length > 0 && (
                      <div className="pt-1">
                        <button
                          type="button"
                          onClick={() => setShowDetailedFinancials((prev) => !prev)}
                          aria-expanded={showDetailedFinancials}
                          className="inline-flex items-center gap-1.5 text-xs text-olive-light hover:underline"
                        >
                          <span>
                            {showDetailedFinancials
                              ? 'Hide detailed financial information'
                              : 'View detailed financial information'}
                          </span>
                          {showDetailedFinancials ? (
                            <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
                          ) : (
                            <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                          )}
                        </button>

                        {showDetailedFinancials && (
                          <ul className="mt-3 space-y-1.5 text-xs text-sage-dim border-t border-[#242820] pt-3">
                            {pos.detailedNotes.map((note, idx) => (
                              <li key={idx} className="leading-relaxed">
                                • {note}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    )}
                  </>
                )}

                {report.ai_available && report.liquidity_and_leverage_analysis.ai_explanation && (
                  <AiNoteBox
                    label="AI observation"
                    text={report.liquidity_and_leverage_analysis.ai_explanation}
                    citations={report.citations}
                    onCitationClick={focusEvidenceCitation}
                    highlightedChunkId={highlightedChunkId}
                  />
                )}
              </article>
            );
          })()}

          {/* 5. Important risks */}
          {(() => {
            const risks = buildStructuredRiskItems(report.retrieved_evidence);
            return (
              <article className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-4 min-w-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-serif text-lg text-sage-ink">Important risks</h3>
                  <span className="text-[11px] text-sage-dim">From uploaded annual reports</span>
                </div>

                {risks.length === 0 ? (
                  <p className="text-sm text-sage-dim leading-relaxed">
                    No annual report PDF passages have been indexed for {companyName} yet.
                  </p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {risks.map((risk) => (
                      <div
                        key={risk.chunkId}
                        className="rounded-xl bg-[#0D0F0B] border border-[#242820] p-4 flex flex-col justify-between gap-3 min-w-0"
                      >
                        <div className="space-y-1.5 min-w-0">
                          <h4 className="font-serif text-sm sm:text-base font-medium text-sage-ink leading-snug break-words">
                            {risk.heading}
                          </h4>
                          <p className="text-xs text-sage-support leading-relaxed break-words">
                            {risk.explanation}
                          </p>
                        </div>

                        <button
                          type="button"
                          onClick={() => focusEvidenceCitation(risk.chunkId)}
                          className="text-left text-[11px] text-olive-light hover:underline break-words"
                        >
                          Source: {risk.reportTitle} · {risk.fiscalYear}, {risk.pageLabel}
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                {report.ai_available && report.risk_and_commentary_analysis.ai_explanation && (
                  <AiNoteBox
                    label="AI risk observation"
                    text={report.risk_and_commentary_analysis.ai_explanation}
                    citations={report.citations}
                    onCitationClick={focusEvidenceCitation}
                    highlightedChunkId={highlightedChunkId}
                  />
                )}
              </article>
            );
          })()}

          {/* 6. What information is missing */}
          {(() => {
            const missing = buildMissingInfoItems(report);
            return (
              <article className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-3 min-w-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-serif text-lg text-sage-ink flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 text-warning-text" aria-hidden="true" />
                    What information is missing
                  </h3>
                  <span className="text-[11px] text-sage-dim">Transparency check</span>
                </div>

                <ul className="space-y-1.5 text-xs sm:text-sm text-sage-support">
                  {missing.items.map((item, idx) => (
                    <li key={idx} className="leading-relaxed">
                      • {item}
                    </li>
                  ))}
                </ul>

                {missing.technicalDetails.length > 0 && (
                  <div className="pt-1">
                    <button
                      type="button"
                      onClick={() => setShowMissingDetails((prev) => !prev)}
                      aria-expanded={showMissingDetails}
                      className="inline-flex items-center gap-1.5 text-xs text-olive-light hover:underline"
                    >
                      <span>
                        {showMissingDetails
                          ? 'Hide technical details'
                          : `View technical details (${missing.technicalDetails.length})`}
                      </span>
                      {showMissingDetails ? (
                        <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
                      ) : (
                        <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                    </button>

                    {showMissingDetails && (
                      <ul className="mt-3 space-y-1.5 text-xs text-sage-dim border-t border-[#242820] pt-3">
                        {missing.technicalDetails.map((detail, idx) => (
                          <li key={idx} className="leading-relaxed">
                            • {detail}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </article>
            );
          })()}

          {/* 7. Official reports used — Expandable Original PDF Pages */}
          <article className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-3.5 min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-serif text-lg text-sage-ink flex items-center gap-2">
                <FileText className="w-4 h-4 text-olive-light" aria-hidden="true" />
                Official reports used ({report.retrieved_evidence.length || uniqueSourceDocs.length})
              </h3>
              <span className="text-[11px] text-sage-dim">
                {report.retrieved_evidence.length > 0
                  ? 'Click any source to inspect its original PDF pages'
                  : 'Document references'}
              </span>
            </div>

            {report.retrieved_evidence.length > 0 ? (
              <div className="space-y-2.5">
                {report.retrieved_evidence.map((ev, evIdx) => {
                  const citIndex = report.citations.findIndex((c) => c.chunk_id === ev.chunk_id);
                  const citationLabel =
                    citIndex >= 0 ? `[${citIndex + 1}]` : `Source ${evIdx + 1}`;
                  return (
                    <CompanySourceCard
                      key={ev.chunk_id}
                      chunk={ev}
                      anchorId={`report-source-${ev.chunk_id}`}
                      citationLabel={citationLabel}
                      isExpanded={!!expandedEvidenceIds[ev.chunk_id]}
                      isHighlighted={highlightedChunkId === ev.chunk_id}
                      onToggle={() => toggleEvidenceSource(ev.chunk_id)}
                    />
                  );
                })}
              </div>
            ) : uniqueSourceDocs.length > 0 ? (
              <ul className="space-y-1.5 text-xs sm:text-sm text-sage-support">
                {uniqueSourceDocs.map((src) => (
                  <li key={src.key}>• {src.label}</li>
                ))}
              </ul>
            ) : (
              <p className="text-xs sm:text-sm text-sage-dim">
                No official annual reports have been indexed for {companyName} yet.
              </p>
            )}
          </article>
        </div>
      )}
    </section>
  );
}
