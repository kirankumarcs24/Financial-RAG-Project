import React, { useRef, useState } from 'react';
import { Search, History, Upload, X, SlidersHorizontal, FileText } from 'lucide-react';
import { Spinner } from '../ui/Spinner';
import { RegulatorSelector } from './RegulatorSelector';
import type { AnswerMode, RegulatorFilter, UserRegDocUploadResponse } from '../../types/api';

const DOC_TYPE_OPTIONS: { value: string; label: string }[] = [
  { value: '', label: 'All document types' },
  { value: 'master_direction', label: 'Master Directions' },
  { value: 'master_circular', label: 'Master Circulars' },
  { value: 'regulation', label: 'Regulations' },
  { value: 'circular', label: 'Circulars & Notifications' },
  { value: 'consultation_paper', label: 'Drafts & Consultations' },
  { value: 'guideline', label: 'Guidelines & FAQs' },
];

interface SearchPanelProps {
  question: string;
  onQuestionChange: (q: string) => void;
  regulator: RegulatorFilter;
  onRegulatorChange: (r: RegulatorFilter) => void;
  includeWithdrawn: boolean;
  onIncludeWithdrawnChange: (v: boolean) => void;
  onSubmit: () => void;
  loading: boolean;
  loadingLabel?: string;
  docType?: string;
  onDocTypeChange?: (val: string) => void;
  answerMode?: AnswerMode;
  onAnswerModeChange?: (mode: AnswerMode) => void;
  userDoc?: UserRegDocUploadResponse | null;
  onUploadUserDoc?: (file: File) => void;
  onRemoveUserDoc?: () => void;
  uploadingUserDoc?: boolean;
  userDocError?: string | null;
}

