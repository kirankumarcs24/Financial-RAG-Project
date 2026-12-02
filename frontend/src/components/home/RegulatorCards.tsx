import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';

const REGULATORS = [
  {
    id: 'RBI',
    name: 'Reserve Bank of India',
    mandate: 'Banking Regulation & KYC Norms',
    description:
      'Central banking authority governing commercial banks and customer due diligence, identification, and record maintenance obligations.',
    sampleQ: 'What are the customer due diligence requirements under RBI KYC regulations?',
  },
  {
    id: 'SEBI',
    name: 'Securities and Exchange Board of India',
    mandate: 'Capital Markets & Corporate Disclosures',
    description:
      'Statutory regulator for listed companies, setting board governance, audit committee, and periodic disclosure standards.',
    sampleQ: 'What are the disclosure requirements under SEBI LODR regulations?',
  },
  {
    id: 'IRDAI',
    name: 'Insurance Regulatory and Development Authority',
    mandate: 'Policyholder Protection & Insurer Obligations',
    description:
      'Regulatory authority overseeing insurance providers, establishing policy transparency, claim settlement timelines, and grievance redressal.',
    sampleQ: 'What are the key obligations of insurers under IRDAI policyholder protection regulations?',
  },
];

export function RegulatorCards() {
  const navigate = useNavigate();

  return (
    <section className="bg-obsidian py-16">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {REGULATORS.map((reg) => (
            <div
              key={reg.id}
              className="surface-panel p-6 flex flex-col justify-between hover:border-olive/60 transition-colors"
            >
              <div>
                <span className="text-[10px] font-mono font-semibold uppercase tracking-wider px-2 py-0.5 border border-charcoal-line bg-obsidian text-sage-support rounded-sm">
                  {reg.id}
                </span>
                <h3 className="font-serif text-xl font-medium text-sage-ink mt-3 mb-1">
                  {reg.name}
                </h3>
                <p className="text-xs font-mono text-sage-dim mb-3">{reg.mandate}</p>
                <p className="text-xs text-sage-support leading-relaxed mb-4">{reg.description}</p>
              </div>
              <button
                type="button"
                onClick={() =>
                  navigate(`/ask?q=${encodeURIComponent(reg.sampleQ)}&regulator=${reg.id}`)
                }
                className="w-full pt-4 inline-flex items-center justify-between text-xs font-mono text-sage-support hover:text-olive-light uppercase tracking-wider transition-colors"
              >
                <span>Query {reg.id}</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
