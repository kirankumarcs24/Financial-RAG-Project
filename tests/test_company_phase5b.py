"""Offline unit & integration tests for Phase 5B (5 Companies, Validation, Bank Ratios, Acquisition & Idempotent RAG)."""

import base64
from pathlib import Path
from typing import Any, List
from urllib.error import HTTPError

from fastapi import HTTPException
import pymupdf
import pytest

from src.api.company_models import CompanyManualPdfUploadRequest
from src.api.company_router import (
    handle_company_document_upload,
    handle_company_financials,
    handle_company_profile,
)
from src.company.acquisition import (
    OfficialReportSource,
    attempt_download_official_pdf,
    ingest_company_pdf_idempotently,
)
from src.company.company_rag import CompanyRAG
from src.company.database import CompanyDatabase
from src.company.financial_engine import analyze_financials
from src.company.models import CompanyProfile, FinancialStatementRecord
from src.company.report_builder import CompanyReportBuilder
from src.company.seed_data import seed_verified_companies
from src.company.validation import validate_financial_statement
from src.indexing.dense_indexer import deterministic_embed_single


def _embedder(texts: List[str]) -> List[List[float]]:
    return [deterministic_embed_single(t) for t in texts]


def _make_sample_pdf(path: Path, text: str) -> Path:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()
    return path


def test_five_priority_companies_have_verified_financials_and_separated_basis(tmp_path: Path) -> None:
    """INFY, HDFCBANK, RELIANCE, TATAMOTORS, SUNPHARMA have verified data with strict consolidated/standalone split."""
    db = CompanyDatabase(db_path=str(tmp_path / "p5b.db"))
    try:
        seed_verified_companies(db)

        for sym in ("INFY", "HDFCBANK", "RELIANCE", "TATAMOTORS", "SUNPHARMA"):
            prof = handle_company_profile(sym, db)
            assert prof.data_availability.profile_available is True
            assert prof.data_availability.financial_data_available is True
            assert prof.data_availability.announcements_available is True

        # Consolidated vs Standalone strictly separated for RELIANCE & TATAMOTORS
        rel_cons = handle_company_financials("RELIANCE", db, statement_type="consolidated")
        rel_stnd = handle_company_financials("RELIANCE", db, statement_type="standalone")
        assert [s.fiscal_year for s in rel_cons.statements] == ["FY2024", "FY2025"]
        assert [s.fiscal_year for s in rel_stnd.statements] == ["FY2024", "FY2025"]
        assert rel_cons.statements[-1].revenue == 980136.0
        assert rel_stnd.statements[-1].revenue == 532792.0
        assert rel_cons.statements[-1].source_page == 99

        tm_cons = handle_company_financials("TATAMOTORS", db, statement_type="consolidated")
        tm_stnd = handle_company_financials("TATAMOTORS", db, statement_type="standalone")
        assert tm_cons.statements[-1].revenue == 439695.0
        assert tm_stnd.statements[-1].revenue == 69419.0

        # SUNPHARMA preserves original INR_MILLION values and documents conversion to INR_CRORE
        sun_cons = handle_company_financials("SUNPHARMA", db, statement_type="consolidated")
        assert [s.fiscal_year for s in sun_cons.statements] == ["FY2024", "FY2025"]
        fy25_sun = sun_cons.statements[-1]
        assert fy25_sun.currency_unit == "INR_CRORE"
        assert fy25_sun.original_unit == "INR_MILLION"
        assert fy25_sun.original_values["revenue"] == 525784.4
        assert fy25_sun.revenue == pytest.approx(52578.44, abs=0.01)
        assert "Divided by 10" in (fy25_sun.unit_conversion_note or "")
    finally:
        db.close()


