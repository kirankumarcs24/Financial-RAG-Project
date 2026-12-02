import { useEffect, useState } from 'react';

export type SectionId = 'home' | 'query' | 'library' | 'about';

export const SECTIONS: { id: SectionId; label: string }[] = [
  { id: 'home', label: 'Home' },
  { id: 'query', label: 'Query' },
  { id: 'library', label: 'Regulatory Library' },
  { id: 'about', label: 'About' },
];

/**
 * Smoothly scrolls to a target section ID while respecting reduced-motion preferences.
 */
export function scrollToSection(id: SectionId) {
  const el = document.getElementById(id);
  if (!el) return;
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  el.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' });
}

/**
 * Tracks the currently active vertical section based on viewport scroll position.
 */
export function useActiveSection(defaultSection: SectionId = 'home'): SectionId {
  const [active, setActive] = useState<SectionId>(defaultSection);

  useEffect(() => {
    const handleScroll = () => {
      const scrollY = window.scrollY;
      const offset = 160; // account for sticky header height

      // If near the very bottom of the page, mark the last section active
      if (window.innerHeight + scrollY >= document.documentElement.scrollHeight - 48) {
        setActive('about');
        return;
      }

      let current: SectionId = 'home';
      for (const { id } of SECTIONS) {
        const el = document.getElementById(id);
        if (!el) continue;
        const top = el.getBoundingClientRect().top + scrollY;
        if (scrollY + offset >= top) {
          current = id;
        }
      }
      setActive(current);
    };

    handleScroll();
    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  return active;
}
