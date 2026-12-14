"""Offline unit and integration tests for Phase 2 RAG-Fusion Multi-Query Retrieval.

Uses in-memory Qdrant, local BM25, and mocked Gemini clients — zero network calls.
"""

import json
from typing import Any, Dict, List, Optional

import pytest

from src.api.models import AskRequest, RetrieveRequest
from src.api.router import handle_ask, handle_retrieve
from src.generation.generator import RegulatoryGenerator
from src.generation.models import Citation, CitationValidationResult, RegulatoryAnswer
from src.indexing.bm25_indexer import BM25Indexer
from src.indexing.dense_indexer import DenseIndexer, deterministic_embed_single
from src.retrieval.hybrid_retriever import HybridRetriever, RetrievedChunk
from src.retrieval.query_generator import MultiQueryGenerator
from src.retrieval.rag_fusion_retriever import RAGFusionRetriever
from src.retrieval.reranker import CrossEncoderReranker
from tests.test_retrieval import sample_parent_chunks, sample_retrieval_chunks


class _DummyResp:
    def __init__(self, text: str) -> None:
        self.text = text


class _MockModels:
    def __init__(self, outcome: Any) -> None:
        self._outcome = outcome
        self.calls: int = 0

    def generate_content(self, model: str, contents: str, config: Any = None) -> _DummyResp:
        self.calls += 1
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return _DummyResp(str(self._outcome))


class _MockClient:
    def __init__(self, outcome: Any) -> None:
        self.models = _MockModels(outcome)


def _build_in_memory_hybrid(rrf_k: int = 60) -> HybridRetriever:
    chunks = sample_retrieval_chunks()
    parents = sample_parent_chunks()

    bm25 = BM25Indexer()
    bm25.build_index(chunks, parents)

    dense = DenseIndexer(
        qdrant_path=":memory:",
        collection_name=f"test_fusion_{id(bm25)}",
        embedder=lambda texts: [deterministic_embed_single(t) for t in texts],
    )
    dense.index_chunks(chunks)

    return HybridRetriever(bm25_indexer=bm25, dense_indexer=dense, parent_chunks=parents, rrf_k=rrf_k)


def _make_mock_query_gen(queries: List[str]) -> MultiQueryGenerator:
    client = _MockClient(json.dumps(queries))
    reg_gen = RegulatoryGenerator(api_key="dummy-key", client=client)
    return MultiQueryGenerator(generator=reg_gen)


def test_rag_fusion_multi_query_retrieval_dedup_and_rrf_ranking() -> None:
    """Fuses BM25+Dense rankings across original + generated queries, deduplicates by chunk_id, and preserves original first."""
    hybrid = _build_in_memory_hybrid(rrf_k=60)
    mq_gen = _make_mock_query_gen([
        "What customer due diligence procedures apply before opening account?",
        "When must banks carry out customer due diligence?",
        "What CDD procedure is required for bank accounts?",
    ])
    fusion = RAGFusionRetriever(hybrid_retriever=hybrid, query_generator=mq_gen, rrf_k=60)

    original = "What are the KYC requirements for bank customers?"
    res = fusion.retrieve_with_fusion(query=original, top_k=5)

    assert res.used_fallback is False
    assert res.queries_used[0] == original
    assert len(res.queries_used) == 4
    assert len(res.chunks) > 0

    # Chunk IDs must be strictly deduplicated
    cids = [c.chunk_id for c in res.chunks]
    assert len(cids) == len(set(cids))

    # Active RBI CDD chunk rbi#c1 should rank top and carry cumulative multi-query RRF score
    top = res.chunks[0]
    assert top.chunk_id == "rbi#c1"
    assert top.rrf_score > (1.0 / 61.0)
    assert top.final_score == top.rrf_score
    assert top.doc_id == "rbi_kyc_2025"
    assert top.reference_number == "RBI/2025/169"
    assert top.page_start == 24
    assert top.page_end == 25


