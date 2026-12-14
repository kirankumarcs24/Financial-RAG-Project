import React from 'react';
import { Search, History } from 'lucide-react';
import { Spinner } from '../ui/Spinner';
import { RegulatorSelector } from './RegulatorSelector';
import type { RegulatorFilter } from '../../types/api';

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
}: SearchPanelProps) {
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || loading) return;
    onSubmit();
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
        </div>
      </div>
    </form>
  );
}
