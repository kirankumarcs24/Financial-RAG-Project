"""Offline tests for Phase 3 Deep Company Analysis FastAPI endpoints & router handlers."""

from pathlib import Path
from typing import Any, List

from fastapi import HTTPException
from pydantic import ValidationError
import pytest

from src.api.company_models import CompanyAnalyzeRequest, CompanyAskRequest
from src.api.company_router import (
    handle_company_analyze,
    handle_company_ask,
    handle_company_financials,
    handle_company_profile,
    handle_company_search,
)
from src.api.dependencies import (
    get_company_report_builder,
    get_generator,
    reset_singletons,
)
from src.api.main import app
from src.company.company_rag import CompanyRAG
from src.company.database import CompanyDatabase
from src.company.doc_processor import process_company_pages
from src.company.models import CompanyProfile
from src.company.report_builder import CompanyReportBuilder
from src.company.seed_data import seed_verified_companies
from src.indexing.dense_indexer import deterministic_embed_single


def _embedder(texts: List[str]) -> List[List[float]]:
    return [deterministic_embed_single(t) for t in texts]


def _setup_company_services(tmp_path: Path) -> tuple[CompanyDatabase, CompanyRAG, str]:
    db = CompanyDatabase(db_path=str(tmp_path / "api_company.db"))
    seed_verified_companies(db)
    db.upsert_company(
        CompanyProfile(
            symbol="TCS",
            name="Tata Consultancy Services Limited",
            bse_code="532540",
            source_name="TCS Filings",
            document_reference="Profile",
        )
    )

    rag = CompanyRAG(
        bm25_dir=tmp_path / "api_bm25",
        qdrant_path=":memory:",
        embedder=_embedder,
        db=db,
    )
    _, infy_chunks = process_company_pages(
        pages=[
            {
                "page_no": 31,
                "type": "text",
                "text": "Management Discussion and Analysis\nInfosys cloud revenue and AI platforms expanded in FY2025.",
            }
        ],
        tables=[],
        symbol="INFY",
        company_name="Infosys Limited",
        title="Infosys Annual Report FY2024-25",
        doc_type="Annual Report",
        fiscal_year="FY2025",
    )
    _, tcs_chunks = process_company_pages(
        pages=[
            {
                "page_no": 19,
                "type": "text",
                "text": "Management Discussion and Analysis\nTCS expanded cloud platforms across banking clients.",
            }
        ],
        tables=[],
        symbol="TCS",
        company_name="Tata Consultancy Services Limited",
        title="TCS Annual Report FY2024-25",
        doc_type="Quarterly Filing",
        fiscal_year="FY2025",
    )
    rag.index_chunks(infy_chunks + tcs_chunks, persist_bm25=False)
    infy_cid = next(c.chunk_id for c in infy_chunks if not c.is_parent)
    return db, rag, infy_cid


def test_company_search_and_profile_endpoints(tmp_path: Path) -> None:
    db, rag, _ = _setup_company_services(tmp_path)
    try:
        s1 = handle_company_search("INFY", db)
        assert s1.total == 1
        assert s1.results[0].symbol == "INFY"

        s2 = handle_company_search("Infosys", db)
        assert s2.results[0].symbol == "INFY"

        s3 = handle_company_search("500209", db)
        assert s3.results[0].symbol == "INFY"

        with pytest.raises(HTTPException) as blank_exc:
            handle_company_search("   ", db)
        assert blank_exc.value.status_code == 422

        prof = handle_company_profile("infy", db)
        assert prof.profile.symbol == "INFY"
        assert len(prof.announcements) == 2

        with pytest.raises(HTTPException) as nf_exc:
            handle_company_profile("MISSING", db)
        assert nf_exc.value.status_code == 404

        with pytest.raises(HTTPException) as bad_exc:
            handle_company_profile("BAD/SYM", db)
        assert bad_exc.value.status_code == 400
    finally:
        rag.close()
        db.close()


def test_company_financials_endpoint_ratios_and_year_validation(tmp_path: Path) -> None:
    db, rag, _ = _setup_company_services(tmp_path)
    try:
        fin = handle_company_financials("INFY", db, start_year="FY2024", end_year="FY2025")
        assert fin.symbol == "INFY"
        assert [s.fiscal_year for s in fin.statements] == ["FY2024", "FY2025"]
        assert fin.trends.yearly_ratios[-1].operating_margin_pct is not None
        assert fin.trends.yearly_ratios[-1].free_cash_flow is not None
        assert fin.missing_data_warnings == []

        fin_full = handle_company_financials("INFY", db, start_year="FY2021", end_year="FY2025")
        assert len(fin_full.missing_data_warnings) > 0

        with pytest.raises(HTTPException) as bad_range:
            handle_company_financials("INFY", db, start_year="FY2025", end_year="FY2022")
        assert bad_range.value.status_code == 422

        with pytest.raises(HTTPException) as bad_yr:
            handle_company_financials("INFY", db, start_year="FYXYZ")
        assert bad_yr.value.status_code == 422
    finally:
        rag.close()
        db.close()


