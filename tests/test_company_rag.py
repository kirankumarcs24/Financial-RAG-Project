"""Tests for Phase 2 Isolated Company RAG (BM25 + Qdrant + Filtering + Provenance)."""

from pathlib import Path
from typing import Any, List

import pytest

from src.company.company_rag import COMPANY_QDRANT_COLLECTION, CompanyRAG
from src.company.database import CompanyDatabase
from src.company.doc_processor import process_company_pages
from src.company.models import CompanyProfile
from src.indexing.dense_indexer import deterministic_embed_single


def _embedder(texts: List[str]) -> List[List[float]]:
    return [deterministic_embed_single(t) for t in texts]


def _sample_company_chunks():
    _, infy_25 = process_company_pages(
        pages=[
            {
                "page_no": 12,
                "type": "text",
                "text": (
                    "Management Discussion and Analysis\n"
                    "Infosys expanded AI and cloud digital transformation services across BFSI clients.\n"
                    "Operating margin remained resilient in FY2025."
                ),
            }
        ],
        tables=[
            {
                "page_no": 45,
                "caption": "Consolidated Revenue Summary (in INR crore)",
                "rows": [
                    {"Particulars": "Revenue from operations", "FY2025": "162,990", "FY2024": "153,670"}
                ],
            }
        ],
        symbol="INFY",
        company_name="Infosys Limited",
        title="Infosys Annual Report FY2024-25",
        fiscal_year="FY2025",
        reporting_period="Year ended March 31, 2025",
        source_url="https://www.infosys.com/investors.html",
    )
    _, infy_24 = process_company_pages(
        pages=[
            {
                "page_no": 18,
                "type": "text",
                "text": (
                    "Risk Factors\n"
                    "Discretionary technology spending slowdown impacted BFSI demand in FY2024."
                ),
            }
        ],
        tables=[],
        symbol="INFY",
        company_name="Infosys Limited",
        title="Infosys Annual Report FY2023-24",
        fiscal_year="FY2024",
        reporting_period="Year ended March 31, 2024",
    )
    _, tcs_25 = process_company_pages(
        pages=[
            {
                "page_no": 20,
                "type": "text",
                "text": (
                    "Business Overview\n"
                    "Tata Consultancy Services continued strong BFSI and cloud transformation growth."
                ),
            }
        ],
        tables=[],
        symbol="TCS",
        company_name="Tata Consultancy Services Limited",
        title="TCS Annual Report FY2024-25",
        fiscal_year="FY2025",
        reporting_period="Year ended March 31, 2025",
    )
    return infy_25 + infy_24 + tcs_25


def test_company_and_fiscal_year_filtering_and_source_provenance(tmp_path: Path) -> None:
    """Verifies strict symbol/FY filtering, deduplication, parent context, and KV-ER provenance."""
    bm25_dir = tmp_path / "company_bm25"
    rag = CompanyRAG(
        bm25_dir=bm25_dir,
        qdrant_path=":memory:",
        embedder=_embedder,
    )
    try:
        chunks = _sample_company_chunks()
        stats = rag.index_chunks(chunks, persist_bm25=True)
        assert stats["dense_indexed"] is True
        assert (bm25_dir / "bm25_model.pkl").exists()

        # 1. Company filter strictly returns INFY only
        infy_hits = rag.retrieve("AI cloud transformation BFSI", symbol="INFY", top_k=5)
        assert len(infy_hits) >= 1
        assert all(h.symbol == "INFY" for h in infy_hits)
        # Strict deduplication check
        assert len({h.chunk_id for h in infy_hits}) == len(infy_hits)

        # 2. Fiscal year filter isolates FY2024 vs FY2025
        fy24_hits = rag.retrieve("BFSI spending risk", symbol="INFY", fiscal_year="FY2024", top_k=5)
        assert len(fy24_hits) == 1
        assert fy24_hits[0].fiscal_year == "FY2024"
        assert fy24_hits[0].page_start == 18
        assert fy24_hits[0].parent_context is not None

        # 3. Table KV-ER retrieval preserves source refs and exact units
        rev_hits = rag.retrieve("Revenue from operations 162990", symbol="INFY", fiscal_year="FY2025", top_k=5)
        assert len(rev_hits) >= 1
        tbl_hit = next((h for h in rev_hits if h.chunk_type == "table"), None)
        assert tbl_hit is not None
        assert tbl_hit.page_start == 45
        assert tbl_hit.currency == "INR"
        assert tbl_hit.unit == "crore"
        assert any("162,990" in kv for kv in tbl_hit.kv_evidence)
        assert tbl_hit.source_url == "https://www.infosys.com/investors.html"

        # 4. Separate company filter returns TCS only
        tcs_hits = rag.retrieve("BFSI cloud transformation", symbol="TCS", top_k=5)
        assert len(tcs_hits) == 1
        assert tcs_hits[0].symbol == "TCS"
    finally:
        rag.close()