export function SearchPanel({
  question,
  onQuestionChange,
  regulator,
  onRegulatorChange,
  includeWithdrawn,
  onIncludeWithdrawnChange,
  onSubmit,
  loading,
  loadingLabel = 'Searching rules…',
  docType = '',
  onDocTypeChange,
  answerMode = 'auto',
  onAnswerModeChange,
  userDoc = null,
  onUploadUserDoc,
  onRemoveUserDoc,
  uploadingUserDoc = false,
  userDocError = null,
}: SearchPanelProps) {
  const [showMoreOptions, setShowMoreOptions] = useState(Boolean(docType || userDoc || answerMode !== 'auto'));
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || loading) return;
    onSubmit();
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && onUploadUserDoc) {
      onUploadUserDoc(file);
    }
    e.target.value = '';
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="surface-panel p-5 sm:p-6 md:p-7 transition-colors"
    >
      <div className="flex flex-col gap-4">
        <div className="space-y-1">
          <label htmlFor="regulatory-question" className="block text-sm font-medium text-sage-ink">
            Ask in your own words
          </label>
          <p className="text-xs text-sage-dim">
            You do not need legal terms, circular numbers, or exact document titles.
          </p>
        </div>

        <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-end">
          <div className="flex-1 relative">
            <textarea
              id="regulatory-question"
              value={question}
              onChange={(e) => onQuestionChange(e.target.value)}
              placeholder="For example: What documents does a bank need to verify my identity?"
              rows={2}
              aria-required="true"
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSubmit(e as unknown as React.FormEvent);
                }
              }}
              className="w-full bg-obsidian border border-charcoal-line rounded-md px-4 py-3 text-sm sm:text-[15px]
                         text-sage-ink placeholder-sage-dim resize-none leading-relaxed
                         focus:outline-none focus:border-olive transition-colors"
            />
          </div>

          <button
            type="submit"
            disabled={!question.trim() || loading}
            className="btn-olive-primary h-12 sm:h-[66px] px-6 shrink-0"
          >
            {loading ? (
              <>
                <Spinner size="sm" className="!text-obsidian" />
                <span>{loadingLabel}</span>
              </>
            ) : (
              <>
                <Search className="h-4 w-4" strokeWidth={2} />
                <span>Get Answer</span>
              </>
            )}
          </button>
        </div>

        {/* Controls row: Regulator selector + Plain-language Historical toggle */}
        <div className="pt-2 flex flex-col gap-3">
          <RegulatorSelector value={regulator} onChange={onRegulatorChange} />

          <label className="inline-flex items-start gap-2.5 cursor-pointer group select-none">
            <input
              type="checkbox"
              checked={includeWithdrawn}
              onChange={(e) => onIncludeWithdrawnChange(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded-sm border-charcoal-line bg-obsidian accent-[#858D54] cursor-pointer shrink-0"
            />
            <span className="text-xs text-sage-dim group-hover:text-sage-support transition-colors leading-relaxed">
              <span className="inline-flex items-center gap-1.5 font-medium text-sage-support">
                <History className="h-3.5 w-3.5 text-olive-light shrink-0" strokeWidth={1.5} />
                Also search old, replaced rules (like the 2016 RBI KYC rules) for comparison
              </span>
              <span className="block text-[11px] text-sage-dim mt-0.5">
                Leave this unchecked to see only active rules that apply today.
              </span>
            </span>
          </label>

          {/* Compact optional controls: Attach PDF & Document Filters */}
          {(onUploadUserDoc || onDocTypeChange || onAnswerModeChange) && (
            <div className="pt-1 flex flex-col gap-2.5">
              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => setShowMoreOptions((prev) => !prev)}
                  className="inline-flex items-center gap-1.5 text-[11px] font-mono text-sage-dim hover:text-sage-ink border border-charcoal-line bg-obsidian/70 px-2.5 py-1 rounded-sm transition-colors"
                >
                  <SlidersHorizontal className="h-3 w-3 text-olive-light" />
                  {showMoreOptions ? 'Hide filters & PDF upload' : 'Document type, answer mode, or upload a PDF'}
                </button>

                {onUploadUserDoc && !userDoc && (
                  <button
                    type="button"
                    disabled={uploadingUserDoc || loading}
                    onClick={() => fileInputRef.current?.click()}
                    className="inline-flex items-center gap-1.5 text-[11px] font-mono text-sage-support hover:text-olive-light border border-charcoal-line hover:border-olive/60 bg-charcoal px-2.5 py-1 rounded-sm transition-colors disabled:opacity-50"
                  >
                    {uploadingUserDoc ? <Spinner size="sm" /> : <Upload className="h-3 w-3 text-olive-light" />}
                    <span>{uploadingUserDoc ? 'Processing PDF…' : 'Ask about your own PDF'}</span>
                  </button>
                )}

                {userDoc && (
                  <div className="inline-flex items-center gap-2 text-[11px] font-mono bg-olive-wash border border-olive/40 text-sage-ink px-2.5 py-1 rounded-sm">
                    <FileText className="h-3 w-3 text-olive-light shrink-0" />
                    <span className="truncate max-w-[220px]" title={userDoc.title}>
                      Your PDF: {userDoc.filename} ({userDoc.page_count}p · unverified)
                    </span>
                    {onRemoveUserDoc && (
                      <button
                        type="button"
                        onClick={onRemoveUserDoc}
                        aria-label="Remove uploaded PDF"
                        className="text-sage-support hover:text-sage-ink"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    )}
                  </div>
                )}

                <input
                  ref={fileInputRef}
                  type="file"
                  accept="application/pdf,.pdf"
                  onChange={handleFileChange}
                  className="hidden"
                />
              </div>

              {userDocError && (
                <p className="text-xs text-warning-text bg-warning-bg border border-warning-border px-3 py-2 rounded-sm">
                  {userDocError}
                </p>
              )}

              {showMoreOptions && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-3 rounded-md bg-obsidian/70 border border-charcoal-line">
                  {onDocTypeChange && (
                    <label className="flex flex-col gap-1 text-[11px]">
                      <span className="font-mono uppercase tracking-wider text-sage-dim">Document Type</span>
                      <select
                        value={docType}
                        onChange={(e) => onDocTypeChange(e.target.value)}
                        className="bg-obsidian border border-charcoal-line rounded-sm px-2.5 py-1.5 text-xs text-sage-ink focus:outline-none focus:border-olive"
                      >
                        {DOC_TYPE_OPTIONS.map((opt) => (
                          <option key={opt.value || 'all'} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    </label>
                  )}

                  {onAnswerModeChange && (
                    <label className="flex flex-col gap-1 text-[11px]">
                      <span className="font-mono uppercase tracking-wider text-sage-dim">Answer Mode</span>
                      <select
                        value={answerMode}
                        onChange={(e) => onAnswerModeChange(e.target.value as AnswerMode)}
                        className="bg-obsidian border border-charcoal-line rounded-sm px-2.5 py-1.5 text-xs text-sage-ink focus:outline-none focus:border-olive"
                      >
                        <option value="auto">Automatic (Official rules or concept guide)</option>
                        <option value="regulatory_interpretation">Official Rules Only (Strict evidence)</option>
                        <option value="general_education">General Financial Concept Guide</option>
                      </select>
                    </label>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </form>
  );
}