def test_company_ask_scoping_citations_and_gemini_fallback(tmp_path: Path) -> None:
    db, rag, infy_cid = _setup_company_services(tmp_path)

    class _MockResp:
        text = f"Infosys expanded cloud and AI in FY2025 [Citation: {infy_cid}]."

    class _MockModels:
        def generate_content(self, model: str, contents: str) -> Any:
            return _MockResp()

    class _MockClient:
        models = _MockModels()

    class _MockGen:
        has_key = True
        model_name = "gemini-3.5-flash"
        client = _MockClient()

    try:
        req = CompanyAskRequest(
            question="How did cloud and AI perform?",
            fiscal_year="FY2025",
            doc_type="Annual Report",
            top_k=5,
        )
        ans = handle_company_ask("INFY", req, db=db, rag=rag, generator=_MockGen())  # type: ignore[arg-type]
        assert ans.is_fully_verified is True
        assert all(c.symbol == "INFY" for c in ans.retrieved_chunks)
        assert ans.citations[0].chunk_id == infy_cid
        assert ans.citations[0].page_start == 31

        # Matching doc_type="Quarterly Filing" returns no INFY hits (TCS chunk is strictly excluded)
        mismatch_req = CompanyAskRequest(
            question="cloud platforms",
            fiscal_year="FY2025",
            doc_type="Quarterly Filing",
        )
        mismatch_ans = handle_company_ask("INFY", mismatch_req, db=db, rag=rag, generator=_MockGen())  # type: ignore[arg-type]
        assert mismatch_ans.abstained is True
        assert mismatch_ans.retrieved_chunks == []

        with pytest.raises(HTTPException) as nf_exc:
            handle_company_ask("UNKNOWNCO", req, db=db, rag=rag, generator=_MockGen())  # type: ignore[arg-type]
        assert nf_exc.value.status_code == 404
    finally:
        rag.close()
        db.close()


def test_company_analyze_endpoint_and_request_validation(tmp_path: Path) -> None:
    db, rag, _ = _setup_company_services(tmp_path)
    try:
        builder = CompanyReportBuilder(db=db, rag=rag, generator=None)
        req = CompanyAnalyzeRequest(start_year="FY2024", end_year="FY2025")
        report = handle_company_analyze("INFY", req, builder=builder)
        assert report.symbol == "INFY"
        assert report.fiscal_years_analyzed == ["FY2024", "FY2025"]
        assert report.ai_available is False
        assert len(report.retrieved_evidence) >= 1

        with pytest.raises(ValidationError):
            CompanyAnalyzeRequest(start_year="FY2025", end_year="FY2021")

        with pytest.raises(HTTPException) as nf_exc:
            handle_company_analyze("MISSINGCO", req, builder=builder)
        assert nf_exc.value.status_code == 404
    finally:
        rag.close()
        db.close()


def test_fastapi_app_mounts_company_routes_without_breaking_regulatory_routes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """FastAPI app keeps /health, /ask, /retrieve, /generate intact and shares single Gemini client."""
    openapi_paths = set(app.openapi()["paths"].keys())
    for expected in (
        "/health",
        "/ask",
        "/retrieve",
        "/generate",
        "/company/search",
        "/company/{symbol}/profile",
        "/company/{symbol}/financials",
        "/company/{symbol}/ask",
        "/company/{symbol}/analyze",
    ):
        assert expected in openapi_paths

    reset_singletons()
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setattr("config.settings.company_db_path", str(tmp_path / "dep.db"))
    monkeypatch.setattr("config.settings.company_bm25_dir", tmp_path / "dep_bm25")
    monkeypatch.setattr("config.settings.company_qdrant_path", str(tmp_path / "dep_qdrant"))
    try:
        gen = get_generator()
        builder = get_company_report_builder()
        assert builder.generator is gen
    finally:
        reset_singletons()


