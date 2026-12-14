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
              Clear Answers Backed by Official Sources
            </h2>

            <div className="space-y-4 text-sm sm:text-base text-sage-support leading-relaxed">
              <p>
                Official financial rules and company annual reports are often hundreds of pages long
                and filled with technical terms. Checking a single rule, or knowing whether an old
                rule is still active today, can take hours of reading.
              </p>
              <p>
                ReguLens is an independent research project built to make rules from RBI, SEBI, and
                IRDAI — along with official filings from listed Indian companies — easier to search
                and understand in plain English.
              </p>
              <p>
                Every answer links back to the official document and page number where the information
                appears. Replaced rules stay clearly marked, and ReguLens tells you plainly whenever
                the loaded documents do not cover your question.
              </p>
            </div>
          </div>

          {/* Right Principles & Academic Notice */}
          <div className="lg:col-span-5 space-y-6 lg:pt-8">
            <div className="space-y-5">
              <div>
                <h3 className="font-serif text-lg text-sage-ink mb-1">
                  Answers From Official Sources
                </h3>
                <p className="text-xs sm:text-sm text-sage-dim leading-relaxed">
                  Every statement includes clickable source references showing the official document
                  and exact page numbers so you can check the original wording yourself.
                </p>
              </div>

              <div>
                <h3 className="font-serif text-lg text-sage-ink mb-1">
                  Current vs. Replaced Rules
                </h3>
                <p className="text-xs sm:text-sm text-sage-dim leading-relaxed">
                  Outdated regulations are left out of normal searches by default and clearly marked as
                  inactive when you choose to compare past rules.
                </p>
              </div>

              <div>
                <h3 className="font-serif text-lg text-sage-ink mb-1">
                  Honest Missing-Data Notices
                </h3>
                <p className="text-xs sm:text-sm text-sage-dim leading-relaxed">
                  When an official report or regulation does not answer your question, ReguLens says
                  so instead of guessing.
                </p>
              </div>
            </div>

            <div className="bg-charcoal rounded-md p-4 text-xs text-sage-dim leading-relaxed">
              <span className="font-mono uppercase tracking-wider text-olive-light block mb-1">
                Academic Project Notice
              </span>
              ReguLens is an independent academic prototype built for education and research. It is
              not affiliated with RBI, SEBI, or IRDAI, and does not provide legal, regulatory, or
              investment advice.
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
