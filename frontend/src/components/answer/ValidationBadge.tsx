import React from 'react';
import { CheckCircle2, XCircle, AlertTriangle, ShieldAlert } from 'lucide-react';
import type { CitationValidationResponse } from '../../types/api';

interface ValidationBadgeProps {
  isFullyVerified: boolean;
  abstained: boolean;
  validation: CitationValidationResponse | null;
}

export function ValidationBadge({ isFullyVerified, abstained, validation }: ValidationBadgeProps) {
  if (abstained) {
    return (
      <div className="flex items-start gap-2.5 bg-amber-50 border border-amber-200 rounded-lg px-4 py-3">
        <AlertTriangle className="h-4 w-4 text-amber-600 mt-0.5 shrink-0" strokeWidth={2} />
        <div>
          <p className="text-sm font-semibold text-amber-800">Insufficient Evidence</p>
          <p className="text-xs text-amber-700 mt-0.5 leading-relaxed">
            The retrieved documents do not contain sufficient evidence to answer this question.
            No answer has been generated to avoid hallucination.
          </p>
        </div>
      </div>
    );
  }

  if (!validation) {
    return (
      <div className="flex items-center gap-2 text-gray-400 text-xs">
        <ShieldAlert className="h-3.5 w-3.5" strokeWidth={1.5} />
        Citation validation unavailable
      </div>
    );
  }

  const { total_citations, valid_citations, invalid_citations, hallucinated_chunk_ids, withdrawn_warnings } = validation;

  if (isFullyVerified && hallucinated_chunk_ids.length === 0) {
    return (
      <div className="flex items-start gap-2.5 bg-green-50 border border-green-200 rounded-lg px-4 py-3">
        <CheckCircle2 className="h-4 w-4 text-green-600 mt-0.5 shrink-0" strokeWidth={2} />
        <div>
          <p className="text-sm font-semibold text-green-800">
            Fully Verified — {valid_citations}/{total_citations} citations valid
          </p>
          <p className="text-xs text-green-700 mt-0.5">
            All cited chunks were retrieved and metadata matches the generated answer.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {invalid_citations > 0 && (
        <div className="flex items-start gap-2.5 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          <XCircle className="h-4 w-4 text-red-600 mt-0.5 shrink-0" strokeWidth={2} />
          <div>
            <p className="text-sm font-semibold text-red-800">
              Partially Verified — {valid_citations}/{total_citations} citations valid
            </p>
            {hallucinated_chunk_ids.length > 0 && (
              <p className="text-xs text-red-700 mt-0.5">
                {hallucinated_chunk_ids.length} hallucinated citation{hallucinated_chunk_ids.length > 1 ? 's' : ''} detected.
                Treat this answer with extra caution.
              </p>
            )}
          </div>
        </div>
      )}

      {withdrawn_warnings.map((w, i) => (
        <div
          key={i}
          className="flex items-start gap-2.5 bg-amber-50 border border-amber-200 rounded-lg px-4 py-3"
        >
          <AlertTriangle className="h-4 w-4 text-amber-600 mt-0.5 shrink-0" strokeWidth={2} />
          <p className="text-xs text-amber-800 leading-relaxed">{w}</p>
        </div>
      ))}
    </div>
  );
}
