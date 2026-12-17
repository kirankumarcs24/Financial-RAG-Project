"""Offline tests for Phase 3 CompanyReportBuilder."""

from pathlib import Path
from typing import Any, List

import pytest

from src.company.company_rag import CompanyRAG
from src.company.database import CompanyDatabase
from src.company.doc_processor import process_company_pages
from src.company.models import CompanyProfile
from src.company.report_builder import (
    CompanyReportBuilder,
    filter_statements_by_year_range,
    normalize_company_symbol,
    parse_fiscal_year_number,
)
from src.company.seed_data import seed_verified_companies
from src.indexing.dense_indexer import deterministic_embed_single


def _embedder(texts: List[str]) -> List[List[float]]:
    return [deterministic_embed_single(t) for t in texts]


def _setup_db_and_rag(tmp_path: Path) -> tuple[CompanyDatabase, CompanyRAG, str]:
    db = CompanyDatabase(db_path=str(tmp_path / "report_test.db"))
    seed_verified_companies(db)
    rag = CompanyRAG(
        bm25_dir=tmp_path / "bm25",
        qdrant_path=":memory:",
        embedder=_embedder,
        db=db,
    )
    doc_rec, chunks = process_company_pages(
        pages=[
            {
                "page_no": 15,
                "type": "text",
                "text": (
                    "Management Discussion and Analysis\n"
                    "Revenue growth in FY2025 was led by cloud and enterprise AI adoption across BFSI clients."
                ),
            },
            {
                "page_no": 27,
                "type": "text",
                "text": (
                    "Risk Factors\n"
                    "Macroeconomic uncertainty and currency fluctuations may pressure operating margins."
                ),
            },
        ],
        tables=[],
        symbol="INFY",
        company_name="Infosys Limited",
        title="Infosys Annual Report FY2024-25",
        fiscal_year="FY2025",
        reporting_period="Year ended March 31, 2025",
        source_url="https://www.infosys.com/investors.html",
    )
    db.upsert_document(doc_rec)
    rag.index_chunks(chunks, persist_bm25=False)
    sample_cid = next(c.chunk_id for c in chunks if not c.is_parent)
    return db, rag, sample_cid


def test_report_generation_with_mocked_gemini_and_verified_citations(tmp_path: Path) -> None:
    """Combines Python financials, documentary evidence, and verified citations in CompanyIntelligenceReport."""
    db, rag, sample_cid = _setup_db_and_rag(tmp_path)

    class _MockResp:
        text = f"Infosys maintained resilient margins with cloud demand [Citation: {sample_cid}]."

    class _MockModels:
        def generate_content(self, model: str, contents: str) -> Any:
            return _MockResp()

    class _MockClient:
        models = _MockModels()

    class _MockGenerator:
        has_key = True
        model_name = "gemini-3.5-flash"
        api_key = "dummy"
        client = _MockClient()

    try:
        builder = CompanyReportBuilder(db=db, rag=rag, generator=_MockGenerator())
        report = builder.build_report("INFY", start_year="FY2023", end_year="FY2025")

        assert report.symbol == "INFY"
        assert report.fiscal_years_requested == "FY2023 to FY2025"
        assert report.fiscal_years_analyzed == ["FY2023", "FY2024", "FY2025"]
        assert len(report.verified_financial_facts) == 3
        assert report.calculated_metrics.revenue_cagr_pct is not None
        assert "162,990.00" in report.growth_analysis.deterministic_summary
        assert "Operating Margin" in report.profitability_analysis.deterministic_summary
        assert "Debt-to-Equity" in report.liquidity_and_leverage_analysis.deterministic_summary
        assert "Operating Cash Flow" in report.cash_flow_analysis.deterministic_summary
        assert report.ai_available is True
        assert report.ai_generated_summary is not None
        assert report.citations_verified is True
        assert report.citations[0].chunk_id == sample_cid
        assert report.citations[0].page_start in (15, 27)
        assert len(report.announcements) == 2
        assert len(report.available_documents) == 1
        assert len(report.missing_data_warnings) > 0
    finally:
        rag.close()
        db.close()


