/**
 * TypeScript interfaces that mirror the FastAPI backend Pydantic schemas exactly.
 * Source of truth: src/api/models.py
 *
 * Citation format in answer text: [Citation: <chunk_id>]
 * Example: "Banks must perform CDD [Citation: rbi_kyc_commercial_banks_2025#c042]."
 */

// ─── /ask ────────────────────────────────────────────────────────────────────

export interface AskRequest {
  question: string;
  regulator?: string | null;
  include_withdrawn?: boolean;
  top_k?: number;
}

export interface CitationResponse {
  chunk_id: string;
  doc_id: string;
  regulator: string;
  title: string;
  reference_number: string | null;
  section_path: string;
  clause: string | null;
  page_start: number;
  page_end: number;
  /** "active" | "withdrawn" */
  status: string;
  is_valid: boolean;
  validation_errors: string[];
}

export interface CitationValidationResponse {
  total_citations: number;
  valid_citations: number;
  invalid_citations: number;
  all_valid: boolean;
  is_fully_verified: boolean;
  hallucinated_chunk_ids: string[];
  metadata_mismatches: Record<string, unknown>[];
  withdrawn_warnings: string[];
}

export interface AskResponse {
  question: string;
  answer: string;
  citations: CitationResponse[];
  abstained: boolean;
  abstention_reason: string | null;
  is_fully_verified: boolean;
  citation_validation: CitationValidationResponse | null;
  retrieved_chunk_ids: string[];
  warnings: string[];
  model_name: string;
  error: string | null;
  retrieval_time_ms?: number | null;
  generation_time_ms?: number | null;
  retry_attempts?: number;
}

export interface GenerateRequest {
  question: string;
  chunk_ids: string[];
  include_withdrawn?: boolean;
}

// ─── /retrieve ───────────────────────────────────────────────────────────────

export interface RetrieveRequest {
  question: string;
  regulator?: string | null;
  include_withdrawn?: boolean;
  top_k?: number;
}

export interface ChunkMetadata {
  chunk_id: string;
  parent_chunk_id: string | null;
  doc_id: string;
  regulator: string;
  title: string;
  reference_number: string | null;
  /** "active" | "withdrawn" */
  status: string;
  section_path: string;
  clause: string | null;
  level: string;
  page_start: number;
  page_end: number;
  text: string;
  context_header: string;
  bm25_score: number | null;
  dense_score: number | null;
  rrf_score: number;
  final_score: number;
}

export interface RetrieveResponse {
  question: string;
  regulator_filter: string | null;
  include_withdrawn: boolean;
  total_retrieved: number;
  chunks: ChunkMetadata[];
  retrieval_time_ms?: number | null;
}

// ─── /health ─────────────────────────────────────────────────────────────────

export interface HealthResponse {
  status: 'ok' | 'degraded';
  version: string;
  gemini_configured: boolean;
  gemini_model: string;
  bm25_index_exists: boolean;
  qdrant_db_exists: boolean;
  documents: string[];
  warnings: string[];
}

// ─── UI helpers ──────────────────────────────────────────────────────────────

export type Regulator = 'RBI' | 'SEBI' | 'IRDAI';
export type RegulatorFilter = Regulator | 'ALL';
