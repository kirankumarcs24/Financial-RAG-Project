import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  ExternalLink,
  FileSearch,
  HelpCircle,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import { getInsurancePolicyPdfUrl } from '../../api/insuranceClient';
import type { PolicyAnalysisReport, PolicyReportSection } from '../../types/insurance';
import { SafeMarkdown } from '../markdown/SafeMarkdown';
import { InsuranceEvidenceCard } from './InsuranceEvidenceCard';

interface PolicyReportPanelProps {
  report: PolicyAnalysisReport;
  onRetryAnalyze?: () => void;
  analyzing?: boolean;
}

const KEY_FACT_LABELS: { key: string; label: string }[] = [
  { key: 'policy_type', label: 'Policy Category' },
  { key: 'insurer', label: 'Insurer' },
  { key: 'sum_insured', label: 'Sum Insured / Cover' },
  { key: 'premium', label: 'Premium Stated' },
  { key: 'policy_term', label: 'Policy Term' },
  { key: 'waiting_period', label: 'Waiting Period' },
  { key: 'co_payment', label: 'Co-Payment' },
  { key: 'deductible', label: 'Deductible' },
  { key: 'room_rent_limit', label: 'Room Rent Limit' },
  { key: 'free_look_period', label: 'Free-Look Period' },
  { key: 'grace_period', label: 'Grace Period' },
];

const NOT_FOUND_LABEL = 'Not found in the uploaded policy.';

