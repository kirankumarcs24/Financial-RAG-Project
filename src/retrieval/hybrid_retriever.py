"""Structure-aware hybrid retrieval combining BM25 keyword search and Qdrant dense vector search.

Applies Reciprocal Rank Fusion (RRF) with lifecycle filtering (withdrawn exclusion),
regulator filtering, citation preservation, and parent context expansion.
"""

from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from config import settings
from src.indexing.bm25_indexer import BM25Indexer
from src.indexing.dense_indexer import DenseIndexer
from src.retrieval.reranker import CrossEncoderReranker

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    """Represents a retrieved regulatory chunk with citation metadata and fusion scores."""

    chunk_id: str
    parent_chunk_id: Optional[str]
    doc_id: str
    node_id: str
    regulator: str
    title: str
    reference_number: Optional[str]
    status: str
    section_path: str
    clause: Optional[str]
    level: str
    page_start: int
    page_end: int
    text: str
    context_header: str
    full_content: str
    parent_context: Optional[str] = None
    bm25_score: Optional[float] = None
    dense_score: Optional[float] = None
    bm25_rank: Optional[int] = None
    dense_rank: Optional[int] = None
    rrf_score: float = 0.0
    final_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert chunk to dictionary for serialization or API response."""
        return {
            "chunk_id": self.chunk_id,
            "parent_chunk_id": self.parent_chunk_id,
            "doc_id": self.doc_id,
            "node_id": self.node_id,
            "regulator": self.regulator,
            "title": self.title,
            "reference_number": self.reference_number,
            "status": self.status,
            "section_path": self.section_path,
            "clause": self.clause,
            "level": self.level,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "text": self.text,
            "context_header": self.context_header,
            "full_content": self.full_content,
            "parent_context": self.parent_context,
            "bm25_score": self.bm25_score,
            "dense_score": self.dense_score,
            "bm25_rank": self.bm25_rank,
            "dense_rank": self.dense_rank,
            "rrf_score": self.rrf_score,
            "final_score": self.final_score,
            "metadata": self.metadata,
        }


class HybridRetriever:
    """Performs hybrid sparse-dense retrieval over regulatory child chunks."""

    def __init__(
        self,
        bm25_indexer: BM25Indexer,
        dense_indexer: DenseIndexer,
        parent_chunks: Optional[Dict[str, Dict[str, Any]]] = None,
        rrf_k: Optional[int] = None,
    ) -> None:
        """Initialize HybridRetriever.

        Args:
            bm25_indexer: Initialized or loaded BM25Indexer instance.
            dense_indexer: Initialized or loaded DenseIndexer instance.
            parent_chunks: Mapping of parent_chunk_id to parent chunk dictionaries.
            rrf_k: RRF smoothing constant k (default: settings.rrf_k = 60).
        """
        self.bm25_indexer = bm25_indexer
        self.dense_indexer = dense_indexer
        self.parent_chunks = parent_chunks or {}
        self.rrf_k = rrf_k if rrf_k is not None else settings.rrf_k

    @classmethod
    def load_default(
        cls,
        bm25_dir: Optional[Union[str, Path]] = None,
        qdrant_path: Optional[str] = None,
        parent_chunks_path: Optional[Union[str, Path]] = None,
        rrf_k: Optional[int] = None,
    ) -> "HybridRetriever":
        """Load hybrid retriever from persisted index files.

        Args:
            bm25_dir: Path to directory containing BM25 index files.
            qdrant_path: Path to Qdrant vector database.
            parent_chunks_path: Path to parent_chunks.json.
            rrf_k: RRF smoothing parameter k.

        Returns:
            Configured HybridRetriever instance.
        """
        idx_bm25_dir = Path(bm25_dir) if bm25_dir else settings.base_dir / "data" / "bm25_index"
        db_qdrant_path = qdrant_path or str(settings.qdrant_path)

        # 1. Load BM25 indexer
        bm25_indexer = BM25Indexer()
        bm25_indexer.load(idx_bm25_dir)

        # 2. Load Dense indexer
        dense_indexer = DenseIndexer(qdrant_path=db_qdrant_path)

        # 3. Load parent chunks
        parent_map: Dict[str, Dict[str, Any]] = {}
        if parent_chunks_path and Path(parent_chunks_path).exists():
            with open(parent_chunks_path, "r", encoding="utf-8") as f:
                parent_map = json.load(f)
        elif (idx_bm25_dir / "parent_chunks.json").exists():
            with open(idx_bm25_dir / "parent_chunks.json", "r", encoding="utf-8") as f:
                parent_map = json.load(f)
        elif (settings.data_processed_dir / "chunks" / "parent_chunks.json").exists():
            with open(
                settings.data_processed_dir / "chunks" / "parent_chunks.json",
                "r",
                encoding="utf-8",
            ) as f:
                parent_map = json.load(f)
        else:
            parent_map = bm25_indexer.parent_chunks

        return cls(
            bm25_indexer=bm25_indexer,
            dense_indexer=dense_indexer,
            parent_chunks=parent_map,
            rrf_k=rrf_k,
        )

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        regulator: Optional[str] = None,
        include_withdrawn: bool = False,
        rerank: bool = False,
        reranker: Optional[CrossEncoderReranker] = None,
        doc_type: Optional[str] = None,
        status_filter: Optional[str] = None,
        expand_query: bool = False,
    ) -> List[RetrievedChunk]:
        """Perform hybrid retrieval combining BM25 and Qdrant with RRF fusion.

        Args:
            query: User search query string.
            top_k: Number of chunks to retrieve (defaults to settings.top_k = 25).
            regulator: Filter by regulator ('RBI', 'SEBI', 'IRDAI').
            include_withdrawn: Whether to include withdrawn/superseded regulatory documents.
            rerank: Whether to apply cross-encoder reranking.
            reranker: Optional custom CrossEncoderReranker instance.
            doc_type: Optional regulatory document type filter.
            status_filter: Optional lifecycle status filter.
            expand_query: Whether to expand synonyms/abbreviations/typos before searching.

        Returns:
            List of RetrievedChunk instances ranked by final score.
        """
        from src.regulatory.query_enhancer import expand_regulatory_query, filter_and_rank_by_lifecycle

        k_retrieve = top_k if top_k is not None else settings.top_k
        fetch_limit = max(k_retrieve * 3, 60) if (doc_type or status_filter) else max(k_retrieve * 2, 50)
        search_query = expand_regulatory_query(query) if expand_query else query

        # 1. BM25 Sparse Search
        bm25_hits = self.bm25_indexer.search(
            query=search_query,
            top_k=fetch_limit,
            regulator=regulator,
            include_withdrawn=include_withdrawn or bool(status_filter),
        )

        # 2. Qdrant Dense Search
        dense_hits = self.dense_indexer.search(
            query=search_query,
            top_k=fetch_limit,
            regulator=regulator,
            include_withdrawn=include_withdrawn or bool(status_filter),
        )

        # 3. Reciprocal Rank Fusion (RRF)
        # Score = sum(1.0 / (rrf_k + rank)) for each ranker where rank starts at 1
        candidates: Dict[str, Dict[str, Any]] = {}

        # Add BM25 ranks
        for rank_idx, (chunk, score) in enumerate(bm25_hits, start=1):
            cid = chunk["chunk_id"]
            if cid not in candidates:
                candidates[cid] = {
                    "raw": chunk,
                    "bm25_score": score,
                    "dense_score": None,
                    "bm25_rank": rank_idx,
                    "dense_rank": None,
                    "rrf_score": 0.0,
                }
            else:
                candidates[cid]["bm25_score"] = score
                candidates[cid]["bm25_rank"] = rank_idx

            candidates[cid]["rrf_score"] += 1.0 / (self.rrf_k + rank_idx)

        # Add Dense ranks
        for rank_idx, (payload, score) in enumerate(dense_hits, start=1):
            cid = payload["chunk_id"]
            if cid not in candidates:
                candidates[cid] = {
                    "raw": payload,
                    "bm25_score": None,
                    "dense_score": score,
                    "bm25_rank": None,
                    "dense_rank": rank_idx,
                    "rrf_score": 0.0,
                }
            else:
                candidates[cid]["dense_score"] = score
                candidates[cid]["dense_rank"] = rank_idx

            candidates[cid]["rrf_score"] += 1.0 / (self.rrf_k + rank_idx)

        if not candidates:
            return []

        # 4. Sort candidates by RRF score descending
        sorted_candidates = sorted(
            candidates.values(),
            key=lambda x: x["rrf_score"],
            reverse=True,
        )

        # 5. Build RetrievedChunk objects and attach parent context
        results: List[RetrievedChunk] = [
            self._build_retrieved_chunk(
                raw=cand["raw"],
                bm25_score=cand["bm25_score"],
                dense_score=cand["dense_score"],
                bm25_rank=cand["bm25_rank"],
                dense_rank=cand["dense_rank"],
                rrf_score=cand["rrf_score"],
            )
            for cand in sorted_candidates
        ]

        # 5.5 Apply doc_type / lifecycle filtering and active-first ordering
        results = filter_and_rank_by_lifecycle(
            results,
            doc_type=doc_type,
            include_withdrawn=include_withdrawn,
            status_filter=status_filter,
            prefer_active_first=not bool(status_filter),
        )

        # 6. Optional Reranking
        if rerank:
            active_reranker = reranker or CrossEncoderReranker(enabled=True)
            results = active_reranker.rerank(query=query, candidates=results, top_n=k_retrieve)
        else:
            results = results[:k_retrieve]

        return results

    def _build_retrieved_chunk(
        self,
        raw: Dict[str, Any],
        bm25_score: Optional[float] = None,
        dense_score: Optional[float] = None,
        bm25_rank: Optional[int] = None,
        dense_rank: Optional[int] = None,
        rrf_score: float = 0.0,
    ) -> RetrievedChunk:
        """Construct a RetrievedChunk from raw indexed metadata with parent context expansion."""
        cid = raw.get("chunk_id", "")
        pid = raw.get("parent_chunk_id")
        meta = raw.get("metadata") or {}

        parent_ctx: Optional[str] = None
        if pid and pid in self.parent_chunks:
            parent_chunk = self.parent_chunks[pid]
            parent_ctx = parent_chunk.get("text") or parent_chunk.get("full_content")

        status = meta.get("status") or raw.get("status", "active")
        reg = meta.get("regulator") or raw.get("regulator", "")
        title = meta.get("title") or raw.get("title", "")
        ref_no = meta.get("reference_number") or raw.get("reference_number")

        return RetrievedChunk(
            chunk_id=cid,
            parent_chunk_id=pid,
            doc_id=raw.get("doc_id", ""),
            node_id=raw.get("node_id", ""),
            regulator=reg,
            title=title,
            reference_number=ref_no,
            status=status,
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

    def get_chunks_by_ids(
        self,
        chunk_ids: List[str],
        include_withdrawn: bool = False,
    ) -> List[RetrievedChunk]:
        """Resolve verified chunks directly from the indexed corpus without re-running retrieval."""
        if not chunk_ids:
            return []

        raw_chunks = getattr(self.bm25_indexer, "chunks", []) or []
        by_id: Dict[str, Dict[str, Any]] = {
            c.get("chunk_id", ""): c for c in raw_chunks if c.get("chunk_id")
        }

        resolved: List[RetrievedChunk] = []
        seen = set()
        for cid in chunk_ids:
            if not cid or cid in seen:
                continue
            seen.add(cid)
            raw = by_id.get(cid)
            if raw is None:
                continue
            meta = raw.get("metadata") or {}
            status = (meta.get("status") or raw.get("status", "active")).lower()
            if status in {"withdrawn", "superseded"} and not include_withdrawn:
                continue
            resolved.append(self._build_retrieved_chunk(raw=raw))

        return resolved
