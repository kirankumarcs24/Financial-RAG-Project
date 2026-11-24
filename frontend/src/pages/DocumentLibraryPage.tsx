import React, { useState } from 'react';
import { FileText, AlertTriangle, ChevronDown, ChevronUp, BookOpen, Layers } from 'lucide-react';
import { Badge } from '../components/ui/Badge';
import { Link } from 'react-router-dom';

/** Real document metadata derived from actual processed PDFs and chunk files. */
const DOCUMENTS = [
  {
    id: 'rbi_kyc_commercial_banks_2025',
    regulator: 'RBI' as const,
    title: 'Reserve Bank of India (Commercial Banks — Know Your Customer) Directions, 2025',
    shortTitle: 'RBI KYC Directions, 2025',
    reference_number: 'RBI/DOR/2025-26/169',
    doc_type: 'Directions',
    status: 'active' as const,
    publication_date: 'November 28, 2025',
    last_updated: 'October 1, 2026',
    page_count: 101,
    child_chunks: 549,
    parent_chunks: 167,
    description:
      'Comprehensive directions governing Know Your Customer (KYC) and Anti-Money Laundering (AML) obligations for commercial banks. Covers customer acceptance policy, customer identification, risk categorisation, and ongoing monitoring requirements.',
  },
  {
    id: 'rbi_kyc_md_2016_withdrawn',
    regulator: 'RBI' as const,
    title: 'Master Direction — Know Your Customer (KYC) Direction, 2016',
    shortTitle: 'RBI KYC Master Direction, 2016',
    reference_number: 'RBI/DBR/2015-16/18',
    doc_type: 'Master Direction',
    status: 'withdrawn' as const,
    publication_date: 'February 25, 2016',
    last_updated: 'Superseded 2025',
    page_count: 107,
    child_chunks: 625,
    parent_chunks: 410,
    description:
      'Historical KYC Master Direction issued in 2016. This document has been withdrawn and superseded by the 2025 Commercial Banks KYC Directions. It is included for comparative historical research only and must not be treated as current or enforceable law.',
  },
  {
    id: 'sebi_lodr_master_circular_2024',
    regulator: 'SEBI' as const,
    title: 'SEBI Master Circular for Listing Obligations and Disclosure Requirements, 2024',
    shortTitle: 'SEBI LODR Master Circular, 2024',
    reference_number: 'SEBI/HO/CFD/PoD2/CIR/P/2024/00',
    doc_type: 'Master Circular',
    status: 'active' as const,
    publication_date: '2024',
    last_updated: 'Consolidated 2024',
    page_count: 261,
    child_chunks: 1283,
    parent_chunks: 261,
    description:
      'Consolidated master circular setting out the listing obligations and disclosure requirements for listed entities. Covers board composition, audit committees, related party transactions, financial reporting, and corporate governance standards.',
  },
  {
    id: 'irdai_pphi_2024',
    regulator: 'IRDAI' as const,
    title: "IRDAI (Protection of Policyholders' Interests) Regulations, 2024",
    shortTitle: 'IRDAI PPHI Regulations, 2024',
    reference_number: 'F. No. IRDAI/Reg/3/200/2024',
    doc_type: 'Regulations',
    status: 'active' as const,
    publication_date: 'March 20, 2024',
    last_updated: 'Current',
    page_count: 32,
    child_chunks: 227,
    parent_chunks: 62,
    description:
      'Regulations governing the protection of policyholders in the Indian insurance sector. Sets standards for policy issuance, claim settlement, grievance redressal, product disclosures, and fair treatment of customers.',
  },
];

type RegulatorFilter = 'ALL' | 'RBI' | 'SEBI' | 'IRDAI';
type StatusFilter = 'ALL' | 'active' | 'withdrawn';

const REGULATOR_BADGE: Record<string, 'blue' | 'green' | 'navy'> = {
  RBI: 'blue',
  SEBI: 'green',
  IRDAI: 'navy',
};

