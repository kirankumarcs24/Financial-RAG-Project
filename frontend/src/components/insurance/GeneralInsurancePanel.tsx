import React, { useState } from 'react';
import type { InsurancePolicyCategory, UploadedPolicySummary } from '../../types/insurance';
import { InsuranceChatThread } from './InsuranceChatThread';

const CATEGORY_OPTIONS: { id: InsurancePolicyCategory | 'all'; label: string }[] = [
  { id: 'all', label: 'All Insurance Topics' },
  { id: 'health', label: 'Health' },
  { id: 'term', label: 'Term Life' },
  { id: 'life', label: 'Life & Savings' },
  { id: 'motor', label: 'Motor' },
  { id: 'travel', label: 'Travel' },
  { id: 'home', label: 'Home & Property' },
  { id: 'business', label: 'Business & Cyber' },
];

const EXAMPLE_GENERAL_QUESTIONS: string[] = [
  'What is a family floater policy?',
  'What is the difference between third-party and comprehensive motor insurance?',
  'What does international travel insurance usually cover?',
  'My insurance company rejected my claim — what steps can I take?',
  'Can I have two health insurance policies and use both?',
];

interface GeneralInsurancePanelProps {
  activePolicy?: UploadedPolicySummary | null;
}

export function GeneralInsurancePanel({ activePolicy = null }: GeneralInsurancePanelProps) {
  const [category, setCategory] = useState<InsurancePolicyCategory | 'all'>('all');

  const categoryFilterHeader = (
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-[11px] font-mono uppercase tracking-wider text-sage-dim mr-1">
        Topic Focus (Optional):
      </span>
      {CATEGORY_OPTIONS.map((opt) => (
        <button
          key={opt.id}
          type="button"
          onClick={() => setCategory(opt.id)}
          className={`px-3 py-1 rounded-full text-xs font-medium border transition-colors ${
            category === opt.id
              ? 'bg-olive text-obsidian border-olive font-semibold'
              : 'bg-obsidian text-sage-support border-charcoal-line hover:border-olive/60'
          }`}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );

  return (
    <section aria-labelledby="general-insurance-heading" className="space-y-6">
      <InsuranceChatThread
        title="Ask the Insurance Assistant"
        subtitle="Ask anything about any type of insurance — health, life, term, motor, travel, home, business, claims, purchase comparisons, or real-life situations — and follow up naturally."
        placeholder="Ask any insurance question or describe your situation (e.g., What should we compare for elderly parents? What if I miss a premium?)…"
        starterExamples={EXAMPLE_GENERAL_QUESTIONS}
        policyId={activePolicy?.policy_id ?? null}
        policyName={activePolicy?.policy_name ?? null}
        policyCategory={category === 'all' ? null : category}
        headerExtra={categoryFilterHeader}
      />
    </section>
  );
}
