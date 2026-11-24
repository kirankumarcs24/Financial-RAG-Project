import React from 'react';
import { Search, Settings2 } from 'lucide-react';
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
  topK: number;
  onTopKChange: (k: number) => void;
  onSubmit: () => void;
  loading: boolean;
}

export function SearchPanel({
  question,
  onQuestionChange,
  regulator,
  onRegulatorChange,
  includeWithdrawn,
  onIncludeWithdrawnChange,
  topK,
  onTopKChange,
  onSubmit,
  loading,
}: SearchPanelProps) {
  const [showOptions, setShowOptions] = React.useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || loading) return;
    onSubmit();
  };

  return (
    <div className="card p-5">
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        {/* Question textarea */}
        <div>
          <label
            htmlFor="question"
            className="block text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2"
          >
            Regulatory Question
          </label>
          <textarea
            id="question"
            value={question}
            onChange={(e) => onQuestionChange(e.target.value)}
            placeholder="Ask about any provision under RBI, SEBI or IRDAI regulations…"
            rows={3}
            className="w-full border border-gray-200 rounded-lg px-3.5 py-3 text-sm
                       text-gray-800 placeholder-gray-400 resize-none
                       focus:outline-none focus:border-gold/60 focus:ring-1 focus:ring-gold/30
                       transition-all duration-150 leading-relaxed"
            aria-required="true"
            onKeyDown={(e) => {
              if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
                e.preventDefault();
                handleSubmit(e as unknown as React.FormEvent);
              }
            }}
          />
          <p className="text-[10px] text-gray-400 mt-1">Press Ctrl+Enter to submit</p>
        </div>

        {/* Regulator selector */}
        <RegulatorSelector value={regulator} onChange={onRegulatorChange} />

        {/* Advanced options toggle */}
        <button
          type="button"
          onClick={() => setShowOptions((s) => !s)}
          className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-gray-600 transition-colors self-start"
        >
          <Settings2 className="h-3.5 w-3.5" />
          {showOptions ? 'Hide options' : 'Advanced options'}
        </button>

        {showOptions && (
          <div className="pl-3 border-l-2 border-ivory-darker flex flex-col gap-3">
            {/* Include withdrawn */}
            <label className="flex items-start gap-3 cursor-pointer group">
              <input
                type="checkbox"
                checked={includeWithdrawn}
                onChange={(e) => onIncludeWithdrawnChange(e.target.checked)}
                className="mt-0.5 h-3.5 w-3.5 accent-gold cursor-pointer"
              />
              <div>
                <span className="text-sm text-gray-700 font-medium group-hover:text-navy transition-colors">
                  Include withdrawn documents
                </span>
                <p className="text-xs text-gray-400 mt-0.5 leading-snug">
                  Historical regulations are excluded by default. Enable only for comparative research.
                  Withdrawn documents will be clearly labelled.
                </p>
              </div>
            </label>

            {/* Top-K slider */}
            <div>
              <label
                htmlFor="topk"
                className="block text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2"
              >
                Evidence depth: {topK} chunks
              </label>
              <input
                id="topk"
                type="range"
                min={3}
                max={15}
                step={1}
                value={topK}
                onChange={(e) => onTopKChange(Number(e.target.value))}
                className="w-full accent-gold"
              />
              <div className="flex justify-between text-[10px] text-gray-400 mt-0.5">
                <span>Focused (3)</span>
                <span>Comprehensive (15)</span>
              </div>
            </div>
          </div>
        )}

        {/* Submit */}
        <button
          type="submit"
          disabled={!question.trim() || loading}
          className="btn-primary w-full justify-center py-3 text-sm"
        >
          {loading ? (
            <>
              <Spinner size="sm" />
              Retrieving &amp; generating…
            </>
          ) : (
            <>
              <Search className="h-4 w-4" strokeWidth={2} />
              Search Regulations
            </>
          )}
        </button>
      </form>
    </div>
  );
}
