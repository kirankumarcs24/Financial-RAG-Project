"""Unit and integration tests for indexing module (BM25 and Qdrant).

Strict Invariant: Tests must never perform network requests or download HuggingFace models.
"""

import math
from pathlib import Path
from typing import Any, Dict, List

import pytest
from qdrant_client import QdrantClient

from config import settings
from src.indexing.bm25_indexer import BM25Indexer, tokenize_for_bm25
from src.indexing.dense_indexer import DenseIndexer, deterministic_embed_single
from src.indexing.indexer import RegulatoryIndexer


def sample_chunks() -> List[Dict[str, Any]]:
    """Fixture providing representative parent and child chunks for testing."""
    return [
        {
            "chunk_id": "test_doc#p1",
            "parent_chunk_id": None,
            "doc_id": "test_doc",
            "node_id": "test_doc#n1",
            "level": "chapter",
            "clause": "1",
            "section_path": "Chapter I > Preliminary",
            "page_start": 1,
            "page_end": 2,
            "text": "Parent chapter preliminary instructions and definitions.",
            "context_header": "Header for Chapter I",
            "full_content": "Header for Chapter I\n\nParent chapter preliminary instructions and definitions.",
            "token_count": 12,
            "text_token_count": 8,
            "is_parent": True,
            "child_chunk_ids": ["test_doc#c1", "test_doc#c2"],
            "metadata": {
                "doc_id": "test_doc",
                "regulator": "RBI",
                "status": "active",
                "title": "RBI KYC Directions",
                "reference_number": "RBI/2025/01",
            },
        },
        {
            "chunk_id": "test_doc#c1",
            "parent_chunk_id": "test_doc#p1",
            "doc_id": "test_doc",
            "node_id": "test_doc#n2",
            "level": "clause",
            "clause": "1.1",
            "section_path": "Chapter I > Preliminary > 1.1",
            "page_start": 1,
            "page_end": 1,
            "text": "Customer Due Diligence procedure must be performed for all individual bank accounts.",
            "context_header": "Header for Clause 1.1",
            "full_content": "Header for Clause 1.1\n\nCustomer Due Diligence procedure must be performed for all individual bank accounts.",
            "token_count": 18,
            "text_token_count": 14,
            "is_parent": False,
            "child_chunk_ids": [],
            "metadata": {
                "doc_id": "test_doc",
                "regulator": "RBI",
                "status": "active",
                "title": "RBI KYC Directions",
                "reference_number": "RBI/2025/01",
            },
        },
        {
            "chunk_id": "test_doc#c2",
            "parent_chunk_id": "test_doc#p1",
            "doc_id": "test_doc",
            "node_id": "test_doc#n3",
            "level": "clause",
            "clause": "1.2",
            "section_path": "Chapter I > Preliminary > 1.2",
            "page_start": 2,
            "page_end": 2,
            "text": "Old withdrawn rule regarding simplified customer verification.",
            "context_header": "Header for Clause 1.2",
            "full_content": "Header for Clause 1.2\n\nOld withdrawn rule regarding simplified customer verification.",
            "token_count": 15,
            "text_token_count": 10,
            "is_parent": False,
            "child_chunk_ids": [],
            "metadata": {
                "doc_id": "test_doc",
                "regulator": "RBI",
                "status": "withdrawn",
                "title": "RBI KYC Directions 2016",
                "reference_number": "RBI/2016/01",
            },
        },
        {
            "chunk_id": "sebi_doc#c1",
            "parent_chunk_id": None,
            "doc_id": "sebi_doc",
            "node_id": "sebi_doc#n1",
            "level": "regulation",
            "clause": "24A",
            "section_path": "Chapter IV > Secretarial Audit",
            "page_start": 10,
            "page_end": 10,
            "text": "Every listed entity shall undertake a secretarial audit by a practicing company secretary.",
            "context_header": "Header for Secretarial Audit",
            "full_content": "Header for Secretarial Audit\n\nEvery listed entity shall undertake a secretarial audit by a practicing company secretary.",
            "token_count": 18,
            "text_token_count": 14,
            "is_parent": False,
            "child_chunk_ids": [],
            "metadata": {
                "doc_id": "sebi_doc",
                "regulator": "SEBI",
                "status": "active",
                "title": "SEBI LODR Regulations",
                "reference_number": "SEBI/2024/02",
            },
        },
    ]


