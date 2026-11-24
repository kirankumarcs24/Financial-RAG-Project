import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SearchPanel } from '../components/search/SearchPanel';
import { AnswerPanel } from '../components/answer/AnswerPanel';
import { EvidencePanel } from '../components/evidence/EvidencePanel';
import { Spinner } from '../components/ui/Spinner';
import { askQuestion, retrieveChunks } from '../api/client';
import { SAMPLE_QUESTIONS } from '../components/home/SampleQuestions';
import type { AskResponse, ChunkMetadata, RegulatorFilter } from '../types/api';
import { Search, Sparkles } from 'lucide-react';

type PageState =
  | { stage: 'idle' }
  | { stage: 'loading' }
  | { stage: 'done'; answer: AskResponse; chunks: ChunkMetadata[] }
  | { stage: 'error'; message: string };

export function AskPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialQ = searchParams.get('q') ?? '';
  const initialReg = (searchParams.get('regulator') as RegulatorFilter | null) ?? 'ALL';
  const initialWithdrawn = searchParams.get('withdrawn') === 'true';

  const [question, setQuestion] = useState(initialQ);
  const [regulator, setRegulator] = useState<RegulatorFilter>(initialReg);
  const [includeWithdrawn, setIncludeWithdrawn] = useState(initialWithdrawn);
  const [topK, setTopK] = useState(7);
  const [state, setState] = useState<PageState>({ stage: 'idle' });
  const [activeChunkId, setActiveChunkId] = useState<string | null>(null);
  const resultsRef = useRef<HTMLDivElement>(null);

  // Auto-submit when arriving from hero search or sample question chips
  const hasAutoSubmitted = useRef(false);
  useEffect(() => {
    if (initialQ && !hasAutoSubmitted.current) {
      hasAutoSubmitted.current = true;
      void handleSubmit(initialQ, initialReg, initialWithdrawn);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSubmit = useCallback(
    async (
      q = question,
      reg = regulator,
      withdrawn = includeWithdrawn,
    ) => {
      const trimmed = q.trim();
      if (!trimmed) return;

      setState({ stage: 'loading' });
      setActiveChunkId(null);

      // Update URL to reflect current query
      const newParams = new URLSearchParams();
      newParams.set('q', trimmed);
      if (reg !== 'ALL') newParams.set('regulator', reg);
      if (withdrawn) newParams.set('withdrawn', 'true');
      setSearchParams(newParams, { replace: true });

      const regulatorParam = reg === 'ALL' ? undefined : reg;

      try {
        // Fire /ask and /retrieve in parallel with allSettled
        const [askOutcome, retrieveOutcome] = await Promise.allSettled([
          askQuestion({
            question: trimmed,
            regulator: regulatorParam,
            include_withdrawn: withdrawn,
            top_k: topK,
          }),
          retrieveChunks({
            question: trimmed,
            regulator: regulatorParam,
            include_withdrawn: withdrawn,
            top_k: topK,
          }),
        ]);

        if (retrieveOutcome.status === 'fulfilled') {
          const chunks = retrieveOutcome.value.chunks;
          let answer: AskResponse;

          if (askOutcome.status === 'fulfilled') {
            answer = askOutcome.value;
          } else {
            // Retrieval succeeded, but generation failed (e.g. timeout or connection issue)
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
                'Answer generation could not complete, but relevant evidence chunks were successfully retrieved below.',
              ],
              model_name: 'N/A',
              error: (askOutcome.reason as Error).message || 'Generation error',
            };
          }

          setState({ stage: 'done', answer, chunks });
        } else {
          // Retrieval itself failed
          const errMsg =
            (retrieveOutcome.reason as Error).message ||
            (askOutcome.status === 'rejected' ? (askOutcome.reason as Error).message : 'Unknown error');
          setState({ stage: 'error', message: errMsg });
        }

        // Scroll results into view on mobile
        setTimeout(() => {
          resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 100);
      } catch (err) {
        setState({ stage: 'error', message: (err as Error).message });
      }
    },
    [question, regulator, includeWithdrawn, topK, setSearchParams],
  );

  const handleCitationClick = useCallback((chunkId: string) => {
    setActiveChunkId((prev) => (prev === chunkId ? null : chunkId));
  }, []);

  const handleSelectSample = (sampleQ: string, sampleReg: string) => {
    setQuestion(sampleQ);
    const regFilter = sampleReg as RegulatorFilter;
    setRegulator(regFilter);
    void handleSubmit(sampleQ, regFilter, includeWithdrawn);
  };

  return (
    <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Page heading */}
      <div className="mb-6">
        <p className="section-label mb-1">Research Tool</p>
        <h1 className="text-2xl font-semibold text-navy">Ask ReguLens</h1>
        <p className="text-gray-500 text-sm mt-1">
          Answers are grounded in official RBI, SEBI and IRDAI documents and must not be treated as legal advice.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[340px_1fr] gap-6 items-start">
        {/* Left: Search panel (sticky on desktop) */}
        <div className="lg:sticky lg:top-24">
          <SearchPanel
            question={question}
            onQuestionChange={setQuestion}
            regulator={regulator}
            onRegulatorChange={setRegulator}
            includeWithdrawn={includeWithdrawn}
            onIncludeWithdrawnChange={setIncludeWithdrawn}
            topK={topK}
            onTopKChange={setTopK}
            onSubmit={() => void handleSubmit()}
            loading={state.stage === 'loading'}
          />
        </div>

        {/* Right: Results */}
        <div ref={resultsRef}>
          {state.stage === 'idle' && (
            <div className="space-y-6">
              <div className="card p-8 text-center bg-gradient-to-b from-white to-ivory/40">
                <div className="h-12 w-12 rounded-full bg-gold/15 border border-gold/25 flex items-center justify-center mx-auto mb-4">
                  <Search className="h-5 w-5 text-gold-muted" />
                </div>
                <h2 className="text-navy font-semibold text-lg mb-2">Ready to Search</h2>
                <p className="text-gray-500 text-sm max-w-md mx-auto leading-relaxed mb-6">
                  Enter a regulatory question and select a regulator to retrieve evidence-grounded answers from official documents. Or choose a sample question below to start exploring immediately.
                </p>

                {/* Sample questions grid */}
                <div className="text-left max-w-2xl mx-auto">
                  <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-3 flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5 text-gold" /> Suggested Questions
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {SAMPLE_QUESTIONS.map(({ q, regulator: reg, tag }) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => handleSelectSample(q, reg)}
                        className="text-left p-3 rounded-lg border border-gray-200 bg-white hover:border-gold/50 hover:shadow-card transition-all group"
                      >
                        <div className="flex items-center gap-2 mb-1.5">
                          <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-navy/8 text-navy">
                            {reg}
                          </span>
                          <span className="text-[10px] text-gray-400">{tag}</span>
                        </div>
                        <p className="text-xs text-gray-700 leading-snug group-hover:text-navy font-medium">
                          {q}
                        </p>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          {state.stage === 'loading' && (
            <div className="card p-12 text-center">
              <Spinner size="lg" className="mx-auto mb-4" />
              <p className="text-navy font-semibold mb-1">Retrieving regulatory evidence…</p>
              <p className="text-gray-400 text-sm max-w-md mx-auto leading-relaxed">
                Running hybrid BM25 + BGE-M3 dense retrieval across indexed regulatory chunks and generating an evidence-grounded answer.
              </p>
            </div>
          )}

          {state.stage === 'error' && (
            <div className="card p-8">
              <div className="bg-red-50 border border-red-200 rounded-lg px-5 py-4">
                <p className="font-semibold text-red-800 mb-1">Request Failed</p>
                <p className="text-sm text-red-700 leading-relaxed font-mono break-all">{state.message}</p>
                <p className="text-xs text-red-600 mt-2">
                  Verify that the FastAPI backend is running locally on port 8000:
                  <code className="ml-1 px-1.5 py-0.5 bg-red-100 rounded text-red-900 font-mono">
                    .venv\Scripts\python.exe -m uvicorn src.api.main:app --port 8000
                  </code>
                </p>
              </div>
            </div>
          )}

          {state.stage === 'done' && (
            <div className="grid grid-cols-1 xl:grid-cols-[1fr_400px] gap-6 items-start">
              {/* Answer + Citations */}
              <AnswerPanel
                response={state.answer}
                onCitationClick={handleCitationClick}
                activeChunkId={activeChunkId}
              />

              {/* Evidence chunks */}
              <div className="xl:sticky xl:top-24">
                <EvidencePanel
                  chunks={state.chunks}
                  activeChunkId={activeChunkId}
                  onChunkFocused={setActiveChunkId}
                />
              </div>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
