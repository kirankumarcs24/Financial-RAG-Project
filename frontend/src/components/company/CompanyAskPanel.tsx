import React, { useState } from 'react';
import {
  AlertCircle,
  FileSearch,
  Send,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
} from 'lucide-react';
import { askCompanyDocuments } from '../../api/companyClient';
import type {
  CompanyDocumentRecord,
  CompanyRAGAnswer,
  CompanyRetrievedChunk,
} from '../../types/company';
import { buildCompanyAskPayload } from './companyUtils';
import { SUPPRESSED_INTRO_HEADINGS } from '../answer/citationUtils';
import { CompanyAiNotice } from './CompanyAiNotice';
import { CompanyProse } from './CompanyProse';
import { CompanySourceCard } from './CompanySourceCard';
import { Spinner } from '../ui/Spinner';

interface CompanyAskPanelProps {
  symbol: string;
  companyName: string;
  availableDocuments: CompanyDocumentRecord[];
  fiscalYearsHint: string[];
  initialResponse?: CompanyRAGAnswer | null;
}

const SAMPLE_COMPANY_QUESTIONS = [
  'Is this company making a profit?',
  'Has its revenue increased?',
  'What are the main risks?',
  'How much debt does the company have?',
  'What does this company do?',
];

export function CompanyAskPanel({
  symbol,
  companyName,
  availableDocuments,
  fiscalYearsHint,
  initialResponse = null,
}: CompanyAskPanelProps) {
  const [question, setQuestion] = useState('');
  const [fiscalYear, setFiscalYear] = useState('ALL');
  const [docType, setDocType] = useState('ALL');
  const [showFilters, setShowFilters] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<CompanyRAGAnswer | null>(initialResponse);
  const [expandedChunkIds, setExpandedChunkIds] = useState<Record<string, boolean>>({});
  const [highlightedChunkId, setHighlightedChunkId] = useState<string | null>(null);

  const uniqueYears = Array.from(
    new Set([
      ...availableDocuments.map((d) => d.fiscal_year),
      ...fiscalYearsHint,
    ]),
  ).sort();

  const uniqueDocTypes = Array.from(
    new Set(availableDocuments.map((d) => d.doc_type)),
  ).sort();

  const submitQuestion = async (qText: string) => {
    const trimmed = qText.trim();
    if (!trimmed) {
      setError('Please enter a question about this company first.');
      return;
    }

    setLoading(true);
    setError(null);
    setHighlightedChunkId(null);

    try {
      const payload = buildCompanyAskPayload({
        question: trimmed,
        fiscalYear,
        docType,
        topK: 5,
      });
      const result = await askCompanyDocuments(symbol, payload);
      setResponse(result);
      setExpandedChunkIds({});
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to answer your question right now.',
      );
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void submitQuestion(question);
  };

  const toggleChunk = (chunkId: string) => {
    setExpandedChunkIds((prev) => ({ ...prev, [chunkId]: !prev[chunkId] }));
  };

  const focusCitation = (chunkId: string) => {
    setExpandedChunkIds((prev) => ({ ...prev, [chunkId]: true }));
    setHighlightedChunkId(chunkId);
    const el = document.getElementById(`company-chunk-${chunkId}`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  };

  return (
    <section
      id="ask-company"
      aria-labelledby="company-ask-heading"
      className="surface-panel p-6 sm:p-8 space-y-5 scroll-mt-[88px]"
    >
      <div className="space-y-1.5">
        <h2
          id="company-ask-heading"
          className="font-serif text-2xl sm:text-[1.65rem] font-normal text-sage-ink"
        >
          Ask a Question About {companyName}
        </h2>
        <p className="text-sm text-sage-support max-w-2xl">
          Ask in plain English. ReguLens checks {companyName}&rsquo;s uploaded annual reports and
          shows the exact pages supporting each answer.
        </p>
      </div>

      {/* Main Question Bar */}
      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={`Ask a question about ${companyName} (e.g., Is this company profitable?)...`}
            aria-label={`Ask a question about ${companyName}`}
            className="flex-1 bg-obsidian border border-[#303629] focus:border-olive rounded-xl px-4 py-3 text-sm text-sage-ink placeholder:text-sage-muted focus:outline-none transition-colors"
          />
          <button
            type="submit"
            disabled={loading}
            className="btn-olive-primary px-6 py-3 text-xs sm:text-sm shrink-0"
          >
            {loading ? (
              <>
                <Spinner size="sm" />
                <span>Searching report...</span>
              </>
            ) : (
              <>
                <span>Get Answer</span>
                <Send className="w-3.5 h-3.5" aria-hidden="true" />
              </>
            )}
          </button>
        </div>

        {/* Progressive Disclosure: Optional Filters */}
        <div>
          <button
            type="button"
            onClick={() => setShowFilters((prev) => !prev)}
            className="inline-flex items-center gap-1.5 text-xs text-sage-dim hover:text-olive-light transition-colors"
          >
            <SlidersHorizontal className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{showFilters ? 'Hide filters' : 'Filter by year or document type'}</span>
            {(fiscalYear !== 'ALL' || docType !== 'ALL') && (
              <span className="text-olive-light">(active)</span>
            )}
          </button>

          {showFilters && (
            <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-xl bg-obsidian border border-[#242820] p-4">
              <label className="block space-y-1">
                <span className="text-xs text-sage-dim">Financial Year</span>
                <select
                  value={fiscalYear}
                  onChange={(e) => setFiscalYear(e.target.value)}
                  className="w-full bg-charcoal border border-[#303629] focus:border-olive rounded-lg px-3 py-2 text-xs text-sage-ink focus:outline-none"
                >
                  <option value="ALL">All Available Years</option>
                  {uniqueYears.map((yr) => (
                    <option key={yr} value={yr}>
                      {yr}
                    </option>
                  ))}
                </select>
              </label>

              <label className="block space-y-1">
                <span className="text-xs text-sage-dim">Report Type</span>
                <select
                  value={docType}
                  onChange={(e) => setDocType(e.target.value)}
                  className="w-full bg-charcoal border border-[#303629] focus:border-olive rounded-lg px-3 py-2 text-xs text-sage-ink focus:outline-none"
                >
                  <option value="ALL">All Reports</option>
                  {uniqueDocTypes.length === 0 ? (
                    <>
                      <option value="annual_report">Annual Report</option>
                      <option value="financial_results">Financial Results</option>
                      <option value="exchange_filing">Exchange Filing</option>
                    </>
                  ) : (
                    uniqueDocTypes.map((dt) => (
                      <option key={dt} value={dt}>
                        {dt.replace(/_/g, ' ')}
                      </option>
                    ))
                  )}
                </select>
              </label>
            </div>
          )}
        </div>
      </form>

      {/* Beginner-Friendly Suggested Questions */}
      <div className="space-y-2">
        <p className="text-xs text-sage-dim">Try asking:</p>
        <div className="flex flex-wrap gap-2">
          {SAMPLE_COMPANY_QUESTIONS.map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => {
                setQuestion(sample);
                void submitQuestion(sample);
              }}
              className="text-left px-3.5 py-2 rounded-full bg-obsidian border border-[#2A2F24] hover:border-olive/60 text-xs text-sage-support hover:text-sage-ink transition-colors"
            >
              {sample}
            </button>
          ))}
        </div>
      </div>

      {/* Error State */}
      {error && (
        <div
          role="alert"
          className="rounded-xl bg-warning-bg border border-warning-border px-4 py-3 text-xs sm:text-sm text-warning-text flex items-start gap-2.5"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {/* Answer & Supporting Report Pages */}
      {response && (
        <div className="space-y-5 pt-3 border-t border-[#262B21]">
          {/* Verification Status (shown only when abstained or a summary exists) */}
          {(response.abstained || (Boolean(response.answer) && !response.error)) && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              {response.abstained ? (
                <span className="inline-flex items-center gap-1.5 text-warning-text font-medium">
                  <ShieldAlert className="w-4 h-4" aria-hidden="true" />
                  Could not verify a clear answer from the available reports
                </span>
              ) : response.is_fully_verified ? (
                <span className="inline-flex items-center gap-1.5 text-olive-light font-medium">
                  <ShieldCheck className="w-4 h-4" aria-hidden="true" />
                  Answer backed by {companyName}&rsquo;s official reports
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 text-warning-text font-medium">
                  <ShieldAlert className="w-4 h-4" aria-hidden="true" />
                  Some parts could not be verified — inspect the official pages below
                </span>
              )}
            </div>
          )}

          {/* Single Compact Notice on AI failure (distinguishes 429 / 503 / 504 with Retry when reasonable) */}
          {response.error ? (
            <CompanyAiNotice
              error={response.error}
              onRetry={() => void submitQuestion(response.question || question)}
              retrying={loading}
              retryLabel="Retry Answer"
            />
          ) : (
            (() => {
              const uniqueWarnings = Array.from(
                new Set(response.warnings.map((w) => w.trim()).filter(Boolean)),
              );
              if (uniqueWarnings.length === 0) return null;
              return (
                <div className="rounded-xl bg-warning-bg border border-warning-border px-4 py-3 text-xs text-warning-text flex items-start gap-2">
                  <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
                  <span>{uniqueWarnings.join(' ')}</span>
                </div>
              );
            })()
          )}

          {/* Readable Paragraph Answer (only rendered when AI actually succeeded or abstained honestly) */}
          {(response.answer || response.abstained) && !response.error && (
            <div className="rounded-xl bg-obsidian border border-[#242820] p-5 sm:p-6 space-y-4">
              <CompanyProse
                text={response.answer}
                citations={response.citations}
                onCitationClick={focusCitation}
                highlightedChunkId={highlightedChunkId}
                suppressIntroHeadings={SUPPRESSED_INTRO_HEADINGS}
              />

              {/* Supporting Page References */}
              {response.citations.length > 0 && (
                <div className="pt-3 border-t border-[#242820] space-y-2">
                  <p className="text-xs text-sage-dim">Referenced report pages (click to inspect):</p>
                  <div className="flex flex-wrap gap-2">
                    {response.citations.map((cit, idx) => (
                      <button
                        key={cit.chunk_id}
                        type="button"
                        onClick={() => focusCitation(cit.chunk_id)}
                        className={`citation-tag !py-1 !px-2.5 text-xs ${
                          highlightedChunkId === cit.chunk_id ? 'highlighted' : ''
                        } ${
                          !cit.is_valid
                            ? '!bg-warning-bg !border-warning-border !text-warning-text'
                            : ''
                        }`}
                      >
                        <span>
                          {cit.is_valid && cit.title
                            ? `[${idx + 1}] ${cit.title} (${cit.fiscal_year}, pp. ${cit.page_start}${
                                cit.page_end !== cit.page_start ? `–${cit.page_end}` : ''
                              })`
                            : `Unverified citation (${cit.chunk_id})`}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Original Pages from Official Sources */}
          <div className="space-y-3">
            <h3 className="text-xs font-medium text-sage-dim flex items-center gap-1.5">
              <FileSearch className="w-3.5 h-3.5 text-olive-light" aria-hidden="true" />
              Official Sources — Original Report Pages ({response.retrieved_chunks.length})
            </h3>

            {response.retrieved_chunks.length === 0 ? (
              <div className="rounded-xl bg-obsidian border border-[#242820] px-4 py-4 text-xs sm:text-sm text-sage-support">
                No annual report pages are indexed for {companyName} yet. After an official PDF is
                added under Official Sources below, matching report pages will appear here.
              </div>
            ) : (
              <div className="space-y-2.5">
                {response.retrieved_chunks.map((chunk: CompanyRetrievedChunk, chunkIdx) => {
                  const citIndex = response.citations.findIndex(
                    (c) => c.chunk_id === chunk.chunk_id,
                  );
                  const citationLabel =
                    citIndex >= 0 ? `[${citIndex + 1}]` : `Source ${chunkIdx + 1}`;
                  return (
                    <CompanySourceCard
                      key={chunk.chunk_id}
                      chunk={chunk}
                      anchorId={`company-chunk-${chunk.chunk_id}`}
                      citationLabel={citationLabel}
                      isExpanded={!!expandedChunkIds[chunk.chunk_id]}
                      isHighlighted={highlightedChunkId === chunk.chunk_id}
                      onToggle={() => toggleChunk(chunk.chunk_id)}
                    />
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