def test_report_gemini_unavailable_fallback_preserves_metrics_and_evidence(tmp_path: Path) -> None:
    """When Gemini throws 503/429 or leaks a key, report returns deterministic facts + evidence with sanitized error."""
    db, rag, _ = _setup_db_and_rag(tmp_path)
    secret = "AIzaSyDummySecretMustNotLeakInReport12345"

    class _BrokenModels:
        def generate_content(self, model: str, contents: str) -> Any:
            raise RuntimeError(f"503 UNAVAILABLE for key={secret}")

    class _BrokenClient:
        models = _BrokenModels()

    class _BrokenGen:
        has_key = True
        model_name = "gemini-3.5-flash"
        api_key = secret
        client = _BrokenClient()

    try:
        builder = CompanyReportBuilder(db=db, rag=rag, generator=_BrokenGen())
        report = builder.build_report("INFY")

        assert report.ai_available is False
        assert report.ai_generated_summary is None
        assert report.error is not None
        assert secret not in report.error
        assert "[REDACTED" in report.error
        assert len(report.verified_financial_facts) == 5
        assert len(report.retrieved_evidence) >= 1
        assert report.calculated_metrics.net_profit_cagr_pct is not None
    finally:
        rag.close()
        db.close()


def test_report_missing_financials_and_input_validation(tmp_path: Path) -> None:
    """Handles company with zero financial statements, invalid symbols, and invalid year ranges."""
    db = CompanyDatabase(db_path=str(tmp_path / "empty_fin.db"))
    db.upsert_company(
        CompanyProfile(
            symbol="EMPTYCO",
            name="Empty Co Limited",
            source_name="Test Filing",
            document_reference="Profile Only",
        )
    )
    try:
        builder = CompanyReportBuilder(db=db, rag=None, generator=None)
        report = builder.build_report("EMPTYCO")
        assert report.verified_financial_facts == []
        assert report.fiscal_years_analyzed == []
        assert any("No verified financial statements" in w for w in report.missing_data_warnings)
        assert report.ai_available is False

        with pytest.raises(LookupError):
            builder.build_report("UNKNOWNCO")

        with pytest.raises(ValueError, match="Invalid company symbol"):
            normalize_company_symbol("INFY/../BAD")

        with pytest.raises(ValueError, match="Invalid fiscal year"):
            parse_fiscal_year_number("FYABCD")

        with pytest.raises(ValueError, match="cannot exceed end_year"):
            filter_statements_by_year_range([], start_year="FY2025", end_year="FY2021")
    finally:
        db.close()


def test_company_summary_plain_english_units_and_no_technical_jargon(tmp_path: Path) -> None:
    """Generated summary text must display ₹ crore units cleanly without N/A, null, or raw field names."""
    db, rag, _ = _setup_db_and_rag(tmp_path)
    try:
        builder = CompanyReportBuilder(db=db, rag=rag, generator=None)
        report = builder.build_report("INFY", include_ai_summary=False)

        all_summaries = " ".join([
            report.growth_analysis.deterministic_summary,
            report.profitability_analysis.deterministic_summary,
            report.liquidity_and_leverage_analysis.deterministic_summary,
            report.cash_flow_analysis.deterministic_summary,
            report.risk_and_commentary_analysis.deterministic_summary,
            *report.missing_data_warnings,
            *report.source_limitations,
        ])
        assert "₹ 162,990.00 crore" in all_summaries
        assert "Operating Margin" in all_summaries
        assert "Free Cash Flow" in report.cash_flow_analysis.deterministic_summary
        assert "₹ 33,457.00 crore" in report.cash_flow_analysis.deterministic_summary
        assert "deterministically computed in Python" not in all_summaries
        assert "null/N/A" not in all_summaries
        assert "N/A" not in all_summaries
        assert "INR_CRORE" not in all_summaries
        assert "return on equity pct" not in all_summaries.lower()
        assert "cfo to pat ratio" not in all_summaries.lower()
        assert "null rather than estimated" not in all_summaries.lower()
    finally:
        rag.close()
        db.close()


