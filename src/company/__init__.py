"""Deep Company Analysis module (Phases 1-2: Financial Engine, Doc Processor & Isolated RAG)."""

from src.company.company_rag import COMPANY_QDRANT_COLLECTION, CompanyRAG
from src.company.database import CompanyDatabase
from src.company.doc_processor import (
    detect_currency_and_unit,
    process_company_pages,
    process_company_pdf,
    save_company_processed_chunks,
)
from src.company.financial_engine import analyze_financials, compute_cagr, compute_yoy_growth
from src.company.models import (
    AnalysisSection,
    CalculatedRatios,
    CompanyAnnouncement,
    CompanyAnswerCitation,
    CompanyChunkRecord,
    CompanyDocumentRecord,
    CompanyEntityRelation,
    CompanyIntelligenceReport,
    CompanyProfile,
    CompanyRAGAnswer,
    CompanyRetrievedChunk,
    FinancialStatementRecord,
    MultiYearTrendSummary,
)
from src.company.report_builder import (
    CompanyReportBuilder,
    filter_statements_by_year_range,
    normalize_company_symbol,
    parse_fiscal_year_number,
)
from src.company.seed_data import seed_verified_companies

__all__ = [
    "COMPANY_QDRANT_COLLECTION",
    "CompanyRAG",
    "CompanyDatabase",
    "CompanyReportBuilder",
    "AnalysisSection",
    "CompanyProfile",
    "FinancialStatementRecord",
    "CalculatedRatios",
    "MultiYearTrendSummary",
    "CompanyAnnouncement",
    "CompanyDocumentRecord",
    "CompanyEntityRelation",
    "CompanyChunkRecord",
    "CompanyRetrievedChunk",
    "CompanyAnswerCitation",
    "CompanyRAGAnswer",
    "CompanyIntelligenceReport",
    "analyze_financials",
    "compute_cagr",
    "compute_yoy_growth",
    "seed_verified_companies",
    "detect_currency_and_unit",
    "process_company_pages",
    "process_company_pdf",
    "save_company_processed_chunks",
    "normalize_company_symbol",
    "parse_fiscal_year_number",
    "filter_statements_by_year_range",
]
