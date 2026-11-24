"""Unit and integration tests for structure-aware hybrid retrieval.

Strict Invariant: Tests must never download HuggingFace models or execute network requests.
"""

from typing import Any, Dict, List

import pytest

from config import settings
from src.indexing.bm25_indexer import BM25Indexer
from src.indexing.dense_indexer import DenseIndexer, deterministic_embed_single
from src.retrieval.hybrid_retriever import HybridRetriever, RetrievedChunk
from src.retrieval.reranker import CrossEncoderReranker


def sample_retrieval_chunks() -> List[Dict[str, Any]]:
    """Fixture providing sample regulatory chunks for retrieval testing."""
    return [
        {
            "chunk_id": "rbi#c1",
            "parent_chunk_id": "rbi#p1",
            "doc_id": "rbi_kyc_2025",
            "node_id": "rbi#n10",
            "level": "clause",
            "clause": "22.(5)",
            "section_path": "Chapter V > Customer Due Diligence > 22",
            "page_start": 24,
            "page_end": 25,
            "text": "The bank shall carry out customer due diligence before opening account.",
            "context_header": "[Doc: RBI KYC 2025 | Ref: RBI/2025/169 | Section: CDD]",
            "full_content": "[Doc: RBI KYC 2025 | Ref: RBI/2025/169 | Section: CDD]\n\nThe bank shall carry out customer due diligence before opening account.",
            "token_count": 25,
            "text_token_count": 20,
            "is_parent": False,
            "metadata": {
                "doc_id": "rbi_kyc_2025",
                "regulator": "RBI",
                "title": "RBI Commercial Banks KYC Directions 2025",
                "reference_number": "RBI/2025/169",
                "status": "active",
            },
        },
        {
            "chunk_id": "rbi#c2",
            "parent_chunk_id": "rbi#p1",
            "doc_id": "rbi_kyc_2016",
            "node_id": "rbi#n20",
            "level": "clause",
            "clause": "14.(e)",
            "section_path": "Chapter V > CDD Procedure > 14",
            "page_start": 23,
            "page_end": 23,
            "text": "The regulated entity shall verify customer identity using old rules.",
            "context_header": "[Doc: RBI KYC 2016 | Ref: RBI/2016/18 | Status: withdrawn]",
            "full_content": "[Doc: RBI KYC 2016 | Ref: RBI/2016/18 | Status: withdrawn]\n\nThe regulated entity shall verify customer identity using old rules.",
            "token_count": 25,
            "text_token_count": 20,
            "is_parent": False,
            "metadata": {
                "doc_id": "rbi_kyc_2016",
                "regulator": "RBI",
                "title": "Master Direction - KYC 2016",
                "reference_number": "RBI/2016/18",
                "status": "withdrawn",
            },
        },
        {
            "chunk_id": "sebi#c1",
            "parent_chunk_id": "sebi#p1",
            "doc_id": "sebi_lodr_2024",
            "node_id": "sebi#n5",
            "level": "clause",
            "clause": "24A.(1)",
            "section_path": "Chapter IV > Secretarial Audit > 1",
            "page_start": 22,
            "page_end": 22,
            "text": "Every listed entity shall undertake a secretarial audit on a yearly basis.",
            "context_header": "[Doc: SEBI LODR 2024 | Ref: SEBI/2024/0155]",
            "full_content": "[Doc: SEBI LODR 2024 | Ref: SEBI/2024/0155]\n\nEvery listed entity shall undertake a secretarial audit on a yearly basis.",
            "token_count": 22,
            "text_token_count": 18,
            "is_parent": False,
            "metadata": {
                "doc_id": "sebi_lodr_2024",
                "regulator": "SEBI",
                "title": "SEBI LODR Master Circular 2024",
                "reference_number": "SEBI/2024/0155",
                "status": "active",
            },
        },
    ]


def sample_parent_chunks() -> Dict[str, Dict[str, Any]]:
    """Fixture providing parent chunks map for testing contextual expansion."""
    return {
        "rbi#p1": {
            "chunk_id": "rbi#p1",
            "text": "Parent section context: General provisions regarding Customer Due Diligence procedure.",
            "full_content": "Parent section context: General provisions regarding Customer Due Diligence procedure.",
        },
        "sebi#p1": {
            "chunk_id": "sebi#p1",
            "text": "Parent section context: Obligations relating to annual secretarial audit report.",
            "full_content": "Parent section context: Obligations relating to annual secretarial audit report.",
        },
    }


def test_retrieved_chunk_dataclass_and_serialization() -> None:
    """Verify RetrievedChunk holds all citation metadata and serializes cleanly."""
    chunk = RetrievedChunk(
        chunk_id="test#c1",
        parent_chunk_id="test#p1",
        doc_id="test_doc",
        node_id="test#n1",
        regulator="RBI",
        title="Test Title",
        reference_number="REF-001",
        status="active",
        section_path="Chapter I > Part A",
        clause="1.1",
        level="clause",
        page_start=5,
        page_end=6,
        text="Substantive clause text.",
        context_header="[Header]",
        full_content="[Header]\n\nSubstantive clause text.",
        parent_context="Parent full text.",
        bm25_score=10.5,
        dense_score=0.88,
        bm25_rank=1,
        dense_rank=1,
        rrf_score=0.0327,
        final_score=0.0327,
        metadata={"key": "val"},
    )
    d = chunk.to_dict()
    assert d["chunk_id"] == "test#c1"
    assert d["parent_chunk_id"] == "test#p1"
    assert d["regulator"] == "RBI"
    assert d["status"] == "active"
    assert d["reference_number"] == "REF-001"
    assert d["parent_context"] == "Parent full text."
    assert d["page_start"] == 5
    assert d["page_end"] == 6


