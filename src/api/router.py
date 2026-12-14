"""Route handler logic for the FastAPI backend.

The business logic is extracted into plain synchronous functions so they can be
tested directly without an HTTP transport layer (required in sandbox environments
where loopback networking may be restricted).

Each function takes the validated Pydantic request and injected dependencies,
and returns the Pydantic response object.  The FastAPI endpoint wrappers in
main.py call these functions and raise HTTPException on error.
"""

import logging
import os
import threading
import time
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException, status

from config import settings
from src.api.models import (
    AskRequest,
    AskResponse,
    ChunkMetadata,
    CitationResponse,
    CitationValidationResponse,
    GenerateRequest,
    HealthResponse,
    RetrieveRequest,
    RetrieveResponse,
)
from src.generation.generator import (
    RegulatoryGenerator,
    resolve_gemini_api_key,
    resolve_gemini_model_name,
)
from src.generation.models import RegulatoryAnswer
from src.retrieval.hybrid_retriever import HybridRetriever
from src.retrieval.query_generator import MultiQueryGenerator
from src.retrieval.rag_fusion_retriever import RAGFusionRetriever

logger = logging.getLogger(__name__)
_retrieve_lock = threading.Lock()


def handle_health() -> HealthResponse:
    """Business logic for GET /health."""
    api_key = resolve_gemini_api_key()
    gemini_configured = bool(api_key)

    bm25_dir = settings.base_dir / "data" / "bm25_index"
    qdrant_dir = Path(settings.qdrant_path)
    chunks_dir = settings.data_processed_dir / "chunks"

    bm25_ok = bm25_dir.exists() and any(bm25_dir.iterdir())
    qdrant_ok = qdrant_dir.exists() and any(qdrant_dir.iterdir())

    chunk_files: List[str] = []
    if chunks_dir.exists():
        chunk_files = sorted(
            f.name
            for f in chunks_dir.iterdir()
            if f.suffix == ".json" and not f.name.startswith("parent")
        )

    warnings: List[str] = []
    if not gemini_configured:
        warnings.append(
            "GEMINI_API_KEY is not configured — /ask will return a configuration error."
        )
    if not bm25_ok:
        warnings.append("BM25 index not found — run the indexing pipeline first.")
    if not qdrant_ok:
        warnings.append("Qdrant database not found — run the indexing pipeline first.")

    overall = "ok" if not warnings else "degraded"

    return HealthResponse(
        status=overall,
        gemini_configured=gemini_configured,
        gemini_model=resolve_gemini_model_name(),
        bm25_index_exists=bm25_ok,
        qdrant_db_exists=qdrant_ok,
        documents=chunk_files,
        warnings=warnings,
    )


def _map_result_to_ask_response(
    result: RegulatoryAnswer,
    retrieval_time_ms: Optional[float],
    generated_queries: Optional[List[str]] = None,
    multi_query_fallback: bool = False,
) -> AskResponse:
    """Map a RegulatoryAnswer domain object to the public AskResponse schema."""
    api_citations = [
        CitationResponse(
            chunk_id=c.chunk_id,
            doc_id=c.doc_id,
            regulator=c.regulator,
            title=c.title,
            reference_number=c.reference_number,
            section_path=c.section_path,
            clause=c.clause,
            page_start=c.page_start,
            page_end=c.page_end,
            status=c.status,
            is_valid=c.is_valid,
            validation_errors=c.validation_errors,
        )
        for c in result.citations
    ]

    cv = result.citation_validation
    api_validation: Optional[CitationValidationResponse] = None
    if cv is not None:
        api_validation = CitationValidationResponse(
            total_citations=cv.total_citations,
            valid_citations=cv.valid_citations,
            invalid_citations=cv.invalid_citations,
            all_valid=cv.all_valid,
            is_fully_verified=cv.is_fully_verified,
            hallucinated_chunk_ids=cv.hallucinated_chunk_ids,
            metadata_mismatches=cv.metadata_mismatches,
            withdrawn_warnings=cv.withdrawn_warnings,
        )

    return AskResponse(
        question=result.question,
        answer=result.answer,
        citations=api_citations,
        abstained=result.abstained,
        abstention_reason=result.abstention_reason,
        is_fully_verified=result.is_fully_verified,
        citation_validation=api_validation,
        retrieved_chunk_ids=result.retrieved_chunk_ids,
        warnings=result.warnings,
        model_name=result.model_name,
        error=result.error,
        retrieval_time_ms=retrieval_time_ms,
        generation_time_ms=result.generation_time_ms,
        retry_attempts=result.retry_attempts,
        generated_queries=list(generated_queries or []),
        multi_query_fallback=multi_query_fallback,
    )


def _execute_retrieval(
    question: str,
    top_k: int,
    regulator: Optional[str],
    include_withdrawn: bool,
    retriever: HybridRetriever,
    query_generator: Optional[MultiQueryGenerator] = None,
    use_multi_query: bool = True,
    rerank: bool = False,
):
    """Run RAG-Fusion multi-query retrieval when enabled, or single-query fallback."""
    if query_generator is not None and use_multi_query:
        fusion = RAGFusionRetriever(
            hybrid_retriever=retriever,
            query_generator=query_generator,
        )
        res = fusion.retrieve_with_fusion(
            query=question,
            top_k=top_k,
            regulator=regulator,
            include_withdrawn=include_withdrawn,
            rerank=rerank,
            use_multi_query=True,
        )
        return res.chunks, res.queries_used, res.used_fallback

    retrieve_kwargs: dict = {
        "query": question,
        "top_k": top_k,
        "regulator": regulator,
        "include_withdrawn": include_withdrawn,
    }
    if rerank:
        retrieve_kwargs["rerank"] = True
    chunks = retriever.retrieve(**retrieve_kwargs)
    return chunks, [question], not use_multi_query


