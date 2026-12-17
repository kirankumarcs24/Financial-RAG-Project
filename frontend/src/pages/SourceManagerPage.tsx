import React, { useCallback, useEffect, useState } from 'react';
import {
  KeyRound,
  Upload,
  Globe,
  RefreshCw,
  CheckCircle2,
  AlertTriangle,
  ExternalLink,
  ShieldAlert,
  Lock,
} from 'lucide-react';
import { Navbar } from '../components/layout/Navbar';
import { Footer } from '../components/layout/Footer';
import { Spinner } from '../components/ui/Spinner';
import {
  adminImportOfficialUrl,
  adminRetryRegulatorySource,
  adminUploadOfficialPdf,
  fetchAdminRegulatorySources,
} from '../api/client';
import type { RegulatorySourceItem, RegulatorySourcesResponse } from '../types/api';

const SESSION_KEY = 'regulens_admin_access_key';

const DOC_TYPES = [
  { value: 'master_direction', label: 'Master Direction' },
  { value: 'master_circular', label: 'Master Circular' },
  { value: 'regulation', label: 'Regulation' },
  { value: 'circular', label: 'Circular / Notification' },
  { value: 'guideline', label: 'Guideline' },
  { value: 'consultation_paper', label: 'Draft / Consultation Paper' },
  { value: 'faq', label: 'FAQ' },
  { value: 'enforcement_order', label: 'Enforcement Order' },
];

