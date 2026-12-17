import React, { useEffect, useState } from 'react';
import { ArrowUpRight, AlertTriangle, CheckCircle2, Clock3 } from 'lucide-react';
import { useScrollReveal } from '../../hooks/useScrollReveal';
import { fetchPublicRegulatorySources } from '../../api/client';
import type { RegulatorFilter, RegulatorySourceItem } from '../../types/api';

export interface LibraryDocument {
  id: string;
  regulator: 'RBI' | 'SEBI' | 'IRDAI';
  title: string;
  year: string;
  publicationDate: string;
  docType: string;
  status: 'active' | 'withdrawn' | 'superseded' | 'proposed';
  referenceNumber: string;
  pageCount: number;
  summary: string;
  sampleQuestion: string;
}

const DOC_TYPE_LABELS: Record<string, string> = {
  master_direction: 'Master Direction',
  master_circular: 'Master Circular',
  regulation: 'Regulations',
  circular: 'Circular',
  notification: 'Notification',
  guideline: 'Guideline',
  consultation_paper: 'Consultation Paper',
  faq: 'FAQ',
  enforcement_order: 'Order / Enforcement',
};

function mapSourceItemToLibraryDoc(item: RegulatorySourceItem): LibraryDocument | null {
  const existing = LIBRARY_DOCUMENTS.find((d) => d.id === item.doc_id);
  if (existing) {
    return {
      ...existing,
      pageCount: item.page_count || existing.pageCount,
      publicationDate: item.publication_date || existing.publicationDate,
      status: (item.status as LibraryDocument['status']) || existing.status,
    };
  }
  const reg = item.regulator.toUpperCase();
  if (reg !== 'RBI' && reg !== 'SEBI' && reg !== 'IRDAI') return null;
  const pubDate = item.publication_date || 'Official filing';
  const yearMatch = pubDate.match(/(19|20)\d{2}/);
  const st = (item.status || 'active').toLowerCase() as LibraryDocument['status'];
  return {
    id: item.doc_id,
    regulator: reg,
    title: item.title,
    year: yearMatch ? yearMatch[0] : 'Latest',
    publicationDate: pubDate,
    docType: DOC_TYPE_LABELS[item.doc_type] ?? item.doc_type,
    status: st,
    referenceNumber: item.reference_number || item.doc_id,
    pageCount: item.page_count || 0,
    summary: `Indexed official ${reg} ${DOC_TYPE_LABELS[item.doc_type] ?? 'document'} available for plain-English regulatory Q&A.${item.effective_date ? ` Effective: ${item.effective_date}.` : ''}`,
    sampleQuestion: `What are the main requirements in ${item.title}?`,
  };
}

/** Ground-truth metadata matching the actual indexed official documents. */
export const LIBRARY_DOCUMENTS: LibraryDocument[] = [
  {
    id: 'rbi_kyc_commercial_banks_2025',
    regulator: 'RBI',
    title: 'Reserve Bank of India (Commercial Banks – Know Your Customer) Directions, 2025',
    year: '2025',
    publicationDate: 'November 28, 2025',
    docType: 'Directions',
    status: 'active',
    referenceNumber: 'RBI/DOR/2025-26/169',
    pageCount: 101,
    summary:
      'Active rules from the Reserve Bank of India explaining bank Know Your Customer (KYC) duties, including verifying customer identity, checking beneficial owners, and keeping records.',
    sampleQuestion: 'What documents does a bank need to verify my identity (KYC)?',
  },
  {
    id: 'sebi_lodr_master_circular_2024',
    regulator: 'SEBI',
    title:
      'Master Circular for Compliance with the Provisions of the SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015 by Listed Entities',
    year: '2024',
    publicationDate: 'November 11, 2024',
    docType: 'Master Circular',
    status: 'active',
    referenceNumber: 'SEBI/HO/CFD/PoD2/CIR/P/0155',
    pageCount: 261,
    summary:
      'Active SEBI rules for companies listed on Indian stock exchanges, covering board governance, audit committees, related-party transactions, and regular investor disclosures.',
    sampleQuestion: 'What important updates must listed companies share with investors?',
  },
  {
    id: 'irdai_pphi_2024',
    regulator: 'IRDAI',
    title:
      'Insurance Regulatory and Development Authority of India (Protection of Policyholders’ Interests, Operations and Allied Matters of Insurers) Regulations, 2024',
    year: '2024',
    publicationDate: 'March 20, 2024',
    docType: 'Regulations',
    status: 'active',
    referenceNumber: 'F. No. IRDAI/Reg/11/205/2024',
    pageCount: 32,
    summary:
      'Active IRDAI rules protecting insurance buyers across life, health, and general policies — covering clear policy terms, claim settlement timelines, free-look cancellations, and complaint handling.',
    sampleQuestion: 'What protections do insurance customers have when making a claim?',
  },
  {
    id: 'rbi_kyc_md_2016_withdrawn',
    regulator: 'RBI',
    title: 'Master Direction – Know Your Customer (KYC) Direction, 2016',
    year: '2016',
    publicationDate: 'February 25, 2016',
    docType: 'Master Direction',
    status: 'withdrawn',
    referenceNumber: 'RBI/DBR/2015-16/18',
    pageCount: 107,
    summary:
      'Old 2016 KYC rules that have been officially replaced by the 2025 RBI KYC Directions. Kept only so you can compare past rules with today’s rules — never treated as active law.',
    sampleQuestion: 'What simplified KYC checks existed under the replaced 2016 RBI KYC rules?',
  },
];