def handle_ask(
    body: AskRequest,
    retriever: HybridRetriever,
    generator: RegulatoryGenerator,
    query_generator: Optional[MultiQueryGenerator] = None,
) -> AskResponse:
    """Business logic for POST /ask."""
    # 1. Retrieve (serialized to protect local Qdrant & lazy BGE-M3 init under parallel requests)
    ret_start = time.monotonic()
    try:
        with _retrieve_lock:
            chunks, queries_used, mq_fallback = _execute_retrieval(
                question=body.question,
                top_k=body.top_k,
                regulator=body.regulator,
                include_withdrawn=body.include_withdrawn,
                retriever=retriever,
                query_generator=query_generator,
                use_multi_query=body.use_multi_query,
                rerank=body.rerank,
            )
    except Exception as exc:
        logger.error("Retrieval failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Retrieval service error: {type(exc).__name__} — {exc}",
        )
    retrieval_time_ms = round((time.monotonic() - ret_start) * 1000.0, 2)

    # 2. Generate
    gen_start = time.monotonic()
    try:
        result = generator.generate_answer(
            question=body.question,
            retrieved_chunks=chunks,
        )
    except Exception as exc:
        logger.error("Generation failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Generation service error: {type(exc).__name__} — {exc}",
        )
    if result.generation_time_ms is None:
        result.generation_time_ms = round((time.monotonic() - gen_start) * 1000.0, 2)

    logger.info(
        "/ask timing: retrieval_time_ms=%.1f generation_time_ms=%.1f retries=%d queries=%d chunks=%d error=%s",
        retrieval_time_ms,
        result.generation_time_ms,
        result.retry_attempts,
        len(queries_used),
        len(chunks),
        bool(result.error),
    )

    return _map_result_to_ask_response(
        result,
        retrieval_time_ms=retrieval_time_ms,
        generated_queries=queries_used,
        multi_query_fallback=mq_fallback,
    )


def handle_generate(
    body: GenerateRequest,
    retriever: HybridRetriever,
    generator: RegulatoryGenerator,
) -> AskResponse:
    """Generate an answer from already-retrieved server-verified chunk IDs without repeating retrieval."""
    try:
        chunks = retriever.get_chunks_by_ids(
            chunk_ids=body.chunk_ids,
            include_withdrawn=body.include_withdrawn,
        )
    except Exception as exc:
        logger.error("Chunk lookup failed for /generate: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Evidence lookup error: {type(exc).__name__} — {exc}",
        )

    gen_start = time.monotonic()
    try:
        result = generator.generate_answer(
            question=body.question,
            retrieved_chunks=chunks,
        )
    except Exception as exc:
        logger.error("Generation failed on /generate: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Generation service error: {type(exc).__name__} — {exc}",
        )
    if result.generation_time_ms is None:
        result.generation_time_ms = round((time.monotonic() - gen_start) * 1000.0, 2)

    logger.info(
        "/generate timing: retrieval_time_ms=0.0 (reused=%d) generation_time_ms=%.1f retries=%d error=%s",
        len(chunks),
        result.generation_time_ms,
        result.retry_attempts,
        bool(result.error),
    )

    return _map_result_to_ask_response(result, retrieval_time_ms=0.0)


def handle_retrieve(
    body: RetrieveRequest,
    retriever: HybridRetriever,
    query_generator: Optional[MultiQueryGenerator] = None,
) -> RetrieveResponse:
    """Business logic for POST /retrieve."""
    ret_start = time.monotonic()
    try:
        with _retrieve_lock:
            chunks, queries_used, mq_fallback = _execute_retrieval(
                question=body.question,
                top_k=body.top_k,
                regulator=body.regulator,
                include_withdrawn=body.include_withdrawn,
                retriever=retriever,
                query_generator=query_generator,
                use_multi_query=body.use_multi_query,
                rerank=body.rerank,
            )
    except Exception as exc:
        logger.error("Retrieval failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Retrieval service error: {type(exc).__name__} — {exc}",
        )
    retrieval_time_ms = round((time.monotonic() - ret_start) * 1000.0, 2)
    logger.info(
        "/retrieve timing: retrieval_time_ms=%.1f queries=%d chunks=%d",
        retrieval_time_ms,
        len(queries_used),
        len(chunks),
    )

    api_chunks = [
        ChunkMetadata(
            chunk_id=c.chunk_id,
            parent_chunk_id=c.parent_chunk_id,
            doc_id=c.doc_id,
            regulator=c.regulator,
            title=c.title,
            reference_number=c.reference_number,
            status=c.status,
            section_path=c.section_path,
            clause=c.clause,
            level=c.level,
            page_start=c.page_start,
            page_end=c.page_end,
            text=c.text,
            context_header=c.context_header,
            bm25_score=c.bm25_score,
            dense_score=c.dense_score,
            rrf_score=c.rrf_score,
            final_score=c.final_score,
        )
        for c in chunks
    ]

    return RetrieveResponse(
        question=body.question,
        regulator_filter=body.regulator,
        include_withdrawn=body.include_withdrawn,
        total_retrieved=len(api_chunks),
        chunks=api_chunks,
        retrieval_time_ms=retrieval_time_ms,
        generated_queries=queries_used,
        multi_query_fallback=mq_fallback,
    )
