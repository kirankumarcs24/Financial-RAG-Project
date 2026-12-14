import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Search,
} from 'lucide-react';
import { searchCompanies } from '../../api/companyClient';
import type { CompanyProfile } from '../../types/company';
import { Spinner } from '../ui/Spinner';

interface CompanySearchBarProps {
  selectedSymbol: string | null;
  onSelectCompany: (company: CompanyProfile) => void;
}

const PAGE_SIZE = 8;

const FEATURED_EXAMPLES: { label: string; symbol: string }[] = [
  { label: 'Infosys', symbol: 'INFY' },
  { label: 'HDFC Bank', symbol: 'HDFCBANK' },
  { label: 'Reliance', symbol: 'RELIANCE' },
  { label: 'Tata Motors', symbol: 'TATAMOTORS' },
  { label: 'Sun Pharma', symbol: 'SUNPHARMA' },
];

export function CompanySearchBar({
  selectedSymbol,
  onSelectCompany,
}: CompanySearchBarProps) {
  const [query, setQuery] = useState('');
  const [activeQuery, setActiveQuery] = useState('');
  const [selectedSector, setSelectedSector] = useState('ALL');
  const [offset, setOffset] = useState(0);

  const [results, setResults] = useState<CompanyProfile[]>([]);
  const [sectors, setSectors] = useState<string[]>([]);
  const [totalMatching, setTotalMatching] = useState(0);
  const [hasMore, setHasMore] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);

  const fetchCatalogue = useCallback(
    async (
      params: { q: string; sector: string; offset: number },
      signal?: AbortSignal,
    ) => {
      setLoading(true);
      setError(null);
      try {
        const data = await searchCompanies(
          {
            q: params.q || undefined,
            sector: params.sector,
            limit: PAGE_SIZE,
            offset: params.offset,
          },
          signal,
        );
        if (signal?.aborted) return;
        setResults(data.results);
        setTotalMatching(data.total_matching ?? data.total);
        setHasMore(Boolean(data.has_more));
        if (data.sectors && data.sectors.length > 0) {
          setSectors(data.sectors);
        }
      } catch (err) {
        if ((err as Error)?.name === 'AbortError') return;
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to load the company directory right now.',
        );
        setResults([]);
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
        }
      }
    },
    [],
  );

  useEffect(() => {
    const controller = new AbortController();
    void fetchCatalogue(
      { q: activeQuery, sector: selectedSector, offset },
      controller.signal,
    );
    return () => controller.abort();
  }, [activeQuery, selectedSector, offset, reloadNonce, fetchCatalogue]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setOffset(0);
    setActiveQuery(query.trim());
  };

  const handleReset = () => {
    setQuery('');
    setActiveQuery('');
    setSelectedSector('ALL');
    setOffset(0);
  };

  const handleQuickExample = async (example: { label: string; symbol: string }) => {
    setQuery(example.label);
    setSelectedSector('ALL');
    setOffset(0);
    setActiveQuery(example.symbol);

    try {
      const data = await searchCompanies({ q: example.symbol, limit: 5 });
      const exact = data.results.find(
        (c) => c.symbol.toUpperCase() === example.symbol.toUpperCase(),
      );
      if (exact) {
        onSelectCompany(exact);
      }
    } catch {
      // fetchCatalogue effect will display connection status clearly if offline
    }
  };

  const currentStart = totalMatching === 0 ? 0 : offset + 1;
  const currentEnd = offset + results.length;

  return (
    <section
      id="find-company"
      aria-labelledby="find-company-heading"
      className="surface-panel p-6 sm:p-8 space-y-5 scroll-mt-[88px]"
    >
      <div className="space-y-1.5">
        <p className="text-xs font-medium text-olive-light">Step 1 · Find a Company</p>
        <h2
          id="find-company-heading"
          className="font-serif text-2xl sm:text-[1.65rem] font-normal text-sage-ink"
        >
          Find a Company
        </h2>
        <p className="text-sm text-sage-support max-w-2xl">
          Search for an Indian listed company to understand its business and financial performance.
        </p>
      </div>

      {/* Prominent Search Bar + Simpler Sector Dropdown */}
      <form onSubmit={handleSubmit} className="flex flex-col md:flex-row gap-3">
        <div className="relative flex-1">
          <Search
            className="w-4 h-4 text-sage-dim absolute left-4 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by company name or symbol (e.g., Infosys, HDFC Bank, INFY)..."
            aria-label="Search for an Indian listed company"
            className="w-full bg-obsidian border border-[#303629] focus:border-olive rounded-xl pl-11 pr-4 py-3 text-sm text-sage-ink placeholder:text-sage-muted focus:outline-none transition-colors"
          />
        </div>

        {sectors.length > 0 && (
          <select
            value={selectedSector}
            onChange={(e) => {
              setSelectedSector(e.target.value);
              setOffset(0);
            }}
            aria-label="Filter by industry sector"
            className="bg-obsidian border border-[#303629] focus:border-olive rounded-xl px-3.5 py-3 text-xs sm:text-sm text-sage-ink focus:outline-none md:w-48"
          >
            <option value="ALL">All Sectors</option>
            {sectors.map((sector) => (
              <option key={sector} value={sector}>
                {sector}
              </option>
            ))}
          </select>
        )}

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="submit"
            disabled={loading}
            className="btn-olive-primary px-6 py-3 text-xs sm:text-sm"
          >
            {loading ? (
              <>
                <Spinner size="sm" />
                <span>Searching...</span>
              </>
            ) : (
              <>
                <span>Search</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </>
            )}
          </button>
          {(activeQuery || selectedSector !== 'ALL') && (
            <button
              type="button"
              onClick={handleReset}
              className="btn-olive-secondary px-4 py-3 text-xs"
            >
              Clear
            </button>
          )}
        </div>
      </form>

      {/* Popular Beginner Examples */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-sage-dim">Popular examples:</span>
        {FEATURED_EXAMPLES.map((ex) => {
          const isActive = selectedSymbol === ex.symbol;
          return (
            <button
              key={ex.symbol}
              type="button"
              onClick={() => void handleQuickExample(ex)}
              className={`px-3 py-1.5 rounded-full border text-xs transition-colors ${
                isActive
                  ? 'bg-olive text-obsidian border-olive font-medium'
                  : 'bg-obsidian border-[#2A2F24] text-sage-support hover:border-olive/60 hover:text-sage-ink'
              }`}
            >
              {ex.label}
            </button>
          );
        })}
      </div>

      {/* Clear Helpful Error Banner with Retry */}
      {error && (
        <div
          role="alert"
          className="rounded-xl bg-warning-bg border border-warning-border px-4 py-3.5 text-xs sm:text-sm text-warning-text flex flex-col sm:flex-row sm:items-center justify-between gap-3"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => setReloadNonce((n) => n + 1)}
            className="btn-olive-secondary px-3 py-1.5 text-xs shrink-0 self-start sm:self-auto"
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Try Again</span>
          </button>
        </div>
      )}

      {!loading && !error && results.length === 0 && (
        <div className="rounded-xl bg-obsidian border border-[#303629] px-4 py-5 text-sm text-sage-support">
          No company matched &ldquo;{activeQuery || query}&rdquo;
          {selectedSector !== 'ALL' ? ` in ${selectedSector}` : ''}. Try searching by company name (e.g., Infosys) or clearing your filter.
        </div>
      )}

      {/* Clean Search Result Cards */}
      {results.length > 0 && (
        <div className="space-y-3 pt-1">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-sage-dim">
            <span>
              Showing {currentStart}–{currentEnd} of {totalMatching}{' '}
              {totalMatching === 1 ? 'company' : 'companies'}
            </span>
            <span>Select any company to explore its profile and numbers</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {results.map((company) => {
              const isSelected = selectedSymbol === company.symbol;
              const avail = company.data_availability;
              const isFullReady = Boolean(
                avail?.financial_data_available || avail?.annual_reports_indexed,
              );

              return (
                <button
                  key={company.symbol}
                  type="button"
                  onClick={() => onSelectCompany(company)}
                  className={`w-full text-left rounded-xl border px-4 py-4 transition-all duration-200 flex items-center justify-between gap-3 ${
                    isSelected
                      ? 'bg-olive-wash border-olive text-sage-ink'
                      : 'bg-obsidian border-[#262B21] hover:border-olive/50 text-sage-body'
                  }`}
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <div
                      className={`mt-0.5 p-2 rounded-lg border shrink-0 ${
                        isSelected
                          ? 'bg-olive/15 border-olive/40 text-olive-light'
                          : 'bg-charcoal border-[#242820] text-sage-dim'
                      }`}
                    >
                      <Building2 className="w-4 h-4" aria-hidden="true" />
                    </div>
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-medium text-sm sm:text-[15px] text-sage-ink truncate">
                          {company.name}
                        </p>
                        <span className="text-[11px] font-mono text-olive-light">
                          {company.symbol}
                        </span>
                      </div>
                      <p className="text-xs text-sage-dim truncate">{company.sector}</p>
                      <div className="pt-0.5">
                        {isFullReady ? (
                          <span className="inline-flex items-center gap-1 text-[11px] text-olive-light">
                            <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                            Financial performance &amp; annual report available
                          </span>
                        ) : (
                          <span className="text-[11px] text-sage-dim">
                            Company profile only (financial data not added yet)
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  <span className="text-xs font-medium text-olive-light shrink-0">
                    {isSelected ? 'Selected' : 'View →'}
                  </span>
                </button>
              );
            })}
          </div>

          {(offset > 0 || hasMore) && (
            <div className="flex items-center justify-between pt-2">
              <button
                type="button"
                disabled={offset === 0 || loading}
                onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                className="btn-olive-secondary px-3.5 py-1.5 text-xs disabled:opacity-40"
              >
                <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Previous</span>
              </button>
              <span className="text-xs text-sage-dim">
                Page {Math.floor(offset / PAGE_SIZE) + 1} of{' '}
                {Math.max(1, Math.ceil(totalMatching / PAGE_SIZE))}
              </span>
              <button
                type="button"
                disabled={!hasMore || loading}
                onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                className="btn-olive-secondary px-3.5 py-1.5 text-xs disabled:opacity-40"
              >
                <span>Next</span>
                <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
