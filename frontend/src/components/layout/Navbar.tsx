import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Scale, Menu, X } from 'lucide-react';
import { HealthIndicator } from '../health/HealthIndicator';
import { SECTIONS, scrollToSection, type SectionId } from '../../hooks/useActiveSection';

interface NavbarProps {
  activeSection: SectionId;
  activeRoute?: 'regulatory' | 'company' | 'insurance';
  onNavigateSection?: (id: SectionId) => void;
}

export function Navbar({
  activeSection,
  activeRoute = 'regulatory',
  onNavigateSection,
}: NavbarProps) {
  const [menuOpen, setMenuOpen] = useState(false);

  const primarySections = SECTIONS.filter((s) => s.id !== 'about');
  const aboutSection = SECTIONS.find((s) => s.id === 'about');

  const handleNavClick = (id: SectionId) => {
    setMenuOpen(false);
    if (onNavigateSection) {
      onNavigateSection(id);
    } else {
      scrollToSection(id);
    }
  };

  const renderSectionLink = (item: { id: SectionId; label: string }, mobile = false) => {
    const isActive = activeRoute === 'regulatory' && activeSection === item.id;
    if (mobile) {
      return (
        <a
          key={item.id}
          href={`#${item.id}`}
          onClick={(e) => {
            e.preventDefault();
            handleNavClick(item.id);
          }}
          className={`px-3 py-2.5 text-xs font-medium uppercase tracking-wider rounded-sm transition-colors ${
            isActive
              ? 'bg-charcoal-elevated text-sage-ink border-l-2 border-olive font-semibold'
              : 'text-sage-support hover:text-olive-light hover:bg-charcoal-elevated/60'
          }`}
        >
          {item.label}
        </a>
      );
    }
    return (
      <a
        key={item.id}
        href={`#${item.id}`}
        onClick={(e) => {
          e.preventDefault();
          handleNavClick(item.id);
        }}
        aria-current={isActive ? 'page' : undefined}
        className={`relative px-2.5 xl:px-3.5 py-2 text-xs font-medium uppercase tracking-editorial transition-colors duration-200 whitespace-nowrap ${
          isActive ? 'text-sage-ink font-semibold' : 'text-sage-dim hover:text-olive-light'
        }`}
      >
        {item.label}
        <span
          className={`absolute left-2.5 right-2.5 xl:left-3.5 xl:right-3.5 bottom-0.5 h-[1.5px] transition-all duration-200 ${
            isActive ? 'bg-olive opacity-100' : 'bg-olive opacity-0'
          }`}
        />
      </a>
    );
  };

  return (
    <header className="sticky top-0 z-50 bg-obsidian/90 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between lg:grid lg:grid-cols-[1fr_auto_1fr] h-[72px] gap-4">
          {/* Left: Preserved Logo & ReguLens Wordmark */}
          <div className="flex items-center justify-start">
            <a
              href="#home"
              onClick={(e) => {
                e.preventDefault();
                handleNavClick('home');
              }}
              className="flex items-center gap-3 group focus-visible:outline-olive-light"
            >
              <div className="flex items-center justify-center h-10 w-10 border border-charcoal-line bg-charcoal text-sage-support group-hover:border-olive group-hover:text-olive-light transition-colors rounded-sm">
                <Scale className="h-5 w-5" strokeWidth={1.5} />
              </div>
              <div>
                <span className="font-serif text-2xl sm:text-[1.65rem] font-bold tracking-tight text-sage-ink leading-none block">
                  Regu<span className="text-olive-light font-normal italic">Lens</span>
                </span>
                <span className="block text-[9px] font-sans font-medium tracking-masthead uppercase text-sage-dim mt-1">
                  Regulatory Intelligence
                </span>
              </div>
            </a>
          </div>

          {/* Upper Centre: Horizontally Arranged Navigation (About strictly last) */}
          <nav
            className="hidden lg:flex items-center justify-center gap-1 xl:gap-2"
            aria-label="Primary navigation"
          >
            {primarySections.map((item) => renderSectionLink(item, false))}
            <Link
              to="/company"
              aria-current={activeRoute === 'company' ? 'page' : undefined}
              className={`relative px-2.5 xl:px-3.5 py-2 text-xs font-medium uppercase tracking-editorial transition-colors duration-200 whitespace-nowrap ${
                activeRoute === 'company'
                  ? 'text-sage-ink font-semibold'
                  : 'text-sage-dim hover:text-olive-light'
              }`}
            >
              Company Analysis
              <span
                className={`absolute left-2.5 right-2.5 xl:left-3.5 xl:right-3.5 bottom-0.5 h-[1.5px] transition-all duration-200 ${
                  activeRoute === 'company' ? 'bg-olive opacity-100' : 'bg-olive opacity-0'
                }`}
              />
            </Link>
            <Link
              to="/insurance"
              aria-current={activeRoute === 'insurance' ? 'page' : undefined}
              className={`relative px-2.5 xl:px-3.5 py-2 text-xs font-medium uppercase tracking-editorial transition-colors duration-200 whitespace-nowrap ${
                activeRoute === 'insurance'
                  ? 'text-sage-ink font-semibold'
                  : 'text-sage-dim hover:text-olive-light'
              }`}
            >
              Insurance Analysis
              <span
                className={`absolute left-2.5 right-2.5 xl:left-3.5 xl:right-3.5 bottom-0.5 h-[1.5px] transition-all duration-200 ${
                  activeRoute === 'insurance' ? 'bg-olive opacity-100' : 'bg-olive opacity-0'
                }`}
              />
            </Link>
            {aboutSection && renderSectionLink(aboutSection, false)}
          </nav>

          {/* Right: Quiet Balance & Service Status */}
          <div className="flex items-center justify-end gap-3">
            <div className="hidden sm:block">
              <HealthIndicator />
            </div>

            <button
              type="button"
              className="lg:hidden text-sage-support hover:text-sage-ink p-2 border border-charcoal-line rounded-sm bg-charcoal"
              onClick={() => setMenuOpen((o) => !o)}
              aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={menuOpen}
            >
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>
      </div>

      {/* Mobile & Tablet Navigation Drawer */}
      {menuOpen && (
        <div className="lg:hidden bg-charcoal px-4 py-4">
          <nav className="flex flex-col gap-1" aria-label="Mobile navigation">
            {primarySections.map((item) => renderSectionLink(item, true))}
            <Link
              to="/company"
              onClick={() => setMenuOpen(false)}
              className={`px-3 py-2.5 text-xs font-medium uppercase tracking-wider rounded-sm transition-colors ${
                activeRoute === 'company'
                  ? 'bg-charcoal-elevated text-sage-ink border-l-2 border-olive font-semibold'
                  : 'text-sage-support hover:text-olive-light hover:bg-charcoal-elevated/60'
              }`}
            >
              Company Analysis
            </Link>
            <Link
              to="/insurance"
              onClick={() => setMenuOpen(false)}
              className={`px-3 py-2.5 text-xs font-medium uppercase tracking-wider rounded-sm transition-colors ${
                activeRoute === 'insurance'
                  ? 'bg-charcoal-elevated text-sage-ink border-l-2 border-olive font-semibold'
                  : 'text-sage-support hover:text-olive-light hover:bg-charcoal-elevated/60'
              }`}
            >
              Insurance Analysis
            </Link>
            {aboutSection && renderSectionLink(aboutSection, true)}
            <div className="pt-3 mt-2 sm:hidden px-3">
              <HealthIndicator />
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}
