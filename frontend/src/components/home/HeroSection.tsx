import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, ArrowRight, Shield, History } from 'lucide-react';
import type { RegulatorFilter } from '../../types/api';

const SAMPLE_QUESTIONS = [
  'What are the customer due diligence requirements under RBI KYC directions?',
  'What are the disclosure requirements under SEBI LODR?',
  'What protections are available to insurance policyholders under IRDAI regulations?',
];

const REGULATOR_OPTIONS: { value: RegulatorFilter; label: string }[] = [
  { value: 'ALL', label: 'All Regulators' },
  { value: 'RBI', label: 'RBI' },
  { value: 'SEBI', label: 'SEBI' },
  { value: 'IRDAI', label: 'IRDAI' },
];

export function HeroSection() {
  const navigate = useNavigate();
  const [question, setQuestion] = useState('');
  const [regulator, setRegulator] = useState<RegulatorFilter>('ALL');
  const [includeWithdrawn, setIncludeWithdrawn] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = question.trim();
    if (!q) return;

    const params = new URLSearchParams();
    params.set('q', q);
    if (regulator !== 'ALL') params.set('regulator', regulator);
    if (includeWithdrawn) params.set('withdrawn', 'true');

    navigate(`/ask?${params.toString()}`);
  };

  const handleSample = (q: string) => {
    const params = new URLSearchParams();
    params.set('q', q);
    if (regulator !== 'ALL') params.set('regulator', regulator);
    if (includeWithdrawn) params.set('withdrawn', 'true');

    navigate(`/ask?${params.toString()}`);
  };

  return (
    <section className="relative overflow-hidden bg-navy">
      {/* Subtle geometric background texture */}
      <div
        aria-hidden
        className="absolute inset-0 opacity-[0.03]"
        style={{
          backgroundImage:
            'repeating-linear-gradient(45deg, #fff 0, #fff 1px, transparent 0, transparent 50%)',
          backgroundSize: '24px 24px',
        }}
      />
      {/* Gold accent line at the very top */}
      <div className="absolute top-0 left-0 right-0 h-0.5 bg-gradient-to-r from-transparent via-gold to-transparent opacity-60" />

      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-20 pb-24">
        {/* Eyebrow */}
        <div className="flex items-center gap-2 mb-6">
          <Shield className="h-4 w-4 text-gold opacity-70" strokeWidth={1.5} />
          <span className="text-gold/70 text-xs font-semibold uppercase tracking-widest">
            Indian Financial Regulatory Intelligence
          </span>
        </div>

        {/* Headline */}
        <h1 className="text-4xl sm:text-5xl lg:text-[3.4rem] font-bold text-white leading-[1.12] tracking-tight max-w-3xl mb-5">
          Navigate{' '}
          <span className="text-gold-light">India's Financial Regulations</span>{' '}
          with Evidence.
        </h1>

        {/* Subheading */}
        <p className="text-white/60 text-lg sm:text-xl leading-relaxed max-w-2xl mb-8">
          Ask complex regulatory questions and explore answers grounded in official{' '}
          <span className="text-white/80 font-medium">RBI</span>,{' '}
          <span className="text-white/80 font-medium">SEBI</span> and{' '}
          <span className="text-white/80 font-medium">IRDAI</span> documents.
          Every assertion is cited. Every source is disclosed.
        </p>

        {/* Search form */}
        <form onSubmit={handleSubmit} className="max-w-3xl bg-white/5 border border-white/10 rounded-xl p-4 sm:p-5 backdrop-blur-sm">
          {/* Regulator filters */}
          <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] font-semibold text-white/40 uppercase tracking-wider mr-1">
                Filter:
              </span>
              {REGULATOR_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setRegulator(opt.value)}
                  className={`px-3 py-1 rounded text-xs font-semibold transition-all duration-150 ${
                    regulator === opt.value
                      ? 'bg-gold text-navy font-bold shadow-sm'
                      : 'bg-white/8 text-white/70 hover:bg-white/15 hover:text-white border border-white/10'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {/* Optional historical document toggle */}
            <label className="flex items-center gap-2 cursor-pointer select-none text-xs text-white/60 hover:text-white/90 transition-colors">
              <input
                type="checkbox"
                checked={includeWithdrawn}
                onChange={(e) => setIncludeWithdrawn(e.target.checked)}
                className="h-3.5 w-3.5 accent-gold cursor-pointer rounded"
              />
              <span className="flex items-center gap-1">
                <History className="h-3 w-3 text-gold/80" />
                Include withdrawn regulations
              </span>
            </label>
          </div>

          {/* Input box */}
          <div className="relative">
            <Search
              className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-white/30"
              strokeWidth={1.5}
            />
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about Customer Due Diligence, LODR compliance, policyholder rights..."
              className="w-full bg-white/8 border border-white/15 text-white placeholder-white/35
                         rounded-lg pl-12 pr-36 py-3.5 text-sm sm:text-base
                         focus:outline-none focus:border-gold/60 focus:bg-white/12
                         transition-all duration-200"
              aria-label="Regulatory question"
            />
            <button
              type="submit"
              disabled={!question.trim()}
              className="absolute right-2 top-1/2 -translate-y-1/2
                         flex items-center gap-1.5 bg-gold hover:bg-gold-light
                         disabled:opacity-40 disabled:cursor-not-allowed
                         text-navy font-semibold px-4 py-2 rounded
                         text-sm transition-colors duration-150 shadow-sm"
            >
              Search
              <ArrowRight className="h-3.5 w-3.5" strokeWidth={2.5} />
            </button>
          </div>

          {/* Sample questions */}
          <div className="mt-4 flex flex-col sm:flex-row flex-wrap gap-2 items-start sm:items-center">
            <span className="text-white/40 text-xs font-medium shrink-0">Sample queries:</span>
            {SAMPLE_QUESTIONS.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => handleSample(q)}
                className="text-left text-xs text-white/60 hover:text-white
                           border border-white/10 hover:border-white/25
                           rounded px-2.5 py-1 transition-all duration-150
                           hover:bg-white/10"
              >
                {q}
              </button>
            ))}
          </div>
        </form>
      </div>
    </section>
  );
}
