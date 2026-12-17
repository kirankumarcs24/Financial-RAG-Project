/**
 * TypeScript interfaces mirroring the FastAPI /company/* Pydantic schemas.
 * Sources of truth: src/company/models.py and src/api/company_models.py
 */

export type ValidationStatus = 'verified' | 'needs_review' | 'rejected';

export type AvailabilityStage =
  | 'profile_only'
  | 'financials_only'
  | 'partial_coverage'
  | 'indexed'
  | 'processing_required';

export interface CompanyDataAvailability {
  profile_available: boolean;
  financial_data_available: boolean;
  annual_reports_indexed: boolean;
  announcements_available: boolean;
  partial_report_coverage?: boolean;
  processing_required?: boolean;
  last_available_fiscal_year: string | null;
  financial_years_count: number;
  needs_review_count?: number;
  indexed_documents_count: number;
  announcements_count: number;
  bm25_pages_indexed?: number;
  dense_pages_indexed?: number;
  total_report_pages?: number;
  availability_stage?: AvailabilityStage;
}

export interface CompanyProfile {
  symbol: string;
  name: string;
  exchange: string;
  bse_code: string | null;
  isin: string | null;
  cin: string | null;
  sector: string;
  industry: string;
  headquarters: string;
  ir_website: string | null;
  overview: string;
  source_name: string;
  document_reference: string;
  source_url: string | null;
  data_availability?: CompanyDataAvailability | null;
}

export interface FinancialStatementRecord {
  symbol: string;
  fiscal_year: string;
  fiscal_year_end: string;
  reporting_period: string;
  statement_type: 'consolidated' | 'standalone';
  accounting_standard: string;
  currency_unit: string;
  revenue: number | null;
  operating_profit: number | null;
  finance_cost: number | null;
  profit_before_tax: number | null;
  net_profit: number | null;
  total_assets: number | null;
  total_equity: number | null;
  current_assets: number | null;
  current_liabilities: number | null;
  non_current_liabilities: number | null;
  total_debt: number | null;
  operating_cash_flow: number | null;
  capex: number | null;
  net_interest_income?: number | null;
  total_deposits?: number | null;
  total_advances?: number | null;
  gross_npa_pct?: number | null;
  net_npa_pct?: number | null;
  capital_adequacy_ratio_pct?: number | null;
  casa_ratio_pct?: number | null;
  net_interest_margin_pct?: number | null;
  notes: string | null;
  source_name: string;
  document_reference: string;
  source_url: string | null;
  source_page?: number | null;
  original_unit?: string | null;
  unit_conversion_note?: string | null;
  original_values?: Record<string, unknown>;
  validation_status?: ValidationStatus;
  validation_notes?: string | null;
}

export interface CalculatedRatios {
  symbol: string;
  fiscal_year: string;
  reporting_period: string;
  statement_type: string;
  currency_unit: string;
  is_banking_entity?: boolean;
  operating_margin_pct: number | null;
  net_profit_margin_pct: number | null;
  return_on_equity_pct: number | null;
  debt_to_equity: number | null;
  interest_coverage: number | null;
  current_ratio: number | null;
  cfo_to_pat_ratio: number | null;
  free_cash_flow: number | null;
  revenue_yoy_growth_pct: number | null;
  net_profit_yoy_growth_pct: number | null;
  loan_to_deposit_ratio_pct?: number | null;
  nii_to_assets_pct?: number | null;
  roa_pct?: number | null;
  reported_gross_npa_pct?: number | null;
  reported_net_npa_pct?: number | null;
  reported_car_pct?: number | null;
  reported_nim_pct?: number | null;
  reported_casa_pct?: number | null;
  missing_inputs: string[];
  source_name: string;
  document_reference: string;
  source_url: string | null;
}

export interface MultiYearTrendSummary {
  symbol: string;
  years_covered: string[];
  latest_fiscal_year: string | null;
  revenue_cagr_pct: number | null;
  operating_profit_cagr_pct: number | null;
  net_profit_cagr_pct: number | null;
  yearly_ratios: CalculatedRatios[];
  data_provenance_notes: string[];
}

export interface CompanyAnnouncement {
  announcement_id: string;
  symbol: string;
  announced_date: string;
  category: string;
  title: string;
  summary: string;
  fiscal_year: string | null;
  source_name: string;
  document_reference: string;
  source_url: string | null;
}

export interface CompanyDocumentRecord {
  doc_id: string;
  symbol: string;
  title: string;
  doc_type: string;
  fiscal_year: string;
  reporting_period: string;
  file_path: string | null;
  source_name: string;
  document_reference: string;
  source_url: string | null;
  publication_date?: string | null;
  download_date?: string | null;
  ingestion_status?: string;
  download_note?: string | null;
  file_sha256?: string | null;
  page_count?: number | null;
  bm25_pages_indexed?: number | null;
  dense_pages_indexed?: number | null;
  coverage_type?: string | null;
}

