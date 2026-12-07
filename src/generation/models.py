"""Pydantic data models for grounded regulatory answer generation and citation validation.

Defines schemas for citations, validation results, and complete regulatory answers.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class Citation(BaseModel):
    """Structured citation referencing a retrieved regulatory chunk."""

    chunk_id: str = Field(description="Unique identifier of the cited chunk")
    doc_id: str = Field(default="", description="Document identifier (e.g., rbi_kyc_md_2025)")
    regulator: str = Field(default="", description="Regulator code (e.g., RBI, SEBI, IRDAI)")
    title: str = Field(default="", description="Full title of the regulatory document")
    reference_number: Optional[str] = Field(default=None, description="Regulatory reference number")
    section_path: str = Field(default="", description="Hierarchical section path")
    clause: Optional[str] = Field(default=None, description="Clause or paragraph identifier")
    page_start: int = Field(default=1, description="Starting page number of the citation")
    page_end: int = Field(default=1, description="Ending page number of the citation")
    status: str = Field(default="active", description="Document status: active or withdrawn")
    inline_tag: str = Field(default="", description="Original inline citation tag, e.g., [Citation: ...]")
    is_valid: bool = Field(default=False, description="Whether citation passed all multi-attribute validation checks")
    validation_errors: List[str] = Field(
        default_factory=list,
        description="List of specific validation error messages if checks failed",
    )


class CitationValidationResult(BaseModel):
    """Summary of citation validation across all citations in an answer."""

    total_citations: int = Field(default=0, description="Total number of citations parsed from answer")
    valid_citations: int = Field(default=0, description="Count of citations passing all validation checks")
    invalid_citations: int = Field(default=0, description="Count of citations failing one or more validation checks")
    all_valid: bool = Field(default=False, description="True if total > 0 and invalid == 0 and hallucinated == 0")
    is_fully_verified: bool = Field(
        default=False,
        description="True if answer is grounded, has no citation errors, and meets verification rules",
    )
    hallucinated_chunk_ids: List[str] = Field(
        default_factory=list,
        description="Chunk IDs cited in the answer that do not exist in retrieved candidate chunks",
    )
    metadata_mismatches: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Detailed mismatch records for citations with attribute discrepancies",
    )
    withdrawn_warnings: List[str] = Field(
        default_factory=list,
        description="Warnings regarding cited chunks from withdrawn/superseded regulations",
    )


class RegulatoryAnswer(BaseModel):
    """Complete structured response from the regulatory answer generator."""

    question: str = Field(description="The original user query")
    answer: str = Field(description="The generated answer text or abstention message")
    citations: List[Citation] = Field(
        default_factory=list,
        description="List of structured citations identified in the answer",
    )
    abstained: bool = Field(
        default=False,
        description="Whether the generator abstained due to insufficient evidence",
    )
    abstention_reason: Optional[str] = Field(
        default=None,
        description="Explanation when abstaining from answering",
    )
    is_fully_verified: bool = Field(
        default=False,
        description="True if answer is backed by fully validated citations without inconsistencies",
    )
    citation_validation: Optional[CitationValidationResult] = Field(
        default=None,
        description="Detailed citation validation breakdown",
    )
    retrieved_chunk_ids: List[str] = Field(
        default_factory=list,
        description="List of chunk IDs passed to the generator as context",
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Advisory warnings (e.g., withdrawn documents, low confidence)",
    )
    model_name: str = Field(
        default="gemini-3.5-flash",
        description="Model name used for generation",
    )
    generation_time_ms: Optional[float] = Field(
        default=None,
        description="Total elapsed time spent in answer generation in milliseconds",
    )
    retry_attempts: int = Field(
        default=0,
        description="Number of retry attempts executed after the initial failure",
    )
    error: Optional[str] = Field(
        default=None,
        description="Error message if generation encountered an unrecoverable runtime/config issue",
    )