export function PolicyReportPanel({
  report,
  onRetryAnalyze,
  analyzing = false,
}: PolicyReportPanelProps) {
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());
  const [highlightedId, setHighlightedId] = useState<string | null>(null);

  const jumpToCitation = (chunkId: string) => {
    setExpandedIds((prev) => new Set(prev).add(chunkId));
    setHighlightedId(chunkId);
    const el = document.getElementById(`ins-rep-ev-${chunkId}`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  const toggleEvidence = (chunkId: string) => {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(chunkId)) next.delete(chunkId);
      else next.add(chunkId);
      return next;
    });
  };

  const renderAiCitation = (chunkId: string, key: string) => {
    const lower = chunkId.trim().toLowerCase();
    const idx = report.retrieved_evidence.findIndex(
      (c) => c.chunk_id.trim().toLowerCase() === lower,
    );
    const ch = idx >= 0 ? report.retrieved_evidence[idx] : undefined;
    const label = ch ? `[${idx + 1} · p.${ch.page_start}]` : '[Policy Page]';

    if (!ch) {
      return (
        <span key={key} className="citation-tag cursor-default">
          {label}
        </span>
      );
    }

    return (
      <button
        key={key}
        type="button"
        onClick={() => jumpToCitation(ch.chunk_id)}
        className={`citation-tag ${highlightedId === ch.chunk_id ? 'highlighted' : ''}`}
        title={`Page ${ch.page_start} — ${ch.section_path}`}
      >
        {label}
      </button>
    );
  };

  const renderSectionBadge = (section: PolicyReportSection) => {
    if (section.key === 'questions_to_ask') {
      return (
        <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-charcoal border border-charcoal-line text-sage-support">
          Buyer Checklist
        </span>
      );
    }
    if (section.key === 'cautions') {
      return section.found_in_policy ? (
        <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-warning-bg border border-warning-border text-warning-text">
          Review Carefully
        </span>
      ) : (
        <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-obsidian border border-charcoal-line text-sage-dim">
          Not Found in PDF
        </span>
      );
    }
    if (section.found_in_policy) {
      return (
        <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-[#1A2016] border border-[#323D27] text-olive-light">
          Found in Policy
        </span>
      );
    }
    return (
      <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-obsidian border border-charcoal-line text-sage-dim">
        Not Found in PDF
      </span>
    );
  };

  return (
    <div className="space-y-6">
      {/* Header & Quick PDF Link */}
      <div className="surface-panel p-5 sm:p-7 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <p className="eyebrow-muted flex items-center gap-1.5">
              <ClipboardList className="w-3.5 h-3.5 text-olive-light" aria-hidden="true" />
              11-Section Policy Breakdown
            </p>
            <h2 className="font-serif text-xl sm:text-2xl font-medium text-sage-ink mt-1">
              {report.policy.policy_name}
            </h2>
            <p className="text-xs text-sage-dim mt-0.5">
              {report.policy.filename} · {report.policy.page_count} page(s) ·{' '}
              {report.policy.policy_type}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href={getInsurancePolicyPdfUrl(report.policy.policy_id, 1)}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-olive-secondary px-3.5 py-2 text-xs inline-flex items-center gap-1.5"
            >
              <span>Open Original PDF</span>
              <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
            </a>
            {onRetryAnalyze && (
              <button
                type="button"
                onClick={onRetryAnalyze}
                disabled={analyzing}
                className="btn-olive-secondary px-3.5 py-2 text-xs"
              >
                <RefreshCw
                  className={`w-3.5 h-3.5 ${analyzing ? 'animate-spin' : ''}`}
                  aria-hidden="true"
                />
                <span>Refresh Report</span>
              </button>
            )}
          </div>
        </div>

        {/* Key Facts at a Glance */}
        <div className="space-y-2.5">
          <p className="text-[11px] font-mono uppercase tracking-wider text-sage-dim">
            Key Details Found in Policy (Missing Values Marked Explicitly)
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {KEY_FACT_LABELS.map(({ key, label }) => {
              const val = report.key_facts[key] || NOT_FOUND_LABEL;
              const isMissing = val === NOT_FOUND_LABEL;
              return (
                <div
                  key={key}
                  className="rounded-xl bg-obsidian border border-charcoal-line px-4 py-3 space-y-1"
                >
                  <p className="text-[10px] font-mono uppercase tracking-wider text-sage-dim">
                    {label}
                  </p>
                  <p
                    className={`text-xs sm:text-sm leading-snug ${
                      isMissing ? 'text-sage-dim italic' : 'text-sage-ink font-medium'
                    }`}
                  >
                    {val}
                  </p>
                </div>
              );
            })}
          </div>
        </div>

        {report.error && !report.ai_used && (() => {
          const lowErr = report.error.toLowerCase();
          const isQuota = lowErr.includes('429') || lowErr.includes('quota');
          return (
            <div
              role="status"
              className="rounded-xl bg-charcoal/80 border border-charcoal-line px-4 py-3 text-xs text-sage-support flex flex-col sm:flex-row sm:items-center justify-between gap-3"
            >
              <p className="leading-relaxed">
                AI-generated narrative enhancement is temporarily unavailable. All extracted policy sections,
                key details, and PDF page references remain available below.
                {isQuota && ' (AI usage limit reached temporarily.)'}
              </p>
              {onRetryAnalyze && !isQuota && (
                <button
                  type="button"
                  onClick={onRetryAnalyze}
                  disabled={analyzing}
                  className="btn-olive-secondary px-3 py-1.5 text-[11px] shrink-0 self-start sm:self-center"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${analyzing ? 'animate-spin' : ''}`} aria-hidden="true" />
                  <span>{analyzing ? 'Retrying…' : 'Retry AI Summary'}</span>
                </button>
              )}
            </div>
          );
        })()}

        {report.ai_used && report.ai_summary_markdown && (
          <div className="rounded-xl bg-obsidian border border-[#323D27] p-4 sm:p-5 space-y-2.5">
            <p className="text-[10px] font-mono uppercase tracking-widest text-olive-light flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
              Plain-English Policy Overview (Grounded in Uploaded Excerpts)
            </p>
            <SafeMarkdown
              content={report.ai_summary_markdown}
              renderCitation={renderAiCitation}
              highlightKeyFacts
            />
          </div>
        )}
      </div>

      {/* All 11 Structured Policy Sections */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {report.sections.map((section, idx) => (
          <div
            key={section.key}
            className={`surface-panel p-5 space-y-3 flex flex-col justify-between ${
              section.key === 'official_sources' || section.key === 'policy_overview'
                ? 'md:col-span-2'
                : ''
            }`}
          >
            <div className="space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <h3 className="font-serif text-lg font-medium text-sage-ink flex items-center gap-2">
                  {section.key === 'cautions' ? (
                    <AlertTriangle className="w-4 h-4 text-warning-text shrink-0" aria-hidden="true" />
                  ) : section.key === 'questions_to_ask' ? (
                    <HelpCircle className="w-4 h-4 text-olive-light shrink-0" aria-hidden="true" />
                  ) : section.found_in_policy ? (
                    <CheckCircle2 className="w-4 h-4 text-olive-light shrink-0" aria-hidden="true" />
                  ) : (
                    <ShieldAlert className="w-4 h-4 text-sage-dim shrink-0" aria-hidden="true" />
                  )}
                  <span>
                    {idx + 1}. {section.title}
                  </span>
                </h3>
                {renderSectionBadge(section)}
              </div>

              <div
                className={`text-xs sm:text-sm leading-relaxed ${
                  section.found_in_policy ? 'text-sage-support' : 'text-sage-dim italic'
                }`}
              >
                <SafeMarkdown content={section.summary} compact highlightKeyFacts />
              </div>

              {section.items.length > 0 && (
                <ul className="space-y-1.5 text-xs sm:text-sm text-sage-support">
                  {section.items.map((item, i) => (
                    <li key={i} className="flex items-start gap-2 leading-relaxed">
                      <span className="text-olive-light mt-1">•</span>
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {section.citations.length > 0 && (
              <div className="pt-2 border-t border-charcoal-line/50 flex flex-wrap items-center gap-1.5">
                <span className="text-[10px] font-mono uppercase tracking-wider text-sage-dim mr-1">
                  Cited pages:
                </span>
                {section.citations.map((cit) => (
                  <button
                    key={cit.chunk_id}
                    type="button"
                    onClick={() => jumpToCitation(cit.chunk_id)}
                    className={`citation-tag ${highlightedId === cit.chunk_id ? 'highlighted' : ''}`}
                    title={`${cit.section_path || 'Policy Section'} — click to read original clause`}
                  >
                    Page {cit.page_start}
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Expandable Policy Evidence & PDF Viewer */}
      {report.retrieved_evidence.length > 0 && (
        <div className="surface-panel p-5 sm:p-7 space-y-3">
          <p className="text-xs font-mono uppercase tracking-wider text-olive-light flex items-center gap-2">
            <FileSearch className="w-4 h-4" aria-hidden="true" />
            Original Policy Clauses & PDF Page Viewer ({report.retrieved_evidence.length})
          </p>
          <div className="space-y-2.5">
            {report.retrieved_evidence.map((chunk, idx) => (
              <InsuranceEvidenceCard
                key={chunk.chunk_id}
                chunk={chunk}
                index={idx + 1}
                anchorId={`ins-rep-ev-${chunk.chunk_id}`}
                isExpanded={expandedIds.has(chunk.chunk_id)}
                isHighlighted={highlightedId === chunk.chunk_id}
                onToggle={() => toggleEvidence(chunk.chunk_id)}
              />
            ))}
          </div>
          <p className="text-[11px] text-sage-dim pt-2 border-t border-charcoal-line/60">
            {report.disclaimer}
          </p>
        </div>
      )}
    </div>
  );
}