interface RegulatoryLibrarySectionProps {
  onQueryDocument?: (question: string, regulator: RegulatorFilter, includeWithdrawn: boolean) => void;
}

export function RegulatoryLibrarySection({ onQueryDocument }: RegulatoryLibrarySectionProps) {
  const { ref: revealRef, visible } = useScrollReveal<HTMLElement>(0.05);
  const [authorityFilter, setAuthorityFilter] = useState<'ALL' | 'RBI' | 'SEBI' | 'IRDAI'>('ALL');
  const [documents, setDocuments] = useState<LibraryDocument[]>(LIBRARY_DOCUMENTS);

  useEffect(() => {
    let cancelled = false;
    fetchPublicRegulatorySources()
      .then((res) => {
        if (cancelled || !Array.isArray(res.sources) || res.sources.length === 0) return;
        const mapped = res.sources
          .map(mapSourceItemToLibraryDoc)
          .filter((d): d is LibraryDocument => d !== null);
        if (mapped.length > 0) {
          setDocuments(mapped);
        }
      })
      .catch(() => {
        // Offline / unit-test fallback preserves baseline LIBRARY_DOCUMENTS cleanly
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const filteredDocs = documents.filter(
    (doc) => authorityFilter === 'ALL' || doc.regulator === authorityFilter,
  );

  return (
    <section
      id="library"
      ref={revealRef}
      className={`reveal-section ${visible ? 'is-visible' : ''} bg-obsidian py-24 sm:py-32 scroll-mt-[72px]`}
    >
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header & Authority Filter */}
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6 mb-10">
          <div className="max-w-2xl">
            <p className="section-kicker mb-2.5">Official Sources</p>
            <h2 className="font-serif text-3xl sm:text-4xl font-normal text-sage-ink tracking-tight mb-3">
              Regulatory Library
            </h2>
            <p className="text-sm sm:text-base text-sage-support leading-relaxed">
              Every official regulatory answer draws only from the verified RBI, SEBI, and IRDAI documents
              below. Each question pulls the most relevant pages rather than summarizing an entire PDF.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 shrink-0">
            {(['ALL', 'RBI', 'SEBI', 'IRDAI'] as const).map((auth) => {
              const isSelected = authorityFilter === auth;
              return (
                <button
                  key={auth}
                  type="button"
                  onClick={() => setAuthorityFilter(auth)}
                  className={`px-3.5 py-1.5 text-xs font-mono uppercase tracking-wider rounded-md border transition-colors ${
                    isSelected
                      ? 'bg-charcoal-elevated border-olive text-sage-ink font-semibold'
                      : 'bg-charcoal border-charcoal-line text-sage-dim hover:border-charcoal-ink hover:text-sage-support'
                  }`}
                >
                  {auth === 'ALL' ? `All (${documents.length})` : auth}
                </button>
              );
            })}
          </div>
        </div>

        {/* Seamless Archive Entries separated by spacing and subtle charcoal surfaces */}
        <div className="space-y-4">
          {filteredDocs.map((doc) => {
            const isWithdrawn = doc.status === 'withdrawn' || doc.status === 'superseded';
            const isProposed = doc.status === 'proposed';
            return (
              <article
                key={doc.id}
                className={`p-6 sm:p-7 rounded-lg transition-colors duration-200 ${
                  isWithdrawn
                    ? 'bg-warning-bg/35 hover:bg-warning-bg/50'
                    : 'bg-obsidian-soft hover:bg-charcoal'
                }`}
              >
                <div className="grid grid-cols-1 lg:grid-cols-[190px_1fr_auto] gap-5 lg:gap-8 items-start">
                  {/* Left Metadata Column */}
                  <div className="flex flex-wrap lg:flex-col items-start gap-2.5">
                    <div className="flex items-center gap-2">
                      <span className="px-2.5 py-1 text-xs font-mono font-semibold uppercase tracking-wider rounded-sm border border-charcoal-line bg-charcoal text-sage-ink">
                        {doc.regulator}
                      </span>
                      <span className="text-xs font-mono text-sage-dim">{doc.year}</span>
                    </div>

                    {isWithdrawn ? (
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-mono uppercase tracking-wider rounded-sm border border-warning-border bg-warning-bg text-warning-text">
                        <AlertTriangle className="h-3 w-3 shrink-0" />
                        {doc.status === 'superseded' ? 'Superseded' : 'Withdrawn'}
                      </span>
                    ) : isProposed ? (
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-mono uppercase tracking-wider rounded-sm border border-charcoal-line bg-charcoal text-sage-support">
                        <Clock3 className="h-3 w-3 shrink-0" />
                        Proposed
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-mono uppercase tracking-wider rounded-sm border border-olive/35 bg-olive-wash text-olive-light">
                        <CheckCircle2 className="h-3 w-3 shrink-0" />
                        Active
                      </span>
                    )}

                    <div className="text-[11px] font-mono text-sage-dim space-y-0.5 lg:mt-1">
                      <p className="text-sage-support">{doc.docType}</p>
                      <p>{doc.pageCount} pages</p>
                    </div>
                  </div>

                  {/* Center Document Details */}
                  <div className="min-w-0">
                    <h3
                      className={`font-serif text-xl sm:text-[1.35rem] font-medium leading-snug mb-2 ${
                        isWithdrawn ? 'text-warning-text' : 'text-sage-ink'
                      }`}
                    >
                      {doc.title}
                    </h3>

                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-mono text-sage-dim mb-3">
                      <span>Ref: {doc.referenceNumber}</span>
                      <span>·</span>
                      <span>Issued: {doc.publicationDate}</span>
                    </div>

                    <p className="text-sm text-sage-support leading-relaxed max-w-3xl">
                      {doc.summary}
                    </p>

                    {isWithdrawn && (
                      <p className="mt-3 text-xs text-warning-text/90">
                        Not current regulation — superseded by the 2025 RBI Commercial Banks KYC Directions.
                        Included solely for historical comparison when explicitly enabled.
                      </p>
                    )}
                  </div>

                  {/* Right Action */}
                  <div className="lg:pt-1 shrink-0">
                    <button
                      type="button"
                      onClick={() =>
                        onQueryDocument?.(doc.sampleQuestion, doc.regulator, isWithdrawn)
                      }
                      className={`inline-flex items-center gap-1.5 text-xs font-mono uppercase tracking-wider px-3.5 py-2 rounded-md border transition-colors ${
                        isWithdrawn
                          ? 'border-warning-border text-warning-text hover:bg-warning-bg'
                          : 'border-charcoal-line text-sage-support hover:border-olive hover:text-olive-light hover:bg-charcoal-elevated'
                      }`}
                    >
                      <span>{isWithdrawn ? 'Compare Past Rules' : 'Ask About This'}</span>
                      <ArrowUpRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
