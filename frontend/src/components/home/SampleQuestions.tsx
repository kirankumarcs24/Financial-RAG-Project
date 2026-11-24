import React from 'react';
import { useNavigate } from 'react-router-dom';
import { MessageSquare } from 'lucide-react';

export const SAMPLE_QUESTIONS = [
  {
    q: 'What are the customer due diligence requirements under RBI KYC directions?',
    regulator: 'RBI',
    tag: 'KYC / AML',
  },
  {
    q: 'What are the disclosure requirements for listed companies under SEBI LODR?',
    regulator: 'SEBI',
    tag: 'Disclosure',
  },
  {
    q: 'What protections are available to insurance policyholders under IRDAI regulations?',
    regulator: 'IRDAI',
    tag: 'Consumer Protection',
  },
  {
    q: 'What are the requirements for Customer Acceptance Policy under RBI KYC norms?',
    regulator: 'RBI',
    tag: 'KYC Policy',
  },
  {
    q: 'What are the board composition requirements for listed entities under SEBI?',
    regulator: 'SEBI',
    tag: 'Governance',
  },
  {
    q: 'What are the solvency margin requirements under IRDAI regulations?',
    regulator: 'IRDAI',
    tag: 'Solvency',
  },
];

const REGULATOR_COLORS: Record<string, string> = {
  RBI: 'bg-blue-50 text-blue-700 border-blue-100',
  SEBI: 'bg-emerald-50 text-emerald-700 border-emerald-100',
  IRDAI: 'bg-violet-50 text-violet-700 border-violet-100',
};

interface SampleQuestionsProps {
  limit?: number;
}

export function SampleQuestions({ limit }: SampleQuestionsProps) {
  const navigate = useNavigate();
  const questions = limit ? SAMPLE_QUESTIONS.slice(0, limit) : SAMPLE_QUESTIONS;

  return (
    <section className="bg-ivory-dark border-y border-ivory-darker">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14">
        <div className="flex items-center gap-2 mb-2">
          <MessageSquare className="h-4 w-4 text-gold" strokeWidth={1.5} />
          <p className="section-label">Sample Questions</p>
        </div>
        <h2 className="text-2xl font-semibold text-navy mb-8">
          Explore Regulatory Topics
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {questions.map(({ q, regulator, tag }) => (
            <button
              key={q}
              onClick={() =>
                navigate(`/ask?q=${encodeURIComponent(q)}&regulator=${regulator}`)
              }
              className="card-hover text-left p-4 group"
            >
              <div className="flex items-center gap-2 mb-2">
                <span
                  className={`text-[10px] font-semibold uppercase tracking-wider px-1.5 py-0.5 rounded border ${REGULATOR_COLORS[regulator]}`}
                >
                  {regulator}
                </span>
                <span className="text-[10px] text-gray-400">{tag}</span>
              </div>
              <p className="text-sm text-gray-700 leading-snug group-hover:text-navy transition-colors">
                {q}
              </p>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
