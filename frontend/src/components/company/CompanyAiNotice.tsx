import React from 'react';
import { AlertCircle, Clock, KeyRound, RefreshCw } from 'lucide-react';
import { categorizeCompanyAiError } from './companyUtils';

interface CompanyAiNoticeProps {
  error: string;
  onRetry?: () => void;
  retrying?: boolean;
  retryLabel?: string;
}

export function CompanyAiNotice({
  error,
  onRetry,
  retrying = false,
  retryLabel = 'Try Again',
}: CompanyAiNoticeProps) {
  const info = categorizeCompanyAiError(error);

  return (
    <div
      role="status"
      className="rounded-xl bg-warning-bg border border-warning-border px-4 py-3.5 text-xs text-warning-text flex flex-col sm:flex-row sm:items-center justify-between gap-3"
    >
      <div className="flex items-start gap-2.5 min-w-0">
        {info.category === 'timeout' ? (
          <Clock className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
        ) : info.category === 'configuration' ? (
          <KeyRound className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
        ) : (
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
        )}
        <div className="space-y-0.5 min-w-0">
          <p className="font-medium text-sage-ink">{info.headline}</p>
          <p className="text-warning-text/90 leading-relaxed">{info.message}</p>
        </div>
      </div>

      {onRetry && info.retryable && (
        <button
          type="button"
          onClick={onRetry}
          disabled={retrying}
          className="btn-olive-secondary px-3 py-1.5 text-[11px] shrink-0 self-start sm:self-center"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${retrying ? 'animate-spin' : ''}`} aria-hidden="true" />
          <span>{retrying ? 'Retrying…' : retryLabel}</span>
        </button>
      )}
    </div>
  );
}