def test_company_document_pdf_and_page_preview_endpoints_with_security(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registered PDFs stream inline with HTTP range support & page previews; paths outside raw_pdfs are blocked."""
    import pymupdf as fitz
    from fastapi.testclient import TestClient

    from src.company.models import CompanyDocumentRecord

    raw_dir = tmp_path / "raw_pdfs" / "INFY"
    raw_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = raw_dir / "INFY_FY2025_IAR.pdf"

    pdf_doc = fitz.open()
    for pno in range(1, 4):
        page = pdf_doc.new_page()
        page.insert_text((72, 72), f"Infosys FY2025 Official Page {pno}")
    pdf_doc.save(pdf_path)
    pdf_doc.close()

    outside_pdf = tmp_path / "outside_secret.pdf"
    outside_doc = fitz.open()
    outside_doc.new_page().insert_text((72, 72), "Secret outside raw_pdfs")
    outside_doc.save(outside_pdf)
    outside_doc.close()

    db = CompanyDatabase(db_path=str(tmp_path / "pdf_test.db"))
    try:
        seed_verified_companies(db)
        db.upsert_document(
            CompanyDocumentRecord(
                doc_id="INFY_FY2025_test_iar",
                symbol="INFY",
                title="Infosys Integrated Annual Report 2024-25",
                doc_type="Annual Report",
                fiscal_year="FY2025",
                reporting_period="Year ended March 31, 2025",
                file_path=str(pdf_path),
                source_name="Infosys IR",
                document_reference="INFY-FY25",
                page_count=3,
                ingestion_status="downloaded_and_indexed",
            )
        )
        db.upsert_document(
            CompanyDocumentRecord(
                doc_id="INFY_outside_escape",
                symbol="INFY",
                title="Outside Escaped PDF",
                doc_type="Annual Report",
                fiscal_year="FY2025",
                reporting_period="FY25",
                file_path=str(outside_pdf),
                source_name="Test",
                document_reference="OUT-1",
                page_count=1,
            )
        )
        db.upsert_document(
            CompanyDocumentRecord(
                doc_id="INFY_missing_file",
                symbol="INFY",
                title="Missing Local File",
                doc_type="Annual Report",
                fiscal_year="FY2025",
                reporting_period="FY25",
                file_path=None,
                source_name="Test",
                document_reference="MISS-1",
            )
        )

        monkeypatch.setattr("config.settings.company_data_dir", tmp_path)
        monkeypatch.setattr("config.settings.company_db_path", str(tmp_path / "pdf_test.db"))
        reset_singletons()
        client = TestClient(app)

        # 1. Full inline PDF response
        full_resp = client.get("/company/documents/INFY_FY2025_test_iar/pdf")
        assert full_resp.status_code == 200
        assert full_resp.headers["content-type"] == "application/pdf"
        assert full_resp.headers["accept-ranges"] == "bytes"
        assert "inline" in full_resp.headers["content-disposition"]
        assert full_resp.content.startswith(b"%PDF-")

        # 2. HTTP Range request returns 206 Partial Content with exact byte slice
        range_resp = client.get(
            "/company/documents/INFY_FY2025_test_iar/pdf",
            headers={"Range": "bytes=0-31"},
        )
        assert range_resp.status_code == 206
        assert len(range_resp.content) == 32
        assert range_resp.headers["content-range"].startswith("bytes 0-31/")
        assert range_resp.content == full_resp.content[:32]

        bad_range = client.get(
            "/company/documents/INFY_FY2025_test_iar/pdf",
            headers={"Range": "bytes=9999999-"},
        )
        assert bad_range.status_code == 416

        # 3. Single-page PDF slice returns a genuine 1-page PDF
        single_resp = client.get("/company/documents/INFY_FY2025_test_iar/pdf?page=2")
        assert single_resp.status_code == 200
        assert single_resp.headers["content-type"] == "application/pdf"
        with fitz.open(stream=single_resp.content, filetype="pdf") as parsed_single:
            assert len(parsed_single) == 1
            assert "Official Page 2" in parsed_single[0].get_text()

        # 4. Page PNG preview preserves exact page layout
        png_resp = client.get("/company/documents/INFY_FY2025_test_iar/pages/2/preview")
        assert png_resp.status_code == 200
        assert png_resp.headers["content-type"] == "image/png"
        assert png_resp.content.startswith(b"\x89PNG\r\n\x1a\n")
        assert png_resp.headers["x-total-pages"] == "3"
        assert png_resp.headers["x-page-number"] == "2"

        # 5. Out-of-bounds page, missing file, and unknown doc return proper errors
        assert client.get("/company/documents/INFY_FY2025_test_iar/pages/99/preview").status_code == 422
        assert client.get("/company/documents/INFY_missing_file/pdf").status_code == 404
        assert client.get("/company/documents/nonexistent_doc/pdf").status_code == 404

        # 6. Security: registered path outside raw_pdfs directory is blocked with 403
        escape_resp = client.get("/company/documents/INFY_outside_escape/pdf")
        assert escape_resp.status_code == 403
    finally:
        reset_singletons()
        db.close()
