"""API-layer Pydantic request and response schemas for the FastAPI backend.

These are distinct from the generation-layer models and serve as the
public contract for `/health`, `/ask`, and `/retrieve` endpoints.
"""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Shared validation helpers
# ---------------------------------------------------------------------------

VALID_REGULATORS = {"RBI", "SEBI", "IRDAI"}


# ---------------------------------------------------------------------------
# /ask  — Request
# ---------------------------------------------------------------------------

class AskRequest(BaseModel):
    """Request body for POST /ask."""

    question: str = Field(
        description="The regulatory question to answer.",
        min_length=1,
        max_length=2000,
    )
    regulator: Optional[str] = Field(
        default=None,
        description="Restrict retrieval to a specific regulator: RBI, SEBI, or IRDAI.",
    )
    include_withdrawn: bool = Field(
        default=False,
        description=(
            "Whether to include withdrawn/superseded regulatory documents in context. "
            "Default is False — withdrawn documents are excluded by default."
        ),
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=25,
        description="Number of evidence chunks to retrieve (1–25).",
    )
    use_multi_query: bool = Field(
        default=True,
        description="Whether to use RAG-Fusion multi-query retrieval (falls back safely to single query).",
    )
    rerank: bool = Field(
        default=False,
        description="Whether to apply optional cross-encoder reranking after RRF fusion.",
    )
    doc_type: Optional[str] = Field(
        default=None,
        description="Optional filter by regulatory document type (e.g. master_direction, master_circular, regulation, circular, consultation_paper, guideline).",
    )
    status_filter: Optional[str] = Field(
        default=None,
        description="Optional lifecycle status filter: active, proposed, superseded, withdrawn.",
    )
    user_doc_id: Optional[str] = Field(
        default=None,
        description="Optional session ID of a user-uploaded PDF to query alongside or separately from official documents.",
    )
    answer_mode: Literal["auto", "regulatory_interpretation", "general_education"] = Field(
        default="auto",
        description="Answer mode: 'auto', 'regulatory_interpretation' (strict evidence), or 'general_education'.",
    )
    conversation_history: List[Dict[str, str]] = Field(
        default_factory=list,
        description="Optional prior Q&A turns used to interpret follow-up regulatory questions.",
    )

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("question must not be blank or whitespace only.")
        return v.strip()

    @field_validator("regulator")
    @classmethod
    def regulator_must_be_valid(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        upper = v.upper()
        if upper not in VALID_REGULATORS:
            raise ValueError(
                f"Invalid regulator '{v}'. Allowed values: {sorted(VALID_REGULATORS)}."
            )
        return upper


# ---------------------------------------------------------------------------
# /ask  — Response
# ---------------------------------------------------------------------------

class CitationResponse(BaseModel):
    """Serialisable citation record returned to API consumers."""

    chunk_id: str
    doc_id: str
    regulator: str
    title: str
    reference_number: Optional[str]
    section_path: str
    clause: Optional[str]
    page_start: int
    page_end: int
    status: str
    is_valid: bool
    validation_errors: List[str]
    source_origin: str = "official_corpus"
    doc_type: Optional[str] = None
    publication_date: Optional[str] = None
    effective_date: Optional[str] = None


class CitationValidationResponse(BaseModel):
    """Citation validation summary returned to API consumers."""

    total_citations: int
    valid_citations: int
    invalid_citations: int
    all_valid: bool
    is_fully_verified: bool
    hallucinated_chunk_ids: List[str]
    metadata_mismatches: List[Dict[str, Any]]
    withdrawn_warnings: List[str]


class AskResponse(BaseModel):
    """Response body for POST /ask."""

    question: str
    answer: str
    citations: List[CitationResponse]
    abstained: bool
    abstention_reason: Optional[str]
    is_fully_verified: bool
    citation_validation: Optional[CitationValidationResponse]
    retrieved_chunk_ids: List[str]
    warnings: List[str]
    model_name: str
    error: Optional[str]
    retrieval_time_ms: Optional[float] = None
    generation_time_ms: Optional[float] = None
    retry_attempts: int = 0
    generated_queries: List[str] = Field(
        default_factory=list,
        description="Queries executed during retrieval (original question first, followed by variants).",
    )
    multi_query_fallback: bool = Field(
        default=False,
        description="True when multi-query expansion fell back to single-query retrieval.",
    )
    resolved_mode: Literal["regulatory_interpretation", "general_education"] = "regulatory_interpretation"
    mode_notice: Optional[str] = None
    user_doc_id: Optional[str] = None
    effective_query: Optional[str] = None


# ---------------------------------------------------------------------------
# /generate  — Request (safe generation reuse from already-retrieved chunk IDs)
# ---------------------------------------------------------------------------

class GenerateRequest(BaseModel):
    """Request body for POST /generate using already-retrieved server-verified chunk IDs."""

    question: str = Field(
        description="The regulatory question to answer.",
        min_length=1,
        max_length=2000,
    )
    chunk_ids: List[str] = Field(
        description="Previously retrieved chunk IDs to reuse as grounded evidence.",
        min_length=1,
        max_length=25,
    )
    include_withdrawn: bool = Field(
        default=False,
        description="Whether withdrawn chunks among chunk_ids are permitted.",
    )
    user_doc_id: Optional[str] = Field(
        default=None,
        description="Optional user-uploaded document ID if chunk_ids include uploaded PDF excerpts.",
    )
    answer_mode: Literal["auto", "regulatory_interpretation", "general_education"] = "auto"
    conversation_history: List[Dict[str, str]] = Field(default_factory=list)

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("question must not be blank or whitespace only.")
        return v.strip()


# ---------------------------------------------------------------------------
# /retrieve  — Request
# ---------------------------------------------------------------------------

class RetrieveRequest(BaseModel):
    """Request body for POST /retrieve."""

    question: str = Field(
        description="The search query to retrieve regulatory evidence for.",
        min_length=1,
        max_length=2000,
    )
    regulator: Optional[str] = Field(
        default=None,
        description="Restrict retrieval to a specific regulator: RBI, SEBI, or IRDAI.",
    )
    include_withdrawn: bool = Field(
        default=False,
        description="Whether to include withdrawn regulatory documents.",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=25,
        description="Number of evidence chunks to return (1–25).",
    )
    use_multi_query: bool = Field(
        default=True,
        description="Whether to use RAG-Fusion multi-query retrieval (falls back safely to single query).",
    )
    rerank: bool = Field(
        default=False,
        description="Whether to apply optional cross-encoder reranking after RRF fusion.",
    )
    doc_type: Optional[str] = Field(
        default=None,
        description="Optional filter by regulatory document type (e.g. master_direction, master_circular, regulation, circular, consultation_paper, guideline).",
    )
    status_filter: Optional[str] = Field(
        default=None,
        description="Optional lifecycle status filter: active, proposed, superseded, withdrawn.",
    )
    user_doc_id: Optional[str] = Field(
        default=None,
        description="Optional session ID of a user-uploaded PDF to query alongside or separately from official documents.",
    )
    answer_mode: Literal["auto", "regulatory_interpretation", "general_education"] = Field(
        default="auto",
        description="Answer mode: 'auto', 'regulatory_interpretation' (strict evidence), or 'general_education'.",
    )
    conversation_history: List[Dict[str, str]] = Field(
        default_factory=list,
        description="Optional prior Q&A turns used to interpret follow-up regulatory questions.",
    )

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("question must not be blank or whitespace only.")
        return v.strip()

    @field_validator("regulator")
    @classmethod
    def regulator_must_be_valid(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        upper = v.upper()
        if upper not in VALID_REGULATORS:
            raise ValueError(
                f"Invalid regulator '{v}'. Allowed values: {sorted(VALID_REGULATORS)}."
            )
        return upper


# ---------------------------------------------------------------------------
# /retrieve  — Response
# ---------------------------------------------------------------------------

class ChunkMetadata(BaseModel):
    """Metadata about a single retrieved evidence chunk."""

    chunk_id: str
    parent_chunk_id: Optional[str]
    doc_id: str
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
    bm25_score: Optional[float]
    dense_score: Optional[float]
    rrf_score: float
    final_score: float
    source_origin: str = "official_corpus"
    doc_type: Optional[str] = None
    publication_date: Optional[str] = None
    effective_date: Optional[str] = None
    version: Optional[str] = None


class RetrieveResponse(BaseModel):
    """Response body for POST /retrieve."""

    question: str
    regulator_filter: Optional[str]
    include_withdrawn: bool
    total_retrieved: int
    chunks: List[ChunkMetadata]
    retrieval_time_ms: Optional[float] = None
    generated_queries: List[str] = Field(
        default_factory=list,
        description="Queries executed during retrieval (original question first, followed by variants).",
    )
    multi_query_fallback: bool = Field(
        default=False,
        description="True when multi-query expansion fell back to single-query retrieval.",
    )
    resolved_mode: Literal["regulatory_interpretation", "general_education"] = "regulatory_interpretation"
    mode_notice: Optional[str] = None
    user_doc_id: Optional[str] = None
    effective_query: Optional[str] = None


# ---------------------------------------------------------------------------
# /health  — Response
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    """Response body for GET /health."""

    status: Literal["ok", "degraded"] = "ok"
    version: str = "1.0.0"
    gemini_configured: bool = Field(
        description="True if GEMINI_API_KEY is set (key value is never exposed)."
    )
    gemini_model: str = Field(description="Configured Gemini model name.")
    bm25_index_exists: bool = Field(description="True if the BM25 index directory exists.")
    qdrant_db_exists: bool = Field(description="True if the Qdrant database directory exists.")
    documents: List[str] = Field(description="Chunk file names present in data/processed/chunks/.")
    warnings: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Error response (used by exception handlers)
# ---------------------------------------------------------------------------

class ErrorResponse(BaseModel):
    """Standard error response returned on 4xx / 5xx errors."""

    detail: str