def test_bank_specific_ratios_omit_industrial_ratios_for_hdfcbank(tmp_path: Path) -> None:
    """Banking entity HDFCBANK calculates LDR, ROA, NII/Assets & CAR while omitting industrial debt/current ratios."""
    db = CompanyDatabase(db_path=str(tmp_path / "bank.db"))
    try:
        seed_verified_companies(db)

        hdfc_stnd = handle_company_financials("HDFCBANK", db, statement_type="standalone")
        assert len(hdfc_stnd.statements) == 2
        latest = hdfc_stnd.trends.yearly_ratios[-1]
        assert latest.is_banking_entity is True
        assert latest.operating_margin_pct is None
        assert latest.debt_to_equity is None
        assert latest.interest_coverage is None
        assert latest.current_ratio is None
        assert latest.loan_to_deposit_ratio_pct == pytest.approx((2619609.0 / 2714715.0) * 100.0, abs=0.05)
        assert latest.roa_pct == pytest.approx((67347.0 / 3910199.0) * 100.0, abs=0.05)
        assert latest.nii_to_assets_pct == pytest.approx((122670.0 / 3910199.0) * 100.0, abs=0.05)
        assert latest.reported_gross_npa_pct == 1.33
        assert latest.reported_net_npa_pct == 0.43
        assert latest.reported_car_pct == 19.6

        # Consolidated vs Standalone HDFCBANK remain distinct
        hdfc_cons = handle_company_financials("HDFCBANK", db, statement_type="consolidated")
        assert [s.fiscal_year for s in hdfc_cons.statements] == ["FY2024", "FY2025"]
        assert hdfc_cons.statements[-1].net_profit == 70792.0
        assert hdfc_cons.statements[-1].net_interest_income == 152473.23

        # ReportBuilder adapts deterministic summaries for banking entity cleanly
        rag = CompanyRAG(bm25_dir=tmp_path / "bm25", qdrant_path=":memory:", embedder=_embedder, db=db)
        try:
            builder = CompanyReportBuilder(db=db, rag=rag, generator=None)
            rep = builder.build_report("HDFCBANK", statement_type="standalone", include_ai_summary=False)
            assert "Loan-to-Deposit Ratio" in rep.liquidity_and_leverage_analysis.deterministic_summary
            assert "Basel III" in rep.liquidity_and_leverage_analysis.deterministic_summary
        finally:
            rag.close()
    finally:
        db.close()


def test_validation_rejects_bad_rows_and_prevents_silent_overwrite(tmp_path: Path) -> None:
    """Validation rejects negative revenue, flags conflicts as needs_review, and excludes unverified data."""
    db = CompanyDatabase(db_path=str(tmp_path / "val.db"))
    try:
        seed_verified_companies(db)

        # 1. Negative revenue -> rejected
        bad = FinancialStatementRecord(
            symbol="RELIANCE",
            fiscal_year="FY2023",
            fiscal_year_end="2023-03-31",
            reporting_period="Year ended March 31, 2023",
            revenue=-100.0,
            source_name="Test Filing",
            document_reference="Ref 1",
        )
        res_bad = db.ingest_financial_statement_validated(bad)
        assert res_bad.status == "rejected"
        assert db.get_financial_statement_one("RELIANCE", "FY2023", "consolidated") is None

        # 2. Conflicting FY2025 RELIANCE row -> needs_review, never overwrites existing verified FY2025!
        conflict = FinancialStatementRecord(
            symbol="RELIANCE",
            fiscal_year="FY2025",
            fiscal_year_end="2025-03-31",
            reporting_period="Year ended March 31, 2025",
            revenue=900000.0,
            source_name="Conflicting Third-Party Digest",
            document_reference="Digest",
        )
        res_conflict = db.ingest_financial_statement_validated(conflict)
        assert res_conflict.status == "needs_review"
        assert res_conflict.conflict_with_existing is True
        preserved = db.get_financial_statement_one("RELIANCE", "FY2025", "consolidated")
        assert preserved is not None
        assert preserved.revenue == 980136.0
        assert preserved.validation_status == "verified"

        # 3. New needs_review row for an unverified profile is excluded from authoritative analyze_financials & surfaced separately
        db.upsert_company(
            CompanyProfile(
                symbol="TESTUNVER",
                name="Test Unverified Holdings Limited",
                exchange="NSE",
                sector="Manufacturing",
                industry="Industrial",
                source_name="NSE Directory",
                document_reference="Unit Test Fixture",
            )
        )
        unverified_row = FinancialStatementRecord(
            symbol="TESTUNVER",
            fiscal_year="FY2025",
            fiscal_year_end="2025-03-31",
            reporting_period="Year ended March 31, 2025",
            profit_before_tax=1000.0,
            net_profit=2000.0,  # Triggers arithmetic warning (>15% above PBT)
            source_name="OCR Unchecked Filing",
            document_reference="Page 42",
        )
        res_unver = db.ingest_financial_statement_validated(unverified_row)
        assert res_unver.status == "needs_review"

        unver_api = handle_company_financials("TESTUNVER", db, statement_type="consolidated")
        assert unver_api.statements == []
        assert len(unver_api.needs_review_statements) == 1
        assert unver_api.trends.yearly_ratios == []
        assert any("needs_review" in note or "awaiting validation review" in note for note in unver_api.missing_data_warnings)
    finally:
        db.close()