def test_company_report_and_ask_share_quota_cooldown_and_do_not_duplicate_errors(
    tmp_path: Path,
) -> None:
    """Shared RegulatoryGenerator pauses repeated Company Ask/Summary Gemini calls during 429 cooldown without duplicating source_limitations."""
    from src.generation.generator import RegulatoryGenerator

    db, rag, _ = _setup_db_and_rag(tmp_path)
    fake_clock = [10.0]
    calls: List[str] = []

    class _QuotaClient:
        def __init__(self) -> None:
            self.models = self

        def generate_content(self, model: str, contents: str, config: Any = None) -> Any:
            calls.append(model)
            raise RuntimeError("429 RESOURCE_EXHAUSTED: Free tier quota exceeded")

    try:
        shared_gen = RegulatoryGenerator(
            client=_QuotaClient(),
            max_retries=0,
            quota_cooldown_seconds=120.0,
            time_fn=lambda: fake_clock[0],
            fallback_models=[],
        )
        builder = CompanyReportBuilder(db=db, rag=rag, generator=shared_gen)

        report = builder.build_report("INFY")
        assert report.ai_available is False
        assert report.ai_generated_summary is None
        assert report.error is not None and "429" in report.error
        assert len(calls) == 1
        assert len(report.verified_financial_facts) == 5
        assert len(report.retrieved_evidence) >= 1
        assert all("429" not in lim and "quota" not in lim.lower() for lim in report.source_limitations)

        # Follow-up Company Ask during cooldown must NOT hit Gemini again while keeping chunks
        ask_res = rag.answer_question(
            "What risk factors and operating margins were reported?",
            symbol="INFY",
            generator=shared_gen,
        )
        assert ask_res.answer == ""
        assert ask_res.error is not None and "429" in ask_res.error
        assert len(calls) == 1
        assert len(ask_res.retrieved_chunks) >= 1
    finally:
        rag.close()
        db.close()


def test_real_five_indexed_companies_and_wipro_profile_only_summary(tmp_path: Path) -> None:
    """Verify CompanyReportBuilder across INFY, HDFCBANK, RELIANCE, TATAMOTORS, SUNPHARMA, and WIPRO."""
    import shutil
    from config import settings

    src_db = Path(settings.company_db_path)
    src_bm25 = Path(settings.company_bm25_dir)
    if not src_db.exists() or not (src_bm25 / "indexed_chunks.json").exists():
        pytest.skip("Company production DB or BM25 index not present")

    copy_db_path = tmp_path / "ro_company.db"
    shutil.copy2(src_db, copy_db_path)
    db = CompanyDatabase(db_path=str(copy_db_path))
    rag = CompanyRAG(bm25_dir=src_bm25, qdrant_path=None, db=db)

    try:
        builder = CompanyReportBuilder(db=db, rag=rag, generator=None)

        for sym in ("INFY", "HDFCBANK", "RELIANCE", "TATAMOTORS", "SUNPHARMA"):
            report = builder.build_report(sym, include_ai_summary=False)
            assert report.symbol == sym
            assert len(report.verified_financial_facts) >= 1
            assert len(report.retrieved_evidence) >= 1
            assert report.ai_available is False
            assert report.ai_generated_summary is None
            assert all(ev.symbol == sym for ev in report.retrieved_evidence)
            if sym == "HDFCBANK":
                assert report.calculated_metrics.yearly_ratios[-1].is_banking_entity is True
            else:
                assert report.calculated_metrics.yearly_ratios[-1].is_banking_entity is False

        wipro = builder.build_report("WIPRO", include_ai_summary=False)
        assert wipro.symbol == "WIPRO"
        assert len(wipro.verified_financial_facts) >= 1
        assert wipro.retrieved_evidence == []

        from src.company.models import CompanyProfile

        db.upsert_company(
            CompanyProfile(
                symbol="TESTPROF",
                name="Profile Only Corp Limited",
                exchange="NSE",
                sector="Healthcare",
                industry="Diagnostics",
                source_name="NSE Directory",
                document_reference="Unit Test Fixture",
            )
        )
        prof_only = builder.build_report("TESTPROF", include_ai_summary=False)
        assert prof_only.symbol == "TESTPROF"
        assert prof_only.verified_financial_facts == []
        assert prof_only.retrieved_evidence == []
        assert any("No verified financial statements" in w for w in prof_only.missing_data_warnings)
    finally:
        rag.close()
        db.close()
