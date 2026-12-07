import test from 'node:test';
import assert from 'node:assert/strict';
import { retryGenerationOnly, runTwoPhaseQuery, type QueryState } from './queryWorkflow.ts';
import { deduplicateCitations, parseTagChunkIds } from '../answer/citationUtils.ts';
import { categorizeError, summarizeErrorDetail } from '../answer/errorUtils.ts';
import type { AskResponse, ChunkMetadata, CitationResponse } from '../../types/api.ts';

function makeChunk(idx: number): ChunkMetadata {
  return {
    chunk_id: `rbi_kyc_commercial_banks_2025#c${idx}`,
    parent_chunk_id: 'rbi_kyc_commercial_banks_2025#p1',
    doc_id: 'rbi_kyc_commercial_banks_2025',
    regulator: 'RBI',
    title: 'Reserve Bank of India (Commercial Banks – Know Your Customer) Directions, 2025',
    reference_number: 'RBI/DOR/2025-26/169',
    status: 'active',
    section_path: `Chapter III > Section ${idx}`,
    clause: String(idx),
    level: 'clause',
    page_start: 10 + idx,
    page_end: 10 + idx,
    text: `Excerpt ${idx} text`,
    context_header: '[Document: RBI KYC 2025]',
    bm25_score: 1.5,
    dense_score: 0.8,
    rrf_score: 0.03,
    final_score: 0.03,
  };
}

test('runTwoPhaseQuery emits retrieving then generating then done with separated timing', async () => {
  const chunks = Array.from({ length: 7 }, (_, i) => makeChunk(i + 1));
  const stages: string[] = [];
  const askRes: AskResponse = {
    question: 'What are CDD rules?',
    answer: 'Banks must verify customer identity [Citation: rbi_kyc_commercial_banks_2025#c1].',
    citations: [],
    abstained: false,
    abstention_reason: null,
    is_fully_verified: true,
    citation_validation: null,
    retrieved_chunk_ids: chunks.map((c) => c.chunk_id),
    warnings: [],
    model_name: 'gemini-3.5-flash',
    error: null,
    generation_time_ms: 1450,
    retry_attempts: 0,
  };

  const next = await runTwoPhaseQuery(
    { question: '  What are CDD rules? ', regulator: 'RBI', includeWithdrawn: false },
    {
      retrieveFn: async () => ({
        question: 'What are CDD rules?',
        regulator_filter: 'RBI',
        include_withdrawn: false,
        total_retrieved: 7,
        chunks,
        retrieval_time_ms: 310,
      }),
      generateFn: async (req) => {
        assert.equal(req.chunk_ids.length, 7);
        return askRes;
      },
    },
    (s: QueryState) => stages.push(s.stage),
  );

  assert.deepEqual(stages, ['retrieving', 'generating', 'done']);
  assert.equal(next.stage, 'done');
  if (next.stage === 'done') {
    assert.equal(next.chunks.length, 7);
    assert.equal(next.retrievalTimeMs, 310);
    assert.equal(next.answer.retrieval_time_ms, 310);
    assert.equal(next.answer.generation_time_ms, 1450);
    assert.equal(next.answer.error, null);
  }
});

test('runTwoPhaseQuery preserves supporting sources when generation fails or times out', async () => {
  const chunks = Array.from({ length: 7 }, (_, i) => makeChunk(i + 1));

  const next = await runTwoPhaseQuery(
    { question: 'What are CDD rules?', regulator: 'RBI', includeWithdrawn: false },
    {
      retrieveFn: async () => ({
        question: 'What are CDD rules?',
        regulator_filter: 'RBI',
        include_withdrawn: false,
        total_retrieved: 7,
        chunks,
        retrieval_time_ms: 280,
      }),
      generateFn: async () => {
        throw new Error('Request timed out after 65s');
      },
    },
  );

  assert.equal(next.stage, 'done');
  if (next.stage === 'done') {
    assert.equal(next.chunks.length, 7);
    assert.equal(next.answer.answer, '');
    assert.match(next.answer.error ?? '', /timed out/);
    assert.equal(next.answer.retrieved_chunk_ids.length, 7);
  }
});

