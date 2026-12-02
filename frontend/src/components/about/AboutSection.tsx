import React from 'react';
import { useScrollReveal } from '../../hooks/useScrollReveal';

export function AboutSection() {
  const { ref: revealRef, visible } = useScrollReveal<HTMLElement>(0.05);

  return (
    <section
      id="about"
      ref={revealRef}
      className={`reveal-section ${visible ? 'is-visible' : ''} bg-obsidian py-24 sm:py-32 scroll-mt-[72px]`}
    >
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-16 items-start">
          {/* Left Narrative Column */}
          <div className="lg:col-span-7">
            <p className="section-kicker mb-2.5">About ReguLens</p>
            <h2 className="font-serif text-3xl sm:text-4xl font-normal text-sage-ink tracking-tight mb-6">
              Clarity Built on Verifiable Regulatory Sources
            </h2>

            <div className="space-y-4 text-sm sm:text-base text-sage-support leading-relaxed">
              <p>
                Indian financial regulations span hundreds of pages of dense master directions,
                consolidated circulars, and statutory notifications across multiple authorities.
                Finding a specific compliance rule — and knowing whether a directive is still in force
                or has been superseded — often requires tedious manual cross-referencing.
              </p>
              <p>
                ReguLens was developed as an independent research project to make official
                regulatory knowledge from the Reserve Bank of India (RBI), the Securities and Exchange
                Board of India (SEBI), and the Insurance Regulatory and Development Authority of India
                (IRDAI) clear, searchable, and accountable.
              </p>
              <p>
                Rather than offering unsupported general answers, ReguLens ties every explanation
                directly to the underlying regulatory document, section, and page number — flagging
                withdrawn rules clearly and abstaining whenever official sources do not support an answer.
              </p>
            </div>
          </div>

          {/* Right Editorial Principles & Academic Notice */}
          <div className="lg:col-span-5 space-y-6 lg:pt-8">
            <div className="space-y-5">
              <div>
                <h3 className="font-serif text-lg text-sage-ink mb-1">
                  Source-Supported Explanations
                </h3>
                <p className="text-xs sm:text-sm text-sage-dim leading-relaxed">
                  Every response presents inline references linked to the exact regulatory passage and
                  page numbers so readers can verify compliance rules directly.
                </p>
              </div>

              <div>
                <h3 className="font-serif text-lg text-sage-ink mb-1">
                  Active vs. Withdrawn Safeguards
                </h3>
                <p className="text-xs sm:text-sm text-sage-dim leading-relaxed">
                  Superseded regulations are excluded from active searches by default and clearly
                  marked whenever accessed for historical comparison.
                </p>
              </div>

              <div>
                <h3 className="font-serif text-lg text-sage-ink mb-1">
                  Honest Boundaries
                </h3>
                <p className="text-xs sm:text-sm text-sage-dim leading-relaxed">
                  When the official documents in the library do not address a topic, ReguLens states
                  that clearly instead of guessing.
                </p>
              </div>
            </div>

            <div className="bg-charcoal rounded-md p-4 text-xs text-sage-dim leading-relaxed">
              <span className="font-mono uppercase tracking-wider text-olive-light block mb-1">
                Scope &amp; Disclaimer
              </span>
              ReguLens is an independent academic prototype created for educational and research
              purposes. It is not affiliated with RBI, SEBI, or IRDAI, and its outputs do not
              constitute formal legal or compliance advice.
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
