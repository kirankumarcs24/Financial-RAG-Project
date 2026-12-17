"""Phase 2: RAG-Fusion Multi-Query Retrieval using Reciprocal Rank Fusion (RRF).

Integrates Phase 1 MultiQueryGenerator with the existing HybridRetriever
(BM25 + BGE-M3/Qdrant) to retrieve across multiple query formulations and
combine rankings via Reciprocal Rank Fusion while strictly preserving chunk
deduplication, metadata, parent context, regulator filters, withdrawn-document
safeguards, optional reranking, and safe single-query fallback.
"""

from dataclasses import dataclass, field
import logging
from typing import Any, Dict, List, Optional

from config import settings
from src.retrieval.hybrid_retriever import HybridRetriever, RetrievedChunk
from src.retrieval.query_generator import MultiQueryGenerator
from src.retrieval.reranker import CrossEncoderReranker

logger = logging.getLogger(__name__)


@dataclass
class RAGFusionResult:
    """Structured result from RAG-Fusion retrieval including query metadata."""

    original_question: str
    queries_used: List[str]
    alternative_queries: List[str] = field(default_factory=list)
    used_fallback: bool = False
    partial_failures: List[str] = field(default_factory=list)
    chunks: List[RetrievedChunk] = field(default_factory=list)


class RAGFusionRetriever:
    """Multi-query RAG-Fusion retriever layered cleanly atop HybridRetriever."""

    def __init__(
        self,
        hybrid_retriever: HybridRetriever,
        query_generator: Optional[MultiQueryGenerator] = None,
        rrf_k: Optional[int] = None,
    ) -> None:
        self.hybrid_retriever = hybrid_retriever
        self.query_generator = query_generator
        if rrf_k is not None:
            self.rrf_k = max(1, int(rrf_k))
        else:
            self.rrf_k = max(1, int(getattr(hybrid_retriever, "rrf_k", settings.rrf_k)))

    def _build_chunk_from_raw(
        self,
        raw: Dict[str, Any],
        bm25_score: Optional[float],
        dense_score: Optional[float],
        bm25_rank: Optional[int],
        dense_rank: Optional[int],
        rrf_score: float,
    ) -> RetrievedChunk:
        """Build a RetrievedChunk preserving parent context and full citation metadata."""
        if hasattr(self.hybrid_retriever, "_build_retrieved_chunk"):
            chunk = self.hybrid_retriever._build_retrieved_chunk(
                raw=raw,
                bm25_score=bm25_score,
                dense_score=dense_score,
                bm25_rank=bm25_rank,
                dense_rank=dense_rank,
                rrf_score=rrf_score,
            )
            chunk.final_score = rrf_score
            return chunk

        meta = raw.get("metadata") or {}
        pid = raw.get("parent_chunk_id")
        parent_map = getattr(self.hybrid_retriever, "parent_chunks", {}) or {}
        parent_ctx: Optional[str] = None
        if pid and pid in parent_map:
            p = parent_map[pid]
            parent_ctx = p.get("text") or p.get("full_content")

        return RetrievedChunk(
            chunk_id=raw.get("chunk_id", ""),
            parent_chunk_id=pid,
            doc_id=raw.get("doc_id", ""),
            node_id=raw.get("node_id", ""),
            regulator=meta.get("regulator") or raw.get("regulator", ""),
            title=meta.get("title") or raw.get("title", ""),
            reference_number=meta.get("reference_number") or raw.get("reference_number"),
            status=meta.get("status") or raw.get("status", "active"),
            section_path=raw.get("section_path", ""),
            clause=raw.get("clause"),
            level=raw.get("level", ""),
            page_start=raw.get("page_start", 0),
            page_end=raw.get("page_end", 0),
            text=raw.get("text", ""),
            context_header=raw.get("context_header", ""),
            full_content=raw.get("full_content", ""),
            parent_context=parent_ctx,
            bm25_score=bm25_score,
            dense_score=dense_score,
            bm25_rank=bm25_rank,
            dense_rank=dense_rank,
            rrf_score=rrf_score,
            final_score=rrf_score,
            metadata=meta,
        )

    def retrieve_with_fusion(
        self,
        query: str,
        top_k: Optional[int] = None,
        regulator: Optional[str] = None,
        include_withdrawn: bool = False,
        rerank: bool = False,
        reranker: Optional[CrossEncoderReranker] = None,
        use_multi_query: bool = True,
        doc_type: Optional[str] = None,
        status_filter: Optional[str] = None,
        expand_query: bool = False,
    ) -> RAGFusionResult:
        """Execute multi-query RAG-Fusion retrieval with RRF ranking and safe fallback."""
        from src.regulatory.query_enhancer import expand_regulatory_query, filter_and_rank_by_lifecycle

        k_retrieve = top_k if top_k is not None else settings.top_k
        fetch_limit = max(k_retrieve * 3, 60) if (doc_type or status_filter) else max(k_retrieve * 2, 50)
        norm_regulator = regulator.strip().upper() if isinstance(regulator, str) and regulator.strip() else None
        effective_withdrawn = include_withdrawn or bool(status_filter)

        # 1. Generate query variants while preserving original question first
        queries_used: List[str] = [query]
        alternative_queries: List[str] = []
        used_fallback = not use_multi_query or self.query_generator is None

        if use_multi_query and self.query_generator is not None:
            try:
                mq_res = self.query_generator.generate_queries(
                    question=query,
                    regulator=norm_regulator,
                    include_withdrawn=include_withdrawn,
                )
                used_fallback = mq_res.used_fallback
                alternative_queries = [
                    alt for alt in mq_res.alternative_queries if alt and alt != query
                ]
                queries_used = [query] + alternative_queries
            except Exception as exc:
                logger.warning("Multi-query generator raised unexpectedly (%s); falling back to original query.", exc)
                used_fallback = True
                queries_used = [query]
                alternative_queries = []

        # 2. Retrieve across each query and fuse rankings via RRF (k default = 60)
        candidates: Dict[str, Dict[str, Any]] = {}
        partial_failures: List[str] = []
        successful_retrievals = 0
        last_exc: Optional[Exception] = None

        has_split_indexers = (
            hasattr(self.hybrid_retriever, "bm25_indexer")
            and hasattr(self.hybrid_retriever, "dense_indexer")
        )

        for q in queries_used:
            q_for_search = expand_regulatory_query(q) if expand_query else q
            if has_split_indexers:
                bm25_ok = False
                dense_ok = False

                try:
                    bm25_hits = self.hybrid_retriever.bm25_indexer.search(
                        query=q_for_search,
                        top_k=fetch_limit,
                        regulator=norm_regulator,
                        include_withdrawn=effective_withdrawn,
                    )
                    bm25_ok = True
                    successful_retrievals += 1
                    for rank_idx, (chunk_dict, score) in enumerate(bm25_hits, start=1):
                        cid = chunk_dict.get("chunk_id", "")
                        if not cid:
                            continue
                        entry = candidates.get(cid)
                        if entry is None:
                            entry = {
                                "kind": "raw",
                                "raw": chunk_dict,
                                "bm25_score": float(score),
                                "dense_score": None,
                                "bm25_rank": rank_idx,
                                "dense_rank": None,
                                "rrf_score": 0.0,
                            }
                            candidates[cid] = entry
                        else:
                            if entry["bm25_score"] is None or float(score) > entry["bm25_score"]:
                                entry["bm25_score"] = float(score)
                            if entry["bm25_rank"] is None or rank_idx < entry["bm25_rank"]:
                                entry["bm25_rank"] = rank_idx
                        entry["rrf_score"] += 1.0 / (self.rrf_k + rank_idx)
                except Exception as exc:
                    last_exc = exc
                    msg = f"BM25 search failed for query '{q}': {exc}"
                    partial_failures.append(msg)
                    logger.warning(msg)

                try:
                    dense_hits = self.hybrid_retriever.dense_indexer.search(
                        query=q_for_search,
                        top_k=fetch_limit,
                        regulator=norm_regulator,
                        include_withdrawn=effective_withdrawn,
                    )
                    dense_ok = True
                    successful_retrievals += 1
                    for rank_idx, (payload, score) in enumerate(dense_hits, start=1):
                        cid = payload.get("chunk_id", "")
                        if not cid:
                            continue
                        entry = candidates.get(cid)
                        if entry is None:
                            entry = {
                                "kind": "raw",
                                "raw": payload,
                                "bm25_score": None,
                                "dense_score": float(score),
                                "bm25_rank": None,
                                "dense_rank": rank_idx,
                                "rrf_score": 0.0,
                            }
                            candidates[cid] = entry
                        else:
                            if entry["dense_score"] is None or float(score) > entry["dense_score"]:
                                entry["dense_score"] = float(score)
                            if entry["dense_rank"] is None or rank_idx < entry["dense_rank"]:
                                entry["dense_rank"] = rank_idx
                        entry["rrf_score"] += 1.0 / (self.rrf_k + rank_idx)
                except Exception as exc:
                    last_exc = exc
                    msg = f"Dense search failed for query '{q}': {exc}"
                    partial_failures.append(msg)
                    logger.warning(msg)

                if not bm25_ok and not dense_ok:
                    logger.warning("Both BM25 and Dense failed for query variant '%s'.", q)
            else:
                # Fallback path for custom/mock retrievers exposing only .retrieve(...)
                try:
                    sub_chunks = self.hybrid_retriever.retrieve(
                        query=q,
                        top_k=fetch_limit,
                        regulator=norm_regulator,
                        include_withdrawn=include_withdrawn,
                        rerank=False,
                    )
                    successful_retrievals += 1
                    for rank_idx, chunk_obj in enumerate(sub_chunks, start=1):
                        cid = chunk_obj.chunk_id
                        if not cid:
                            continue
                        entry = candidates.get(cid)
                        if entry is None:
                            entry = {
                                "kind": "obj",
                                "obj": chunk_obj,
                                "bm25_score": chunk_obj.bm25_score,
                                "dense_score": chunk_obj.dense_score,
                                "bm25_rank": chunk_obj.bm25_rank,
                                "dense_rank": chunk_obj.dense_rank,
                                "rrf_score": 0.0,
                            }
                            candidates[cid] = entry
                        else:
                            if chunk_obj.bm25_score is not None and (
                                entry["bm25_score"] is None or chunk_obj.bm25_score > entry["bm25_score"]
                            ):
                                entry["bm25_score"] = chunk_obj.bm25_score
                            if chunk_obj.dense_score is not None and (
                                entry["dense_score"] is None or chunk_obj.dense_score > entry["dense_score"]
                            ):
                                entry["dense_score"] = chunk_obj.dense_score
                            if chunk_obj.bm25_rank is not None and (
                                entry["bm25_rank"] is None or chunk_obj.bm25_rank < entry["bm25_rank"]
                            ):
                                entry["bm25_rank"] = chunk_obj.bm25_rank
                            if chunk_obj.dense_rank is not None and (
                                entry["dense_rank"] is None or chunk_obj.dense_rank < entry["dense_rank"]
                            ):
                                entry["dense_rank"] = chunk_obj.dense_rank
                        entry["rrf_score"] += 1.0 / (self.rrf_k + rank_idx)
                except Exception as exc:
                    last_exc = exc
                    msg = f"Retrieval failed for query '{q}': {exc}"
                    partial_failures.append(msg)
                    logger.warning(msg)

        if successful_retrievals == 0 and last_exc is not None:
            raise last_exc

        if not candidates:
            return RAGFusionResult(
                original_question=query,
                queries_used=queries_used,
                alternative_queries=alternative_queries,
                used_fallback=used_fallback,
                partial_failures=partial_failures,
                chunks=[],
            )

        # 3. Sort deduplicated candidates by cumulative RRF score descending
        sorted_entries = sorted(
            candidates.values(),
            key=lambda e: e["rrf_score"],
            reverse=True,
        )

        # 4. Construct RetrievedChunk objects and enforce lifecycle & regulator guards
        fused_chunks: List[RetrievedChunk] = []
        for entry in sorted_entries:
            if entry["kind"] == "raw":
                chunk = self._build_chunk_from_raw(
                    raw=entry["raw"],
                    bm25_score=entry["bm25_score"],
                    dense_score=entry["dense_score"],
                    bm25_rank=entry["bm25_rank"],
                    dense_rank=entry["dense_rank"],
                    rrf_score=entry["rrf_score"],
                )
            else:
                base_obj: RetrievedChunk = entry["obj"]
                chunk = RetrievedChunk(
                    chunk_id=base_obj.chunk_id,
                    parent_chunk_id=base_obj.parent_chunk_id,
                    doc_id=base_obj.doc_id,
                    node_id=base_obj.node_id,
                    regulator=base_obj.regulator,
                    title=base_obj.title,
                    reference_number=base_obj.reference_number,
                    status=base_obj.status,
                    section_path=base_obj.section_path,
                    clause=base_obj.clause,
                    level=base_obj.level,
                    page_start=base_obj.page_start,
                    page_end=base_obj.page_end,
                    text=base_obj.text,
                    context_header=base_obj.context_header,
                    full_content=base_obj.full_content,
                    parent_context=base_obj.parent_context,
                    bm25_score=entry["bm25_score"],
                    dense_score=entry["dense_score"],
                    bm25_rank=entry["bm25_rank"],
                    dense_rank=entry["dense_rank"],
                    rrf_score=entry["rrf_score"],
                    final_score=entry["rrf_score"],
                    metadata=base_obj.metadata,
                )

            if not effective_withdrawn and chunk.status.lower() in {"withdrawn", "superseded"}:
                continue
            if norm_regulator and chunk.regulator.upper() != norm_regulator:
                continue

            fused_chunks.append(chunk)

        fused_chunks = filter_and_rank_by_lifecycle(
            fused_chunks,
            doc_type=doc_type,
            include_withdrawn=include_withdrawn,
            status_filter=status_filter,
            prefer_active_first=not bool(status_filter),
        )

        # 5. Optional cross-encoder reranking or top-K slicing
        if rerank:
            active_reranker = reranker or CrossEncoderReranker(enabled=True)
            final_chunks = active_reranker.rerank(query=query, candidates=fused_chunks, top_n=k_retrieve)
        else:
            final_chunks = fused_chunks[:k_retrieve]

        return RAGFusionResult(
            original_question=query,
            queries_used=queries_used,
            alternative_queries=alternative_queries,
            used_fallback=used_fallback,
            partial_failures=partial_failures,
            chunks=final_chunks,
        )

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        regulator: Optional[str] = None,
        include_withdrawn: bool = False,
        rerank: bool = False,
        reranker: Optional[CrossEncoderReranker] = None,
        use_multi_query: bool = True,
    ) -> List[RetrievedChunk]:
        """Drop-in compatible retrieve() returning fused top-K RetrievedChunk objects."""
        return self.retrieve_with_fusion(
            query=query,
            top_k=top_k,
            regulator=regulator,
            include_withdrawn=include_withdrawn,
            rerank=rerank,
            reranker=reranker,
            use_multi_query=use_multi_query,
        ).chunks
