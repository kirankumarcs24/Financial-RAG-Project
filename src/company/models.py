"""Pydantic domain models for Deep Company Analysis (Indian Listed Companies).

Every financial statement record, calculated ratio row, announcement, and
document record carries explicit source, reporting period, and document
reference provenance so figures remain verifiable and never fabricated.
"""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


ValidationStatus = Literal["verified", "needs_review", "rejected"]
DocumentIngestionStatus = Literal[
    "registered",
    "downloaded_and_indexed",
    "manual_upload_required",
    "download_failed",
]


class CompanyDataAvailability(BaseModel):
    """Distinguishes listed company catalogue presence from ingested financial/report data."""

    profile_available: bool = True
    financial_data_available: bool = False
    annual_reports_indexed: bool = False
    announcements_available: bool = False
    partial_report_coverage: bool = False
    processing_required: bool = False
    last_available_fiscal_year: Optional[str] = None
    financial_years_count: int = 0
    needs_review_count: int = 0
    indexed_documents_count: int = 0
    announcements_count: int = 0
    bm25_pages_indexed: int = 0
    dense_pages_indexed: int = 0
    total_report_pages: int = 0
    availability_stage: Literal[
        "profile_only",
        "financials_only",
        "partial_coverage",
        "indexed",
        "processing_required",
    ] = "profile_only"


class CompanyProfile(BaseModel):
    """Master profile metadata for an Indian listed company."""

    symbol: str = Field(description="Primary NSE ticker symbol (e.g., INFY).")
    name: str = Field(description="Official registered company name.")
    exchange: str = Field(default="NSE / BSE", description="Listed stock exchanges.")
    bse_code: Optional[str] = Field(default=None, description="BSE scrip code.")
    isin: Optional[str] = Field(default=None, description="ISIN identifier.")
    cin: Optional[str] = Field(default=None, description="MCA Corporate Identity Number.")
    sector: str = Field(default="", description="Primary industry sector.")
    industry: str = Field(default="", description="Detailed sub-industry.")
    headquarters: str = Field(default="", description="Registered/headquarters location.")
    ir_website: Optional[str] = Field(default=None, description="Official investor relations URL.")
    overview: str = Field(default="", description="Factual business overview sourced from filings.")
    source_name: str = Field(description="Official source for profile metadata.")
    document_reference: str = Field(description="Official filing/document reference.")
    source_url: Optional[str] = Field(default=None, description="Official reference URL.")
    data_availability: Optional[CompanyDataAvailability] = Field(
        default=None,
        description="Live status of ingested financials, annual reports, and announcements.",
    )


class FinancialStatementRecord(BaseModel):
    """Single fiscal-year financial statement record with full provenance.

    Optional metrics left as None indicate figures not published or not yet
    verified from official filings; they are never estimated or fabricated.
    """

    symbol: str
    fiscal_year: str = Field(description="Fiscal year label (e.g., FY2025).")
    fiscal_year_end: str = Field(description="Period end ISO date (e.g., 2025-03-31).")
    reporting_period: str = Field(description="Human-readable period (e.g., Year ended March 31, 2025).")
    statement_type: Literal["consolidated", "standalone"] = "consolidated"
    accounting_standard: str = Field(default="Ind AS / IFRS", description="Accounting framework.")
    currency_unit: str = Field(default="INR_CRORE", description="Monetary unit of numeric values.")

    # Core income statement items
    revenue: Optional[float] = Field(default=None, description="Revenue from operations.")
    operating_profit: Optional[float] = Field(default=None, description="Operating profit / EBIT.")
    finance_cost: Optional[float] = Field(default=None, description="Finance cost / interest expense.")
    profit_before_tax: Optional[float] = Field(default=None, description="Profit before tax (PBT).")
    net_profit: Optional[float] = Field(default=None, description="Net profit / PAT attributable to owners.")

    # Core balance sheet items
    total_assets: Optional[float] = Field(default=None, description="Total assets.")
    total_equity: Optional[float] = Field(default=None, description="Total shareholders' equity.")
    current_assets: Optional[float] = Field(default=None, description="Total current assets.")
    current_liabilities: Optional[float] = Field(default=None, description="Total current liabilities.")
    non_current_liabilities: Optional[float] = Field(default=None, description="Total non-current liabilities.")
    total_debt: Optional[float] = Field(default=None, description="Total borrowings and/or lease liabilities.")

    # Core cash flow items
    operating_cash_flow: Optional[float] = Field(default=None, description="Net cash generated from operating activities.")
    capex: Optional[float] = Field(default=None, description="Capital expenditure outflow (positive magnitude).")

    # Bank / financial-institution specific metrics (None for non-bank corporates)
    net_interest_income: Optional[float] = Field(default=None, description="Bank Net Interest Income (NII).")
    total_deposits: Optional[float] = Field(default=None, description="Bank total deposits.")
    total_advances: Optional[float] = Field(default=None, description="Bank advances / loans.")
    gross_npa_pct: Optional[float] = Field(default=None, description="Gross NPA ratio (%).")
    net_npa_pct: Optional[float] = Field(default=None, description="Net NPA ratio (%).")
    capital_adequacy_ratio_pct: Optional[float] = Field(default=None, description="Basel III Capital Adequacy Ratio (%).")
    casa_ratio_pct: Optional[float] = Field(default=None, description="CASA ratio (%).")
    net_interest_margin_pct: Optional[float] = Field(default=None, description="Net Interest Margin (%).")

    # Provenance, unit preservation & auditable validation status
    notes: Optional[str] = Field(default=None, description="Clarifying accounting or basis notes.")
    source_name: str = Field(description="Official document/filing name.")
    document_reference: str = Field(description="Exact statement or filing reference.")
    source_url: Optional[str] = Field(default=None, description="Official disclosure link.")
    source_page: Optional[int] = Field(default=None, description="1-based page number in source PDF.")
    original_unit: Optional[str] = Field(default=None, description="Original unit stated in the source filing (e.g., INR_MILLION).")
    unit_conversion_note: Optional[str] = Field(default=None, description="Conversion rule applied to normalize into currency_unit.")
    original_values: Dict[str, Any] = Field(default_factory=dict, description="Pre-conversion metric values from filing.")
    validation_status: ValidationStatus = Field(default="verified", description="Auditable data quality status.")
    validation_notes: Optional[str] = Field(default=None, description="Validation findings or review notes.")


