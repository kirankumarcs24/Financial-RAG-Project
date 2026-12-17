import React, { useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  ExternalLink,
  Layers,
  MapPin,
} from 'lucide-react';
import type {
  CompanyDataAvailability,
  CompanyDocumentRecord,
  CompanyProfile,
} from '../../types/company';

interface CompanyProfileHeaderProps {
  profile: CompanyProfile;
  availableDocuments: CompanyDocumentRecord[];
  dataAvailability?: CompanyDataAvailability;
}

export function CompanyProfileHeader({
  profile,
  availableDocuments,
  dataAvailability,
}: CompanyProfileHeaderProps) {
  const [showRegistryDetails, setShowRegistryDetails] = useState(false);
  const avail = dataAvailability ?? profile.data_availability;

  const hasFinancials = Boolean(avail?.financial_data_available);
  const reportsCount = avail?.indexed_documents_count ?? availableDocuments.length;
  const hasReports = Boolean(avail?.annual_reports_indexed || availableDocuments.length > 0);

  return (
    <section
      id="company-overview"
      aria-labelledby="company-profile-heading"
      className="surface-panel p-6 sm:p-8 space-y-6 scroll-mt-[88px]"
    >
      {/* Header Row */}
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
        <div className="space-y-2">
          <h2
            id="company-profile-heading"
            className="font-serif text-2xl sm:text-3xl font-normal text-sage-ink tracking-tight"
          >
            {profile.name}
          </h2>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs sm:text-sm text-sage-support">
            <span className="inline-flex items-center gap-1.5">
              <Layers className="w-3.5 h-3.5 text-olive-light" aria-hidden="true" />
              {profile.sector || 'Sector not listed'}
              {profile.industry ? ` · ${profile.industry}` : ''}
            </span>
            {profile.headquarters && (
              <span className="inline-flex items-center gap-1.5">
                <MapPin className="w-3.5 h-3.5 text-olive-light" aria-hidden="true" />
                {profile.headquarters}
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {profile.ir_website && (
            <a
              href={profile.ir_website}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-olive-secondary px-4 py-2 text-xs"
            >
              <span>Investor Relations Website</span>
              <ExternalLink className="w-3 h-3" aria-hidden="true" />
            </a>
          )}
        </div>
      </div>

      {/* Plain-English Business Description */}
      <div className="rounded-xl bg-obsidian border border-[#242820] p-5 space-y-2">
        <p className="text-xs font-medium text-sage-dim">What this company does</p>
        <p className="text-sm sm:text-[15px] leading-relaxed text-sage-body">
          {profile.overview}
        </p>
      </div>

      {/* Clear Distinction: Company Profile vs. Loaded Financial Information */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl bg-obsidian border border-[#242820] p-4 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-medium text-olive-light">
            <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>Company Profile Available</span>
          </div>
          <p className="text-xs sm:text-sm text-sage-support leading-relaxed">
            General business information, industry sector, and stock exchange symbol (
            <span className="text-sage-ink font-medium">{profile.symbol}</span>) are verified.
          </p>
        </div>

        <div className="rounded-xl bg-obsidian border border-[#242820] p-4 space-y-1.5">
          <div
            className={`flex items-center gap-2 text-xs font-medium ${
              hasFinancials || hasReports ? 'text-olive-light' : 'text-sage-support'
            }`}
          >
            {hasFinancials || hasReports ? (
              <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
            ) : (
              <Clock className="w-4 h-4 shrink-0" aria-hidden="true" />
            )}
            <span>Financial Data &amp; Annual Reports</span>
          </div>
          <p className="text-xs sm:text-sm text-sage-support leading-relaxed">
            {hasFinancials ? (
              <>
                Verified financial data for{' '}
                <span className="text-sage-ink font-medium">
                  {avail?.financial_years_count} year(s)
                </span>
                {avail?.last_available_fiscal_year ? ` (up to ${avail.last_available_fiscal_year})` : ''} and{' '}
                <span className="text-sage-ink font-medium">
                  {reportsCount} indexed annual {reportsCount === 1 ? 'report' : 'reports'}
                </span>{' '}
                are loaded below.
                {avail?.partial_report_coverage && avail.total_report_pages ? (
                  <>
                    {' '}
                    ({avail.dense_pages_indexed ?? avail.bm25_pages_indexed ?? 0} priority pages indexed
                    across {avail.total_report_pages} total report pages.)
                  </>
                ) : null}
              </>
            ) : hasReports ? (
              <>
                {reportsCount} official {reportsCount === 1 ? 'report is' : 'reports are'} indexed
                for Ask a Question, while structured multi-year financial figures have not been added yet.
              </>
            ) : (
              <>
                Financial data and annual reports have not been added for {profile.name} yet. You can
                upload an official PDF report in Official Sources below.
              </>
            )}
          </p>
        </div>
      </div>

      {/* Progressive Disclosure: Stock Exchange Identifiers & Provenance */}
      <div className="border-t border-[#22261E] pt-3">
        <button
          type="button"
          onClick={() => setShowRegistryDetails((prev) => !prev)}
          className="inline-flex items-center gap-1.5 text-xs text-sage-dim hover:text-olive-light transition-colors"
        >
          <span>
            {showRegistryDetails ? 'Hide' : 'Show'} exchange ticker codes &amp; profile source
          </span>
          {showRegistryDetails ? (
            <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
          ) : (
            <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
          )}
        </button>

        {showRegistryDetails && (
          <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="rounded-lg bg-obsidian px-3.5 py-2.5 border border-[#242820]">
              <p className="text-[11px] text-sage-dim">NSE Symbol</p>
              <p className="font-mono text-sage-ink mt-0.5">{profile.symbol}</p>
            </div>
            <div className="rounded-lg bg-obsidian px-3.5 py-2.5 border border-[#242820]">
              <p className="text-[11px] text-sage-dim">BSE Code</p>
              <p className="font-mono text-sage-ink mt-0.5">
                {profile.bse_code ?? 'Not listed'}
              </p>
            </div>
            <div className="rounded-lg bg-obsidian px-3.5 py-2.5 border border-[#242820]">
              <p className="text-[11px] text-sage-dim">ISIN</p>
              <p className="font-mono text-sage-ink mt-0.5">
                {profile.isin ?? 'Not listed'}
              </p>
            </div>
            <div className="rounded-lg bg-obsidian px-3.5 py-2.5 border border-[#242820]">
              <p className="text-[11px] text-sage-dim">Profile Source</p>
              <p className="text-sage-support mt-0.5 truncate" title={profile.source_name}>
                {profile.source_name}
              </p>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