def test_isolation_from_regulatory_indexes_and_missing_doc_handling(tmp_path: Path) -> None:
    """CompanyRAG uses dedicated storage/collection and never leaks regulatory RBI/SEBI chunks."""
    rag = CompanyRAG(
        bm25_dir=tmp_path / "comp_bm25",
        qdrant_path=str(tmp_path / "comp_qdrant"),
        embedder=_embedder,
    )
    try:
        assert rag.collection_name == COMPANY_QDRANT_COLLECTION
        assert rag.collection_name != "financial_regulations_child_chunks"
        assert "company" in str(rag.bm25_dir).lower() or "comp_bm25" in str(rag.bm25_dir)

        # Missing documents -> clean abstention, no error/fabrication
        empty_ans = rag.answer_question("What was the revenue?", symbol="INFY")
        assert empty_ans.abstained is True
        assert empty_ans.retrieved_chunks == []

        # Missing PDF path handled gracefully by ingest_pdf()
        ingest_fail = rag.ingest_pdf(
            tmp_path / "missing.pdf",
            symbol="INFY",
            company_name="Infosys Limited",
        )
        assert ingest_fail["success"] is False
        assert "not found" in ingest_fail["error"].lower()
    finally:
        rag.close()


def test_graceful_fallback_when_embedding_service_unavailable(tmp_path: Path) -> None:
    """When dense embedder raises, CompanyRAG degrades gracefully to BM25 retrieval."""

    def broken_embedder(texts: List[str]) -> List[List[float]]:
        raise RuntimeError("Local BGE-M3 weights unavailable offline")

    rag = CompanyRAG(
        bm25_dir=tmp_path / "bm25_fallback",
        qdrant_path=":memory:",
        embedder=broken_embedder,
    )
    try:
        chunks = _sample_company_chunks()
        stats = rag.index_chunks(chunks, persist_bm25=True)
        assert stats["dense_indexed"] is False
        assert stats["indexed_children"] > 0

        # Retrieval must still succeed via BM25 with exact provenance
        hits = rag.retrieve("AI cloud transformation", symbol="INFY", fiscal_year="FY2025", top_k=3)
        assert len(hits) >= 1
        assert hits[0].symbol == "INFY"
        assert hits[0].fiscal_year == "FY2025"

        ans = rag.answer_question("AI cloud transformation?", symbol="INFY", fiscal_year="FY2025")
        assert len(ans.retrieved_chunks) >= 1
        assert any("BM25 fallback" in w for w in ans.warnings)
    finally:
        rag.close()