test('retryGenerationOnly reuses retrieved chunks without repeating retrieval', async () => {
  const chunks = Array.from({ length: 7 }, (_, i) => makeChunk(i + 1));
  let generateCalls = 0;

  const next = await retryGenerationOnly(
    {
      question: 'What are CDD rules?',
      chunks,
      includeWithdrawn: false,
      retrievalTimeMs: 295,
    },
    async (req) => {
      generateCalls += 1;
      assert.equal(req.chunk_ids.length, 7);
      return {
        question: req.question,
        answer: 'Consolidated answer [Citation: rbi_kyc_commercial_banks_2025#c1].',
        citations: [],
        abstained: false,
        abstention_reason: null,
        is_fully_verified: true,
        citation_validation: null,
        retrieved_chunk_ids: req.chunk_ids,
        warnings: [],
        model_name: 'gemini-3.5-flash',
        error: null,
        generation_time_ms: 980,
        retry_attempts: 0,
      };
    },
  );

  assert.equal(generateCalls, 1);
  assert.equal(next.stage, 'done');
  if (next.stage === 'done') {
    assert.equal(next.retrievalTimeMs, 295);
    assert.equal(next.answer.error, null);
  }
});

test('runTwoPhaseQuery exits loading into error state when retrieval fails', async () => {
  const stages: string[] = [];
  const next = await runTwoPhaseQuery(
    { question: 'What are CDD rules?', regulator: 'ALL', includeWithdrawn: false },
    {
      retrieveFn: async () => {
        throw new Error('Network error — backend unreachable');
      },
      generateFn: async () => {
        throw new Error('Should not be called when retrieval fails');
      },
    },
    (s: QueryState) => stages.push(s.stage),
  );

  assert.deepEqual(stages, ['retrieving', 'error']);
  assert.equal(next.stage, 'error');
  if (next.stage === 'error') {
    assert.match(next.message, /Network error/);
  }
});

test('deduplicateCitations removes repeated chunk references while preserving order', () => {
  const mk = (chunk_id: string, is_valid = true): CitationResponse => ({
    chunk_id,
    doc_id: 'rbi_kyc_commercial_banks_2025',
    regulator: 'RBI',
    title: 'RBI KYC 2025',
    reference_number: 'RBI/DOR/2025-26/169',
    section_path: 'Chapter III',
    clause: null,
    page_start: 10,
    page_end: 10,
    status: 'active',
    is_valid,
    validation_errors: [],
  });

  const deduped = deduplicateCitations([mk('c1'), mk('c2'), mk('c1'), mk('c3'), mk('c2')]);
  assert.deepEqual(
    deduped.map((c) => c.chunk_id),
    ['c1', 'c2', 'c3'],
  );
  assert.deepEqual(
    parseTagChunkIds('rbi_kyc_commercial_banks_2025#c1, Citation: rbi_kyc_commercial_banks_2025#c2'),
    ['rbi_kyc_commercial_banks_2025#c1', 'rbi_kyc_commercial_banks_2025#c2'],
  );
});

test('categorizeError separates quota exhaustion from transient 503/504 and truncates verbose details', () => {
  assert.equal(
    categorizeError('Gemini API temporarily unavailable: 429 RESOURCE_EXHAUSTED Free Tier limit exceeded'),
    'quota_exhausted',
  );
  assert.equal(
    categorizeError('Gemini API temporarily unavailable: 503 UNAVAILABLE high demand'),
    'transient_availability',
  );
  assert.equal(
    categorizeError('504 DEADLINE_EXCEEDED'),
    'transient_availability',
  );
  assert.equal(
    categorizeError('401 UNAUTHENTICATED: invalid API key'),
    'configuration',
  );

  const longError = 'x'.repeat(300);
  const summary = summarizeErrorDetail(longError);
  assert.equal(summary.length, 260);
  assert.ok(summary.endsWith('…'));
});
