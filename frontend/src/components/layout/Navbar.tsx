import React, { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { Scale, Menu, X, Search } from 'lucide-react';
import { HealthIndicator } from '../health/HealthIndicator';

const NAV_LINKS = [
  { to: '/',             label: 'Home' },
  { to: '/ask',          label: 'Ask ReguLens' },
  { to: '/library',      label: 'Document Library' },
  { to: '/how-it-works', label: 'How It Works' },
  { to: '/about',        label: 'About' },
];

export function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const navigate = useNavigate();

  return (
    <header className="bg-navy sticky top-0 z-50 shadow-panel">
      {/* Top meta bar */}
      <div className="border-b border-white/5 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto flex items-center justify-between h-7">
          <span className="text-[10px] text-white/40 tracking-wide truncate">
            Academic Research Prototype · Not legal advice · Not affiliated with RBI, SEBI or IRDAI
          </span>
          <HealthIndicator />
        </div>
      </div>

      {/* Main navbar */}
      <div className="px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto flex items-center justify-between h-14">
          {/* Brand */}
          <Link to="/" className="flex items-center gap-2.5 group">
            <div className="flex items-center justify-center h-8 w-8 rounded-lg bg-gold/15 border border-gold/25 group-hover:bg-gold/25 transition-colors">
              <Scale className="h-4 w-4 text-gold-light" strokeWidth={1.5} />
            </div>
            <div>
              <span className="text-white font-semibold text-lg leading-none tracking-tight">
                Regu<span className="text-gold-light">Lens</span>
              </span>
              <div className="text-[9px] text-white/40 tracking-widest uppercase leading-none mt-0.5">
                Regulatory Intelligence
              </div>
            </div>
          </Link>

          {/* Desktop nav */}
          <nav className="hidden md:flex items-center gap-1" aria-label="Primary navigation">
            {NAV_LINKS.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.to === '/'}
                className={({ isActive }) =>
                  `px-3.5 py-1.5 rounded text-sm font-medium transition-colors duration-150 ${
                    isActive
                      ? 'text-gold-light bg-white/10 font-semibold'
                      : 'text-white/70 hover:text-white hover:bg-white/6'
                  }`
                }
              >
                {link.label}
              </NavLink>
            ))}
          </nav>

          {/* Desktop CTA */}
          <div className="hidden md:flex items-center gap-3">
            <button
              onClick={() => navigate('/ask')}
              className="flex items-center gap-1.5 bg-gold hover:bg-gold-light text-navy
                         px-4 py-1.5 rounded text-sm font-semibold transition-colors duration-150 shadow-sm"
            >
              <Search className="h-3.5 w-3.5" strokeWidth={2.5} />
              Ask a Question
            </button>
          </div>

          {/* Mobile hamburger */}
          <button
            className="md:hidden text-white/70 hover:text-white p-1.5"
            onClick={() => setMenuOpen((o) => !o)}
            aria-label={menuOpen ? 'Close menu' : 'Open menu'}
          >
            {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile menu */}
      {menuOpen && (
        <div className="md:hidden border-t border-white/8 bg-navy-light shadow-xl">
          <nav className="px-4 py-3 flex flex-col gap-1">
            {NAV_LINKS.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.to === '/'}
                onClick={() => setMenuOpen(false)}
                className={({ isActive }) =>
                  `px-3 py-2 rounded text-sm font-medium transition-colors ${
                    isActive
                      ? 'text-gold-light bg-white/10 font-semibold'
                      : 'text-white/70 hover:text-white hover:bg-white/5'
                  }`
                }
              >
                {link.label}
              </NavLink>
            ))}
            <button
              onClick={() => { setMenuOpen(false); navigate('/ask'); }}
              className="mt-2 flex items-center justify-center gap-1.5 bg-gold text-navy
                         px-4 py-2 rounded text-sm font-semibold"
            >
              <Search className="h-3.5 w-3.5" strokeWidth={2.5} />
              Ask a Question
            </button>
          </nav>
        </div>
      )}
    </header>
  );
}