export interface AcquisitionRecord {
  acquisition_id: string;
  symbol: string;
  fiscal_year: string;
  report_title: string;
  source_url: string;
  publication_date: string | null;
  download_date: string;
  status: string;
  local_path: string | null;
  file_sha256: string | null;
  reason: string | null;
}

export interface CompanyEntityRelation {
  company: string;
  symbol: string;
  relation: string;
  value: string;
  period: string | null;
  unit: string | null;
  currency: string | null;
}

export interface CompanyRetrievedChunk {
  chunk_id: string;
  parent_chunk_id: string | null;
  doc_id: string;
  symbol: string;
  company_name: string;
  title: string;
  doc_type: string;
  fiscal_year: string;
  reporting_period: string;
  section_path: string;
  page_start: number;
  page_end: number;
  chunk_type: string;
  text: string;
  context_header: string;
  full_content: string;
  parent_context: string | null;
  kv_evidence: string[];
  er_evidence: CompanyEntityRelation[];
  currency: string | null;
  unit: string | null;
  source_name: string;
  document_reference: string;
  source_url: string | null;
  bm25_score: number | null;
  dense_score: number | null;
  rrf_score: number;
  final_score: number;
}

export interface CompanyAnswerCitation {
  chunk_id: string;
  doc_id: string;
  symbol: string;
  title: string;
  fiscal_year: string;
  section_path: string;
  page_start: number;
  page_end: number;
  source_name: string;
  is_valid: boolean;
}

export interface CompanyRAGAnswer {
  question: string;
  symbol: string | null;
  fiscal_year: string | null;
  answer: string;
  citations: CompanyAnswerCitation[];
  retrieved_chunks: CompanyRetrievedChunk[];
  is_fully_verified: boolean;
  abstained: boolean;
  error: string | null;
  warnings: string[];
}

export interface AnalysisSection {
  heading: string;
  deterministic_summary: string;
  ai_explanation: string | null;
  supporting_chunk_ids: string[];
}

export interface CompanyIntelligenceReport {
  symbol: string;
  company_name: string;
  profile: CompanyProfile;
  statement_type: string;
  fiscal_years_requested: string | null;
  fiscal_years_analyzed: string[];
  verified_financial_facts: FinancialStatementRecord[];
  announcements: CompanyAnnouncement[];
  available_documents: CompanyDocumentRecord[];
  calculated_metrics: MultiYearTrendSummary;
  growth_analysis: AnalysisSection;
  profitability_analysis: AnalysisSection;
  liquidity_and_leverage_analysis: AnalysisSection;
  cash_flow_analysis: AnalysisSection;
  risk_and_commentary_analysis: AnalysisSection;
  ai_generated_summary: string | null;
  ai_available: boolean;
  ai_model_name: string | null;
  retrieved_evidence: CompanyRetrievedChunk[];
  citations: CompanyAnswerCitation[];
  citations_verified: boolean;
  missing_data_warnings: string[];
  source_limitations: string[];
  provenance_references: string[];
  error: string | null;
}

// ─── Endpoint Request / Response Contracts ────────────────────────────────────

export interface CompanySearchResponse {
  query: string;
  total: number;
  total_matching?: number;
  offset?: number;
  limit?: number;
  has_more?: boolean;
  sectors?: string[];
  results: CompanyProfile[];
}

export interface CompanyProfileResponse {
  profile: CompanyProfile;
  data_availability?: CompanyDataAvailability;
  available_documents: CompanyDocumentRecord[];
  announcements: CompanyAnnouncement[];
  acquisition_logs?: AcquisitionRecord[];
}

export interface CompanyFinancialsResponse {
  symbol: string;
  company_name: string;
  statement_type: string;
  fiscal_years_requested: string | null;
  statements: FinancialStatementRecord[];
  needs_review_statements?: FinancialStatementRecord[];
  trends: MultiYearTrendSummary;
  missing_data_warnings: string[];
  source_limitations: string[];
}

export interface CompanyManualPdfUploadRequest {
  title: string;
  doc_type: string;
  fiscal_year: string;
  reporting_period?: string | null;
  source_name?: string;
  source_url?: string | null;
  filename: string;
  content_base64: string;
}

export interface CompanyDocumentUploadResponse {
  success: boolean;
  resumed: boolean;
  skipped: boolean;
  doc_id: string;
  file_sha256: string;
  document: CompanyDocumentRecord;
  pages_processed: number;
  child_chunks: number;
}

export interface CompanyAskRequest {
  question: string;
  fiscal_year?: string | null;
  doc_type?: string | null;
  top_k?: number;
}

export interface CompanyAnalyzeRequest {
  statement_type?: 'consolidated' | 'standalone';
  start_year?: string | null;
  end_year?: string | null;
  focus_question?: string | null;
  top_k_evidence?: number;
  include_ai_summary?: boolean;
}
