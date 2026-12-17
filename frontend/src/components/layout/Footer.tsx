import React from 'react';
import { Link } from 'react-router-dom';
import { Scale, ExternalLink } from 'lucide-react';
import { SECTIONS, scrollToSection, type SectionId } from '../../hooks/useActiveSection';

interface FooterProps {
  onNavigateSection?: (id: SectionId) => void;
}

export function Footer({ onNavigateSection }: FooterProps) {
  const handleNav = (id: SectionId) => {
    if (onNavigateSection) {
      onNavigateSection(id);
    } else {
      scrollToSection(id);
    }
  };

  return (
    <footer className="bg-obsidian-soft text-sage-support pt-16 pb-12">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8 pb-10">
          {/* Brand Colophon — Preserved Logo & Wordmark */}
          <div className="md:col-span-2">
            <div className="flex items-center gap-3 mb-3">
              <div className="flex items-center justify-center h-9 w-9 border border-charcoal-line bg-charcoal text-sage-support rounded-sm">
                <Scale className="h-4 w-4" strokeWidth={1.5} />
              </div>
              <div>
                <span className="font-serif text-xl font-bold tracking-tight text-sage-ink leading-none">
                  Regu<span className="text-olive-light font-normal italic">Lens</span>
                </span>
                <span className="block text-[9px] font-sans uppercase tracking-masthead text-sage-dim mt-0.5">
                  Indian Financial Regulatory Intelligence
                </span>
              </div>
            </div>
            <p className="text-sage-dim text-xs leading-relaxed max-w-md mt-3">
              Plain-English answers from official RBI, SEBI, and IRDAI documents, alongside verified
              financial results and annual report search for listed Indian companies.
            </p>
          </div>

          {/* Section Navigation (About strictly last) */}
          <div>
            <p className="text-sage-support text-[10px] font-mono font-semibold uppercase tracking-widest mb-3">
              Sections
            </p>
            <ul className="space-y-2">
              {SECTIONS.filter((sec) => sec.id !== 'about').map((sec) => (
                <li key={sec.id}>
                  <a
                    href={`#${sec.id}`}
                    onClick={(e) => {
                      e.preventDefault();
                      handleNav(sec.id);
                    }}
                    className="text-sage-dim hover:text-olive-light text-xs tracking-wide transition-colors"
                  >
                    {sec.label}
                  </a>
                </li>
              ))}
              <li>
                <Link
                  to="/company"
                  className="text-sage-dim hover:text-olive-light text-xs tracking-wide transition-colors"
                >
                  Company Analysis
                </Link>
              </li>
              <li>
                <Link
                  to="/insurance"
                  className="text-sage-dim hover:text-olive-light text-xs tracking-wide transition-colors"
                >
                  Insurance Analysis
                </Link>
              </li>
              <li>
                <a
                  href="#about"
                  onClick={(e) => {
                    e.preventDefault();
                    handleNav('about');
                  }}
                  className="text-sage-dim hover:text-olive-light text-xs tracking-wide transition-colors"
                >
                  About
                </a>
              </li>
            </ul>
          </div>

          {/* Official Regulators */}
          <div>
            <p className="text-sage-support text-[10px] font-mono font-semibold uppercase tracking-widest mb-3">
              Official Authorities
            </p>
            <ul className="space-y-2">
              {[
                ['Reserve Bank of India', 'https://www.rbi.org.in'],
                ['Securities and Exchange Board of India', 'https://www.sebi.gov.in'],
                ['Insurance Regulatory and Development Authority', 'https://www.irdai.gov.in'],
              ].map(([label, href]) => (
                <li key={href}>
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 text-sage-dim hover:text-olive-light text-xs transition-colors"
                  >
                    {label}
                    <ExternalLink className="h-3 w-3 opacity-60 shrink-0" />
                  </a>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="pt-6 flex flex-col sm:flex-row items-center justify-between gap-3 text-[11px] text-sage-dim">
          <p>
            Independent academic research prototype · Not legal advice · Not affiliated with RBI, SEBI, or IRDAI.
          </p>
          <p className="font-mono text-sage-muted">
            Always verify important decisions with official sources ·{' '}
            <Link to="/admin/sources" className="hover:text-olive-light underline underline-offset-2">
              Source Manager
            </Link>
          </p>
        </div>
      </div>
    </footer>
  );
}
