import React, { useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  ExternalLink,
  FileText,
  Upload,
} from 'lucide-react';
import { getCompanyDocumentPdfUrl, uploadCompanyDocument } from '../../api/companyClient';
import type { AcquisitionRecord, CompanyDocumentRecord } from '../../types/company';
import { Spinner } from '../ui/Spinner';

interface CompanyDocumentsPanelProps {
  symbol: string;
  companyName: string;
  availableDocuments: CompanyDocumentRecord[];
  acquisitionLogs?: AcquisitionRecord[];
  onDocumentUploaded?: () => void;
}

function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return window.btoa(binary);
}

export function CompanyDocumentsPanel({
  symbol,
  companyName,
  availableDocuments,
  acquisitionLogs = [],
  onDocumentUploaded,
}: CompanyDocumentsPanelProps) {
  const [showUploadForm, setShowUploadForm] = useState(false);
  const [showLogs, setShowLogs] = useState(false);
  const [expandedDetailIds, setExpandedDetailIds] = useState<Record<string, boolean>>({});

  const [title, setTitle] = useState(`${companyName} Annual Report 2024-25`);
  const [fiscalYear, setFiscalYear] = useState('FY2025');
  const [docType, setDocType] = useState('Annual Report');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setUploadError('Please select a PDF report file to upload.');
      return;
    }

    setUploading(true);
    setUploadError(null);
    setUploadSuccess(null);

    try {
      const buf = await selectedFile.arrayBuffer();
      const b64 = arrayBufferToBase64(buf);
      const res = await uploadCompanyDocument(symbol, {
        title: title.trim() || selectedFile.name,
        doc_type: docType,
        fiscal_year: fiscalYear,
        filename: selectedFile.name,
        content_base64: b64,
        source_name: `${companyName} Official IR Upload`,
      });
      setUploadSuccess(
        res.skipped
          ? `This report is already uploaded and ready (${res.doc_id}).`
          : `Added ${res.pages_processed} pages for ${companyName}. You can now ask questions about it above.`,
      );
      setSelectedFile(null);
      if (onDocumentUploaded) {
        onDocumentUploaded();
      }
    } catch (err) {
      setUploadError(
        err instanceof Error ? err.message : 'Unable to upload and read this PDF.',
      );
    } finally {
      setUploading(false);
    }
  };

  return (
    <section
      id="company-sources"
      aria-labelledby="company-documents-heading"
      className="surface-panel p-6 sm:p-8 space-y-5 scroll-mt-[88px]"
    >
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-2">
        <div className="space-y-1.5">
          <h2
            id="company-documents-heading"
            className="font-serif text-2xl sm:text-[1.65rem] font-normal text-sage-ink"
          >
            Official Sources
          </h2>
          <p className="text-sm text-sage-support max-w-2xl">
            Annual reports and official filings listed for {companyName}. Indexed reports can be
            searched in Ask a Question above.
          </p>
        </div>
        <span className="text-xs text-sage-dim shrink-0">
          {availableDocuments.length} {availableDocuments.length === 1 ? 'document' : 'documents'} listed
        </span>
      </div>

      {/* Document Cards */}
      {availableDocuments.length > 0 ? (
        <div className="space-y-3">
          {availableDocuments.map((doc) => {
            const hasLocalPdf = Boolean(doc.file_path);
            const showDetails = !!expandedDetailIds[doc.doc_id];
            const metaParts = [
              doc.fiscal_year,
              doc.page_count ? `${doc.page_count} pages` : null,
              doc.publication_date ? `Published ${doc.publication_date}` : null,
            ].filter(Boolean) as string[];

            return (
              <div
                key={doc.doc_id}
                className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-2"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <FileText className="w-4 h-4 text-olive-light shrink-0" aria-hidden="true" />
                    <span className="text-sm sm:text-base font-medium text-sage-ink">
                      {doc.title}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-3 shrink-0">
                    {hasLocalPdf && (
                      <a
                        href={getCompanyDocumentPdfUrl(doc.doc_id)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 text-xs text-olive-light hover:underline"
                      >
                        <span>View PDF</span>
                        <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                      </a>
                    )}
                    {doc.source_url && (
                      <a
                        href={doc.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 text-xs text-olive-light hover:underline"
                      >
                        <span>Open Official Report</span>
                        <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                      </a>
                    )}
                  </div>
                </div>

                {metaParts.length > 0 && (
                  <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-sage-support">
                    {metaParts.map((part, idx) => (
                      <React.Fragment key={`${doc.doc_id}-m-${idx}`}>
                        {idx > 0 && <span className="text-sage-dim">·</span>}
                        <span className={part.startsWith('Published') ? 'text-sage-dim' : undefined}>
                          {part}
                        </span>
                      </React.Fragment>
                    ))}
                  </div>
                )}

                {doc.coverage_type && doc.coverage_type !== 'full' && doc.page_count && (
                  <p className="text-[11px] text-sage-dim leading-relaxed">
                    Coverage note: {doc.bm25_pages_indexed ?? 0} substantive pages in keyword search and{' '}
                    {doc.dense_pages_indexed ?? 0} priority business, risk &amp; financial pages in semantic
                    search (out of {doc.page_count} report pages; blank/AGM-proxy pages excluded).
                  </p>
                )}

                {doc.download_note && (
                  <div className="pt-0.5">
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedDetailIds((prev) => ({
                          ...prev,
                          [doc.doc_id]: !prev[doc.doc_id],
                        }))
                      }
                      aria-expanded={showDetails}
                      className="inline-flex items-center gap-1 text-[11px] text-sage-dim hover:text-olive-light transition-colors"
                    >
                      <span>{showDetails ? 'Hide details' : 'Show details'}</span>
                      {showDetails ? (
                        <ChevronUp className="w-3 h-3" aria-hidden="true" />
                      ) : (
                        <ChevronDown className="w-3 h-3" aria-hidden="true" />
                      )}
                    </button>

                    {showDetails && (
                      <div className="mt-2 rounded-lg bg-charcoal/70 border border-[#262B21] px-3 py-2.5 space-y-2 text-xs text-sage-dim">
                        <p className="leading-relaxed">{doc.download_note}</p>
                        {!hasLocalPdf && (
                          <button
                            type="button"
                            onClick={() => {
                              setTitle(doc.title);
                              setFiscalYear(doc.fiscal_year || 'FY2025');
                              setDocType(doc.doc_type || 'Annual Report');
                              setShowUploadForm(true);
                            }}
                            className="inline-flex items-center gap-1.5 text-[11px] text-olive-light hover:underline"
                          >
                            <Upload className="w-3 h-3" aria-hidden="true" />
                            <span>Upload PDF for this report</span>
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="rounded-xl bg-obsidian border border-[#242820] px-5 py-6 text-center space-y-2">
          <Clock className="w-5 h-5 text-sage-dim mx-auto" aria-hidden="true" />
          <p className="text-sm text-sage-ink">
            No annual reports are indexed for {companyName} yet.
          </p>
          <p className="text-xs text-sage-support max-w-lg mx-auto">
            Only verified official company filings are added here. You can upload an official PDF
            below if you want to make it searchable right away.
          </p>
        </div>
      )}

      {/* Progressive Disclosure Controls: Upload & Download History */}
      <div className="flex flex-wrap items-center gap-4 pt-1 border-t border-[#20241C]">
        <button
          type="button"
          onClick={() => setShowUploadForm((prev) => !prev)}
          className="inline-flex items-center gap-1.5 text-xs text-olive-light hover:underline pt-2"
        >
          <Upload className="w-3.5 h-3.5" aria-hidden="true" />
          <span>{showUploadForm ? 'Hide PDF upload' : 'Add an official PDF report'}</span>
          {showUploadForm ? (
            <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
          ) : (
            <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
          )}
        </button>

        {acquisitionLogs.length > 0 && (
          <button
            type="button"
            onClick={() => setShowLogs((prev) => !prev)}
            className="inline-flex items-center gap-1.5 text-xs text-sage-dim hover:text-sage-ink pt-2"
          >
            <span>
              {showLogs ? 'Hide download status notes' : `Show download notes (${acquisitionLogs.length})`}
            </span>
          </button>
        )}
      </div>

      {showLogs && acquisitionLogs.length > 0 && (
        <div className="space-y-2">
          {acquisitionLogs.map((log) => (
            <div
              key={log.acquisition_id}
              className="rounded-xl bg-obsidian border border-[#242820] p-4 space-y-1 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-medium text-sage-ink">{log.report_title}</span>
                <span className="text-sage-dim font-mono">{log.status}</span>
              </div>
              {log.reason && <p className="text-sage-support">{log.reason}</p>}
              <p className="text-[11px] font-mono text-sage-dim">
                Checked {log.download_date} · {log.source_url}
              </p>
            </div>
          ))}
        </div>
      )}

      {showUploadForm && (
        <form
          onSubmit={handleUploadSubmit}
          className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-3"
        >
          <p className="text-xs font-medium text-sage-ink">
            Upload an official PDF report for {companyName}
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Report Title"
              aria-label="Report title"
              className="bg-charcoal border border-[#303629] rounded-lg px-3 py-2 text-xs text-sage-ink focus:border-olive focus:outline-none"
            />
            <input
              type="text"
              value={fiscalYear}
              onChange={(e) => setFiscalYear(e.target.value)}
              placeholder="FY2025"
              aria-label="Fiscal year"
              className="bg-charcoal border border-[#303629] rounded-lg px-3 py-2 text-xs font-mono text-sage-ink focus:border-olive focus:outline-none"
            />
            <select
              value={docType}
              onChange={(e) => setDocType(e.target.value)}
              aria-label="Document type"
              className="bg-charcoal border border-[#303629] rounded-lg px-3 py-2 text-xs text-sage-ink focus:border-olive focus:outline-none"
            >
              <option value="Annual Report">Annual Report</option>
              <option value="Annual Financial Results">Annual Financial Results</option>
              <option value="Exchange Filing">Exchange Filing</option>
            </select>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <input
              type="file"
              accept="application/pdf,.pdf"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              aria-label="Select official PDF file"
              className="text-xs text-sage-support file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border file:border-[#303629] file:bg-charcoal file:text-xs file:text-sage-ink hover:file:border-olive"
            />
            <button
              type="submit"
              disabled={uploading || !selectedFile}
              className="btn-olive-secondary px-4 py-2 text-xs shrink-0 disabled:opacity-40"
            >
              {uploading ? (
                <>
                  <Spinner size="sm" />
                  <span>Indexing PDF...</span>
                </>
              ) : (
                <>
                  <Upload className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Upload &amp; Index</span>
                </>
              )}
            </button>
          </div>

          {uploadError && (
            <p className="text-xs text-warning-text flex items-start gap-2">
              <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{uploadError}</span>
            </p>
          )}
          {uploadSuccess && (
            <p className="text-xs text-olive-light flex items-start gap-2">
              <CheckCircle2 className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{uploadSuccess}</span>
            </p>
          )}
        </form>
      )}
    </section>
  );
}
