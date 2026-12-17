"""Route handler logic for the FastAPI backend.

The business logic is extracted into plain synchronous functions so they can be
tested directly without an HTTP transport layer (required in sandbox environments
where loopback networking may be restricted).

Each function takes the validated Pydantic request and injected dependencies,
and returns the Pydantic response object.  The FastAPI endpoint wrappers in
main.py call these functions and raise HTTPException on error.
"""

import inspect
import logging
import os
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional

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
from src.regulatory.query_enhancer import (
    classify_regulatory_answer_mode,
    expand_regulatory_query,
    filter_and_rank_by_lifecycle,
    generate_general_education_response,
    rewrite_regulatory_followup,
)
from src.regulatory.user_doc_store import (
    InMemoryUserRegDocStore,
    UserRegulatoryDocNotFoundError,
)
from src.retrieval.hybrid_retriever import HybridRetriever, RetrievedChunk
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
    chunks_by_id: Optional[Dict[str, RetrievedChunk]] = None,
    resolved_mode: str = "regulatory_interpretation",
    mode_notice: Optional[str] = None,
    user_doc_id: Optional[str] = None,
    effective_query: Optional[str] = None,
) -> AskResponse:
    """Map a RegulatoryAnswer domain object to the public AskResponse schema."""
    chunk_lookup = chunks_by_id or {}
    api_citations: List[CitationResponse] = []
    for c in result.citations:
        matched = chunk_lookup.get(c.chunk_id)
        c_meta = (matched.metadata or {}) if matched is not None else {}
        source_origin = str(
            c_meta.get("source_origin")
            or ("user_uploaded" if (c.status or "").lower() == "user_provided" else "official_corpus")
        )
        api_citations.append(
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
                source_origin=source_origin,
                doc_type=c_meta.get("doc_type"),
                publication_date=c_meta.get("publication_date"),
                effective_date=c_meta.get("effective_date"),
            )
        )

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
        resolved_mode=resolved_mode,  # type: ignore[arg-type]
        mode_notice=mode_notice,
        user_doc_id=user_doc_id,
        effective_query=effective_query,
    )


def _supports_kwarg(fn: object, name: str) -> bool:
    try:
        return name in inspect.signature(fn).parameters  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False