def test_hybrid_retriever_rrf_scoring_and_fusion() -> None:
    """Verify RRF formula combination and score calculation."""
    chunks = sample_retrieval_chunks()
    parents = sample_parent_chunks()

    bm25 = BM25Indexer()
    bm25.build_index(chunks, parents)

    dense = DenseIndexer(
        qdrant_path=":memory:",
        collection_name="test_rrf",
        embedder=lambda texts: [deterministic_embed_single(t) for t in texts],
    )
    dense.index_chunks(chunks)

    retriever = HybridRetriever(bm25_indexer=bm25, dense_indexer=dense, parent_chunks=parents, rrf_k=60)
    results = retriever.retrieve(query="customer due diligence", top_k=5)

    assert len(results) > 0
    top = results[0]
    # Verify RRF score computation: score must be positive and combine ranks
    assert top.rrf_score > 0.0
    if top.bm25_rank is not None and top.dense_rank is not None:
        expected_score = (1.0 / (60 + top.bm25_rank)) + (1.0 / (60 + top.dense_rank))
        assert pytest.approx(top.rrf_score, rel=1e-5) == expected_score


def test_hybrid_retriever_lifecycle_withdrawn_filtering() -> None:
    """Verify withdrawn documents are excluded by default and included only when requested."""
    chunks = sample_retrieval_chunks()
    parents = sample_parent_chunks()

    bm25 = BM25Indexer()
    bm25.build_index(chunks, parents)

    dense = DenseIndexer(
        qdrant_path=":memory:",
        collection_name="test_lifecycle",
        embedder=lambda texts: [deterministic_embed_single(t) for t in texts],
    )
    dense.index_chunks(chunks)

    retriever = HybridRetriever(bm25_indexer=bm25, dense_indexer=dense, parent_chunks=parents)

    # 1. Default: exclude withdrawn
    active_results = retriever.retrieve(query="customer identity old rules", include_withdrawn=False)
    for r in active_results:
        assert r.status != "withdrawn"
        assert r.chunk_id != "rbi#c2"

    # 2. Explicit: include withdrawn
    all_results = retriever.retrieve(query="customer identity old rules", include_withdrawn=True)
    withdrawn_cids = [r.chunk_id for r in all_results if r.status == "withdrawn"]
    assert "rbi#c2" in withdrawn_cids


def test_hybrid_retriever_regulator_filtering() -> None:
    """Verify regulator filtering strictly scopes results to the requested regulator."""
    chunks = sample_retrieval_chunks()
    parents = sample_parent_chunks()

    bm25 = BM25Indexer()
    bm25.build_index(chunks, parents)

    dense = DenseIndexer(
        qdrant_path=":memory:",
        collection_name="test_regulator",
        embedder=lambda texts: [deterministic_embed_single(t) for t in texts],
    )
    dense.index_chunks(chunks)

    retriever = HybridRetriever(bm25_indexer=bm25, dense_indexer=dense, parent_chunks=parents)

    # Filter SEBI
    sebi_results = retriever.retrieve(query="audit compliance", regulator="SEBI")
    assert len(sebi_results) > 0
    assert all(r.regulator == "SEBI" for r in sebi_results)

    # Filter RBI
    rbi_results = retriever.retrieve(query="audit compliance", regulator="RBI")
    assert all(r.regulator == "RBI" for r in rbi_results)


def test_hybrid_retriever_parent_context_expansion() -> None:
    """Verify parent context is populated from parent chunks map."""
    chunks = sample_retrieval_chunks()
    parents = sample_parent_chunks()

    bm25 = BM25Indexer()
    bm25.build_index(chunks, parents)

    dense = DenseIndexer(
        qdrant_path=":memory:",
        collection_name="test_parent_ctx",
        embedder=lambda texts: [deterministic_embed_single(t) for t in texts],
    )
    dense.index_chunks(chunks)

    retriever = HybridRetriever(bm25_indexer=bm25, dense_indexer=dense, parent_chunks=parents)
    results = retriever.retrieve(query="customer due diligence", top_k=5)

    rbi_hit = next((r for r in results if r.chunk_id == "rbi#c1"), None)
    assert rbi_hit is not None
    assert rbi_hit.parent_chunk_id == "rbi#p1"
    assert rbi_hit.parent_context is not None
    assert "General provisions regarding Customer Due Diligence" in rbi_hit.parent_context


def test_cross_encoder_reranker_fallback() -> None:
    """Verify reranker gracefully preserves RRF ranks when disabled or offline."""
    candidates = [
        RetrievedChunk(
            chunk_id=f"c{i}",
            parent_chunk_id=None,
            doc_id="doc",
            node_id=f"n{i}",
            regulator="RBI",
            title="Title",
            reference_number=None,
            status="active",
            section_path="Path",
            clause=None,
            level="clause",
            page_start=1,
            page_end=1,
            text=f"Text {i}",
            context_header="",
            full_content=f"Text {i}",
            rrf_score=0.1 / (i + 1),
            final_score=0.1 / (i + 1),
        )
        for i in range(5)
    ]

    # When disabled, should return candidates unchanged
    reranker = CrossEncoderReranker(enabled=False)
    reranked = reranker.rerank(query="test", candidates=candidates, top_n=3)
    assert len(reranked) == 3
    assert reranked[0].chunk_id == "c0"
    assert reranked[1].chunk_id == "c1"