def test_tokenize_for_bm25() -> None:
    """Verify BM25 tokenizer produces lowercase tokens and ignores punctuation."""
    tokens = tokenize_for_bm25("Section 24A: Secretarial Audit (LODR) - 2024!")
    assert "section" in tokens
    assert "24a" in tokens
    assert "secretarial" in tokens
    assert "audit" in tokens
    assert "2024" in tokens
    assert tokenize_for_bm25("") == []


def test_bm25_indexer_build_search_and_persistence(tmp_path: Path) -> None:
    """Verify BM25 index building, persistence, loading, and filtered retrieval."""
    chunks = sample_chunks()
    children = [c for c in chunks if not c["is_parent"]]
    parents = {c["chunk_id"]: c for c in chunks if c["is_parent"]}

    indexer = BM25Indexer()
    indexer.build_index(children, parents)

    # 1. Search for Customer Due Diligence
    hits = indexer.search("Customer Due Diligence", top_k=5)
    assert len(hits) > 0
    top_chunk, score = hits[0]
    assert top_chunk["chunk_id"] == "test_doc#c1"
    assert score > 0.0

    # 2. Lifecycle filter: withdrawn clause excluded by default
    assert all(c["metadata"]["status"] != "withdrawn" for c, _ in hits)

    # 3. Lifecycle filter: withdrawn clause included when requested
    withdrawn_hits = indexer.search("simplified verification", top_k=5, include_withdrawn=True)
    withdrawn_ids = [c["chunk_id"] for c, _ in withdrawn_hits]
    assert "test_doc#c2" in withdrawn_ids

    # 4. Regulator filter
    sebi_hits = indexer.search("secretarial audit", top_k=5, regulator="SEBI")
    assert len(sebi_hits) == 1
    assert sebi_hits[0][0]["chunk_id"] == "sebi_doc#c1"

    rbi_hits = indexer.search("secretarial audit", top_k=5, regulator="RBI")
    assert len(rbi_hits) == 0

    # 5. Serialization and deserialization
    indexer.save(tmp_path)
    loaded = BM25Indexer().load(tmp_path)
    loaded_hits = loaded.search("Customer Due Diligence", top_k=5)
    assert len(loaded_hits) == len(hits)
    assert loaded_hits[0][0]["chunk_id"] == hits[0][0]["chunk_id"]


def test_deterministic_embedding() -> None:
    """Verify offline fallback produces normalized, deterministic 1024-dim vectors."""
    v1 = deterministic_embed_single("Customer Due Diligence RBI", dim=1024)
    v2 = deterministic_embed_single("Customer Due Diligence RBI", dim=1024)
    v3 = deterministic_embed_single("Completely different topic SEBI LODR", dim=1024)

    assert len(v1) == 1024
    assert v1 == v2  # Perfectly deterministic

    # L2 norm check
    norm = math.sqrt(sum(x * x for x in v1))
    assert math.isclose(norm, 1.0, rel_tol=1e-5)

    # Similarity check
    dot_same = sum(a * b for a, b in zip(v1, v2))
    dot_diff = sum(a * b for a, b in zip(v1, v3))
    assert math.isclose(dot_same, 1.0, rel_tol=1e-5)
    assert dot_same > dot_diff


def test_dense_indexer_in_memory() -> None:
    """Verify DenseIndexer with in-memory Qdrant and offline deterministic embeddings."""
    chunks = sample_chunks()
    indexer = DenseIndexer(
        qdrant_path=":memory:",
        collection_name="test_regulations",
        embedder=lambda texts: [deterministic_embed_single(t) for t in texts],
    )

    # Invariant: index child chunks only
    upserted = indexer.index_chunks(chunks, recreate=True)
    assert upserted == 3  # exactly 3 child chunks out of 4 total chunks
    assert indexer.count() == 3

    # Idempotence: indexing again with recreate=False does not create duplicate points
    upserted_again = indexer.index_chunks(chunks, recreate=False)
    assert upserted_again == 3
    assert indexer.count() == 3

    # Search: active by default
    active_results = indexer.search("Customer Due Diligence", top_k=5, include_withdrawn=False)
    assert len(active_results) > 0
    retrieved_cids = [payload["chunk_id"] for payload, _ in active_results]
    assert "test_doc#c1" in retrieved_cids
    assert "test_doc#c2" not in retrieved_cids  # withdrawn excluded

    # Search: withdrawn included
    all_results = indexer.search("simplified verification", top_k=5, include_withdrawn=True)
    all_cids = [payload["chunk_id"] for payload, _ in all_results]
    assert "test_doc#c2" in all_cids

    # Search: regulator filter
    sebi_results = indexer.search("secretarial audit", regulator="SEBI", top_k=5)
    assert len(sebi_results) == 1
    assert sebi_results[0][0]["chunk_id"] == "sebi_doc#c1"

    rbi_results = indexer.search("secretarial audit", regulator="RBI", top_k=5)
    assert len(rbi_results) == 0


