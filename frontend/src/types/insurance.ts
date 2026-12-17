export type InsurancePolicyCategory =
  | 'health'
  | 'term'
  | 'life'
  | 'motor'
  | 'travel'
  | 'home'
  | 'business'
  | 'general';

export interface InsuranceEvidenceChunk {
  chunk_id: string;
  doc_id: string;
  title: string;
  source_type: 'irdai_regulation' | 'uploaded_policy';
  regulator?: string | null;
  section_path: string;
  clause?: string | null;
  page_start: number;
  page_end: number;
  status: string;
  text: string;
  parent_context?: string | null;
  bm25_score?: number | null;
  dense_score?: number | null;
  rrf_score?: number | null;
}

export interface InsuranceCitation {
  chunk_id: string;
  doc_id: string;
  title: string;
  source_type: 'irdai_regulation' | 'uploaded_policy';
  regulator?: string | null;
  section_path: string;
  page_start: number;
  page_end: number;
  status: string;
  quote_snippet: string;
  is_valid: boolean;
}

export interface GeneralInsuranceQuestionRequest {
  question: string;
  policy_category?: InsurancePolicyCategory | null;
  top_k?: number;
}

export interface GeneralInsuranceAnswerResponse {
  question: string;
  topic_detected: string;
  everyday_explanation: string;
  irdai_rules_summary: string;
  key_points: string[];
  buying_checklist: string[];
  example?: string | null;
  citations: InsuranceCitation[];
  retrieved_chunks: InsuranceEvidenceChunk[];
  insufficient_irdai_evidence: boolean;
  ai_used: boolean;
  model_used?: string | null;
  warnings: string[];
  error?: string | null;
  disclaimer: string;
}

export interface UploadedPolicySummary {
  policy_id: string;
  filename: string;
  policy_name: string;
  insurer_name: string;
  policy_type: string;
  page_count: number;
  digital_pages: number;
  ocr_pages: number;
  needs_ocr_pages: number;
  chunk_count: number;
  uploaded_at: string;
  extraction_warnings: string[];
}

export interface InsurancePolicyUploadResponse {
  success: boolean;
  policy: UploadedPolicySummary;
  extracted_facts: Record<string, string>;
}

export interface InsurancePolicyDeleteResponse {
  success: boolean;
  policy_id: string;
  deleted: boolean;
  message: string;
}

export interface PolicyReportSection {
  key: string;
  title: string;
  summary: string;
  items: string[];
  found_in_policy: boolean;
  citations: InsuranceCitation[];
}

export interface PolicyAnalysisReport {
  policy: UploadedPolicySummary;
  sections: PolicyReportSection[];
  key_facts: Record<string, string>;
  retrieved_evidence: InsuranceEvidenceChunk[];
  ai_summary_markdown: string;
  ai_used: boolean;
  warnings: string[];
  error?: string | null;
  disclaimer: string;
}

export interface PolicySuitabilityRequest {
  question: string;
  user_needs?: string | null;
  top_k?: number;
}

export interface PolicySuitabilityResponse {
  policy_id: string;
  question: string;
  user_needs?: string | null;
  needs_provided: boolean;
  direct_answer: string;
  matching_features: string[];
  limitations: string[];
  exclusions_and_costs: string[];
  missing_information: string[];
  questions_for_insurer: string[];
  citations: InsuranceCitation[];
  retrieved_chunks: InsuranceEvidenceChunk[];
  insufficient_evidence: boolean;
  ai_used: boolean;
  warnings: string[];
  error?: string | null;
  disclaimer: string;
}

export type InsuranceAnswerMode = 'general' | 'guidance' | 'policy' | 'combined' | 'unrelated';

export interface InsuranceChatTurn {
  role: 'user' | 'assistant';
  content: string;
  mode?: InsuranceAnswerMode | null;
  timestamp?: string | null;
}

export interface InsuranceChatRequest {
  message: string;
  session_id?: string | null;
  policy_id?: string | null;
  policy_category?: InsurancePolicyCategory | null;
  user_needs?: string | null;
  history?: InsuranceChatTurn[];
  top_k?: number;
}

export interface InsuranceChatResponse {
  session_id: string;
  policy_id?: string | null;
  policy_name?: string | null;
  message: string;
  standalone_query: string;
  answer_mode: InsuranceAnswerMode;
  answer_markdown: string;
  policy_findings_summary?: string | null;
  general_or_irdai_summary?: string | null;
  calculation_steps: string[];
  citations: InsuranceCitation[];
  retrieved_chunks: InsuranceEvidenceChunk[];
  history: InsuranceChatTurn[];
  turn_count: number;
  insufficient_evidence: boolean;
  ai_used: boolean;
  response_status?:
    | 'gemini_success'
    | 'fallback_used'
    | 'insufficient_evidence'
    | 'gemini_timeout'
    | 'quota_exhausted'
    | 'service_unavailable'
    | 'retrieval_error'
    | 'error';
  error_category?:
    | 'quota_exhausted'
    | 'timeout'
    | 'service_unavailable'
    | 'configuration'
    | 'retrieval_error'
    | 'unknown'
    | null;
  model_used?: string | null;
  warnings: string[];
  error?: string | null;
  disclaimer: string;
}

export interface InsuranceChatClearResponse {
  success: boolean;
  session_id: string;
  cleared: boolean;
  message: string;
}
