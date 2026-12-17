/**
 * TypeScript interfaces that mirror the FastAPI backend Pydantic schemas exactly.
 * Source of truth: src/api/models.py
 *
 * Citation format in answer text: [Citation: <chunk_id>]
 * Example: "Banks must perform CDD [Citation: rbi_kyc_commercial_banks_2025#c042]."
 */

// ─── /ask ────────────────────────────────────────────────────────────────────

export type AnswerMode = 'auto' | 'regulatory_interpretation' | 'general_education';

export interface ConversationTurn {
  role: 'user' | 'assistant';
  content: string;
}

export interface AskRequest {
  question: string;
  regulator?: string | null;
  include_withdrawn?: boolean;
  top_k?: number;
  doc_type?: string | null;
  status_filter?: string | null;
  user_doc_id?: string | null;
  answer_mode?: AnswerMode;
  conversation_history?: ConversationTurn[];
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
  /** "active" | "withdrawn" | "superseded" | "proposed" | "user_provided" */
  status: string;
  is_valid: boolean;
  validation_errors: string[];
  source_origin?: string;
  doc_type?: string | null;
  publication_date?: string | null;
  effective_date?: string | null;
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
  resolved_mode?: 'regulatory_interpretation' | 'general_education';
  mode_notice?: string | null;
  user_doc_id?: string | null;
  effective_query?: string | null;
}

export interface GenerateRequest {
  question: string;
  chunk_ids: string[];
  include_withdrawn?: boolean;
  user_doc_id?: string | null;
  answer_mode?: AnswerMode;
  conversation_history?: ConversationTurn[];
}

// ─── /retrieve ───────────────────────────────────────────────────────────────

export interface RetrieveRequest {
  question: string;
  regulator?: string | null;
  include_withdrawn?: boolean;
  top_k?: number;
  doc_type?: string | null;
  status_filter?: string | null;
  user_doc_id?: string | null;
  conversation_history?: ConversationTurn[];
}

export interface ChunkMetadata {
  chunk_id: string;
  parent_chunk_id: string | null;
  doc_id: string;
  regulator: string;
  title: string;
  reference_number: string | null;
  /** "active" | "withdrawn" | "superseded" | "proposed" | "user_provided" */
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
  source_origin?: string;
  doc_type?: string | null;
  publication_date?: string | null;
  effective_date?: string | null;
  version?: string | null;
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

// ─── Regulatory Sources & User PDF Upload ───────────────────────────────────

export interface RegulatorySourceItem {
  doc_id: string;
  title: string;
  regulator: string;
  doc_type: string;
  source_type?: string;
  source_url: string | null;
  publication_date: string | null;
  effective_date: string | null;
  last_updated_date?: string | null;
  reference_number: string | null;
  version: string | null;
  status: string;
  superseded_by?: string | null;
  amends_doc_id?: string | null;
  supersedes_doc_id?: string | null;
  page_count: number;
  child_chunk_count?: number;
  chunk_count?: number;
  indexed?: boolean;
  processing_status: string;
  error_message?: string | null;
  file_sha256?: string | null;
}

export interface PortalLinkItem {
  regulator: string;
  label: string;
  portal_url: string;
  doc_types: string[];
  allowed_hosts: string[];
}

export interface RegulatorySourcesResponse {
  sources: RegulatorySourceItem[];
  summary: Record<string, unknown>;
  supported_doc_types: Record<string, string[]>;
  approved_domains: string[];
  portal_links: PortalLinkItem[];
}

export interface UserRegDocUploadResponse {
  success: boolean;
  user_doc_id: string;
  filename: string;
  title: string;
  page_count: number;
  chunk_count: number;
  source_origin: string;
  status: string;
  notice: string;
}

export interface AdminImportUrlRequest {
  url: string;
  regulator: string;
  doc_type: string;
  title?: string | null;
  publication_date?: string | null;
  effective_date?: string | null;
  reference_number?: string | null;
  version?: string | null;
  status?: string;
  superseded_by?: string | null;
}