def test_official_download_honestly_handles_403_html_and_idempotent_ingestion(tmp_path: Path) -> None:
    """Blocked portals log manual_upload_required; local PDF ingestion & manual upload are idempotent and isolated."""
    db = CompanyDatabase(db_path=str(tmp_path / "acq.db"))
    rag = CompanyRAG(bm25_dir=tmp_path / "bm25", qdrant_path=":memory:", embedder=_embedder, db=db)
    try:
        seed_verified_companies(db)

        # 1. HTTP 403 -> recorded honestly as manual_upload_required
        src = OfficialReportSource(
            symbol="INFY",
            company_name="Infosys Limited",
            fiscal_year="FY2025",
            reporting_period="Year ended March 31, 2025",
            report_title="Infosys FY25 Release",
            doc_type="Annual Financial Results",
            source_name="Infosys IR",
            source_url="https://www.infosys.com/blocked.pdf",
        )

        def _fake_403(*args: Any, **kwargs: Any) -> Any:
            raise HTTPError(src.source_url, 403, "Forbidden", hdrs=None, fp=None)  # type: ignore[arg-type]

        acq_rec = attempt_download_official_pdf(
            src, dest_dir=tmp_path / "raw_infy", db=db, opener=_fake_403
        )
        assert acq_rec.status == "manual_upload_required"
        assert "HTTP 403" in (acq_rec.reason or "")
        assert db.get_company("INFY").data_availability.annual_reports_indexed is False  # type: ignore[union-attr]

        # 2. Idempotent ingestion of a real PDF (run twice -> 2nd call skips duplicate chunks)
        pdf_path = _make_sample_pdf(
            tmp_path / "sun_fy25.pdf",
            "Management Discussion and Analysis\nSun Pharma specialty dermatology and ophthalmology revenue expanded in FY2025.",
        )
        first = ingest_company_pdf_idempotently(
            rag,
            db,
            pdf_path,
            symbol="SUNPHARMA",
            company_name="Sun Pharmaceutical Industries Limited",
            title="Sun Pharma Annual Report 2024-25",
            doc_type="Annual Report",
            fiscal_year="FY2025",
            reporting_period="Year ended March 31, 2025",
            processed_dir=tmp_path / "proc",
        )
        assert first["success"] is True
        assert first["skipped"] is False
        chunk_count_after_first = len(rag.bm25_indexer.chunks)

        second = ingest_company_pdf_idempotently(
            rag,
            db,
            pdf_path,
            symbol="SUNPHARMA",
            company_name="Sun Pharmaceutical Industries Limited",
            title="Sun Pharma Annual Report 2024-25",
            doc_type="Annual Report",
            fiscal_year="FY2025",
            reporting_period="Year ended March 31, 2025",
            processed_dir=tmp_path / "proc",
        )
        assert second["success"] is True
        assert second["resumed"] is True
        assert second["skipped"] is True
        assert len(rag.bm25_indexer.chunks) == chunk_count_after_first

        # 3. Manual PDF upload endpoint rejects non-PDFs cleanly and indexes valid PDFs for HDFCBANK
        bad_req = CompanyManualPdfUploadRequest(
            title="Invalid Upload",
            fiscal_year="FY2025",
            filename="not_a_pdf.pdf",
            content_base64=base64.b64encode(b"<html>not pdf</html>").decode("ascii"),
        )
        with pytest.raises(HTTPException) as bad_exc:
            handle_company_document_upload("HDFCBANK", bad_req, db=db, rag=rag, raw_dir=tmp_path / "up", processed_dir=tmp_path / "proc")
        assert bad_exc.value.status_code == 422

        hdfc_pdf = _make_sample_pdf(
            tmp_path / "hdfc_fy25.pdf",
            "HDFC Bank Annual Report FY2025\nCASA deposits and Basel III capital adequacy remained strong at 19.6 percent.",
        )
        good_req = CompanyManualPdfUploadRequest(
            title="HDFC Bank Integrated Annual Report 2024-25",
            doc_type="Annual Report",
            fiscal_year="FY2025",
            filename="HDFCBANK_FY25.pdf",
            content_base64=base64.b64encode(hdfc_pdf.read_bytes()).decode("ascii"),
        )
        up_res = handle_company_document_upload("HDFCBANK", good_req, db=db, rag=rag, raw_dir=tmp_path / "up", processed_dir=tmp_path / "proc")
        assert up_res.success is True
        assert up_res.document.symbol == "HDFCBANK"

        # Retrieval isolation: querying HDFCBANK must not return SUNPHARMA chunks
        hdfc_hits = rag.retrieve("specialty dermatology capital adequacy", symbol="HDFCBANK", top_k=5)
        assert all(h.symbol == "HDFCBANK" for h in hdfc_hits)
        sun_hits = rag.retrieve("specialty dermatology capital adequacy", symbol="SUNPHARMA", top_k=5)
        assert all(h.symbol == "SUNPHARMA" for h in sun_hits)
    finally:
        rag.close()
        db.close()


