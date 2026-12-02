import React from 'react';
import { ArrowUpRight } from 'lucide-react';
import type { RegulatorFilter } from '../../types/api';

export interface SampleQuestionItem {
  q: string;
  regulator: RegulatorFilter;
  tag: string;
}

export const SAMPLE_QUESTIONS: SampleQuestionItem[] = [
  {
    q: 'What are the customer due diligence requirements under RBI KYC regulations?',
    regulator: 'RBI',
    tag: 'RBI · KYC 2025',
  },
  {
    q: 'What are the disclosure requirements under SEBI LODR regulations?',
    regulator: 'SEBI',
    tag: 'SEBI · LODR 2024',
  },
  {
    q: 'What are the key obligations of insurers under IRDAI policyholder protection regulations?',
    regulator: 'IRDAI',
    tag: 'IRDAI · PPHI 2024',
  },
  {
    q: 'What are the requirements for maintaining customer records under RBI directions?',
    regulator: 'RBI',
    tag: 'RBI · Record Keeping',
  },
];

interface SampleQuestionsProps {
  onSelect: (question: string, regulator: RegulatorFilter) => void;
  disabled?: boolean;
}

export function SampleQuestions({ onSelect, disabled = false }: SampleQuestionsProps) {
  return (
    <div className="mt-8">
      <p className="text-[11px] font-mono uppercase tracking-wider text-sage-dim mb-3.5">
        Suggested Questions
      </p>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {SAMPLE_QUESTIONS.map((item) => (
          <button
            key={item.q}
            type="button"
            disabled={disabled}
            onClick={() => onSelect(item.q, item.regulator)}
            className="group text-left p-4 rounded-md border border-charcoal-line bg-charcoal/80
                       hover:bg-charcoal-elevated hover:border-olive/60 transition-all duration-200
                       disabled:opacity-50 disabled:cursor-not-allowed flex items-start justify-between gap-3"
          >
            <div className="min-w-0">
              <span className="inline-block text-[10px] font-mono uppercase tracking-wider text-sage-dim group-hover:text-olive-light mb-1 transition-colors">
                {item.tag}
              </span>
              <p className="text-xs sm:text-[13px] text-sage-support group-hover:text-sage-ink leading-snug transition-colors">
                {item.q}
              </p>
            </div>
            <ArrowUpRight
              className="h-3.5 w-3.5 text-sage-muted group-hover:text-olive-light shrink-0 mt-1 transition-colors"
              strokeWidth={1.75}
            />
          </button>
        ))}
      </div>
    </div>
  );
}
