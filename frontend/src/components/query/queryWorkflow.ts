import type {
  AskResponse,
  ChunkMetadata,
  GenerateRequest,
  RegulatorFilter,
  RetrieveRequest,
  RetrieveResponse,
} from '../../types/api';

export type QueryState =
  | { stage: 'idle' }
  | { stage: 'retrieving' }
  | { stage: 'generating'; chunks: ChunkMetadata[]; retrievalTimeMs: number | null }
  | { stage: 'done'; answer: AskResponse; chunks: ChunkMetadata[]; retrievalTimeMs: number | null }
  | { stage: 'error'; message: string };

export interface TwoPhaseQueryDeps {
  retrieveFn: (req: RetrieveRequest) => Promise<RetrieveResponse>;
  generateFn: (req: GenerateRequest) => Promise<AskResponse>;
}

function buildGenerationFailureAnswer(
  question: string,
  chunks: ChunkMetadata[],
  errorMessage: string,
  retrievalTimeMs: number | null,
): AskResponse {
  return {
    question,
    answer: '',
    citations: [],
    abstained: false,
    abstention_reason: null,
    is_fully_verified: false,
    citation_validation: null,
    retrieved_chunk_ids: chunks.map((c) => c.chunk_id),
    warnings: [
      'A written summary could not be prepared right now, so matching passages from official sources are shown below.',
    ],
    model_name: '',
    error: errorMessage || 'Generation unavailable',
    retrieval_time_ms: retrievalTimeMs,
    generation_time_ms: null,
    retry_attempts: 0,
  };
}

/**
 * Execute retrieval first so supporting sources and progress appear immediately,
 * then run answer generation using the retrieved chunk IDs.
 */
export async function runTwoPhaseQuery(
  params: {
    question: string;
    regulator: RegulatorFilter;
    includeWithdrawn: boolean;
    topK?: number;
  },
  deps: TwoPhaseQueryDeps,
  onProgress?: (state: QueryState) => void,
): Promise<QueryState> {
  const trimmed = params.question.trim();
  const regulatorParam = params.regulator === 'ALL' ? undefined : params.regulator;
  const topK = params.topK ?? 7;

  onProgress?.({ stage: 'retrieving' });

  let retrieved: RetrieveResponse;
  try {
    retrieved = await deps.retrieveFn({
      question: trimmed,
      regulator: regulatorParam,
      include_withdrawn: params.includeWithdrawn,
      top_k: topK,
    });
  } catch (err) {
    const errState: QueryState = {
      stage: 'error',
      message: (err as Error)?.message || 'Unable to retrieve regulatory passages.',
    };
    onProgress?.(errState);
    return errState;
  }

  const chunks = retrieved.chunks;
  const retrievalTimeMs = retrieved.retrieval_time_ms ?? null;

  if (chunks.length === 0) {
    const emptyDone: QueryState = {
      stage: 'done',
      chunks: [],
      retrievalTimeMs,
      answer: {
        question: trimmed,
        answer: 'I could not find enough information in the available official documents to answer this confidently.',
        citations: [],
        abstained: true,
        abstention_reason: 'No matching sections were found in the loaded official sources.',
        is_fully_verified: false,
        citation_validation: null,
        retrieved_chunk_ids: [],
        warnings: [],
        model_name: '',
        error: null,
        retrieval_time_ms: retrievalTimeMs,
        generation_time_ms: 0,
        retry_attempts: 0,
      },
    };
    onProgress?.(emptyDone);
    return emptyDone;
  }

  return retryGenerationOnly(
    {
      question: trimmed,
      chunks,
      includeWithdrawn: params.includeWithdrawn,
      retrievalTimeMs,
    },
    deps.generateFn,
    onProgress,
  );
}

/**
 * Retry ONLY answer generation using already-retrieved chunks without repeating retrieval.
 */
export async function retryGenerationOnly(
  params: {
    question: string;
    chunks: ChunkMetadata[];
    includeWithdrawn: boolean;
    retrievalTimeMs: number | null;
  },
  generateFn: (req: GenerateRequest) => Promise<AskResponse>,
  onProgress?: (state: QueryState) => void,
): Promise<QueryState> {
  const { question, chunks, includeWithdrawn, retrievalTimeMs } = params;

  onProgress?.({
    stage: 'generating',
    chunks,
    retrievalTimeMs,
  });

  try {
    const answer = await generateFn({
      question,
      chunk_ids: chunks.map((c) => c.chunk_id),
      include_withdrawn: includeWithdrawn,
    });
    const doneState: QueryState = {
      stage: 'done',
      chunks,
      retrievalTimeMs,
      answer: {
        ...answer,
        retrieval_time_ms: retrievalTimeMs ?? answer.retrieval_time_ms ?? null,
      },
    };
    onProgress?.(doneState);
    return doneState;
  } catch (err) {
    if ((err as Error)?.name === 'AbortError' && (err as Error)?.message === 'Request superseded') {
      throw err;
    }
    const doneWithErr: QueryState = {
      stage: 'done',
      chunks,
      retrievalTimeMs,
      answer: buildGenerationFailureAnswer(
        question,
        chunks,
        (err as Error)?.message || 'Generation unavailable',
        retrievalTimeMs,
      ),
    };
    onProgress?.(doneWithErr);
    return doneWithErr;
  }
}