function DocCard({ doc }: { doc: typeof DOCUMENTS[0] }) {
  const [expanded, setExpanded] = useState(false);
  const isWithdrawn = doc.status === 'withdrawn';

  return (
    <div className={`card overflow-hidden transition-all duration-200 ${isWithdrawn ? 'border-amber-200 bg-amber-50/20' : 'hover:border-navy/20'}`}>
      {/* Withdrawn warning banner */}
      {isWithdrawn && (
        <div className="bg-amber-100/70 border-b border-amber-200 px-4 py-2.5 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0" strokeWidth={2} />
          <p className="text-xs font-semibold text-amber-900 leading-snug">
            Withdrawn Regulation — This document has been superseded and is NOT enforceable current law. Indexed for historical research only.
          </p>
        </div>
      )}

      <div className="p-5 sm:p-6">
        {/* Header row */}
        <div className="flex items-start justify-between gap-3 mb-4">
          <div className="flex items-start gap-3.5">
            <div
              className={`mt-0.5 h-10 w-10 rounded-lg border flex items-center justify-center shrink-0 ${
                isWithdrawn
                  ? 'bg-amber-100 border-amber-300 text-amber-800'
                  : 'bg-ivory border-ivory-darker text-navy'
              }`}
            >
              <FileText className="h-5 w-5" strokeWidth={1.5} />
            </div>
            <div>
              <h2 className={`font-semibold text-base leading-snug ${isWithdrawn ? 'text-amber-900' : 'text-navy'}`}>
                {isWithdrawn ? (
                  <span>
                    <span className="withdrawn-title">{doc.shortTitle}</span>
                    <span className="ml-2 text-xs font-bold text-amber-700 uppercase tracking-wider not-italic">
                      [WITHDRAWN]
                    </span>
                  </span>
                ) : (
                  doc.shortTitle
                )}
              </h2>
              <p className="text-xs text-gray-500 mt-1">{doc.title}</p>
              <div className="flex flex-wrap items-center gap-1.5 mt-2">
                <Badge variant={REGULATOR_BADGE[doc.regulator]} size="xs">
                  {doc.regulator}
                </Badge>
                <Badge variant={isWithdrawn ? 'amber' : 'green'} size="xs">
                  {isWithdrawn ? 'Withdrawn' : 'Active'}
                </Badge>
                <span className="text-[11px] text-gray-400 bg-gray-100 px-1.5 py-0.5 rounded font-medium">
                  {doc.doc_type}
                </span>
                {doc.reference_number && (
                  <span className="text-[11px] font-mono text-gray-500">
                    Ref: {doc.reference_number}
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Real Stats Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-4 bg-ivory/60 rounded-lg p-3 border border-ivory-darker">
          <div>
            <p className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold">Pages</p>
            <p className="text-xs font-semibold text-navy mt-0.5">{doc.page_count} pages</p>
          </div>
          <div>
            <p className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold">Child Chunks</p>
            <p className="text-xs font-semibold text-navy mt-0.5">{doc.child_chunks.toLocaleString()} chunks</p>
          </div>
          <div>
            <p className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold">Parent Sections</p>
            <p className="text-xs font-semibold text-navy mt-0.5">{doc.parent_chunks} sections</p>
          </div>
          <div>
            <p className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold">Published</p>
            <p className="text-xs font-semibold text-navy mt-0.5">{doc.publication_date}</p>
          </div>
        </div>

        {/* Description toggle */}
        <button
          type="button"
          onClick={() => setExpanded((e) => !e)}
          className="flex items-center gap-1.5 text-xs text-navy/70 hover:text-navy font-medium transition-colors"
        >
          {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          {expanded ? 'Hide detailed overview' : 'Show detailed overview'}
        </button>

        {expanded && (
          <div className="mt-4 pt-4 border-t border-gray-100 space-y-3">
            <p className="text-sm text-gray-700 leading-relaxed">{doc.description}</p>
            <div className="flex flex-wrap items-center justify-between text-[11px] text-gray-400 font-mono pt-2">
              <span>Internal Document ID: {doc.id}</span>
              <span>Last Verification: {doc.last_updated}</span>
            </div>
            {!isWithdrawn ? (
              <div className="pt-2">
                <Link
                  to={`/ask?q=What are the primary compliance requirements under ${encodeURIComponent(doc.shortTitle)}?&regulator=${doc.regulator}`}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-navy border border-navy/20
                             px-3.5 py-1.5 rounded hover:bg-navy/5 hover:border-navy/40 transition-colors"
                >
                  Ask about this regulation →
                </Link>
              </div>
            ) : (
              <div className="pt-2">
                <Link
                  to={`/ask?q=What were the historical provisions under ${encodeURIComponent(doc.shortTitle)}?&regulator=${doc.regulator}&withdrawn=true`}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-900 border border-amber-300 bg-amber-50
                             px-3.5 py-1.5 rounded hover:bg-amber-100 transition-colors"
                >
                  Explore historical provisions (withdrawn flag enabled) →
                </Link>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export function DocumentLibraryPage() {
  const [regulatorFilter, setRegulatorFilter] = useState<RegulatorFilter>('ALL');
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('ALL');

  const filtered = DOCUMENTS.filter((d) => {
    const matchesRegulator = regulatorFilter === 'ALL' || d.regulator === regulatorFilter;
    const matchesStatus = statusFilter === 'ALL' || d.status === statusFilter;
    return matchesRegulator && matchesStatus;
  });

  const totalPages = DOCUMENTS.reduce((s, d) => s + d.page_count, 0);
  const totalChunks = DOCUMENTS.reduce((s, d) => s + d.child_chunks, 0);
  const activeCount = DOCUMENTS.filter((d) => d.status === 'active').length;
  const withdrawnCount = DOCUMENTS.filter((d) => d.status === 'withdrawn').length;

  return (
    <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
      {/* Header */}
      <div className="mb-8">
        <p className="section-label mb-1">Index &amp; Corpus</p>
        <h1 className="text-2xl font-semibold text-navy mb-2">Document Library</h1>
        <p className="text-gray-500 text-sm leading-relaxed max-w-3xl">
          Comprehensive catalog of official Indian financial regulatory documents indexed in ReguLens.
          Every document is segmented into structure-aware hierarchical chunks. Withdrawn documents are clearly
          marked and excluded from active answers by default.
        </p>
      </div>

      {/* Actual Project Data Metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-8">
        {[
          { label: 'Indexed Documents', value: DOCUMENTS.length, sub: 'RBI · SEBI · IRDAI' },
          { label: 'Total Pages Extracted', value: totalPages, sub: 'PDF pages parsed' },
          { label: 'Total Chunks Indexed', value: totalChunks.toLocaleString(), sub: 'BM25 + Qdrant vectors' },
          { label: 'Active / Withdrawn', value: `${activeCount} Active / ${withdrawnCount} Withdrawn`, sub: 'Default safeguard applied' },
        ].map(({ label, value, sub }) => (
          <div key={label} className="card p-4 text-center">
            <p className="text-xl sm:text-2xl font-bold text-navy">{value}</p>
            <p className="text-xs font-semibold text-gray-700 mt-1">{label}</p>
            <p className="text-[10px] text-gray-400 mt-0.5">{sub}</p>
          </div>
        ))}
      </div>

      {/* Filter controls */}
      <div className="card p-4 mb-6 flex flex-wrap items-center justify-between gap-4">
        {/* Regulator filters */}
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs font-semibold uppercase tracking-wider text-gray-400 mr-1 flex items-center gap-1">
            <BookOpen className="h-3.5 w-3.5 text-gold" /> Regulator:
          </span>
          {(['ALL', 'RBI', 'SEBI', 'IRDAI'] as RegulatorFilter[]).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setRegulatorFilter(r)}
              className={`px-3 py-1 rounded text-xs font-semibold border transition-all ${
                regulatorFilter === r
                  ? 'bg-navy text-white border-navy'
                  : 'bg-white text-gray-600 border-gray-200 hover:border-gray-300'
              }`}
            >
              {r === 'ALL' ? 'All Regulators' : r}
            </button>
          ))}
        </div>

        {/* Lifecycle status filter */}
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs font-semibold uppercase tracking-wider text-gray-400 mr-1 flex items-center gap-1">
            <Layers className="h-3.5 w-3.5 text-gold" /> Lifecycle Status:
          </span>
          {(['ALL', 'active', 'withdrawn'] as StatusFilter[]).map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setStatusFilter(s)}
              className={`px-3 py-1 rounded text-xs font-semibold border transition-all ${
                statusFilter === s
                  ? s === 'withdrawn'
                    ? 'bg-amber-600 text-white border-amber-600'
                    : 'bg-navy text-white border-navy'
                  : 'bg-white text-gray-600 border-gray-200 hover:border-gray-300'
              }`}
            >
              {s === 'ALL' ? 'All Statuses' : s === 'active' ? 'Active Law' : 'Withdrawn / Historical'}
            </button>
          ))}
        </div>
      </div>

      {/* Disclaimer banner */}
      <div className="bg-amber-50/70 border border-amber-200 rounded-lg px-4 py-3 mb-6 flex items-start gap-2.5">
        <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" strokeWidth={2} />
        <p className="text-xs text-amber-800 leading-relaxed">
          <strong>Academic Prototype Notice:</strong> ReguLens indexes a representative research corpus of 4 primary regulatory documents.
          For official gazette notifications, master directions, circulars, and continuous regulatory amendments, consult the official portals of
          the Reserve Bank of India, SEBI, and IRDAI directly.
        </p>
      </div>

      {/* Document grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {filtered.map((doc) => (
          <DocCard key={doc.id} doc={doc} />
        ))}
      </div>
    </main>
  );
}
