"""Pydantic request and response schemas for the /company API endpoints (Phase 3)."""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator

from src.company.models import (
    AcquisitionRecord,
    CompanyAnnouncement,
    CompanyDataAvailability,
    CompanyDocumentRecord,
    CompanyProfile,
    FinancialStatementRecord,
    MultiYearTrendSummary,
)
from src.company.report_builder import parse_fiscal_year_number


class CompanySearchResponse(BaseModel):
    """Response body for GET /company/search."""

    query: str
    total: int
    total_matching: int = 0
    offset: int = 0
    limit: int = 20
    has_more: bool = False
    sectors: List[str] = Field(default_factory=list)
    results: List[CompanyProfile]


class CompanyProfileResponse(BaseModel):
    """Response body for GET /company/{symbol}/profile."""

    profile: CompanyProfile
    data_availability: CompanyDataAvailability = Field(default_factory=CompanyDataAvailability)
    available_documents: List[CompanyDocumentRecord] = Field(default_factory=list)
    announcements: List[CompanyAnnouncement] = Field(default_factory=list)
    acquisition_logs: List[AcquisitionRecord] = Field(default_factory=list)


class CompanyFinancialsResponse(BaseModel):
    """Response body for GET /company/{symbol}/financials."""

    symbol: str
    company_name: str
    statement_type: str
    fiscal_years_requested: Optional[str] = None
    statements: List[FinancialStatementRecord] = Field(default_factory=list)
    needs_review_statements: List[FinancialStatementRecord] = Field(default_factory=list)
    trends: MultiYearTrendSummary
    missing_data_warnings: List[str] = Field(default_factory=list)
    source_limitations: List[str] = Field(default_factory=list)


class CompanyManualPdfUploadRequest(BaseModel):
    """Request body for POST /company/{symbol}/documents/upload (manual official PDF fallback)."""

    title: str = Field(min_length=3, max_length=200)
    doc_type: str = Field(default="Annual Report", min_length=2, max_length=80)
    fiscal_year: str = Field(default="FY2025")
    reporting_period: Optional[str] = Field(default=None, max_length=120)
    source_name: str = Field(default="Manual Official IR Filing Upload", max_length=200)
    source_url: Optional[str] = Field(default=None, max_length=500)
    filename: str = Field(default="company_report.pdf", max_length=160)
    content_base64: str = Field(min_length=8, description="Base64-encoded official PDF bytes.")

    @field_validator("fiscal_year")
    @classmethod
    def validate_upload_fy(cls, v: str) -> str:
        yr = parse_fiscal_year_number(v)
        return f"FY{yr}"


class CompanyDocumentUploadResponse(BaseModel):
    """Response body after idempotent manual PDF ingestion into CompanyRAG."""

    success: bool
    resumed: bool = False
    skipped: bool = False
    doc_id: str
    file_sha256: str
    document: CompanyDocumentRecord
    pages_processed: int = 0
    child_chunks: int = 0


class CompanyAskRequest(BaseModel):
    """Request body for POST /company/{symbol}/ask."""

    question: str = Field(min_length=1, max_length=2000)
    fiscal_year: Optional[str] = Field(
        default=None,
        description="Optional fiscal year filter (e.g., FY2025 or 2025).",
    )
    doc_type: Optional[str] = Field(
        default=None,
        description="Optional document type filter (e.g., Annual Report).",
    )
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("question must not be blank or whitespace only.")
        return v.strip()

    @field_validator("fiscal_year")
    @classmethod
    def validate_fy(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        yr = parse_fiscal_year_number(v)
        return f"FY{yr}"


class CompanyAnalyzeRequest(BaseModel):
    """Request body for POST /company/{symbol}/analyze."""

    statement_type: Literal["consolidated", "standalone"] = "consolidated"
    start_year: Optional[str] = Field(
        default=None,
        description="Optional inclusive start fiscal year (e.g., FY2021 or 2021).",
    )
    end_year: Optional[str] = Field(
        default=None,
        description="Optional inclusive end fiscal year (e.g., FY2025 or 2025).",
    )
    focus_question: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Optional research focus for retrieving supporting company passages.",
    )
    top_k_evidence: int = Field(default=6, ge=1, le=15)
    include_ai_summary: bool = Field(
        default=True,
        description="Whether to include optional Gemini narrative explanations alongside verified metrics.",
    )

    @field_validator("start_year", "end_year")
    @classmethod
    def validate_opt_year(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        yr = parse_fiscal_year_number(v)
        return f"FY{yr}"

    @model_validator(mode="after")
    def validate_year_order(self) -> "CompanyAnalyzeRequest":
        if self.start_year and self.end_year:
            if parse_fiscal_year_number(self.start_year) > parse_fiscal_year_number(self.end_year):
                raise ValueError(
                    f"Invalid fiscal year range: start_year ({self.start_year}) cannot exceed end_year ({self.end_year})."
                )
        return self