def test_regulatory_indexer_loading() -> None:
    """Verify RegulatoryIndexer correctly loads and partitions processed chunk files."""
    indexer = RegulatoryIndexer()
    children, parents = indexer.load_chunks()

    # Exact expected counts across all 4 regulatory documents
    assert len(children) == 2684
    assert len(parents) == 900
    assert all(not c.get("is_parent") for c in children)
    assert all(p.get("is_parent") for p in parents.values())

    # Verify withdrawn status is preserved for RBI 2016
    rbi_2016_children = [c for c in children if c.get("doc_id") == "rbi_kyc_md_2016_withdrawn"]
    assert len(rbi_2016_children) == 625
    assert all(c.get("metadata", {}).get("status") == "withdrawn" for c in rbi_2016_children)


def test_dense_indexer_resumable_skip_existing() -> None:
    """Verify resume mode skips existing genuine points and indexes only missing ones."""
    chunks = sample_chunks()
    child_chunks = [c for c in chunks if not c["is_parent"]]
    assert len(child_chunks) == 3

    embedded_calls = []

    def mock_embedder(texts: List[str]) -> List[List[float]]:
        embedded_calls.extend(texts)
        return [deterministic_embed_single(t) for t in texts]

    indexer = DenseIndexer(
        qdrant_path=":memory:",
        collection_name="test_resume",
        embedder=mock_embedder,
        allow_fallback=False,
    )

    # 1. Index first 2 child chunks
    initial_chunks = child_chunks[:2]
    indexer.index_chunks(initial_chunks, recreate=True, resume=False)
    assert indexer.count() == 2
    assert len(embedded_calls) == 2

    # 2. Resume indexing all child chunks (should only embed the 1 missing chunk)
    embedded_calls.clear()
    final_count = indexer.index_chunks(child_chunks, recreate=False, resume=True)
    assert final_count == 3
    assert len(embedded_calls) == 1  # only the 3rd chunk was passed to embedder

    # 3. Resume again when all chunks exist (should embed 0 chunks)
    embedded_calls.clear()
    rerun_count = indexer.index_chunks(child_chunks, recreate=False, resume=True)
    assert rerun_count == 3
    assert len(embedded_calls) == 0


def test_dense_indexer_missing_point_detection() -> None:
    """Verify genuine point detection correctly distinguishes indexed vs missing chunk IDs."""
    chunks = sample_chunks()
    child_chunks = [c for c in chunks if not c["is_parent"]]

    indexer = DenseIndexer(
        qdrant_path=":memory:",
        collection_name="test_missing_detect",
        embedder=lambda texts: [deterministic_embed_single(t) for t in texts],
    )

    indexer.index_chunks([child_chunks[0]], recreate=True, resume=False)
    genuine_ids = indexer.get_genuine_indexed_chunk_ids()

    assert child_chunks[0]["chunk_id"] in genuine_ids
    assert child_chunks[1]["chunk_id"] not in genuine_ids
    assert child_chunks[2]["chunk_id"] not in genuine_ids


def test_dense_indexer_duplicate_id_idempotence() -> None:
    """Verify deterministic UUID assignment prevents duplicate points on repeated upsert."""
    chunks = sample_chunks()
    child_chunks = [c for c in chunks if not c["is_parent"]]

    indexer = DenseIndexer(
        qdrant_path=":memory:",
        collection_name="test_idempotence",
        embedder=lambda texts: [deterministic_embed_single(t) for t in texts],
    )

    # Index same chunks three times
    indexer.index_chunks(child_chunks, recreate=True, resume=False)
    indexer.index_chunks(child_chunks, recreate=False, resume=False)
    indexer.index_chunks(child_chunks, recreate=False, resume=False)

    assert indexer.count() == len(child_chunks)  # Exactly 3 points, 0 duplicates


def test_dense_indexer_fallback_rejected_when_strict() -> None:
    """Verify RuntimeError is raised when model fails to load and allow_fallback=False."""
    indexer = DenseIndexer(
        qdrant_path=":memory:",
        collection_name="test_strict",
        model_name="nonexistent/fake-model-xyz",
        allow_fallback=False,
    )

    with pytest.raises(RuntimeError, match="Fallback embeddings are disabled"):
        indexer.embed_texts(["Test clause text"])