def test_rag_fusion_exact_rrf_math_with_configurable_k() -> None:
    """Verifies exact cumulative RRF formula across multiple query rank lists using custom rrf_k."""

    class TwoQueryMockHybrid:
        def __init__(self) -> None:
            self.rrf_k = 60
            self.parent_chunks = {}

        def retrieve(self, query: str, top_k: int = 5, **kwargs: Any) -> List[RetrievedChunk]:
            def mk(cid: str) -> RetrievedChunk:
                return RetrievedChunk(
                    chunk_id=cid,
                    parent_chunk_id=None,
                    doc_id="doc",
                    node_id=cid,
                    regulator="RBI",
                    title="Doc",
                    reference_number=None,
                    status="active",
                    section_path="Sec",
                    clause=None,
                    level="clause",
                    page_start=1,
                    page_end=1,
                    text="Text",
                    context_header="",
                    full_content="Text",
                )

            if "Original" in query:
                return [mk("cA"), mk("cB")]  # cA rank 1, cB rank 2
            return [mk("cB"), mk("cC")]      # cB rank 1, cC rank 2

    mq_gen = _make_mock_query_gen([
        "Alternative query about customer KYC requirements",
    ])
    fusion = RAGFusionRetriever(hybrid_retriever=TwoQueryMockHybrid(), query_generator=mq_gen, rrf_k=10)
    res = fusion.retrieve_with_fusion(query="Original KYC requirements?", top_k=5)

    by_id = {c.chunk_id: c for c in res.chunks}
    # cB appears at rank 2 (1/(10+2)) and rank 1 (1/(10+1)) -> beats cA (only rank 1)
    assert res.chunks[0].chunk_id == "cB"
    assert by_id["cB"].rrf_score == pytest.approx((1.0 / 12.0) + (1.0 / 11.0))
    assert by_id["cA"].rrf_score == pytest.approx(1.0 / 11.0)
    assert by_id["cC"].rrf_score == pytest.approx(1.0 / 12.0)


def test_rag_fusion_regulator_and_withdrawn_filters() -> None:
    """Regulator filter and withdrawn exclusion apply consistently; include_withdrawn=True restores historical hits."""
    hybrid = _build_in_memory_hybrid()
    mq_gen = _make_mock_query_gen([
        "What customer identity old rules apply?",
        "What secretarial audit compliance rules apply?",
    ])
    fusion = RAGFusionRetriever(hybrid_retriever=hybrid, query_generator=mq_gen)

    # 1. Default excludes withdrawn RBI 2016 chunk rbi#c2
    active_only = fusion.retrieve(query="customer identity old rules", top_k=5)
    assert all(c.status != "withdrawn" for c in active_only)
    assert all(c.chunk_id != "rbi#c2" for c in active_only)

    # 2. Explicit include_withdrawn=True surfaces rbi#c2
    with_hist = fusion.retrieve(query="customer identity old rules", top_k=5, include_withdrawn=True)
    assert any(c.chunk_id == "rbi#c2" and c.status == "withdrawn" for c in with_hist)

    # 3. Regulator filter strictly scopes all hits to SEBI
    sebi_hits = fusion.retrieve(query="secretarial audit compliance", top_k=5, regulator="SEBI")
    assert len(sebi_hits) > 0
    assert all(c.regulator == "SEBI" for c in sebi_hits)


def test_rag_fusion_fallback_when_gemini_unavailable() -> None:
    """Falls back cleanly to single original query when Gemini 503/429/missing key occurs."""
    hybrid = _build_in_memory_hybrid()
    failing_client = _MockClient(RuntimeError("503 UNAVAILABLE: model overloaded"))
    reg_gen = RegulatoryGenerator(api_key="dummy-key", client=failing_client)
    mq_gen = MultiQueryGenerator(generator=reg_gen)

    fusion = RAGFusionRetriever(hybrid_retriever=hybrid, query_generator=mq_gen)
    original = "customer due diligence before opening account"
    res = fusion.retrieve_with_fusion(query=original, top_k=5)

    assert res.used_fallback is True
    assert res.queries_used == [original]
    assert len(res.chunks) > 0
    assert res.chunks[0].chunk_id == "rbi#c1"


def test_rag_fusion_handles_partial_retrieval_failure_gracefully() -> None:
    """If one query variant's retrieval fails, results from healthy queries are preserved."""

    class FlakyHybrid:
        def __init__(self) -> None:
            self.rrf_k = 60
            self.parent_chunks = {}

        def retrieve(self, query: str, top_k: int = 5, **kwargs: Any) -> List[RetrievedChunk]:
            if "broken" in query.lower():
                raise TimeoutError("Simulated transient search failure on variant")
            return [
                RetrievedChunk(
                    chunk_id="rbi#c1",
                    parent_chunk_id="rbi#p1",
                    doc_id="rbi_kyc_2025",
                    node_id="n1",
                    regulator="RBI",
                    title="RBI KYC 2025",
                    reference_number="RBI/2025/169",
                    status="active",
                    section_path="Chapter V",
                    clause="22",
                    level="clause",
                    page_start=24,
                    page_end=24,
                    text="Customer due diligence obligation.",
                    context_header="[Header]",
                    full_content="Customer due diligence obligation.",
                )
            ]

    mq_gen = _make_mock_query_gen([
        "broken variant query about KYC",
        "healthy variant query about KYC",
    ])
    fusion = RAGFusionRetriever(hybrid_retriever=FlakyHybrid(), query_generator=mq_gen)
    res = fusion.retrieve_with_fusion(query="KYC requirements?", top_k=5)

    assert len(res.partial_failures) == 1
    assert len(res.chunks) == 1
    assert res.chunks[0].chunk_id == "rbi#c1"


