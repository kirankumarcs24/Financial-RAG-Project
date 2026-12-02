import React, { useCallback, useEffect, useState } from 'react';
import { Navbar } from '../components/layout/Navbar';
import { Footer } from '../components/layout/Footer';
import { HeroSection } from '../components/home/HeroSection';
import { QuerySection, type PendingLibraryQuery } from '../components/query/QuerySection';
import { RegulatoryLibrarySection } from '../components/library/RegulatoryLibrarySection';
import { AboutSection } from '../components/about/AboutSection';
import { scrollToSection, useActiveSection, type SectionId } from '../hooks/useActiveSection';
import type { RegulatorFilter } from '../types/api';

interface HomePageProps {
  initialSection?: SectionId;
}

export function HomePage({ initialSection = 'home' }: HomePageProps) {
  const activeSection = useActiveSection(initialSection);
  const [pendingQuery, setPendingQuery] = useState<PendingLibraryQuery | null>(null);

  // Support direct route navigation (/ask, /library, /about) by scrolling to the target section
  useEffect(() => {
    if (initialSection !== 'home') {
      const timer = setTimeout(() => {
        scrollToSection(initialSection);
      }, 60);
      return () => clearTimeout(timer);
    }
  }, [initialSection]);

  const handleNavigateSection = useCallback((id: SectionId) => {
    scrollToSection(id);
  }, []);

  const handleQueryFromLibrary = useCallback(
    (question: string, regulator: RegulatorFilter, includeWithdrawn: boolean) => {
      setPendingQuery({
        question,
        regulator,
        includeWithdrawn,
        nonce: Date.now(),
      });
      scrollToSection('query');
    },
    [],
  );

  return (
    <div className="min-h-screen flex flex-col bg-obsidian text-sage-ink">
      <Navbar activeSection={activeSection} onNavigateSection={handleNavigateSection} />
      <main className="flex-1">
        <HeroSection />
        <QuerySection pendingQuery={pendingQuery} />
        <RegulatoryLibrarySection onQueryDocument={handleQueryFromLibrary} />
        <AboutSection />
      </main>
      <Footer onNavigateSection={handleNavigateSection} />
    </div>
  );
}
