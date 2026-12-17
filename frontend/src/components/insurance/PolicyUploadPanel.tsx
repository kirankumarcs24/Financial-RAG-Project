import React, { useRef, useState } from 'react';
import { AlertCircle, CheckCircle2, FileText, ShieldAlert, Trash2, Upload } from 'lucide-react';
import { uploadInsurancePolicy } from '../../api/insuranceClient';
import type { InsurancePolicyUploadResponse } from '../../types/insurance';
import { Spinner } from '../ui/Spinner';

interface PolicyUploadPanelProps {
  onPolicyUploaded: (res: InsurancePolicyUploadResponse) => void;
  onDeletePolicy?: () => void;
  deleting?: boolean;
  activePolicyName?: string;
  deletedNotice?: string | null;
}

const POLICY_TYPES = [
  { value: 'auto', label: 'Detect automatically from PDF' },
  { value: 'Health Insurance', label: 'Health Insurance' },
  { value: 'Term Life Insurance', label: 'Term Life Insurance' },
  { value: 'Life / Savings Insurance', label: 'Life / Endowment / ULIP' },
  { value: 'Motor Insurance', label: 'Motor Insurance' },
];

export function PolicyUploadPanel({
  onPolicyUploaded,
  onDeletePolicy,
  deleting = false,
  activePolicyName,
  deletedNotice = null,
}: PolicyUploadPanelProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [policyName, setPolicyName] = useState('');
  const [policyType, setPolicyType] = useState('auto');
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadMeta, setUploadMeta] = useState<InsurancePolicyUploadResponse | null>(null);

  const handleFileChosen = (file: File | null) => {
    setError(null);
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setError('Please select a valid PDF (.pdf) insurance policy file.');
      return;
    }
    setSelectedFile(file);
  };

  const handleUpload = async (fileToUpload?: File) => {
    const targetFile = fileToUpload || selectedFile;
    if (!targetFile) {
      setError('Please choose an insurance policy PDF first.');
      return;
    }
    setUploading(true);
    setError(null);
    try {
      const res = await uploadInsurancePolicy(targetFile, {
        policyName: policyName.trim() || undefined,
        policyType: policyType === 'auto' ? undefined : policyType,
      });
      setUploadMeta(res);
      onPolicyUploaded(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to read the uploaded policy PDF.');
    } finally {
      setUploading(false);
    }
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    const dropped = e.dataTransfer.files?.[0] ?? null;
    handleFileChosen(dropped);
  };

  return (
    <div className="surface-panel p-5 sm:p-7 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <p className="eyebrow-muted flex items-center gap-1.5">
            <FileText className="w-3.5 h-3.5 text-olive-light" aria-hidden="true" />
            Private In-Memory Session · Upload Any Insurance PDF
          </p>
          <h2 className="font-serif text-xl sm:text-2xl font-medium text-sage-ink mt-1">
            Upload Your Insurance Policy PDF
          </h2>
          <p className="text-xs sm:text-sm text-sage-support mt-1">
            Supports health, life, term, motor policies, policy schedules, and benefit illustrations
            (up to 25 MB). Your PDF stays isolated in memory for this session only.
          </p>
        </div>
        {activePolicyName && (
          <div className="flex flex-wrap items-center gap-2 self-start">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#1A2016] border border-[#323D27] text-xs font-mono text-olive-light">
              <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
              Active: {activePolicyName}
            </span>
            {onDeletePolicy && (
              <button
                type="button"
                onClick={() => {
                  setSelectedFile(null);
                  setUploadMeta(null);
                  setError(null);
                  if (fileInputRef.current) fileInputRef.current.value = '';
                  onDeletePolicy();
                }}
                disabled={deleting}
                className="btn-olive-secondary px-3 py-1.5 text-xs text-danger-text border-danger-border/60 hover:border-danger-border"
              >
                <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                <span>{deleting ? 'Deleting…' : 'Delete Policy'}</span>
              </button>
            )}
          </div>
        )}
      </div>

      {deletedNotice && !activePolicyName && (
        <div
          role="status"
          className="rounded-xl border border-[#323D27] bg-[#161C12] px-4 py-3 text-xs sm:text-sm text-olive-light flex items-center gap-2"
        >
          <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>{deletedNotice}</span>
        </div>
      )}

      {/* Drop Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={onDrop}
        className={`rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
          dragActive
            ? 'border-olive bg-olive-wash'
            : 'border-charcoal-line bg-obsidian hover:border-olive/60'
        }`}
      >
        <input
          ref={fileInputRef}
          id="insurance-pdf-input"
          type="file"
          accept=".pdf,application/pdf"
          className="hidden"
          onChange={(e) => handleFileChosen(e.target.files?.[0] ?? null)}
        />

        <Upload className="w-7 h-7 text-olive-light mx-auto mb-2.5" aria-hidden="true" />
        <p className="text-sm text-sage-ink font-medium">
          {selectedFile ? selectedFile.name : 'Drag & drop your policy PDF here, or browse from device'}
        </p>
        <p className="text-xs text-sage-dim mt-1">
          {selectedFile
            ? `${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB · Ready to analyse`
            : 'PDF format only · Policy wordings, policy schedules, and brochures'}
        </p>

        <div className="mt-4 flex flex-wrap items-center justify-center gap-3">
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="btn-olive-secondary px-4 py-2 text-xs"
            disabled={uploading}
          >
            Choose PDF File
          </button>
          <button
            type="button"
            onClick={() => handleUpload()}
            disabled={uploading || !selectedFile}
            className="btn-olive-primary px-5 py-2 text-xs"
          >
            {uploading ? (
              <>
                <Spinner className="h-3.5 w-3.5" />
                <span>Reading & Indexing Policy…</span>
              </>
            ) : (
              <span>Upload & Analyse Policy</span>
            )}
          </button>
        </div>
      </div>

      {/* Optional Policy Label & Category */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label
            htmlFor="policy-name-override"
            className="block text-[11px] font-mono uppercase tracking-wider text-sage-dim mb-1"
          >
            Custom Policy Name (Optional)
          </label>
          <input
            id="policy-name-override"
            type="text"
            value={policyName}
            onChange={(e) => setPolicyName(e.target.value)}
            placeholder="e.g., Family Optima Health Plan"
            className="w-full rounded-lg bg-obsidian border border-charcoal-line focus:border-olive text-xs sm:text-sm text-sage-ink px-3.5 py-2"
          />
        </div>
        <div>
          <label
            htmlFor="policy-type-override"
            className="block text-[11px] font-mono uppercase tracking-wider text-sage-dim mb-1"
          >
            Policy Category
          </label>
          <select
            id="policy-type-override"
            value={policyType}
            onChange={(e) => setPolicyType(e.target.value)}
            className="w-full rounded-lg bg-obsidian border border-charcoal-line focus:border-olive text-xs sm:text-sm text-sage-ink px-3.5 py-2"
          >
            {POLICY_TYPES.map((pt) => (
              <option key={pt.value} value={pt.value}>
                {pt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-danger-border bg-danger-bg px-4 py-3 text-xs sm:text-sm text-danger-text flex items-start gap-2.5"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {uploadMeta && (
        <div className="rounded-xl bg-obsidian border border-[#2C3325] px-4 py-3 space-y-2">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-sage-support">
            <span className="font-medium text-sage-ink">{uploadMeta.policy.policy_name}</span>
            <span>Category: {uploadMeta.policy.policy_type}</span>
            <span>{uploadMeta.policy.page_count} page(s)</span>
            <span>{uploadMeta.policy.digital_pages} text page(s)</span>
            {uploadMeta.policy.ocr_pages > 0 && (
              <span>{uploadMeta.policy.ocr_pages} OCR page(s)</span>
            )}
            <span>{uploadMeta.policy.chunk_count} searchable sections</span>
          </div>
          {uploadMeta.policy.extraction_warnings.map((w, idx) => (
            <p key={idx} className="text-[11px] text-warning-text flex items-start gap-1.5">
              <ShieldAlert className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{w}</span>
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
