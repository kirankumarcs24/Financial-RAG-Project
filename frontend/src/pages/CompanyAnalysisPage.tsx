import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, Building2, RefreshCw } from 'lucide-react';
import { getCompanyFinancials, getCompanyProfile } from '../api/companyClient';
import type {
  CompanyFinancialsResponse,
  CompanyProfile,
  CompanyProfileResponse,
} from '../types/company';
import type { SectionId } from '../hooks/useActiveSection';
import { Navbar } from '../components/layout/Navbar';
import { Footer } from '../components/layout/Footer';
import { CompanySearchBar } from '../components/company/CompanySearchBar';
import { CompanyProfileHeader } from '../components/company/CompanyProfileHeader';
import { FinancialTrendsPanel } from '../components/company/FinancialTrendsPanel';
import { AnnouncementsPanel } from '../components/company/AnnouncementsPanel';
import { CompanyDocumentsPanel } from '../components/company/CompanyDocumentsPanel';
import { CompanyAskPanel } from '../components/company/CompanyAskPanel';
import { IntelligenceReportPanel } from '../components/company/IntelligenceReportPanel';
import { Spinner } from '../components/ui/Spinner';

const SECTION_ROUTE_MAP: Record<SectionId, string> = {
  home: '/',
  query: '/ask',
  library: '/library',
  about: '/about',
};

const JOURNEY_JUMPS: { id: string; label: string }[] = [
  { id: 'company-overview', label: 'Overview' },
  { id: 'financial-performance', label: 'Financial Performance' },
  { id: 'ask-company', label: 'Ask a Question' },
  { id: 'company-summary', label: 'Company Summary' },
  { id: 'company-sources', label: 'Official Sources' },
];

