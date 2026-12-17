"""Tests for Phase A Company Ingestion Optimizations (Chunking, Caching, Model Reuse, Checkpointing)."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List
import sys

import pymupdf

from src.company.acquisition import ingest_company_pdf_idempotently
from src.company.company_rag import COMPANY_QDRANT_COLLECTION, CompanyRAG
from src.company.database import CompanyDatabase
from src.company.doc_processor import (
    build_compact_embed_text,
    process_company_pages,
)
from src.company.seed_data import seed_verified_companies
from src.indexing.dense_indexer import (
    DEFAULT_COLLECTION_NAME,
    DenseIndexer,
    clear_dense_model_cache,
    deterministic_embed_single,
)
from src.structure.chunking import count_tokens


def _make_sample_pdf(path: Path, pages_text: List[str]) -> Path:
    doc = pymupdf.open()
    for txt in pages_text:
        pg = doc.new_page()
        pg.insert_text((54, 64), txt)
    doc.save(path)
    doc.close()
    return path


def test_compact_embed_text_and_lossless_evidence_preservation() -> None:
    """Long punctuation-free narrative blocks split safely <=360 embed tokens with zero lost evidence."""
    # Punctuation-free newline block (mimics extracted schedules/lists that previously produced 5,000+ token chunks)
    lines = [
        f"Business segment revenue item {i:02d} digital cloud AI transformation INR {1000 + i} crore"
        for i in range(1, 55)
    ]
    long_block = "Management Discussion and Analysis\n" + "\n".join(lines) + "\nRevenue from operations: ₹1,62,990 crore\n"

    _, chunks = process_company_pages(
        pages=[{"page_no": 12, "type": "text", "text": long_block}],
        tables=[],
        symbol="INFY",
        company_name="Infosys Limited",
        title="Infosys Integrated Annual Report 2024-25",
        fiscal_year="FY2025",
    )

    child_chunks = [c for c in chunks if not c.is_parent]
    assert len(child_chunks) >= 2
    for c in child_chunks:
        assert c.embed_text is not None
        assert count_tokens(c.embed_text) <= 360
        assert c.page_start == 12
        assert c.page_end == 12

    # All original line items and the explicit KV metric must appear across the preserved child chunks
    combined_text = "\n".join(c.text for c in child_chunks)
    for i in range(1, 55):
        assert f"item {i:02d}" in combined_text
    assert any(
        any("1,62,990" in kv for kv in c.kv_evidence) and len(c.er_evidence) >= 1
        for c in child_chunks
    )


def test_oversized_financial_table_adaptive_slicing_preserves_all_rows() -> None:
    """Wide multi-column financial tables slice adaptively <=360 embed tokens without losing any rows."""
    wide_rows = [
        {
            "Particulars of Consolidated Balance Sheet Disclosure": (
                f"Non-current financial asset category number {i:02d} including long-term lease receivables and deposits"
            ),
            "FY2025 (INR Crore)": f"{5000 + i * 11}",
            "FY2024 (INR Crore)": f"{4500 + i * 10}",
            "YoY Variance (%)": f"{10 + (i % 5)}.2%",
            "Accounting Note Ref": f"Note {10 + i}A Consolidated Ind AS Schedule",
        }
        for i in range(1, 13)
    ]

    _, chunks = process_company_pages(
        pages=[{"page_no": 284, "type": "text", "text": "Consolidated Balance Sheet (INR in crores)"}],
        tables=[{"page_no": 284, "caption": "Consolidated Balance Sheet Schedule (INR in crores)", "rows": wide_rows}],
        symbol="HDFCBANK",
        company_name="HDFC Bank Limited",
        title="HDFC Bank Integrated Annual Report 2024-25",
        fiscal_year="FY2025",
    )

    tbl_children = [c for c in chunks if c.chunk_type == "table" and not c.is_parent]
    assert len(tbl_children) >= 3  # 12 wide rows adaptively split instead of 3 bloated chunks
    for tc in tbl_children:
        assert tc.embed_text is not None
        assert count_tokens(tc.embed_text) <= 360
        assert tc.page_start == 284
        assert "[Original Source Text]" in tc.full_content
        assert "[Entity-Relation Evidence]" in tc.full_content

    # Every single row (01..12) and its KV evidence must be preserved across child chunks
    all_kv = [kv for tc in tbl_children for kv in tc.kv_evidence]
    for i in range(1, 13):
        assert any(f"category number {i:02d}" in kv for kv in all_kv)

    # Direct build_compact_embed_text safety check on extreme single-line input
    extreme = build_compact_embed_text("[Header]", " ".join(["revenue"] * 600), max_tokens=360)
    assert count_tokens(extreme) <= 360


def test_sha256_embedding_cache_hits_misses_and_seq_limit_key(tmp_path: Path) -> None:
    """SHA-256 embedding cache eliminates recomputation and isolates entries by model & max_seq_length."""
    cache_db = tmp_path / "embed_cache.db"
    call_log: List[int] = []

    def counting_embedder(texts: List[str]) -> List[List[float]]:
        call_log.append(len(texts))
        return [deterministic_embed_single(t) for t in texts]

    sample_chunks = [
        {
            "chunk_id": f"INFY_FY2025#c{i}",
            "doc_id": "INFY_FY2025_DOC",
            "is_parent": False,
            "page_start": i,
            "page_end": i,
            "text": f"Full verbatim text {i}",
            "full_content": f"Full verbatim + ER text {i}",
            "embed_text": f"Compact embed text {i}",
            "metadata": {"symbol": "INFY", "fiscal_year": "FY2025"},
        }
        for i in range(1, 7)
    ]

    # Run 1: Cache misses -> computes all 6 vectors
    idx1 = DenseIndexer(
        qdrant_path=":memory:",
        collection_name=COMPANY_QDRANT_COLLECTION,
        embedder=counting_embedder,
        max_seq_length=512,
        cache_path=cache_db,
    )
    try:
        idx1.index_chunks(sample_chunks, batch_size=4, upsert_batch_size=32, sort_by_length=True)
        assert sum(call_log) == 6
        assert idx1.last_index_stats["cache_misses"] == 6
        assert idx1.last_index_stats["cache_hits"] == 0
    finally:
        idx1.close()

    # Run 2: Fresh Qdrant collection with same cache + same max_seq_length -> 100% cache hits (0 computations)
    call_log.clear()
    idx2 = DenseIndexer(
        qdrant_path=":memory:",
        collection_name=COMPANY_QDRANT_COLLECTION,
        embedder=counting_embedder,
        max_seq_length=512,
        cache_path=cache_db,
    )
    try:
        idx2.index_chunks(sample_chunks, batch_size=4, upsert_batch_size=32, sort_by_length=True)
        assert sum(call_log) == 0
        assert idx2.last_index_stats["cache_hits"] == 6
        assert idx2.last_index_stats["cache_misses"] == 0
        assert idx2.count() == 6
    finally:
        idx2.close()

    # Run 3: Different max_seq_length invalidates composite cache key safely -> computes 6 vectors
    call_log.clear()
    idx3 = DenseIndexer(
        qdrant_path=":memory:",
        collection_name=COMPANY_QDRANT_COLLECTION,
        embedder=counting_embedder,
        max_seq_length=768,
        cache_path=cache_db,
    )
    try:
        idx3.index_chunks(sample_chunks, batch_size=4, upsert_batch_size=32, sort_by_length=True)
        assert sum(call_log) == 6
        assert idx3.last_index_stats["cache_misses"] == 6
    finally:
        idx3.close()


def test_length_sorted_batching_checkpoint_upserts_and_payload_integrity() -> None:
    """Length sorting orders batches ascending, upserts in checkpoints of 32-64, and keeps full payload."""
    seen_embed_lengths: List[int] = []

    def spy_embedder(texts: List[str]) -> List[List[float]]:
        for t in texts:
            seen_embed_lengths.append(len(t))
        return [deterministic_embed_single(t) for t in texts]

    # Create 70 chunks in descending length order to verify sorting really happens
    chunks = [
        {
            "chunk_id": f"TM_FY2025#c{i}",
            "doc_id": "TM_FY2025_DOC",
            "is_parent": False,
            "page_start": 1,
            "page_end": 1,
            "text": f"Full text {i}",
            "full_content": f"Complete verbatim + KV + ER text {i}",
            "embed_text": f"Short-{i} " + ("x" * ((70 - i) * 10)),
            "metadata": {"symbol": "TATAMOTORS", "kv_evidence": [f"Metric {i} = 100"]},
        }
        for i in range(70)
    ]

    idx = DenseIndexer(
        qdrant_path=":memory:",
        collection_name=COMPANY_QDRANT_COLLECTION,
        embedder=spy_embedder,
        max_seq_length=512,
    )
    upsert_sizes: List[int] = []
    orig_upsert = idx.client.upsert

    def spy_upsert(*args: Any, **kwargs: Any) -> Any:
        pts = kwargs.get("points") if "points" in kwargs else args[1]
        upsert_sizes.append(len(pts))
        return orig_upsert(*args, **kwargs)

    idx.client.upsert = spy_upsert  # type: ignore[method-assign]
    try:
        idx.index_chunks(chunks, batch_size=4, upsert_batch_size=32, sort_by_length=True)
        # Checkpoint batching: 32, 32, 6 instead of 18 small batches
        assert upsert_sizes == [32, 32, 6]
        # Length-sorted ascending order
        assert seen_embed_lengths == sorted(seen_embed_lengths)
        # Complete full_content + KV metadata preserved in Qdrant payload (not overwritten by compact embed_text)
        pts, _ = idx.client.scroll(collection_name=COMPANY_QDRANT_COLLECTION, limit=5, with_payload=True)
        assert pts[0].payload["full_content"].startswith("Complete verbatim + KV + ER text")
        assert len(pts[0].payload["metadata"]["kv_evidence"]) == 1
    finally:
        idx.close()


def test_dense_model_reuse_and_regulatory_seq_length_isolation(monkeypatch: Any) -> None:
    """BGE-M3 model instance is loaded once and reused; company max_seq_length=512 never leaks to regulatory."""
    clear_dense_model_cache()
    load_calls: List[str] = []
    recorded_seq_lengths: List[int] = []

    class _DummyModel:
        def __init__(self, model_name: str, device: str = "cpu", local_files_only: bool = True) -> None:
            load_calls.append(model_name)
            self.max_seq_length = 8192

        def encode(self, texts: List[str], **kwargs: Any) -> List[List[float]]:
            recorded_seq_lengths.append(self.max_seq_length)
            return [deterministic_embed_single(t) for t in texts]

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(SentenceTransformer=_DummyModel),
    )

    comp_idx = DenseIndexer(
        qdrant_path=":memory:",
        collection_name=COMPANY_QDRANT_COLLECTION,
        max_seq_length=512,
        num_threads=4,
    )
    reg_idx = DenseIndexer(
        qdrant_path=":memory:",
        collection_name=DEFAULT_COLLECTION_NAME,
        max_seq_length=None,
        num_threads=4,
    )
    try:
        comp_idx.embed_texts(["company text"])
        reg_idx.embed_texts(["regulatory text"])
        comp_idx.embed_texts(["company text 2"])

        assert len(load_calls) == 1  # Reused across both DenseIndexer instances
        assert recorded_seq_lengths == [512, 8192, 512]
        assert comp_idx._model.max_seq_length == 8192  # Restored cleanly after company encode
    finally:
        comp_idx.close()
        reg_idx.close()
        clear_dense_model_cache()


def test_idempotent_qdrant_upsert_and_company_regulatory_isolation(tmp_path: Path) -> None:
    """Idempotent CompanyRAG ingestion uses cache/Qdrant without duplicates or regulatory index cross-talk."""
    db = CompanyDatabase(db_path=str(tmp_path / "comp.db"))
    seed_verified_companies(db)
    cache_db = tmp_path / "company_embed_cache.db"
    embed_calls: List[int] = []

    def counting_embedder(texts: List[str]) -> List[List[float]]:
        embed_calls.append(len(texts))
        return [deterministic_embed_single(t) for t in texts]

    rag = CompanyRAG(
        bm25_dir=tmp_path / "bm25",
        qdrant_path=str(tmp_path / "comp_qdrant"),
        embedder=counting_embedder,
        db=db,
        max_seq_length=512,
        embedding_cache_path=cache_db,
        upsert_batch_size=32,
    )
    try:
        assert rag.collection_name == COMPANY_QDRANT_COLLECTION
        assert rag.collection_name != DEFAULT_COLLECTION_NAME

        pdf_path = _make_sample_pdf(
            tmp_path / "infy_sample.pdf",
            [
                "Management Discussion and Analysis\nInfosys Topaz AI adoption drove cloud growth.\nRevenue from operations: ₹1,62,990 crore",
                "Risk Factors\nCurrency volatility and client concentration remain key operating risks.",
            ],
        )

        res1 = ingest_company_pdf_idempotently(
            rag,
            db,
            pdf_path,
            symbol="INFY",
            company_name="Infosys Limited",
            title="Infosys Sample AR",
            fiscal_year="FY2025",
            processed_dir=tmp_path / "proc",
        )
        assert res1["success"] is True
        assert res1["skipped"] is False
        first_points = rag.dense_indexer.count()
        assert first_points >= 2
        assert sum(embed_calls) == first_points

        # Repeat ingestion -> skips without recomputing vectors or duplicating Qdrant/BM25 records
        embed_calls.clear()
        res2 = ingest_company_pdf_idempotently(
            rag,
            db,
            pdf_path,
            symbol="INFY",
            company_name="Infosys Limited",
            title="Infosys Sample AR",
            fiscal_year="FY2025",
            processed_dir=tmp_path / "proc",
        )
        assert res2["success"] is True
        assert res2["skipped"] is True
        assert res2["vectors_computed"] == 0
        assert sum(embed_calls) == 0
        assert rag.dense_indexer.count() == first_points

        # Force reindex still skips already-present Qdrant points + uses cache -> 0 new vectors computed
        res3 = ingest_company_pdf_idempotently(
            rag,
            db,
            pdf_path,
            symbol="INFY",
            company_name="Infosys Limited",
            title="Infosys Sample AR",
            fiscal_year="FY2025",
            processed_dir=tmp_path / "proc",
            force_reindex=True,
        )
        assert res3["success"] is True
        assert res3["vectors_computed"] == 0
        assert sum(embed_calls) == 0
        assert rag.dense_indexer.count() == first_points
    finally:
        rag.close()
        db.close()


def test_selective_priority_indexing_and_coverage_tracking(tmp_path: Path) -> None:
    """Decorative/AGM pages are skipped while priority pages populate BM25, dense Qdrant, and coverage stats."""
    from src.company.doc_processor import classify_company_report_page

    assert classify_company_report_page("Annual Report 2024-25", page_no=1, total_pages=100) == "skip_decorative"
    assert (
        classify_company_report_page(
            "Notice of the 44th Annual General Meeting\nRemote e-voting instructions\nProxy Form MGT-11",
            page_no=95,
            total_pages=100,
        )
        == "skip_decorative"
    )
    assert (
        classify_company_report_page(
            "Management Discussion and Analysis\nConsolidated Balance Sheet showed assets of INR 85,000 crore.",
            page_no=25,
            total_pages=100,
        )
        == "priority"
    )

    pages = [
        "Cover Spread",  # page 1 -> skip_decorative
        (
            "Management Discussion and Analysis\n"
            "TCS generated consolidated revenue of INR 2,55,324 crore and operating profit of INR 62,165 crore in FY2025.\n"
            "Key risks include global macroeconomic uncertainty and currency volatility across major geographies."
        ),  # page 2 -> priority
        (
            "Corporate Directory and Shareholder Information\n"
            "Registered Office: Mumbai. Registrar and Share Transfer Agent details for equity shareholders in India."
            " Annual general correspondence timings, investor grievance contact email, and regional service desk hours."
        ),  # page 3 -> standard (BM25 only when priority_dense_only=True)
        "Notice of the 30th Annual General Meeting\nRemote e-voting instructions and Attendance Slip for shareholders.",  # page 4 -> skip_decorative
    ]
    pdf_path = _make_sample_pdf(tmp_path / "tcs_sample.pdf", pages)

    db = CompanyDatabase(db_path=str(tmp_path / "cov.db"))
    seed_verified_companies(db)
    rag = CompanyRAG(
        bm25_dir=tmp_path / "bm25",
        qdrant_path=":memory:",
        embedder=lambda txts: [deterministic_embed_single(t) for t in txts],
        db=db,
    )
    try:
        res = ingest_company_pdf_idempotently(
            rag,
            db,
            pdf_path,
            symbol="TCS",
            company_name="Tata Consultancy Services Limited",
            title="TCS Integrated Annual Report 2024-25",
            fiscal_year="FY2025",
            processed_dir=tmp_path / "proc",
            skip_decorative=True,
            priority_dense_only=True,
        )
        assert res["success"] is True
        doc = res["document"]
        assert doc.page_count == 4
        assert doc.bm25_pages_indexed == 2
        assert doc.dense_pages_indexed == 1
        assert doc.coverage_type == "selective_priority"

        prof = db.get_company("TCS")
        assert prof is not None and prof.data_availability is not None
        avail = prof.data_availability
        assert avail.annual_reports_indexed is True
        assert avail.partial_report_coverage is True
        assert avail.availability_stage == "partial_coverage"
        assert avail.bm25_pages_indexed == 2
        assert avail.dense_pages_indexed == 1
        assert avail.total_report_pages == 4
    finally:
        rag.close()
        db.close()