def test_company_rag_grounded_answer_with_mocked_gemini_and_db_registration(tmp_path: Path) -> None:
    """Mocked Gemini synthesis cites verified company chunk IDs and registers document in CompanyDatabase."""
    db = CompanyDatabase(db_path=str(tmp_path / "comp.db"))
    db.upsert_company(
        CompanyProfile(
            symbol="INFY",
            name="Infosys Limited",
            source_name="Official IR",
            document_reference="Profile",
        )
    )
    rag = CompanyRAG(
        bm25_dir=tmp_path / "bm25",
        qdrant_path=":memory:",
        embedder=_embedder,
        db=db,
    )
    try:
        chunks = [c for c in _sample_company_chunks() if c.symbol == "INFY" and c.fiscal_year == "FY2025"]
        rag.index_chunks(chunks, persist_bm25=False)
        target_cid = next(c.chunk_id for c in chunks if c.chunk_type == "table")

        class _MockResp:
            text = f"Infosys reported FY2025 revenue of ₹162,990 crore [Citation: {target_cid}]."

        class _MockGen:
            has_key = True
            model_name = "gemini-3.5-flash"

            class _Models:
                def generate_content(self, model: str, contents: str) -> Any:
                    return _MockResp()

            class _Client:
                models = None

            def __init__(self) -> None:
                self.client = self._Client()
                self.client.models = self._Models()

        ans = rag.answer_question(
            "What was Infosys FY2025 revenue?",
            symbol="INFY",
            fiscal_year="FY2025",
            generator=_MockGen(),
        )
        assert ans.is_fully_verified is True
        assert ans.citations[0].chunk_id == target_cid
        assert ans.citations[0].page_start == 45
    finally:
        rag.close()
        db.close()


def test_company_prompts_instruct_plain_english_and_abstention(tmp_path: Path) -> None:
    """Company Ask & Company Summary prompts must instruct plain-English ratio/term explanations without fabrication."""
    from src.company.report_builder import CompanyReportBuilder

    db = CompanyDatabase(db_path=str(tmp_path / "comp_readability.db"))
    db.upsert_company(
        CompanyProfile(
            symbol="INFY",
            name="Infosys Limited",
            source_name="Official IR",
            document_reference="Profile",
        )
    )
    rag = CompanyRAG(
        bm25_dir=tmp_path / "bm25_r",
        qdrant_path=":memory:",
        embedder=_embedder,
        db=db,
    )
    try:
        chunks = [c for c in _sample_company_chunks() if c.symbol == "INFY" and c.fiscal_year == "FY2025"]
        rag.index_chunks(chunks, persist_bm25=False)
        target_cid = next(c.chunk_id for c in chunks if c.chunk_type == "table")
        captured_prompts: List[str] = []

        class _CapturingModels:
            def generate_content(self, model: str, contents: str) -> Any:
                captured_prompts.append(contents)
                return type(
                    "_Resp",
                    (),
                    {
                        "text": (
                            f"### Simple answer\nInfosys earned ₹162,990 crore [Citation: {target_cid}].\n\n"
                            f"### What this means\nRevenue is the money received from services [Citation: {target_cid}]."
                        )
                    },
                )()

        class _CapturingGen:
            has_key = True
            model_name = "gemini-3.5-flash"

            def __init__(self) -> None:
                self.client = type("_C", (), {"models": _CapturingModels()})()

        gen = _CapturingGen()
        ask_res = rag.answer_question(
            "Is this company making money?",
            symbol="INFY",
            fiscal_year="FY2025",
            generator=gen,
        )
        assert "### Simple answer" in ask_res.answer
        assert len(captured_prompts) == 1
        assert "no finance or accounting background" in captured_prompts[0]
        assert "NEVER invent, estimate, or alter any financial figures" in captured_prompts[0]

        builder = CompanyReportBuilder(db=db, rag=rag, generator=gen)
        report = builder.build_report("INFY", include_ai_summary=True)
        assert report.ai_available is True
        assert len(captured_prompts) == 2
        assert "no finance background" in captured_prompts[1]
        assert "briefly explain what it tells the reader" in captured_prompts[1]
    finally:
        rag.close()
        db.close()
