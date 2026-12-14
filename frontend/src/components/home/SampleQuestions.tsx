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
    q: 'What documents does a bank need to verify my identity (KYC)?',
    regulator: 'RBI',
    tag: 'RBI · Bank KYC Rules',
  },
  {
    q: 'What important updates must listed companies share with investors?',
    regulator: 'SEBI',
    tag: 'SEBI · Company Disclosures',
  },
  {
    q: 'What protections do insurance customers have when making a claim?',
    regulator: 'IRDAI',
    tag: 'IRDAI · Policyholder Rights',
  },
  {
    q: 'How must banks safely keep customer records and update KYC details?',
    regulator: 'RBI',
    tag: 'RBI · Customer Records',
  },
];

interface SampleQuestionsProps {
  onSelect: (question: string, regulator: RegulatorFilter) => void;
  disabled?: boolean;
}

export function SampleQuestions({ onSelect, disabled = false }: SampleQuestionsProps) {
  return (
    <div className="mt-8">
      <p className="text-xs font-medium text-sage-dim mb-3">
        Not sure what to ask? Try a beginner question:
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
              <span className="inline-block text-[11px] font-medium text-olive-light mb-1 transition-colors">
                {item.tag}
              </span>
              <p className="text-xs sm:text-sm text-sage-support group-hover:text-sage-ink leading-snug transition-colors">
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
