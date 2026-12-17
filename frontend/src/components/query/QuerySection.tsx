import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SearchPanel } from '../search/SearchPanel';
import { SampleQuestions } from '../home/SampleQuestions';
import { AnswerPanel } from '../answer/AnswerPanel';
import { EvidencePanel } from '../evidence/EvidencePanel';
import { Spinner } from '../ui/Spinner';
import {
  askQuestion,
  deleteUserRegulatoryPdf,
  generateFromChunks,
  retrieveChunks,
  uploadUserRegulatoryPdf,
} from '../../api/client';
import {
  retryGenerationOnly,
  runTwoPhaseQuery,
  type QueryState,
} from './queryWorkflow';
import { useScrollReveal } from '../../hooks/useScrollReveal';
import type {
  AnswerMode,
  ConversationTurn,
  RegulatorFilter,
  UserRegDocUploadResponse,
} from '../../types/api';
import { AlertCircle, CheckCircle2, RotateCcw } from 'lucide-react';

export interface PendingLibraryQuery {
  question: string;
  regulator: RegulatorFilter;
  includeWithdrawn: boolean;
  nonce: number;
}

interface QuerySectionProps {
  pendingQuery?: PendingLibraryQuery | null;
}

const DEFAULT_TOP_K = 7;

export function QuerySection({ pendingQuery }: QuerySectionProps) {
  const { ref: revealRef, visible } = useScrollReveal<HTMLElement>(0.05);
  const [searchParams, setSearchParams] = useSearchParams();

  const initialQ = searchParams.get('q') ?? '';
  const initialReg = (searchParams.get('regulator') as RegulatorFilter | null) ?? 'ALL';
  const initialWithdrawn = searchParams.get('withdrawn') === 'true';

  const [question, setQuestion] = useState(initialQ);
  const [regulator, setRegulator] = useState<RegulatorFilter>(initialReg);
  const [includeWithdrawn, setIncludeWithdrawn] = useState(initialWithdrawn);
  const [docType, setDocType] = useState<string>('');
  const [answerMode, setAnswerMode] = useState<AnswerMode>('auto');
  const [userDoc, setUserDoc] = useState<UserRegDocUploadResponse | null>(null);
  const [uploadingUserDoc, setUploadingUserDoc] = useState(false);
  const [userDocError, setUserDocError] = useState<string | null>(null);
  const [conversationHistory, setConversationHistory] = useState<ConversationTurn[]>([]);
  const [state, setState] = useState<QueryState>({ stage: 'idle' });
  const [activeChunkId, setActiveChunkId] = useState<string | null>(null);
  const resultsRef = useRef<HTMLDivElement>(null);
  const inFlightControllerRef = useRef<AbortController | null>(null);

  const isBusy = state.stage === 'retrieving' || state.stage === 'generating';

  const startFreshController = () => {
    if (inFlightControllerRef.current) {
      inFlightControllerRef.current.abort();
    }
    const controller = new AbortController();
    inFlightControllerRef.current = controller;
    return controller;
  };

  useEffect(() => {
    return () => {
      inFlightControllerRef.current?.abort();
    };
  }, []);

  const executeQuery = useCallback(
    async (
      q = question,
      reg = regulator,
      withdrawn = includeWithdrawn,
      selectedDocType = docType,
      selectedMode = answerMode,
      activeUserDocId = userDoc?.user_doc_id ?? null,
      historySnapshot = conversationHistory,
    ) => {
      const trimmed = q.trim();
      if (!trimmed) return;

      const controller = startFreshController();
      setActiveChunkId(null);

      const newParams = new URLSearchParams();
      newParams.set('q', trimmed);
      if (reg !== 'ALL') newParams.set('regulator', reg);
      if (withdrawn) newParams.set('withdrawn', 'true');
      setSearchParams(newParams, { replace: true });

      try {
        const finalState = await runTwoPhaseQuery(
          {
            question: trimmed,
            regulator: reg,
            includeWithdrawn: withdrawn,
            topK: DEFAULT_TOP_K,
            docType: selectedDocType || null,
            userDocId: activeUserDocId,
            answerMode: selectedMode,
            conversationHistory: historySnapshot,
          },
          {
            retrieveFn: (req) => retrieveChunks(req, controller.signal),
            generateFn: (req) => generateFromChunks(req, controller.signal),
            askFn: (req) => askQuestion(req, controller.signal),
          },
          (next) => {
            if (!controller.signal.aborted) {
              setState(next);
            }
          },
        );

        if (!controller.signal.aborted) {
          if (finalState.stage === 'done' && !finalState.answer.error && finalState.answer.answer) {
            setConversationHistory((prev) => [
              ...prev.slice(-4),
              { role: 'user', content: trimmed },
              { role: 'assistant', content: finalState.answer.answer.slice(0, 500) },
            ]);
          }
          setTimeout(() => {
            resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
          }, 100);
        }
      } catch (err) {
        if ((err as Error)?.name === 'AbortError' && (err as Error)?.message === 'Request superseded') {
          return;
        }
        if (!controller.signal.aborted) {
          setState({
            stage: 'error',
            message: (err as Error)?.message || 'Unexpected query error',
          });
        }
      } finally {
        if (inFlightControllerRef.current === controller) {
          inFlightControllerRef.current = null;
        }
      }
    },
    [question, regulator, includeWithdrawn, docType, answerMode, userDoc, conversationHistory, setSearchParams],
  );

  const handleUploadUserDoc = async (file: File) => {
    setUploadingUserDoc(true);
    setUserDocError(null);
    try {
      const uploaded = await uploadUserRegulatoryPdf(file);
      setUserDoc(uploaded);
    } catch (err) {
      setUserDocError((err as Error)?.message || 'Could not process the selected PDF.');
    } finally {
      setUploadingUserDoc(false);
    }
  };

  const handleRemoveUserDoc = async () => {
    if (!userDoc) return;
    const id = userDoc.user_doc_id;
    setUserDoc(null);
    setUserDocError(null);
    try {
      await deleteUserRegulatoryPdf(id);
    } catch {
      // Session already gone or expired
    }
  };

  const handleRetryGeneration = useCallback(async () => {
    if (state.stage !== 'done' || isBusy) return;
    if (state.chunks.length === 0) {
      await executeQuery();
      return;
    }

    const controller = startFreshController();
    try {
      await retryGenerationOnly(
        {
          question: state.answer.question || question.trim(),
          chunks: state.chunks,
          includeWithdrawn,
          retrievalTimeMs: state.retrievalTimeMs,
          userDocId: userDoc?.user_doc_id ?? null,
          answerMode,
          conversationHistory,
        },
        (req) => generateFromChunks(req, controller.signal),
        (next) => {
          if (!controller.signal.aborted) {
            setState(next);
          }
        },
      );
    } catch (err) {
      if ((err as Error)?.name === 'AbortError' && (err as Error)?.message === 'Request superseded') {
        return;
      }
      if (!controller.signal.aborted) {
        setState({
          stage: 'done',
          chunks: state.chunks,
          retrievalTimeMs: state.retrievalTimeMs,
          answer: {
            ...state.answer,
            answer: '',
            abstained: false,
            is_fully_verified: false,
            error: (err as Error)?.message || 'Generation unavailable',
          },
        });
      }
    } finally {
      if (inFlightControllerRef.current === controller) {
        inFlightControllerRef.current = null;
      }
    }
  }, [state, isBusy, question, includeWithdrawn, executeQuery]);

  const hasAutoSubmitted = useRef(false);
  useEffect(() => {
    if (initialQ && !hasAutoSubmitted.current) {
      hasAutoSubmitted.current = true;
      void executeQuery(initialQ, initialReg, initialWithdrawn);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!pendingQuery) return;
    setQuestion(pendingQuery.question);
    setRegulator(pendingQuery.regulator);
    setIncludeWithdrawn(pendingQuery.includeWithdrawn);
    void executeQuery(pendingQuery.question, pendingQuery.regulator, pendingQuery.includeWithdrawn);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingQuery?.nonce]);

  const handleSampleSelect = (sampleQ: string, sampleReg: RegulatorFilter) => {
    if (isBusy) return;
    setQuestion(sampleQ);
    setRegulator(sampleReg);
    void executeQuery(sampleQ, sampleReg, includeWithdrawn);
  };

  const handleCitationClick = useCallback((chunkId: string) => {
    setActiveChunkId((prev) => (prev === chunkId ? null : chunkId));
  }, []);

  return (
    <section
      id="query"
      ref={revealRef}
      className={`reveal-section ${visible ? 'is-visible' : ''} bg-obsidian py-24 sm:py-32 scroll-mt-[72px]`}
    >
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Section Heading */}
        <div className="max-w-2xl mb-10">
          <p className="section-kicker mb-2.5">Financial Rules Guide</p>
          <h2 className="font-serif text-3xl sm:text-4xl font-normal text-sage-ink tracking-tight mb-3">
            Ask a Question About Financial Rules
          </h2>
          <p className="text-sm sm:text-base text-sage-support leading-relaxed">
            Ask us about RBI, SEBI or IRDAI rules. We will explain the answer in simple English and
            show you the official source.
          </p>
        </div>

        {/* Query Form */}
        <SearchPanel
          question={question}
          onQuestionChange={setQuestion}
          regulator={regulator}
          onRegulatorChange={setRegulator}
          includeWithdrawn={includeWithdrawn}
          onIncludeWithdrawnChange={setIncludeWithdrawn}
          onSubmit={() => void executeQuery()}
          loading={isBusy}
          loadingLabel={state.stage === 'generating' ? 'Writing simple answer…' : 'Searching rules…'}
          docType={docType}
          onDocTypeChange={setDocType}
          answerMode={answerMode}
          onAnswerModeChange={setAnswerMode}
          userDoc={userDoc}
          onUploadUserDoc={(file) => void handleUploadUserDoc(file)}
          onRemoveUserDoc={() => void handleRemoveUserDoc()}
          uploadingUserDoc={uploadingUserDoc}
          userDocError={userDocError}
        />

        {conversationHistory.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-sage-dim bg-obsidian-soft border border-charcoal-line rounded-sm px-3 py-2">
            <span>
              Follow-up mode active ({Math.floor(conversationHistory.length / 2)} prior turn
              {Math.floor(conversationHistory.length / 2) === 1 ? '' : 's'} remembered for context)
            </span>
            <button
              type="button"
              onClick={() => setConversationHistory([])}
              className="inline-flex items-center gap-1 text-olive-light hover:underline"
            >
              <RotateCcw className="h-3 w-3" />
              Start new topic
            </button>
          </div>
        )}

        {/* Sample Queries */}
        {state.stage === 'idle' && (
          <SampleQuestions onSelect={handleSampleSelect} disabled={isBusy} />
        )}

        {/* Results & Separated Two-Stage Progress */}
        <div ref={resultsRef} className="mt-8 space-y-6">
          {(state.stage === 'retrieving' || state.stage === 'generating') && (
            <div className="surface-panel p-6 sm:p-7 space-y-4">
              {/* Stage 1: Retrieval Progress */}
              <div className="flex items-start gap-3">
                {state.stage === 'retrieving' ? (
                  <Spinner size="sm" className="mt-0.5" />
                ) : (
                  <CheckCircle2 className="h-4 w-4 text-olive-light shrink-0 mt-0.5" strokeWidth={2} />
                )}
                <div className="text-xs sm:text-sm">
                  <span className="font-medium text-sage-ink block">
                    {state.stage === 'retrieving'
                      ? 'Step 1 of 2 — Looking up matching official documents…'
                      : `Step 1 of 2 — Found ${state.chunks.length} official rule passages${
                          state.retrievalTimeMs != null
                            ? ` (${(state.retrievalTimeMs / 1000).toFixed(2)}s)`
                            : ''
                        }`}
                  </span>
                  {state.stage === 'retrieving' && (
                    <span className="text-[11px] text-sage-dim mt-1 block">
                      The first question after startup can take up to a minute while search tools finish loading.
                    </span>
                  )}
                </div>
              </div>

              {/* Stage 2: Answer Generation Progress */}
              <div className="flex items-center gap-3">
                {state.stage === 'generating' ? (
                  <Spinner size="sm" />
                ) : (
                  <span className="h-4 w-4 rounded-full border border-charcoal-line inline-block shrink-0" />
                )}
                <div className="text-xs sm:text-sm">
                  <span
                    className={
                      state.stage === 'generating'
                        ? 'font-medium text-sage-ink'
                        : 'text-sage-dim'
                    }
                  >
                    {state.stage === 'generating'
                      ? 'Step 2 of 2 — Writing a simple English explanation from the official text…'
                      : 'Step 2 of 2 — Write a simple English explanation'}
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* Immediately display retrieved sources while generation is still running */}
          {state.stage === 'generating' && (
            <EvidencePanel
              chunks={state.chunks}
              activeChunkId={activeChunkId}
              onChunkFocused={setActiveChunkId}
            />
          )}

          {state.stage === 'error' && (
            <div className="bg-warning-bg border border-warning-border rounded-lg p-6">
              <div className="flex items-start gap-3">
                <AlertCircle className="h-5 w-5 text-warning-text shrink-0 mt-0.5" strokeWidth={1.75} />
                <div>
                  <p className="font-serif text-base font-medium text-sage-ink mb-1">
                    Could Not Complete Search
                  </p>
                  <p className="text-xs sm:text-sm text-warning-text/90 leading-relaxed">
                    We could not reach the search service or finish your request right now. Please check your connection and try again.
                  </p>
                  {!state.message.toLowerCase().includes('uvicorn') && (
                    <p className="text-[11px] font-mono text-warning-muted mt-2 break-words">
                      {state.message}
                    </p>
                  )}
                </div>
              </div>
            </div>
          )}

          {state.stage === 'done' && (
            <div className="space-y-6">
              {/* Primary Content: One Consolidated Regulatory Answer */}
              <AnswerPanel
                response={state.answer}
                onCitationClick={handleCitationClick}
                activeChunkId={activeChunkId}
                onRetry={() => void handleRetryGeneration()}
                retrying={isBusy}
              />

              {/* Secondary Evidence: Expandable Supporting Sources */}
              <EvidencePanel
                chunks={state.chunks}
                activeChunkId={activeChunkId}
                onChunkFocused={setActiveChunkId}
              />

              <SampleQuestions onSelect={handleSampleSelect} disabled={isBusy} />
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
