import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  BookOpen,
  Calculator,
  ChevronDown,
  ChevronUp,
  Clock,
  FileText,
  Info,
  MessageSquare,
  RefreshCw,
  RotateCcw,
  Scale,
  Send,
} from 'lucide-react';
import { chatInsuranceAssistant, clearInsuranceChat } from '../../api/insuranceClient';
import type {
  InsuranceChatResponse,
  InsuranceChatTurn,
  InsurancePolicyCategory,
} from '../../types/insurance';
import { SUPPRESSED_INTRO_HEADINGS } from '../answer/citationUtils';
import { SafeMarkdown } from '../markdown/SafeMarkdown';
import { Spinner } from '../ui/Spinner';
import { InsuranceEvidenceCard } from './InsuranceEvidenceCard';

export function InsuranceTurnNotice({
  res,
  onRetry,
  retrying,
}: {
  res: InsuranceChatResponse;
  onRetry: () => void;
  retrying: boolean;
}) {
  const status =
    res.response_status ??
    (res.ai_used
      ? 'gemini_success'
      : res.insufficient_evidence
      ? 'insufficient_evidence'
      : res.answer_markdown
      ? 'fallback_used'
      : 'error');

  if (status === 'gemini_success') return null;

  const isQuota =
    status === 'quota_exhausted' ||
    res.error_category === 'quota_exhausted' ||
    (res.error ?? '').toLowerCase().includes('429') ||
    (res.error ?? '').toLowerCase().includes('quota');
  const isConfig = res.error_category === 'configuration';

  // Case B: Deterministic fallback produced a useful answer -> calm, non-alarmist notice
  if (status === 'fallback_used' && res.answer_markdown) {
    return (
      <div
        role="status"
        className="rounded-xl bg-charcoal/80 border border-charcoal-line px-3.5 py-2.5 text-xs text-sage-support flex flex-col sm:flex-row sm:items-center justify-between gap-2.5"
      >
        <div className="flex items-start gap-2 min-w-0">
          <Info className="w-3.5 h-3.5 text-olive-light shrink-0 mt-0.5" aria-hidden="true" />
          <p className="leading-relaxed">
            AI-generated enhancement is temporarily unavailable. This explanation uses the information
            currently available from your sources.
            {isQuota && ' (AI usage limit reached temporarily.)'}
          </p>
        </div>

        {!isQuota && !isConfig && (
          <button
            type="button"
            onClick={onRetry}
            disabled={retrying}
            className="btn-olive-secondary px-2.5 py-1 text-[11px] shrink-0 self-start sm:self-center"
          >
            <RefreshCw className={`w-3 h-3 ${retrying ? 'animate-spin' : ''}`} aria-hidden="true" />
            <span>{retrying ? 'Retrying…' : 'Retry AI Enhancement'}</span>
          </button>
        )}
      </div>
    );
  }

  // Case C: Genuinely insufficient evidence
  if (status === 'insufficient_evidence' || res.insufficient_evidence) {
    return (
      <div
        role="status"
        className="rounded-xl bg-warning-bg/70 border border-warning-border px-3.5 py-2.5 text-xs text-warning-text flex items-start gap-2"
      >
        <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
        <p className="leading-relaxed">
          Not enough matching clauses or official regulatory text were found to confirm that detail.
        </p>
      </div>
    );
  }

  // Cases D & E: Both generation and fallback failed
  if (!res.error) return null;
  const headline = isQuota
    ? 'AI Generation Temporarily Limited'
    : status === 'gemini_timeout' || res.error_category === 'timeout'
    ? 'AI Service Timed Out'
    : status === 'retrieval_error' || res.error_category === 'retrieval_error'
    ? 'Could Not Complete Source Search'
    : 'AI Service Temporarily Unavailable';
  const detail = isQuota
    ? 'The AI generation limit has been reached temporarily. Try again once the usage window resets.'
    : 'Could not generate an answer right now. Please try again shortly.';

  return (
    <div
      role="alert"
      className="rounded-xl bg-warning-bg border border-warning-border px-4 py-3 text-xs text-warning-text flex flex-col sm:flex-row sm:items-center justify-between gap-3"
    >
      <div className="flex items-start gap-2.5 min-w-0">
        {res.error_category === 'timeout' ? (
          <Clock className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
        ) : (
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
        )}
        <div className="space-y-0.5">
          <p className="font-medium text-sage-ink">{headline}</p>
          <p className="leading-relaxed">{detail}</p>
        </div>
      </div>

      {!isQuota && !isConfig && (
        <button
          type="button"
          onClick={onRetry}
          disabled={retrying}
          className="btn-olive-secondary px-3 py-1.5 text-[11px] shrink-0 self-start sm:self-center"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${retrying ? 'animate-spin' : ''}`} aria-hidden="true" />
          <span>{retrying ? 'Retrying…' : 'Try Again'}</span>
        </button>
      )}
    </div>
  );
}

interface ChatMessageEntry {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  response?: InsuranceChatResponse;
}

interface InsuranceChatThreadProps {
  title: string;
  subtitle: string;
  placeholder: string;
  starterExamples: string[];
  policyId?: string | null;
  policyName?: string | null;
  policyCategory?: InsurancePolicyCategory | null;
  userNeeds?: string | null;
  headerExtra?: React.ReactNode;
}

const MODE_LABELS: Record<string, string> = {
  general: 'General Insurance & IRDAI Guide',
  guidance: 'Insurance Purchase Guidance',
  policy: 'From Your Uploaded Policy',
  combined: 'Policy + General / IRDAI Comparison',
  unrelated: 'Insurance Scope Guide',
};

export function InsuranceChatThread({
  title,
  subtitle,
  placeholder,
  starterExamples,
  policyId = null,
  policyName = null,
  policyCategory = null,
  userNeeds = null,
  headerExtra,
}: InsuranceChatThreadProps) {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessageEntry[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [openSourcesByTurn, setOpenSourcesByTurn] = useState<Record<string, boolean>>({});
  const [expandedEvidenceIds, setExpandedEvidenceIds] = useState<Set<string>>(new Set());
  const [highlightedEvidenceId, setHighlightedEvidenceId] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const inFlightRef = useRef(false);

  const sendMessage = async (textToSend: string) => {
    const trimmed = textToSend.trim();
    if (!trimmed || loading || inFlightRef.current) return;

    inFlightRef.current = true;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    const userMsgId = `u_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
    const priorHistory: InsuranceChatTurn[] = messages.map((m) => ({
      role: m.role,
      content: m.content,
      mode: m.response?.answer_mode ?? null,
    }));

    setMessages((prev) => [...prev, { id: userMsgId, role: 'user', content: trimmed }]);
    setInput('');
    setLoading(true);
    setError(null);

    try {
      const res = await chatInsuranceAssistant(
        {
          message: trimmed,
          session_id: sessionId,
          policy_id: policyId || null,
          policy_category: policyCategory || null,
          user_needs: userNeeds?.trim() || null,
          history: priorHistory,
          top_k: 6,
        },
        controller.signal,
      );
      setSessionId(res.session_id);
      const botMsgId = `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
      setMessages((prev) => [
        ...prev,
        {
          id: botMsgId,
          role: 'assistant',
          content: res.answer_markdown,
          response: res,
        },
      ]);
    } catch (err) {
      if ((err as Error)?.name === 'AbortError') return;
      setError(
        err instanceof Error ? err.message : 'Unable to reach the insurance assistant right now.',
      );
    } finally {
      inFlightRef.current = false;
      if (!controller.signal.aborted) {
        setLoading(false);
      }
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void sendMessage(input);
  };

  const handleNewConversation = async () => {
    const currentSid = sessionId;
    abortRef.current?.abort();
    setMessages([]);
    setSessionId(null);
    setError(null);
    setOpenSourcesByTurn({});
    setExpandedEvidenceIds(new Set());
    setHighlightedEvidenceId(null);
    if (currentSid) {
      try {
        await clearInsuranceChat(currentSid);
      } catch {
        // Ignore cleanup failure for expired sessions
      }
    }
  };

  const handleCitationClick = (turnId: string, chunkId: string) => {
    const evKey = `${turnId}:${chunkId}`;
    setOpenSourcesByTurn((prev) => ({ ...prev, [turnId]: true }));
    setExpandedEvidenceIds((prev) => new Set(prev).add(evKey));
    setHighlightedEvidenceId(evKey);
    window.setTimeout(() => {
      const el = document.getElementById(`ins-chat-ev-${turnId}-${chunkId}`);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }, 40);
  };

  const toggleEvidence = (turnId: string, chunkId: string) => {
    const evKey = `${turnId}:${chunkId}`;
    setExpandedEvidenceIds((prev) => {
      const next = new Set(prev);
      if (next.has(evKey)) next.delete(evKey);
      else next.add(evKey);
      return next;
    });
  };

  const renderTurnCitation = (turnId: string, res: InsuranceChatResponse) => {
    return (chunkId: string, key: string) => {
      const lower = chunkId.trim().toLowerCase();
      const idx = res.retrieved_chunks.findIndex(
        (c) => c.chunk_id.trim().toLowerCase() === lower,
      );
      const chunk = idx >= 0 ? res.retrieved_chunks[idx] : undefined;
      if (!chunk) {
        return (
          <span key={key} className="citation-tag cursor-default">
            [Source]
          </span>
        );
      }
      const prefix = chunk.source_type === 'irdai_regulation' ? 'IRDAI' : 'Policy';
      const label = `[${prefix} ${idx + 1} · p.${chunk.page_start}]`;
      const evKey = `${turnId}:${chunk.chunk_id}`;

      return (
        <button
          key={key}
          type="button"
          onClick={() => handleCitationClick(turnId, chunk.chunk_id)}
          className={`citation-tag ${highlightedEvidenceId === evKey ? 'highlighted' : ''}`}
          title={`${chunk.title} — Page ${chunk.page_start}`}
        >
          {label}
        </button>
      );
    };
  };

  const lastDisclaimer =
    [...messages]
      .reverse()
      .find((m) => m.role === 'assistant' && m.response?.disclaimer)?.response?.disclaimer ?? null;

  return (
    <div className="surface-panel p-5 sm:p-7 space-y-5">
      {/* Header Row */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
        <div className="space-y-1">
          <h2 className="font-serif text-xl sm:text-2xl font-medium text-sage-ink flex items-center gap-2">
            <MessageSquare className="w-5 h-5 text-olive-light shrink-0" aria-hidden="true" />
            <span>{title}</span>
          </h2>
          <p className="text-xs sm:text-sm text-sage-support leading-relaxed">{subtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {policyName && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#1A2016] border border-[#323D27] text-[11px] font-mono text-olive-light">
              <FileText className="w-3 h-3" aria-hidden="true" />
              Policy linked: {policyName}
            </span>
          )}
          {messages.length > 0 && (
            <button
              type="button"
              onClick={() => void handleNewConversation()}
              className="btn-olive-secondary px-3 py-1.5 text-xs"
              disabled={loading}
            >
              <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
              <span>New Conversation</span>
            </button>
          )}
        </div>
      </div>

      {headerExtra}

      {/* Conversation History Thread */}
      {messages.length > 0 && (
        <div className="space-y-4 pt-2 border-t border-charcoal-line/60" aria-live="polite">
          {messages.map((msg) => {
            if (msg.role === 'user') {
              return (
                <div key={msg.id} className="flex justify-end">
                  <div className="max-w-3xl rounded-2xl rounded-br-sm bg-olive-wash border border-olive/40 px-4 py-3 text-sm text-sage-ink leading-relaxed">
                    {msg.content}
                  </div>
                </div>
              );
            }

            const res = msg.response;
            const sourcesOpen = Boolean(openSourcesByTurn[msg.id]);

            return (
              <div
                key={msg.id}
                className="rounded-2xl rounded-bl-sm bg-obsidian border border-charcoal-line p-4 sm:p-5 space-y-4"
              >
                {res && (
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[10px] font-mono uppercase tracking-widest px-2.5 py-0.5 rounded bg-[#1A2016] border border-[#323D27] text-olive-light">
                      {MODE_LABELS[res.answer_mode] || 'Insurance Assistant'}
                    </span>
                    {res.policy_name &&
                      res.answer_mode !== 'general' &&
                      res.answer_mode !== 'guidance' &&
                      res.answer_mode !== 'unrelated' && (
                      <span className="text-[11px] font-mono text-sage-dim">
                        {res.policy_name}
                      </span>
                    )}
                  </div>
                )}

                {res && (
                  <InsuranceTurnNotice
                    res={res}
                    onRetry={() => void sendMessage(res.message)}
                    retrying={loading}
                  />
                )}

                <SafeMarkdown
                  content={msg.content}
                  suppressIntroHeadings={SUPPRESSED_INTRO_HEADINGS}
                  renderCitation={res ? renderTurnCitation(msg.id, res) : undefined}
                  highlightKeyFacts
                  splitLongParagraphs
                />

                {/* Separated Comparison Cards for Combined Policy + General/IRDAI Turns */}
                {res?.answer_mode === 'combined' &&
                  (res.policy_findings_summary || res.general_or_irdai_summary) && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                      {res.policy_findings_summary && (
                        <div className="rounded-xl bg-charcoal/80 border border-charcoal-line p-3.5 space-y-1.5">
                          <p className="text-[10px] font-mono uppercase tracking-wider text-olive-light flex items-center gap-1.5">
                            <FileText className="w-3.5 h-3.5" aria-hidden="true" />
                            What Your Policy Says
                          </p>
                          <SafeMarkdown
                            content={res.policy_findings_summary}
                            renderCitation={renderTurnCitation(msg.id, res)}
                            compact
                          />
                        </div>
                      )}
                      {res.general_or_irdai_summary && (
                        <div className="rounded-xl bg-charcoal/80 border border-charcoal-line p-3.5 space-y-1.5">
                          <p className="text-[10px] font-mono uppercase tracking-wider text-sage-support flex items-center gap-1.5">
                            <Scale className="w-3.5 h-3.5" aria-hidden="true" />
                            General Practice &amp; IRDAI Rules
                          </p>
                          <SafeMarkdown
                            content={res.general_or_irdai_summary}
                            renderCitation={renderTurnCitation(msg.id, res)}
                            compact
                          />
                        </div>
                      )}
                    </div>
                  )}

                {/* Step-by-Step Policy Math Summary */}
                {res && res.calculation_steps.length > 0 && (
                  <div className="rounded-xl bg-charcoal/70 border border-olive/30 p-3.5 space-y-2">
                    <p className="text-[10px] font-mono uppercase tracking-wider text-olive-light flex items-center gap-1.5">
                      <Calculator className="w-3.5 h-3.5" aria-hidden="true" />
                      Calculation Breakdown
                    </p>
                    <ul className="space-y-1 text-xs sm:text-sm text-sage-support">
                      {res.calculation_steps.map((step, sIdx) => (
                        <li key={sIdx} className="leading-relaxed">
                          {step}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Expandable Sources for This Turn */}
                {res && res.retrieved_chunks.length > 0 && (
                  <div className="pt-2 border-t border-charcoal-line/60 space-y-2.5">
                    <button
                      type="button"
                      onClick={() =>
                        setOpenSourcesByTurn((prev) => ({ ...prev, [msg.id]: !prev[msg.id] }))
                      }
                      aria-expanded={sourcesOpen}
                      className="inline-flex items-center gap-1.5 text-xs font-mono text-olive-light hover:text-sage-ink transition-colors"
                    >
                      <BookOpen className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>
                        {sourcesOpen
                          ? `Hide Supporting Sources (${res.retrieved_chunks.length})`
                          : `Inspect Supporting Sources (${res.retrieved_chunks.length})`}
                      </span>
                      {sourcesOpen ? (
                        <ChevronUp className="w-3.5 h-3.5" />
                      ) : (
                        <ChevronDown className="w-3.5 h-3.5" />
                      )}
                    </button>

                    {sourcesOpen && (
                      <div className="space-y-2">
                        {res.retrieved_chunks.map((chunk, idx) => {
                          const evKey = `${msg.id}:${chunk.chunk_id}`;
                          return (
                            <InsuranceEvidenceCard
                              key={evKey}
                              chunk={chunk}
                              index={idx + 1}
                              anchorId={`ins-chat-ev-${msg.id}-${chunk.chunk_id}`}
                              isExpanded={expandedEvidenceIds.has(evKey)}
                              isHighlighted={highlightedEvidenceId === evKey}
                              onToggle={() => toggleEvidence(msg.id, chunk.chunk_id)}
                            />
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}

          {loading && (
            <div className="rounded-xl bg-obsidian border border-charcoal-line px-4 py-3 flex items-center gap-2.5 text-xs sm:text-sm text-sage-support">
              <Spinner className="h-4 w-4" />
              <span>Thinking and checking relevant insurance evidence…</span>
            </div>
          )}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-danger-border bg-danger-bg px-4 py-3 text-xs sm:text-sm text-danger-text flex items-start gap-2.5"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {/* Conversational Message Input */}
      <form onSubmit={handleSubmit} className="space-y-3">
        <label htmlFor={`ins-chat-input-${policyId || 'general'}`} className="sr-only">
          Ask any insurance question or follow-up
        </label>
        <div className="flex flex-col sm:flex-row gap-3">
          <textarea
            id={`ins-chat-input-${policyId || 'general'}`}
            rows={2}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                void sendMessage(input);
              }
            }}
            placeholder={placeholder}
            className="w-full rounded-lg bg-obsidian border border-charcoal-line focus:border-olive text-sm text-sage-ink placeholder:text-sage-dim px-4 py-3 resize-y"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="btn-olive-primary sm:self-end shrink-0 min-h-[46px] px-5"
          >
            {loading ? (
              <>
                <Spinner className="h-4 w-4" />
                <span>Replying…</span>
              </>
            ) : (
              <>
                <Send className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{messages.length > 0 ? 'Send Follow-up' : 'Ask Assistant'}</span>
              </>
            )}
          </button>
        </div>
      </form>

      {/* Starter Examples (clearly optional examples only) */}
      <div className="space-y-2">
        <p className="text-[11px] font-mono uppercase tracking-wider text-sage-dim">
          Example questions (or ask anything in your own words)
        </p>
        <div className="flex flex-wrap gap-2">
          {starterExamples.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => void sendMessage(q)}
              disabled={loading}
              className="text-left text-xs px-3 py-1.5 rounded-lg bg-obsidian border border-charcoal-line text-sage-support hover:border-olive hover:text-sage-ink transition-colors"
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      {lastDisclaimer && (
        <p className="text-[11px] text-sage-dim pt-2 border-t border-charcoal-line/60">
          {lastDisclaimer}
        </p>
      )}
    </div>
  );
}