class CalculatedRatios(BaseModel):
    """Deterministically computed Python financial ratios for one fiscal year."""

    symbol: str
    fiscal_year: str
    reporting_period: str
    statement_type: str
    currency_unit: str
    is_banking_entity: bool = False

    # Industrial / general corporate ratios (None for banks or missing inputs)
    operating_margin_pct: Optional[float] = None
    net_profit_margin_pct: Optional[float] = None
    return_on_equity_pct: Optional[float] = None
    debt_to_equity: Optional[float] = None
    interest_coverage: Optional[float] = None
    current_ratio: Optional[float] = None
    cfo_to_pat_ratio: Optional[float] = None
    free_cash_flow: Optional[float] = None
    revenue_yoy_growth_pct: Optional[float] = None
    net_profit_yoy_growth_pct: Optional[float] = None

    # Bank-specific calculated & verified metrics (populated only for banking entities)
    loan_to_deposit_ratio_pct: Optional[float] = None
    nii_to_assets_pct: Optional[float] = None
    roa_pct: Optional[float] = None
    reported_gross_npa_pct: Optional[float] = None
    reported_net_npa_pct: Optional[float] = None
    reported_car_pct: Optional[float] = None
    reported_nim_pct: Optional[float] = None
    reported_casa_pct: Optional[float] = None

    missing_inputs: List[str] = Field(
        default_factory=list,
        description="Transparent notes on ratios skipped due to unverified/missing inputs or sector accounting basis.",
    )
    source_name: str
    document_reference: str
    source_url: Optional[str] = None


class MultiYearTrendSummary(BaseModel):
    """Multi-year trend and ratio synthesis computed purely in Python."""

    symbol: str
    years_covered: List[str] = Field(default_factory=list)
    latest_fiscal_year: Optional[str] = None
    revenue_cagr_pct: Optional[float] = None
    operating_profit_cagr_pct: Optional[float] = None
    net_profit_cagr_pct: Optional[float] = None
    yearly_ratios: List[CalculatedRatios] = Field(default_factory=list)
    data_provenance_notes: List[str] = Field(default_factory=list)


class CompanyAnnouncement(BaseModel):
    """Official corporate disclosure or exchange announcement with provenance."""

    announcement_id: str
    symbol: str
    announced_date: str = Field(description="ISO date YYYY-MM-DD.")
    category: str = Field(description="e.g., Financial Results, Dividend, Governance, Filing.")
    title: str
    summary: str
    fiscal_year: Optional[str] = None
    source_name: str
    document_reference: str
    source_url: Optional[str] = None


class CompanyDocumentRecord(BaseModel):
    """Catalog metadata for company annual reports and filings (Phase 2/5B RAG)."""

    doc_id: str
    symbol: str
    title: str
    doc_type: str
    fiscal_year: str
    reporting_period: str
    file_path: Optional[str] = None
    source_name: str
    document_reference: str
    source_url: Optional[str] = None
    publication_date: Optional[str] = None
    download_date: Optional[str] = None
    ingestion_status: DocumentIngestionStatus = "registered"
    download_note: Optional[str] = None
    file_sha256: Optional[str] = None
    page_count: Optional[int] = None
    bm25_pages_indexed: Optional[int] = None
    dense_pages_indexed: Optional[int] = None
    coverage_type: Optional[str] = None


class AcquisitionRecord(BaseModel):
    """Auditable log of official annual report / filing acquisition attempts."""

    acquisition_id: str
    symbol: str
    fiscal_year: str
    report_title: str
    source_url: str
    publication_date: Optional[str] = None
    download_date: str
    status: Literal["downloaded", "manual_upload_required", "download_failed", "indexed"]
    local_path: Optional[str] = None
    file_sha256: Optional[str] = None
    reason: Optional[str] = None