def test_rag_fusion_parent_context_and_optional_reranker() -> None:
    """Preserves parent_context expansion and integrates with CrossEncoderReranker."""
    hybrid = _build_in_memory_hybrid()
    mq_gen = _make_mock_query_gen([
        "What customer due diligence procedures must banks follow?",
        "What are the rules for bank account CDD?",
    ])
    fusion = RAGFusionRetriever(hybrid_retriever=hybrid, query_generator=mq_gen)

    class _ReverseReranker(CrossEncoderReranker):
        def __init__(self) -> None:
            super().__init__(enabled=True)
            self.called_with_query: Optional[str] = None

        def rerank(self, query: str, candidates: List[Any], top_n: int = 5) -> List[Any]:
            self.called_with_query = query
            reversed_list = list(reversed(candidates))
            return reversed_list[:top_n]

    reranker = _ReverseReranker()
    res = fusion.retrieve_with_fusion(
        query="customer due diligence",
        top_k=2,
        rerank=True,
        reranker=reranker,
    )

    assert reranker.called_with_query == "customer due diligence"
    assert len(res.chunks) <= 2
    rbi_hit = next((c for c in res.chunks if c.chunk_id == "rbi#c1"), None)
    if rbi_hit is not None:
        assert rbi_hit.parent_context is not None
        assert "General provisions regarding Customer Due Diligence" in rbi_hit.parent_context


def test_api_endpoints_use_rag_fusion_and_preserve_single_query_fallback() -> None:
    """/retrieve and /ask return generated_queries when multi-query is active and preserve baseline when disabled."""
    hybrid = _build_in_memory_hybrid()
    mq_gen = _make_mock_query_gen([
        "What customer due diligence procedures must banks follow?",
        "What CDD steps apply before opening bank accounts?",
    ])

    # 1. /retrieve with multi-query enabled
    ret_req = RetrieveRequest(question="What is CDD for bank accounts?", regulator="RBI", top_k=3)
    ret_res = handle_retrieve(ret_req, hybrid, query_generator=mq_gen)
    assert ret_res.generated_queries[0] == "What is CDD for bank accounts?"
    assert len(ret_res.generated_queries) == 3
    assert ret_res.multi_query_fallback is False
    assert ret_res.total_retrieved == len(ret_res.chunks)
    assert ret_res.chunks[0].chunk_id == "rbi#c1"

    # 2. /retrieve with use_multi_query=False stays single-query
    single_req = RetrieveRequest(
        question="What is CDD for bank accounts?",
        regulator="RBI",
        top_k=3,
        use_multi_query=False,
    )
    single_res = handle_retrieve(single_req, hybrid, query_generator=mq_gen)
    assert single_res.generated_queries == ["What is CDD for bank accounts?"]
    assert single_res.multi_query_fallback is True

    # 3. /ask preserves citations and validation alongside generated_queries
    class _StubAnswerGenerator:
        def generate_answer(self, question: str, retrieved_chunks: List[RetrievedChunk]) -> RegulatoryAnswer:
            cid = retrieved_chunks[0].chunk_id
            return RegulatoryAnswer(
                question=question,
                answer=f"Banks must perform CDD [Citation: {cid}].",
                citations=[
                    Citation(
                        chunk_id=cid,
                        doc_id=retrieved_chunks[0].doc_id,
                        regulator=retrieved_chunks[0].regulator,
                        title=retrieved_chunks[0].title,
                        section_path=retrieved_chunks[0].section_path,
                        page_start=retrieved_chunks[0].page_start,
                        page_end=retrieved_chunks[0].page_end,
                        status=retrieved_chunks[0].status,
                        inline_tag=f"[Citation: {cid}]",
                        is_valid=True,
                    )
                ],
                abstained=False,
                is_fully_verified=True,
                citation_validation=CitationValidationResult(
                    total_citations=1,
                    valid_citations=1,
                    invalid_citations=0,
                    all_valid=True,
                    is_fully_verified=True,
                ),
                retrieved_chunk_ids=[c.chunk_id for c in retrieved_chunks],
                model_name="gemini-3.5-flash",
            )

    ask_req = AskRequest(question="What is CDD for bank accounts?", regulator="RBI", top_k=3)
    ask_res = handle_ask(ask_req, hybrid, _StubAnswerGenerator(), query_generator=mq_gen)  # type: ignore[arg-type]
    assert ask_res.is_fully_verified is True
    assert len(ask_res.generated_queries) == 3
    assert ask_res.citations[0].chunk_id == "rbi#c1"