export function CompanyAnalysisPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const urlSymbol = searchParams.get('symbol')?.trim().toUpperCase() || null;

  const [selectedSymbol, setSelectedSymbol] = useState<string | null>(urlSymbol);
  const [statementType, setStatementType] = useState<'consolidated' | 'standalone'>('consolidated');

  const [profileData, setProfileData] = useState<CompanyProfileResponse | null>(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);

  const [financials, setFinancials] = useState<CompanyFinancialsResponse | null>(null);
  const [financialsLoading, setFinancialsLoading] = useState(false);
  const [financialsError, setFinancialsError] = useState<string | null>(null);

  const [profileRefreshKey, setProfileRefreshKey] = useState(0);

  const handleNavigateRegulatorySection = (id: SectionId) => {
    navigate(SECTION_ROUTE_MAP[id]);
  };

  const handleDocumentUploaded = useCallback(() => {
    setProfileRefreshKey((k) => k + 1);
  }, []);

  useEffect(() => {
    if (urlSymbol && urlSymbol !== selectedSymbol) {
      setSelectedSymbol(urlSymbol);
    }
  }, [urlSymbol, selectedSymbol]);

  useEffect(() => {
    if (!selectedSymbol) {
      setProfileData(null);
      setProfileLoading(false);
      setProfileError(null);
      return;
    }

    const controller = new AbortController();
    setProfileLoading(true);
    setProfileError(null);

    getCompanyProfile(selectedSymbol, controller.signal)
      .then((res) => {
        setProfileData(res);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setProfileError(
          err instanceof Error ? err.message : 'Unable to load company overview.',
        );
        setProfileData(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setProfileLoading(false);
        }
      });

    return () => controller.abort();
  }, [selectedSymbol, profileRefreshKey]);

  useEffect(() => {
    if (!selectedSymbol) {
      setFinancials(null);
      setFinancialsLoading(false);
      setFinancialsError(null);
      return;
    }

    const controller = new AbortController();
    setFinancialsLoading(true);
    setFinancialsError(null);

    getCompanyFinancials(
      selectedSymbol,
      { statement_type: statementType },
      controller.signal,
    )
      .then((res) => {
        setFinancials(res);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setFinancialsError(
          err instanceof Error ? err.message : 'Unable to load financial numbers.',
        );
        setFinancials(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setFinancialsLoading(false);
        }
      });

    return () => controller.abort();
  }, [selectedSymbol, statementType, profileRefreshKey]);

  const handleSelectCompany = (company: CompanyProfile) => {
    setSelectedSymbol(company.symbol);
    setSearchParams({ symbol: company.symbol });
  };

  const fiscalYearsHint = financials?.statements.map((s) => s.fiscal_year) ?? [];

  const jumpToSection = (id: string) => {
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  return (
    <div className="min-h-screen flex flex-col overflow-x-hidden bg-obsidian text-sage-body selection:bg-olive/30 selection:text-sage-ink">
      <Navbar
        activeSection="home"
        activeRoute="company"
        onNavigateSection={handleNavigateRegulatorySection}
      />

      <main className="flex-1 max-w-5xl w-full min-w-0 mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-14 space-y-10">
        {/* Clear Introduction */}
        <header className="space-y-3 max-w-3xl">
          <p className="text-xs font-medium text-olive-light tracking-wide">
            Company Analysis
          </p>
          <h1 className="font-serif text-3xl sm:text-4xl lg:text-[2.65rem] font-normal text-sage-ink tracking-tight leading-[1.15]">
            Explore Indian Companies
          </h1>
          <p className="text-sm sm:text-base text-sage-support leading-relaxed">
            Choose a company to understand its business, review its financial performance, ask
            questions about its annual reports, and check official sources.
          </p>
        </header>

        {/* A. Find a Company */}
        <CompanySearchBar
          selectedSymbol={selectedSymbol}
          onSelectCompany={handleSelectCompany}
        />

        {/* Onboarding Empty State */}
        {!selectedSymbol && (
          <div className="surface-panel p-8 sm:p-10 text-center space-y-3">
            <Building2 className="w-6 h-6 text-olive-light mx-auto" aria-hidden="true" />
            <h2 className="font-serif text-xl sm:text-2xl font-normal text-sage-ink">
              Pick a company above to begin
            </h2>
            <p className="text-xs sm:text-sm text-sage-support max-w-xl mx-auto leading-relaxed">
              Select <span className="text-sage-ink">Infosys</span>,{' '}
              <span className="text-sage-ink">HDFC Bank</span>,{' '}
              <span className="text-sage-ink">Reliance</span>,{' '}
              <span className="text-sage-ink">Tata Motors</span>, or{' '}
              <span className="text-sage-ink">Sun Pharma</span> to review full financial results
              and indexed annual reports, or search any other listed company for its business profile.
            </p>
          </div>
        )}

        {/* Loading State */}
        {selectedSymbol && profileLoading && (
          <div className="surface-panel p-8 flex flex-col items-center justify-center gap-3 text-sage-support">
            <Spinner size="md" label="Loading company information" />
            <p className="text-xs sm:text-sm">
              Loading {selectedSymbol} details...
            </p>
          </div>
        )}

        {/* Connection / Profile Error Banner with Retry */}
        {selectedSymbol && !profileLoading && profileError && (
          <div
            role="alert"
            className="rounded-2xl bg-warning-bg border border-warning-border px-5 py-4 text-sm text-warning-text flex flex-col sm:flex-row sm:items-center justify-between gap-3"
          >
            <div className="flex items-start gap-3">
              <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-medium">Could not load {selectedSymbol} right now</p>
                <p className="text-xs sm:text-sm opacity-90">{profileError}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setProfileRefreshKey((k) => k + 1)}
              className="btn-olive-secondary px-4 py-2 text-xs shrink-0 self-start sm:self-auto"
            >
              <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Try Again</span>
            </button>
          </div>
        )}

        {/* Guided User Journey: B -> C -> D -> E -> F */}
        {selectedSymbol && !profileLoading && profileData && (
          <div className="space-y-8 min-w-0">
            {/* Simple Quick-Jump Navigation Strip */}
            <nav
              aria-label="Company analysis sections"
              className="flex flex-wrap items-center gap-2 rounded-xl bg-charcoal border border-[#22261E] px-4 py-3"
            >
              <span className="text-xs text-sage-dim mr-1">On this page:</span>
              {JOURNEY_JUMPS.map((jump) => (
                <button
                  key={jump.id}
                  type="button"
                  onClick={() => jumpToSection(jump.id)}
                  className="px-3 py-1 rounded-full bg-obsidian border border-[#2A2F24] hover:border-olive text-xs text-sage-support hover:text-sage-ink transition-colors"
                >
                  {jump.label}
                </button>
              ))}
            </nav>

            {/* B. Company Overview + Latest Company Updates */}
            <CompanyProfileHeader
              profile={profileData.profile}
              availableDocuments={profileData.available_documents}
              dataAvailability={profileData.data_availability}
            />

            <AnnouncementsPanel
              companyName={profileData.profile.name}
              announcements={profileData.announcements}
            />

            {/* C. Financial Performance */}
            <FinancialTrendsPanel
              financials={financials}
              loading={financialsLoading}
              error={financialsError}
              statementType={statementType}
              onChangeStatementType={setStatementType}
            />

            {/* D. Ask a Question */}
            <CompanyAskPanel
              key={`ask-${profileData.profile.symbol}`}
              symbol={profileData.profile.symbol}
              companyName={profileData.profile.name}
              availableDocuments={profileData.available_documents}
              fiscalYearsHint={fiscalYearsHint}
            />

            {/* E. Company Summary */}
            <IntelligenceReportPanel
              key={`report-${profileData.profile.symbol}-${statementType}`}
              symbol={profileData.profile.symbol}
              companyName={profileData.profile.name}
              statementType={statementType}
              hasSummaryData={Boolean(
                profileData.data_availability?.financial_data_available ||
                  profileData.data_availability?.annual_reports_indexed ||
                  profileData.available_documents.length > 0 ||
                  (financials?.statements.length ?? 0) > 0,
              )}
            />

            {/* F. Sources and Documents */}
            <CompanyDocumentsPanel
              key={`docs-${profileData.profile.symbol}`}
              symbol={profileData.profile.symbol}
              companyName={profileData.profile.name}
              availableDocuments={profileData.available_documents}
              acquisitionLogs={profileData.acquisition_logs}
              onDocumentUploaded={handleDocumentUploaded}
            />
          </div>
        )}
      </main>

      <Footer onNavigateSection={handleNavigateRegulatorySection} />
    </div>
  );
}
