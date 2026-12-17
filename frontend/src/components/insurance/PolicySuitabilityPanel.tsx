import React, { useState } from 'react';
import { InsuranceChatThread } from './InsuranceChatThread';

interface PolicySuitabilityPanelProps {
  policyId: string;
  policyName: string;
}

const EXAMPLE_POLICY_QUESTIONS: string[] = [
  'Is this waiting period normal for health insurance?',
  'What are the main disadvantages or catches in this policy?',
  'How much do I pay on a ₹1,00,000 hospital claim under these rules?',
  'Is this policy suitable for my needs?',
  'What is missing or unclear in this policy PDF?',
];

export function PolicySuitabilityPanel({
  policyId,
  policyName,
}: PolicySuitabilityPanelProps) {
  const [userNeeds, setUserNeeds] = useState('');

  const needsBar = (
    <div>
      <label
        htmlFor="policy-user-needs"
        className="block text-[11px] font-mono uppercase tracking-wider text-sage-dim mb-1"
      >
        Your Needs or Priorities (Optional)
      </label>
      <input
        id="policy-user-needs"
        type="text"
        value={userNeeds}
        onChange={(e) => setUserNeeds(e.target.value)}
        placeholder="e.g., Family cover for senior parents with diabetes, low out-of-pocket charges"
        className="w-full rounded-lg bg-obsidian border border-charcoal-line focus:border-olive text-xs sm:text-sm text-sage-ink placeholder:text-sage-dim px-3.5 py-2.5"
      />
    </div>
  );

  return (
    <InsuranceChatThread
      key={policyId}
      title={`Ask About ${policyName}`}
      subtitle="Ask any question or multi-turn follow-up about your uploaded policy, compare terms against general insurance practice or IRDAI rules, or calculate out-of-pocket claim costs."
      placeholder="Ask about clauses, calculations, or follow-ups — e.g., What if one person uses ₹2 lakh? Or: Is this waiting period normal?"
      starterExamples={EXAMPLE_POLICY_QUESTIONS}
      policyId={policyId}
      policyName={policyName}
      userNeeds={userNeeds}
      headerExtra={needsBar}
    />
  );
}