export function SourceManagerPage() {
  const [adminKey, setAdminKey] = useState<string>(() => sessionStorage.getItem(SESSION_KEY) ?? '');
  const [keyInput, setKeyInput] = useState<string>(() => sessionStorage.getItem(SESSION_KEY) ?? '');
  const [catalog, setCatalog] = useState<RegulatorySourcesResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [actionBanner, setActionBanner] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);
  const [activeTab, setActiveTab] = useState<'upload' | 'url'>('upload');

  // Upload PDF form
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [regulator, setRegulator] = useState('RBI');
  const [docType, setDocType] = useState('circular');
  const [referenceNumber, setReferenceNumber] = useState('');
  const [publicationDate, setPublicationDate] = useState('');
  const [effectiveDate, setEffectiveDate] = useState('');
  const [version, setVersion] = useState('');
  const [docStatus, setDocStatus] = useState('active');
  const [submitting, setSubmitting] = useState(false);

  // Import URL form
  const [sourceUrl, setSourceUrl] = useState('');
  const [retryingId, setRetryingId] = useState<string | null>(null);

  const loadSources = useCallback(async (keyToUse: string) => {
    if (!keyToUse.trim()) {
      setCatalog(null);
      return;
    }
    setLoading(true);
    setAuthError(null);
    try {
      const data = await fetchAdminRegulatorySources(keyToUse.trim());
      setCatalog(data);
      sessionStorage.setItem(SESSION_KEY, keyToUse.trim());
      setAdminKey(keyToUse.trim());
    } catch (err) {
      setCatalog(null);
      setAuthError((err as Error)?.message || 'Failed to authenticate admin access.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (adminKey.trim()) {
      void loadSources(adminKey);
    }
  }, [adminKey, loadSources]);

  const handleUnlock = (e: React.FormEvent) => {
    e.preventDefault();
    void loadSources(keyInput);
  };

  const handleLock = () => {
    sessionStorage.removeItem(SESSION_KEY);
    setAdminKey('');
    setKeyInput('');
    setCatalog(null);
    setAuthError(null);
    setActionBanner(null);
  };

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!adminKey || !uploadFile || !title.trim()) return;
    setSubmitting(true);
    setActionBanner(null);
    try {
      const res = await adminUploadOfficialPdf(adminKey, {
        file: uploadFile,
        title: title.trim(),
        regulator,
        doc_type: docType,
        reference_number: referenceNumber.trim() || undefined,
        publication_date: publicationDate.trim() || undefined,
        effective_date: effectiveDate.trim() || undefined,
        version: version.trim() || undefined,
        status: docStatus,
      });
      setActionBanner({
        kind: 'ok',
        text: `Ingested "${String(res.title || title)}" (${String(res.child_chunks ?? 0)} chunks indexed cleanly).`,
      });
      setUploadFile(null);
      setTitle('');
      setReferenceNumber('');
      await loadSources(adminKey);
    } catch (err) {
      setActionBanner({ kind: 'err', text: (err as Error)?.message || 'PDF ingestion failed.' });
    } finally {
      setSubmitting(false);
    }
  };

  const handleUrlImportSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!adminKey || !sourceUrl.trim()) return;
    setSubmitting(true);
    setActionBanner(null);
    try {
      const res = await adminImportOfficialUrl(adminKey, {
        url: sourceUrl.trim(),
        regulator,
        doc_type: docType,
        title: title.trim() || null,
        reference_number: referenceNumber.trim() || null,
        publication_date: publicationDate.trim() || null,
        effective_date: effectiveDate.trim() || null,
        version: version.trim() || null,
        status: docStatus,
      });
      setActionBanner({
        kind: 'ok',
        text: `Downloaded and indexed "${String(res.title || sourceUrl)}" (${String(res.child_chunks ?? 0)} chunks).`,
      });
      setSourceUrl('');
      setTitle('');
      await loadSources(adminKey);
    } catch (err) {
      setActionBanner({ kind: 'err', text: (err as Error)?.message || 'URL import failed.' });
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = async (doc: RegulatorySourceItem) => {
    if (!adminKey) return;
    setRetryingId(doc.doc_id);
    setActionBanner(null);
    try {
      await adminRetryRegulatorySource(adminKey, doc.doc_id);
      setActionBanner({ kind: 'ok', text: `Successfully retried and indexed "${doc.title}".` });
      await loadSources(adminKey);
    } catch (err) {
      setActionBanner({ kind: 'err', text: (err as Error)?.message || 'Retry failed.' });
    } finally {
      setRetryingId(null);
    }
  };

  const summary = catalog?.summary as
    | {
        total_indexed_documents?: number;
        total_child_chunks?: number;
        total_pages?: number;
        by_status?: Record<string, number>;
      }
    | undefined;

  return (
    <div className="min-h-screen flex flex-col bg-obsidian text-sage-body">
      <Navbar activeSection="library" />

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-16 space-y-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="section-kicker mb-2">Restricted Administration</p>
            <h1 className="font-serif text-3xl sm:text-4xl font-normal text-sage-ink tracking-tight">
              Official Regulatory Source Manager
            </h1>
            <p className="text-sm text-sage-support mt-2 max-w-2xl">
              Add official RBI, SEBI, and IRDAI PDFs or allowlisted official URLs incrementally without
              rebuilding existing indexes. Existing official documents remain untouched.
            </p>
          </div>

          {catalog && (
            <button
              type="button"
              onClick={handleLock}
              className="inline-flex items-center gap-1.5 text-xs font-mono border border-charcoal-line bg-charcoal px-3 py-1.5 rounded-sm text-sage-support hover:text-sage-ink"
            >
              <Lock className="h-3.5 w-3.5" />
              Lock Session
            </button>
          )}
        </div>

        {/* Access Gate */}
        {!catalog && (
          <form onSubmit={handleUnlock} className="surface-panel p-6 sm:p-8 max-w-xl space-y-4">
            <div className="flex items-center gap-2.5 text-sage-ink">
              <KeyRound className="h-5 w-5 text-olive-light" />
              <h2 className="font-serif text-xl">Authorised Admin Access Required</h2>
            </div>
            <p className="text-xs text-sage-support leading-relaxed">
              Enter the server&apos;s configured <code className="text-sage-ink">REGULATORY_ADMIN_KEY</code> to
              manage official corpus sources. Public users can continue querying and uploading temporary PDFs on the
              Ask page without admin access.
            </p>
            <div className="flex flex-col sm:flex-row gap-3">
              <input
                type="password"
                value={keyInput}
                onChange={(e) => setKeyInput(e.target.value)}
                placeholder="Enter admin access key…"
                className="flex-1 bg-obsidian border border-charcoal-line rounded-sm px-3.5 py-2 text-sm text-sage-ink focus:outline-none focus:border-olive"
                required
              />
              <button type="submit" disabled={loading || !keyInput.trim()} className="btn-olive-primary px-5 py-2 text-xs">
                {loading ? <Spinner size="sm" className="!text-obsidian" /> : 'Unlock Source Manager'}
              </button>
            </div>
            {authError && (
              <div className="flex items-start gap-2 text-xs text-warning-text bg-warning-bg border border-warning-border p-3 rounded-sm">
                <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
                <span>{authError}</span>
              </div>
            )}
          </form>
        )}

        {/* Authenticated Dashboard */}
        {catalog && (
          <>
            {actionBanner && (
              <div
                className={`p-3.5 rounded-md border text-xs flex items-start gap-2.5 ${
                  actionBanner.kind === 'ok'
                    ? 'bg-olive-wash/40 border-olive/40 text-sage-ink'
                    : 'bg-warning-bg border-warning-border text-warning-text'
                }`}
              >
                {actionBanner.kind === 'ok' ? (
                  <CheckCircle2 className="h-4 w-4 text-olive-light shrink-0 mt-0.5" />
                ) : (
                  <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                )}
                <span>{actionBanner.text}</span>
              </div>
            )}

            {/* Summary Metrics */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                ['Registered Sources', String(catalog.sources.length)],
                ['Active Rules', String(summary?.by_status?.active ?? 0)],
                ['Historical / Proposed', String((summary?.by_status?.withdrawn ?? 0) + (summary?.by_status?.superseded ?? 0) + (summary?.by_status?.proposed ?? 0))],
                ['Indexed Chunks', String(summary?.total_child_chunks ?? 0)],
              ].map(([label, val]) => (
                <div key={label} className="surface-panel p-4">
                  <p className="text-[11px] font-mono uppercase tracking-wider text-sage-dim">{label}</p>
                  <p className="font-serif text-2xl text-sage-ink mt-1">{val}</p>
                </div>
              ))}
            </div>

            {/* Ingestion Form */}
            <div className="surface-panel p-6 space-y-5">
              <div className="flex flex-wrap gap-2 border-b border-charcoal-line pb-4">
                <button
                  type="button"
                  onClick={() => setActiveTab('upload')}
                  className={`inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-mono rounded-sm border ${
                    activeTab === 'upload'
                      ? 'bg-charcoal-elevated border-olive text-sage-ink'
                      : 'bg-obsidian border-charcoal-line text-sage-dim'
                  }`}
                >
                  <Upload className="h-3.5 w-3.5" />
                  Upload Official PDF
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab('url')}
                  className={`inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-mono rounded-sm border ${
                    activeTab === 'url'
                      ? 'bg-charcoal-elevated border-olive text-sage-ink'
                      : 'bg-obsidian border-charcoal-line text-sage-dim'
                  }`}
                >
                  <Globe className="h-3.5 w-3.5" />
                  Import Approved Official URL
                </button>
              </div>

              <form
                onSubmit={activeTab === 'upload' ? handleUploadSubmit : handleUrlImportSubmit}
                className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
              >
                {activeTab === 'upload' ? (
                  <label className="sm:col-span-2 lg:col-span-3 flex flex-col gap-1 text-xs">
                    <span className="font-mono text-sage-support">Official PDF File *</span>
                    <input
                      type="file"
                      accept="application/pdf,.pdf"
                      required
                      onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
                      className="bg-obsidian border border-charcoal-line rounded-sm px-3 py-2 text-xs text-sage-ink"
                    />
                  </label>
                ) : (
                  <label className="sm:col-span-2 lg:col-span-3 flex flex-col gap-1 text-xs">
                    <span className="font-mono text-sage-support">
                      Official HTTPS PDF URL (Allowlisted: {catalog.approved_domains.join(', ')}) *
                    </span>
                    <input
                      type="url"
                      value={sourceUrl}
                      onChange={(e) => setSourceUrl(e.target.value)}
                      placeholder="https://www.rbi.org.in/..."
                      required
                      className="bg-obsidian border border-charcoal-line rounded-sm px-3 py-2 text-xs text-sage-ink"
                    />
                  </label>
                )}

                <label className="sm:col-span-2 flex flex-col gap-1 text-xs">
                  <span className="font-mono text-sage-support">
                    Document Title {activeTab === 'upload' ? '*' : '(optional)'}
                  </span>
                  <input
                    type="text"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    required={activeTab === 'upload'}
                    placeholder="e.g., Master Direction – Outsourcing of IT Services, 2023"
                    className="bg-obsidian border border-charcoal-line rounded-sm px-3 py-2 text-xs text-sage-ink"
                  />
                </label>

                <label className="flex flex-col gap-1 text-xs">
                  <span className="font-mono text-sage-support">Regulator *</span>
                  <select
                    value={regulator}
                    onChange={(e) => setRegulator(e.target.value)}
                    className="bg-obsidian border border-charcoal-line rounded-sm px-3 py-2 text-xs text-sage-ink"
                  >
                    <option value="RBI">RBI</option>
                    <option value="SEBI">SEBI</option>
                    <option value="IRDAI">IRDAI</option>
                  </select>
                </label>

                <label className="flex flex-col gap-1 text-xs">
                  <span className="font-mono text-sage-support">Document Type</span>
                  <select
                    value={docType}
                    onChange={(e) => setDocType(e.target.value)}
                    className="bg-obsidian border border-charcoal-line rounded-sm px-3 py-2 text-xs text-sage-ink"
                  >
                    {DOC_TYPES.map((dt) => (
                      <option key={dt.value} value={dt.value}>
                        {dt.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="flex flex-col gap-1 text-xs">
                  <span className="font-mono text-sage-support">Lifecycle Status</span>
                  <select
                    value={docStatus}
                    onChange={(e) => setDocStatus(e.target.value)}
                    className="bg-obsidian border border-charcoal-line rounded-sm px-3 py-2 text-xs text-sage-ink"
                  >
                    <option value="active">Active</option>
                    <option value="proposed">Proposed / Consultation</option>
                    <option value="superseded">Superseded (Historical)</option>
                    <option value="withdrawn">Withdrawn (Historical)</option>
                  </select>
                </label>

                <label className="flex flex-col gap-1 text-xs">
                  <span className="font-mono text-sage-support">Reference / Circular No.</span>
                  <input
                    type="text"
                    value={referenceNumber}
                    onChange={(e) => setReferenceNumber(e.target.value)}
                    placeholder="e.g., RBI/2023-24/102"
                    className="bg-obsidian border border-charcoal-line rounded-sm px-3 py-2 text-xs text-sage-ink"
                  />
                </label>

                <label className="flex flex-col gap-1 text-xs">
                  <span className="font-mono text-sage-support">Publication Date</span>
                  <input
                    type="text"
                    value={publicationDate}
                    onChange={(e) => setPublicationDate(e.target.value)}
                    placeholder="e.g., April 10, 2023"
                    className="bg-obsidian border border-charcoal-line rounded-sm px-3 py-2 text-xs text-sage-ink"
                  />
                </label>

                <label className="flex flex-col gap-1 text-xs">
                  <span className="font-mono text-sage-support">Effective Date</span>
                  <input
                    type="text"
                    value={effectiveDate}
                    onChange={(e) => setEffectiveDate(e.target.value)}
                    placeholder="e.g., October 1, 2023"
                    className="bg-obsidian border border-charcoal-line rounded-sm px-3 py-2 text-xs text-sage-ink"
                  />
                </label>

                <label className="flex flex-col gap-1 text-xs">
                  <span className="font-mono text-sage-support">Version</span>
                  <input
                    type="text"
                    value={version}
                    onChange={(e) => setVersion(e.target.value)}
                    placeholder="e.g., v1.0"
                    className="bg-obsidian border border-charcoal-line rounded-sm px-3 py-2 text-xs text-sage-ink"
                  />
                </label>

                <div className="sm:col-span-2 lg:col-span-3 flex flex-wrap items-center justify-between gap-3 pt-2">
                  <div className="flex flex-wrap gap-3 text-[11px] font-mono text-sage-dim">
                    {(catalog.portal_links || []).map((lk) => (
                      <a
                        key={lk.portal_url}
                        href={lk.portal_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 hover:text-olive-light"
                      >
                        {lk.regulator}: {lk.label}
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    ))}
                  </div>

                  <button type="submit" disabled={submitting} className="btn-olive-primary px-5 py-2 text-xs">
                    {submitting ? (
                      <>
                        <Spinner size="sm" className="!text-obsidian" />
                        <span>Ingesting…</span>
                      </>
                    ) : activeTab === 'upload' ? (
                      'Validate & Index PDF'
                    ) : (
                      'Fetch & Index URL'
                    )}
                  </button>
                </div>
              </form>
            </div>

            {/* Source Registry Table */}
            <div className="surface-panel p-6 space-y-4">
              <div className="flex items-center justify-between gap-3">
                <h2 className="font-serif text-xl text-sage-ink">Registered Sources ({catalog.sources.length})</h2>
                <button
                  type="button"
                  onClick={() => void loadSources(adminKey)}
                  className="inline-flex items-center gap-1.5 text-xs font-mono text-sage-dim hover:text-sage-ink border border-charcoal-line px-2.5 py-1 rounded-sm"
                >
                  <RefreshCw className={`h-3 w-3 ${loading ? 'animate-spin' : ''}`} />
                  Refresh
                </button>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-charcoal-line text-sage-dim font-mono uppercase text-[10px]">
                      <th className="py-2 pr-3">Regulator</th>
                      <th className="py-2 pr-3">Title &amp; Reference</th>
                      <th className="py-2 pr-3">Lifecycle</th>
                      <th className="py-2 pr-3">Pages / Chunks</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-charcoal-line/60">
                    {catalog.sources.map((src) => (
                      <tr key={src.doc_id} className="align-top">
                        <td className="py-3 pr-3 font-mono font-semibold text-sage-ink">{src.regulator}</td>
                        <td className="py-3 pr-3 max-w-md">
                          <p className="text-sage-ink font-medium leading-snug">{src.title}</p>
                          <p className="text-[11px] font-mono text-sage-dim mt-0.5">
                            {src.doc_type} · {src.reference_number || src.doc_id}
                            {src.publication_date ? ` · ${src.publication_date}` : ''}
                          </p>
                          {src.error_message && (
                            <p className="text-[11px] text-warning-text mt-1">{src.error_message}</p>
                          )}
                        </td>
                        <td className="py-3 pr-3 font-mono uppercase text-[11px] text-sage-support">
                          {src.status}
                        </td>
                        <td className="py-3 pr-3 font-mono text-sage-support">
                          {src.page_count}p · {src.child_chunk_count ?? src.chunk_count ?? 0} chunks
                        </td>
                        <td className="py-3 pr-3 font-mono text-[11px]">
                          <span
                            className={`px-2 py-0.5 rounded-sm border ${
                              src.processing_status === 'indexed'
                                ? 'bg-olive-wash border-olive/40 text-olive-light'
                                : src.processing_status === 'failed' || src.processing_status === 'rejected'
                                ? 'bg-warning-bg border-warning-border text-warning-text'
                                : 'bg-charcoal border-charcoal-line text-sage-support'
                            }`}
                          >
                            {src.processing_status}
                          </span>
                        </td>
                        <td className="py-3">
                          {(src.processing_status === 'failed' || src.processing_status === 'pending') && (
                            <button
                              type="button"
                              disabled={retryingId === src.doc_id}
                              onClick={() => void handleRetry(src)}
                              className="inline-flex items-center gap-1 text-[11px] font-mono text-olive-light border border-olive/40 px-2 py-1 rounded-sm hover:bg-olive-wash"
                            >
                              <RefreshCw className={`h-3 w-3 ${retryingId === src.doc_id ? 'animate-spin' : ''}`} />
                              Retry
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </main>

      <Footer />
    </div>
  );
}