def _execute_retrieval(
    question: str,
    top_k: int,
    regulator: Optional[str],
    include_withdrawn: bool,
    retriever: HybridRetriever,
    query_generator: Optional[MultiQueryGenerator] = None,
    use_multi_query: bool = True,
    rerank: bool = False,
    doc_type: Optional[str] = None,
    status_filter: Optional[str] = None,
    user_doc_id: Optional[str] = None,
    user_doc_store: Optional[InMemoryUserRegDocStore] = None,
    conversation_history: Optional[List[Dict[str, str]]] = None,
):
    """Run RAG-Fusion multi-query retrieval with lifecycle filtering and optional user PDF merging."""
    effective_query = rewrite_regulatory_followup(question, conversation_history)

    user_chunks: List[RetrievedChunk] = []
    if user_doc_id:
        if user_doc_store is None:
            raise HTTPException(status_code=404, detail="User document store is unavailable.")
        try:
            session = user_doc_store.get_session(user_doc_id)
        except UserRegulatoryDocNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        user_chunks = session.search(expand_regulatory_query(effective_query), top_k=min(max(2, top_k), 8))

    if query_generator is not None and use_multi_query:
        fusion = RAGFusionRetriever(
            hybrid_retriever=retriever,
            query_generator=query_generator,
        )
        res = fusion.retrieve_with_fusion(
            query=effective_query,
            top_k=top_k,
            regulator=regulator,
            include_withdrawn=include_withdrawn,
            rerank=rerank,
            use_multi_query=True,
            doc_type=doc_type,
            status_filter=status_filter,
            expand_query=True,
        )
        official_chunks, queries_used, mq_fallback = res.chunks, res.queries_used, res.used_fallback
    else:
        retrieve_kwargs: dict = {
            "query": effective_query,
            "top_k": top_k,
            "regulator": regulator,
            "include_withdrawn": include_withdrawn,
        }
        if rerank:
            retrieve_kwargs["rerank"] = True
        if doc_type and _supports_kwarg(retriever.retrieve, "doc_type"):
            retrieve_kwargs["doc_type"] = doc_type
        if status_filter and _supports_kwarg(retriever.retrieve, "status_filter"):
            retrieve_kwargs["status_filter"] = status_filter
        if _supports_kwarg(retriever.retrieve, "expand_query"):
            retrieve_kwargs["expand_query"] = True

        official_chunks = retriever.retrieve(**retrieve_kwargs)
        if doc_type or status_filter:
            official_chunks = filter_and_rank_by_lifecycle(
                official_chunks,
                doc_type=doc_type,
                include_withdrawn=include_withdrawn,
                status_filter=status_filter,
            )
        queries_used, mq_fallback = [effective_query], not use_multi_query

    if not user_chunks:
        return official_chunks, queries_used, mq_fallback, effective_query

    # Merge user-uploaded chunks clearly alongside official corpus chunks (never exceeding bounded context)
    reserved_user = min(len(user_chunks), max(2, top_k // 2))
    reserved_official = max(0, top_k - reserved_user)
    merged: List[RetrievedChunk] = list(user_chunks[:reserved_user]) + list(official_chunks[:reserved_official])
    # Fill remaining capacity with leftover user/official chunks if needed
    seen_ids = {c.chunk_id for c in merged}
    for extra in list(official_chunks[reserved_official:]) + list(user_chunks[reserved_user:]):
        if len(merged) >= max(top_k, reserved_user):
            break
        if extra.chunk_id not in seen_ids:
            seen_ids.add(extra.chunk_id)
            merged.append(extra)
    return merged, queries_used, mq_fallback, effective_query


def handle_ask(
    body: AskRequest,
    retriever: HybridRetriever,
    generator: RegulatoryGenerator,
    query_generator: Optional[MultiQueryGenerator] = None,
    user_doc_store: Optional[InMemoryUserRegDocStore] = None,
) -> AskResponse:
    """Business logic for POST /ask."""
    effective_question = rewrite_regulatory_followup(body.question, body.conversation_history)
    resolved_mode = classify_regulatory_answer_mode(effective_question, requested_mode=body.answer_mode)

    if resolved_mode == "general_education" and not body.user_doc_id:
        gen_start = time.monotonic()
        edu = generate_general_education_response(effective_question, generator=generator)
        gen_ms = round((time.monotonic() - gen_start) * 1000.0, 2)
        return AskResponse(
            question=body.question,
            answer=edu["answer"],
            citations=[],
            abstained=False,
            abstention_reason=None,
            is_fully_verified=False,
            citation_validation=None,
            retrieved_chunk_ids=[],
            warnings=[],
            model_name=edu["model_name"],
            error=None,
            retrieval_time_ms=0.0,
            generation_time_ms=gen_ms,
            retry_attempts=0,
            generated_queries=[effective_question],
            multi_query_fallback=False,
            resolved_mode="general_education",
            mode_notice=edu["note"],
            user_doc_id=None,
            effective_query=effective_question,
        )

    # 1. Retrieve (serialized to protect local Qdrant & lazy BGE-M3 init under parallel requests)
    ret_start = time.monotonic()
    try:
        with _retrieve_lock:
            chunks, queries_used, mq_fallback, effective_question = _execute_retrieval(
                question=body.question,
                top_k=body.top_k,
                regulator=body.regulator,
                include_withdrawn=body.include_withdrawn,
                retriever=retriever,
                query_generator=query_generator,
                use_multi_query=body.use_multi_query,
                rerank=body.rerank,
                doc_type=body.doc_type,
                status_filter=body.status_filter,
                user_doc_id=body.user_doc_id,
                user_doc_store=user_doc_store,
                conversation_history=body.conversation_history,
            )
    except HTTPException:
        raise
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
            question=effective_question,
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

    chunks_by_id = {c.chunk_id: c for c in chunks}
    return _map_result_to_ask_response(
        result,
        retrieval_time_ms=retrieval_time_ms,
        generated_queries=queries_used,
        multi_query_fallback=mq_fallback,
        chunks_by_id=chunks_by_id,
        resolved_mode="regulatory_interpretation",
        user_doc_id=body.user_doc_id,
        effective_query=effective_question,
    )


def handle_generate(
    body: GenerateRequest,
    retriever: HybridRetriever,
    generator: RegulatoryGenerator,
    user_doc_store: Optional[InMemoryUserRegDocStore] = None,
) -> AskResponse:
    """Generate an answer from already-retrieved server-verified chunk IDs without repeating retrieval."""
    effective_question = rewrite_regulatory_followup(body.question, body.conversation_history)
    resolved_mode = classify_regulatory_answer_mode(effective_question, requested_mode=body.answer_mode)

    if resolved_mode == "general_education" and not body.user_doc_id:
        gen_start = time.monotonic()
        edu = generate_general_education_response(effective_question, generator=generator)
        gen_ms = round((time.monotonic() - gen_start) * 1000.0, 2)
        return AskResponse(
            question=body.question,
            answer=edu["answer"],
            citations=[],
            abstained=False,
            abstention_reason=None,
            is_fully_verified=False,
            citation_validation=None,
            retrieved_chunk_ids=[],
            warnings=[],
            model_name=edu["model_name"],
            error=None,
            retrieval_time_ms=0.0,
            generation_time_ms=gen_ms,
            retry_attempts=0,
            generated_queries=[effective_question],
            multi_query_fallback=False,
            resolved_mode="general_education",
            mode_notice=edu["note"],
            user_doc_id=None,
            effective_query=effective_question,
        )

    try:
        chunks = list(
            retriever.get_chunks_by_ids(
                chunk_ids=body.chunk_ids,
                include_withdrawn=body.include_withdrawn,
            )
        )
        if body.user_doc_id and user_doc_store is not None:
            try:
                session = user_doc_store.get_session(body.user_doc_id)
            except UserRegulatoryDocNotFoundError:
                session = None
            if session is not None:
                existing_ids = {c.chunk_id for c in chunks}
                for uc in session.get_chunks_by_ids(body.chunk_ids):
                    if uc.chunk_id not in existing_ids:
                        chunks.append(uc)
    except Exception as exc:
        logger.error("Chunk lookup failed for /generate: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Evidence lookup error: {type(exc).__name__} — {exc}",
        )

    gen_start = time.monotonic()
    try:
        result = generator.generate_answer(
            question=effective_question,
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

    chunks_by_id = {c.chunk_id: c for c in chunks}
    return _map_result_to_ask_response(
        result,
        retrieval_time_ms=0.0,
        chunks_by_id=chunks_by_id,
        resolved_mode="regulatory_interpretation",
        user_doc_id=body.user_doc_id,
        effective_query=effective_question,
    )


def handle_retrieve(
    body: RetrieveRequest,
    retriever: HybridRetriever,
    query_generator: Optional[MultiQueryGenerator] = None,
    user_doc_store: Optional[InMemoryUserRegDocStore] = None,
) -> RetrieveResponse:
    """Business logic for POST /retrieve."""
    ret_start = time.monotonic()
    try:
        with _retrieve_lock:
            chunks, queries_used, mq_fallback, _ = _execute_retrieval(
                question=body.question,
                top_k=body.top_k,
                regulator=body.regulator,
                include_withdrawn=body.include_withdrawn,
                retriever=retriever,
                query_generator=query_generator,
                use_multi_query=body.use_multi_query,
                rerank=body.rerank,
                doc_type=body.doc_type,
                status_filter=body.status_filter,
                user_doc_id=body.user_doc_id,
                user_doc_store=user_doc_store,
                conversation_history=body.conversation_history,
            )
    except HTTPException:
        raise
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

    api_chunks: List[ChunkMetadata] = []
    for c in chunks:
        c_meta = c.metadata or {}
        source_origin = str(
            c_meta.get("source_origin")
            or ("user_uploaded" if (c.status or "").lower() == "user_provided" else "official_corpus")
        )
        api_chunks.append(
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
                source_origin=source_origin,
                doc_type=c_meta.get("doc_type"),
                publication_date=c_meta.get("publication_date"),
                effective_date=c_meta.get("effective_date"),
                version=c_meta.get("version"),
            )
        )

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