def test_resumable_page_continuation_without_duplicates(tmp_path: Path) -> None:
    """Partial PDF indexing (pages 1-2) resumes from page 3 through end without duplicating chunks."""
    pdf_path = tmp_path / "multi_page_tm.pdf"
    doc = pymupdf.open()
    for i, text in enumerate(
        [
            "Page 1 Overview\nTata Motors commercial vehicles overview.",
            "Page 2 Strategy\nJaguar Land Rover electrification roadmap.",
            "Page 3 Consolidated Balance Sheet\nTotal equity 122754 crore.",
            "Page 4 Consolidated Cash Flows\nNet cash from operating activities 63102 crore.",
        ],
        start=1,
    ):
        pg = doc.new_page()
        pg.insert_text((72, 72), text)
    doc.save(pdf_path)
    doc.close()

    db = CompanyDatabase(db_path=str(tmp_path / "resume_p5b.db"))
    rag = CompanyRAG(bm25_dir=tmp_path / "bm25", qdrant_path=":memory:", embedder=_embedder, db=db)
    try:
        seed_verified_companies(db)
        proc_dir = tmp_path / "proc"

        part1 = ingest_company_pdf_idempotently(
            rag,
            db,
            pdf_path,
            symbol="TATAMOTORS",
            company_name="Tata Motors Limited",
            title="Tata Motors Sample Report",
            fiscal_year="FY2025",
            processed_dir=proc_dir,
            max_pages=2,
        )
        assert part1["success"] is True
        assert part1["resumed"] is False
        assert part1["pages_processed"] == 2
        part1_child_ids = [c["chunk_id"] for c in rag.bm25_indexer.chunks]

        part2 = ingest_company_pdf_idempotently(
            rag,
            db,
            pdf_path,
            symbol="TATAMOTORS",
            company_name="Tata Motors Limited",
            title="Tata Motors Sample Report",
            fiscal_year="FY2025",
            processed_dir=proc_dir,
            max_pages=None,
        )
        assert part2["success"] is True
        assert part2["resumed"] is True
        assert part2["skipped"] is False
        assert part2["pages_previously_indexed"] == 2
        assert part2["start_page"] == 3
        assert part2["end_page"] == 4
        assert part2["additional_pages_processed"] == 2

        all_ids = [c["chunk_id"] for c in rag.bm25_indexer.chunks]
        assert len(all_ids) == len(set(all_ids))
        assert set(part1_child_ids).issubset(set(all_ids))
        assert min(c["page_start"] for c in rag.bm25_indexer.chunks) == 1
        assert max(c["page_end"] for c in rag.bm25_indexer.chunks) == 4

        # Third call with full document already indexed must skip cleanly with zero duplicates
        part3 = ingest_company_pdf_idempotently(
            rag,
            db,
            pdf_path,
            symbol="TATAMOTORS",
            company_name="Tata Motors Limited",
            title="Tata Motors Sample Report",
            fiscal_year="FY2025",
            processed_dir=proc_dir,
            max_pages=None,
        )
        assert part3["success"] is True
        assert part3["resumed"] is True
        assert part3["skipped"] is True
        assert len(rag.bm25_indexer.chunks) == len(all_ids)
    finally:
        rag.close()
        db.close()
