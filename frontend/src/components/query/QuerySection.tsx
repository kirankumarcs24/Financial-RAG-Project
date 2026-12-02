import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SearchPanel } from '../search/SearchPanel';
import { SampleQuestions } from '../home/SampleQuestions';
import { AnswerPanel } from '../answer/AnswerPanel';
import { EvidencePanel } from '../evidence/EvidencePanel';
import { Spinner } from '../ui/Spinner';
import { askQuestion, retrieveChunks } from '../../api/client';
import { useScrollReveal } from '../../hooks/useScrollReveal';
import type { AskResponse, ChunkMetadata, RegulatorFilter } from '../../types/api';
import { AlertCircle } from 'lucide-react';

type QueryState =
  | { stage: 'idle' }
  | { stage: 'loading' }
  | { stage: 'done'; answer: AskResponse; chunks: ChunkMetadata[] }
  | { stage: 'error'; message: string };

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
  const [state, setState] = useState<QueryState>({ stage: 'idle' });
  const [activeChunkId, setActiveChunkId] = useState<string | null>(null);
  const resultsRef = useRef<HTMLDivElement>(null);

  const executeQuery = useCallback(
    async (
      q = question,
      reg = regulator,
      withdrawn = includeWithdrawn,
    ) => {
      const trimmed = q.trim();
      if (!trimmed) return;

      setState({ stage: 'loading' });
      setActiveChunkId(null);

      const newParams = new URLSearchParams();
      newParams.set('q', trimmed);
      if (reg !== 'ALL') newParams.set('regulator', reg);
      if (withdrawn) newParams.set('withdrawn', 'true');
      setSearchParams(newParams, { replace: true });

      const regulatorParam = reg === 'ALL' ? undefined : reg;

      try {
        const [askOutcome, retrieveOutcome] = await Promise.allSettled([
          askQuestion({
            question: trimmed,
            regulator: regulatorParam,
            include_withdrawn: withdrawn,
            top_k: DEFAULT_TOP_K,
          }),
          retrieveChunks({
            question: trimmed,
            regulator: regulatorParam,
            include_withdrawn: withdrawn,
            top_k: DEFAULT_TOP_K,
          }),
        ]);

        if (retrieveOutcome.status === 'fulfilled') {
          const chunks = retrieveOutcome.value.chunks;
          let answer: AskResponse;

          if (askOutcome.status === 'fulfilled') {
            answer = askOutcome.value;
          } else {
            answer = {
              question: trimmed,
              answer: '',
              citations: [],
              abstained: false,
              abstention_reason: null,
              is_fully_verified: false,
              citation_validation: null,
              retrieved_chunk_ids: chunks.map((c) => c.chunk_id),
              warnings: [
                'A synthesized answer could not be generated right now, but relevant supporting passages from official regulations were retrieved.',
              ],
              model_name: '',
              error: (askOutcome.reason as Error).message || 'Generation unavailable',
            };
          }

          setState({ stage: 'done', answer, chunks });
        } else {
          const errMsg =
            (retrieveOutcome.reason as Error).message ||
            (askOutcome.status === 'rejected' ? (askOutcome.reason as Error).message : 'Unable to reach service');
          setState({ stage: 'error', message: errMsg });
        }

        setTimeout(() => {
          resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }, 100);
      } catch (err) {
        setState({ stage: 'error', message: (err as Error).message });
      }
    },
    [question, regulator, includeWithdrawn, setSearchParams],
  );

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
          <p className="section-kicker mb-2.5">Regulatory Inquiry</p>
          <h2 className="font-serif text-3xl sm:text-4xl font-normal text-sage-ink tracking-tight mb-3">
            Query Indian Financial Regulations
          </h2>
          <p className="text-sm sm:text-base text-sage-support leading-relaxed">
            Ask a compliance or regulatory question across RBI, SEBI, and IRDAI publications.
            Every response is grounded in official document text with verifiable citations and page references.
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
          loading={state.stage === 'loading'}
        />

        {/* Sample Queries */}
        {state.stage === 'idle' && (
          <SampleQuestions onSelect={handleSampleSelect} disabled={false} />
        )}

        {/* Results Container */}
        <div ref={resultsRef} className="mt-8">
          {state.stage === 'loading' && (
            <div className="surface-panel p-10 sm:p-12 text-center">
              <Spinner size="lg" className="mx-auto mb-4" />
              <p className="font-serif text-xl text-sage-ink mb-1.5">
                Searching Regulatory Documents…
              </p>
              <p className="text-xs sm:text-sm text-sage-dim max-w-md mx-auto leading-relaxed">
                Locating relevant regulatory passages and verifying source references.
              </p>
            </div>
          )}

          {state.stage === 'error' && (
            <div className="bg-warning-bg border border-warning-border rounded-lg p-6">
              <div className="flex items-start gap-3">
                <AlertCircle className="h-5 w-5 text-warning-text shrink-0 mt-0.5" strokeWidth={1.75} />
                <div>
                  <p className="font-serif text-base font-medium text-sage-ink mb-1">
                    Unable to Complete Regulatory Search
                  </p>
                  <p className="text-xs sm:text-sm text-warning-text/90 leading-relaxed">
                    The regulatory search service is currently unreachable or encountered an unexpected error.
                    Please verify the service connection and try again.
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
              <div className="grid grid-cols-1 lg:grid-cols-[1.25fr_0.95fr] gap-6 items-start">
                <AnswerPanel
                  response={state.answer}
                  onCitationClick={handleCitationClick}
                  activeChunkId={activeChunkId}
                  onRetry={() => void executeQuery()}
                />

                <div className="lg:sticky lg:top-24">
                  <EvidencePanel
                    chunks={state.chunks}
                    activeChunkId={activeChunkId}
                    onChunkFocused={setActiveChunkId}
                  />
                </div>
              </div>

              <SampleQuestions onSelect={handleSampleSelect} disabled={false} />
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
