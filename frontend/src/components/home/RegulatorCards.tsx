import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Building2, TrendingUp, ShieldCheck } from 'lucide-react';

const REGULATORS = [
  {
    id: 'RBI',
    name: 'Reserve Bank of India',
    abbr: 'RBI',
    icon: Building2,
    description:
      "India's central bank and primary monetary authority. Regulates commercial banks, NBFCs, payment systems, and foreign exchange. Issues KYC directions, AML guidelines, and prudential norms.",
    color: 'border-blue-200 bg-blue-50/40',
    iconColor: 'text-blue-700',
    iconBg: 'bg-blue-50 border-blue-100',
    badgeColor: 'bg-blue-700 text-white',
    sampleQ: 'What are the customer due diligence requirements under RBI KYC directions?',
  },
  {
    id: 'SEBI',
    name: 'Securities and Exchange Board of India',
    abbr: 'SEBI',
    icon: TrendingUp,
    description:
      "Regulator for India's securities markets. Governs stock exchanges, listed companies, brokers, mutual funds, and investment advisors. The LODR regulations set disclosure and governance standards for listed entities.",
    color: 'border-emerald-200 bg-emerald-50/40',
    iconColor: 'text-emerald-700',
    iconBg: 'bg-emerald-50 border-emerald-100',
    badgeColor: 'bg-emerald-700 text-white',
    sampleQ: 'What are the disclosure requirements under SEBI LODR?',
  },
  {
    id: 'IRDAI',
    name: 'Insurance Regulatory and Development Authority of India',
    abbr: 'IRDAI',
    icon: ShieldCheck,
    description:
      "India's insurance sector regulator. Oversees life, general, and health insurance companies. Protects policyholders and sets product, solvency, and conduct standards for insurers operating in India.",
    color: 'border-violet-200 bg-violet-50/40',
    iconColor: 'text-violet-700',
    iconBg: 'bg-violet-50 border-violet-100',
    badgeColor: 'bg-violet-700 text-white',
    sampleQ: 'What protections are available to insurance policyholders under IRDAI regulations?',
  },
];

export function RegulatorCards() {
  const navigate = useNavigate();

  return (
    <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
      {/* Section header */}
      <div className="mb-10 max-w-2xl">
        <p className="section-label mb-2">Coverage</p>
        <h2 className="text-3xl font-semibold text-navy mb-3">
          Three Major Indian Financial Regulators
        </h2>
        <p className="text-gray-500 leading-relaxed">
          ReguLens indexes official regulatory documents from India's three primary financial
          regulatory authorities, enabling evidence-grounded research across the full regulatory
          landscape.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {REGULATORS.map((reg) => {
          const Icon = reg.icon;
          return (
            <div
              key={reg.id}
              className={`card-hover border ${reg.color} p-6 flex flex-col justify-between`}
            >
              <div>
                <div className="flex items-start justify-between mb-4">
                  <div className={`h-10 w-10 rounded border ${reg.iconBg} flex items-center justify-center`}>
                    <Icon className={`h-5 w-5 ${reg.iconColor}`} strokeWidth={1.5} />
                  </div>
                  <span className={`text-[10px] font-bold tracking-widest px-2 py-1 rounded ${reg.badgeColor}`}>
                    {reg.abbr}
                  </span>
                </div>

                <h3 className="font-semibold text-navy text-base mb-2 leading-snug">
                  {reg.name}
                </h3>
                <p className="text-gray-500 text-sm leading-relaxed mb-6">
                  {reg.description}
                </p>
              </div>

              <button
                type="button"
                onClick={() =>
                  navigate(`/ask?q=${encodeURIComponent(reg.sampleQ)}&regulator=${reg.id}`)
                }
                className="text-xs text-navy/70 hover:text-navy font-semibold
                           border border-navy/15 hover:border-navy/35 rounded
                           px-3 py-1.5 transition-colors self-start hover:bg-navy/5"
              >
                Explore sample query →
              </button>
            </div>
          );
        })}
      </div>
    </section>
  );
}
