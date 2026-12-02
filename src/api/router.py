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
    HealthResponse,
    RetrieveRequest,
    RetrieveResponse,
)
from src.generation.generator import RegulatoryGenerator
from src.retrieval.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)


def handle_health() -> HealthResponse:
    """Business logic for GET /health."""
    api_key = (
        settings.gemini_api_key
        or os.getenv("GEMINI_API_KEY", os.getenv("GOOGLE_API_KEY", ""))
    )
    gemini_configured = bool(api_key.strip())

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
        gemini_model=settings.gemini_model_name or os.getenv("GEMINI_MODEL_NAME", "gemini-3.8-flash"),
        bm25_index_exists=bm25_ok,
        qdrant_db_exists=qdrant_ok,
        documents=chunk_files,
        warnings=warnings,
    )


def handle_ask(
    body: AskRequest,
    retriever: HybridRetriever,
    generator: RegulatoryGenerator,
) -> AskResponse:
    """Business logic for POST /ask."""
    # 1. Retrieve
    try:
        chunks = retriever.retrieve(
            query=body.question,
            top_k=body.top_k,
            regulator=body.regulator,
            include_withdrawn=body.include_withdrawn,
        )
    except Exception as exc:
        logger.error("Retrieval failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Retrieval service error: {type(exc).__name__} — {exc}",
        )

    # 2. Generate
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

    # 3. Map to API response models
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
    )


def handle_retrieve(
    body: RetrieveRequest,
    retriever: HybridRetriever,
) -> RetrieveResponse:
    """Business logic for POST /retrieve."""
    try:
        chunks = retriever.retrieve(
            query=body.question,
            top_k=body.top_k,
            regulator=body.regulator,
            include_withdrawn=body.include_withdrawn,
        )
    except Exception as exc:
        logger.error("Retrieval failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Retrieval service error: {type(exc).__name__} — {exc}",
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
    )
