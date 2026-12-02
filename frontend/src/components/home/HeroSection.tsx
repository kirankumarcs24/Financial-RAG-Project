import React from 'react';
import { ChevronDown } from 'lucide-react';
import { scrollToSection } from '../../hooks/useActiveSection';

export function HeroSection() {
  return (
    <section
      id="home"
      className="relative min-h-[calc(100vh-72px)] flex flex-col justify-between bg-obsidian scroll-mt-[72px]"
    >
      {/* Top breathing space */}
      <div className="h-10 sm:h-14" aria-hidden="true" />

      {/* Centered Editorial Introduction */}
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-14 sm:py-24 text-center">
        <p className="section-kicker mb-6">
          Indian Financial Regulatory Intelligence
        </p>

        <h1 className="font-serif text-4xl sm:text-5xl md:text-6xl lg:text-[4.15rem] font-normal text-sage-ink leading-[1.12] tracking-tight mb-7">
          Uncover the Clarity Behind Every Regulation.
        </h1>

        <p className="font-sans text-base sm:text-lg text-sage-support leading-relaxed max-w-2xl mx-auto font-normal">
          Transforming complex regulatory information into accessible knowledge, meaningful insights, and clear
          explanations — empowering you to understand better and make informed decisions.
        </p>

        <div className="mt-11 flex flex-wrap items-center justify-center gap-4">
          <button
            type="button"
            onClick={() => scrollToSection('query')}
            className="btn-olive-primary px-7 py-3"
          >
            Ask a Regulatory Question
          </button>
          <button
            type="button"
            onClick={() => scrollToSection('library')}
            className="btn-olive-secondary px-7 py-3"
          >
            Explore the Library
          </button>
        </div>
      </div>

      {/* Subtle Scroll Indicator */}
      <div className="pb-10 flex justify-center">
        <button
          type="button"
          onClick={() => scrollToSection('query')}
          className="group inline-flex flex-col items-center gap-1.5 text-sage-dim hover:text-sage-ink transition-colors duration-200"
          aria-label="Scroll to Query section"
        >
          <span className="font-mono text-[10px] uppercase tracking-masthead">
            Scroll to Query
          </span>
          <ChevronDown
            className="h-4 w-4 text-olive-light group-hover:translate-y-0.5 transition-transform duration-200"
            strokeWidth={1.5}
          />
        </button>
      </div>
    </section>
  );
}