class CompanyEntityRelation(BaseModel):
    """Grounded Entity-Relation triple extracted from company tables or disclosures."""

    company: str
    symbol: str
    relation: str
    value: str
    period: Optional[str] = None
    unit: Optional[str] = None
    currency: Optional[str] = None


class CompanyChunkRecord(BaseModel):
    """Structured parent or child chunk for a company filing with optional KV-ER evidence."""

    chunk_id: str
    parent_chunk_id: Optional[str] = None
    doc_id: str
    symbol: str
    company_name: str
    title: str
    doc_type: str
    fiscal_year: str
    reporting_period: str
    section_path: str
    page_start: int
    page_end: int
    chunk_type: Literal["narrative", "table", "section_parent"] = "narrative"
    is_parent: bool = False
    text: str
    context_header: str
    full_content: str
    embed_text: Optional[str] = Field(
        default=None,
        description="Compact text representation (<=360 tokens) optimized for dense embedding; falls back to full_content.",
    )
    kv_evidence: List[str] = Field(default_factory=list)
    er_evidence: List[CompanyEntityRelation] = Field(default_factory=list)
    currency: Optional[str] = None
    unit: Optional[str] = None
    token_count: int = 0
    source_name: str = ""
    document_reference: str = ""
    source_url: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CompanyRetrievedChunk(BaseModel):
    """Retrieved evidence unit returned by isolated CompanyRAG search."""

    chunk_id: str
    parent_chunk_id: Optional[str] = None
    doc_id: str
    symbol: str
    company_name: str
    title: str
    doc_type: str
    fiscal_year: str
    reporting_period: str
    section_path: str
    page_start: int
    page_end: int
    chunk_type: str = "narrative"
    text: str
    context_header: str
    full_content: str
    parent_context: Optional[str] = None
    kv_evidence: List[str] = Field(default_factory=list)
    er_evidence: List[CompanyEntityRelation] = Field(default_factory=list)
    currency: Optional[str] = None
    unit: Optional[str] = None
    source_name: str = ""
    document_reference: str = ""
    source_url: Optional[str] = None
    bm25_score: Optional[float] = None
    dense_score: Optional[float] = None
    rrf_score: float = 0.0
    final_score: float = 0.0


class CompanyAnswerCitation(BaseModel):
    """Verified source citation for a company document answer."""

    chunk_id: str
    doc_id: str
    symbol: str
    title: str
    fiscal_year: str
    section_path: str
    page_start: int
    page_end: int
    source_name: str
    is_valid: bool = True


class CompanyRAGAnswer(BaseModel):
    """Answer returned by isolated CompanyRAG search + optional Gemini synthesis."""

    question: str
    symbol: Optional[str] = None
    fiscal_year: Optional[str] = None
    answer: str = ""
    citations: List[CompanyAnswerCitation] = Field(default_factory=list)
    retrieved_chunks: List[CompanyRetrievedChunk] = Field(default_factory=list)
    is_fully_verified: bool = False
    abstained: bool = False
    error: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)


class AnalysisSection(BaseModel):
    """Structured narrative and deterministic metrics for one intelligence report area."""

    heading: str
    deterministic_summary: str
    ai_explanation: Optional[str] = None
    supporting_chunk_ids: List[str] = Field(default_factory=list)


class CompanyIntelligenceReport(BaseModel):
    """Consolidated Deep Company Analysis report keeping facts, math, AI prose, and gaps distinct."""

    symbol: str
    company_name: str
    profile: CompanyProfile
    statement_type: str = "consolidated"
    fiscal_years_requested: Optional[str] = None
    fiscal_years_analyzed: List[str] = Field(default_factory=list)

    # 1. Verified raw financial facts & corporate filings
    verified_financial_facts: List[FinancialStatementRecord] = Field(default_factory=list)
    announcements: List[CompanyAnnouncement] = Field(default_factory=list)
    available_documents: List[CompanyDocumentRecord] = Field(default_factory=list)

    # 2. Pure Python calculated metrics & trends (never LLM-computed)
    calculated_metrics: MultiYearTrendSummary

    # 3. Pillar-by-pillar deterministic facts + optional grounded explanations
    growth_analysis: AnalysisSection
    profitability_analysis: AnalysisSection
    liquidity_and_leverage_analysis: AnalysisSection
    cash_flow_analysis: AnalysisSection
    risk_and_commentary_analysis: AnalysisSection

    # 4. Explanatory AI-generated synthesis (clearly labeled; None if Gemini unavailable)
    ai_generated_summary: Optional[str] = None
    ai_available: bool = False
    ai_model_name: Optional[str] = None

    # 5. Retrieved documentary evidence & verified citations
    retrieved_evidence: List[CompanyRetrievedChunk] = Field(default_factory=list)
    citations: List[CompanyAnswerCitation] = Field(default_factory=list)
    citations_verified: bool = False

    # 6. Explicit missing-data warnings and source limitations
    missing_data_warnings: List[str] = Field(default_factory=list)
    source_limitations: List[str] = Field(default_factory=list)
    provenance_references: List[str] = Field(default_factory=list)
    error: Optional[str] = None
