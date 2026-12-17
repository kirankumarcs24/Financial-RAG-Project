"""Pydantic data models for the isolated Insurance Analysis module."""

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


NOT_FOUND_IN_POLICY = "Not found in the uploaded policy."

GENERAL_INSURANCE_DISCLAIMER = (
    "Educational overview based on general insurance concepts and official IRDAI "
    "regulatory documents available in ReguLens. This is not personalised financial, "
    "legal, or tax advice."
)

POLICY_SUITABILITY_DISCLAIMER = (
    "Objective comparison based only on clauses found in the uploaded policy PDF. "
    "This analysis does not make buy or reject decisions, replace licensed insurer "
    "or advisor guidance, or guarantee claim approvals or investment returns."
)


class InsuranceEvidenceChunk(BaseModel):
    """Single retrieved passage from either official IRDAI regulations or an uploaded policy PDF."""

    chunk_id: str
    doc_id: str
    title: str
    source_type: Literal["irdai_regulation", "uploaded_policy"] = "uploaded_policy"
    regulator: Optional[str] = None
    section_path: str = ""
    clause: Optional[str] = None
    page_start: int = 1
    page_end: int = 1
    status: str = "active"
    text: str = ""
    parent_context: Optional[str] = None
    bm25_score: Optional[float] = None
    dense_score: Optional[float] = None
    rrf_score: Optional[float] = None


class InsuranceCitation(BaseModel):
    """Source citation referencing either an official IRDAI document or uploaded policy page."""

    chunk_id: str
    doc_id: str
    title: str
    source_type: Literal["irdai_regulation", "uploaded_policy"] = "uploaded_policy"
    regulator: Optional[str] = None
    section_path: str = ""
    page_start: int = 1
    page_end: int = 1
    status: str = "active"
    quote_snippet: str = ""
    is_valid: bool = True


class GeneralInsuranceQuestionRequest(BaseModel):
    """Request for beginner-friendly general insurance Q&A backed by IRDAI regulations."""

    question: str = Field(..., min_length=3, max_length=1500)
    policy_category: Optional[
        Literal["health", "term", "life", "motor", "travel", "home", "business", "general"]
    ] = None
    top_k: int = Field(default=6, ge=1, le=12)


class GeneralInsuranceAnswerResponse(BaseModel):
    """Structured beginner-friendly response distinguishing general education vs IRDAI rules."""

    question: str
    topic_detected: str = "General Insurance"
    everyday_explanation: str = ""
    irdai_rules_summary: str = ""
    key_points: List[str] = Field(default_factory=list)
    buying_checklist: List[str] = Field(default_factory=list)
    example: Optional[str] = None
    citations: List[InsuranceCitation] = Field(default_factory=list)
    retrieved_chunks: List[InsuranceEvidenceChunk] = Field(default_factory=list)
    insufficient_irdai_evidence: bool = False
    ai_used: bool = False
    model_used: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    error: Optional[str] = None
    disclaimer: str = GENERAL_INSURANCE_DISCLAIMER


class UploadedPolicySummary(BaseModel):
    """Metadata and extraction quality metrics for one uploaded policy session."""

    policy_id: str
    filename: str
    policy_name: str
    insurer_name: str = NOT_FOUND_IN_POLICY
    policy_type: str = "Insurance Policy"
    page_count: int = 0
    digital_pages: int = 0
    ocr_pages: int = 0
    needs_ocr_pages: int = 0
    chunk_count: int = 0
    uploaded_at: str
    extraction_warnings: List[str] = Field(default_factory=list)


class PolicyChunk(BaseModel):
    """In-memory chunk extracted from an uploaded insurance policy PDF."""

    chunk_id: str
    parent_chunk_id: Optional[str] = None
    is_parent: bool = False
    policy_id: str
    filename: str
    section_path: str = "Policy Document"
    clause: Optional[str] = None
    page_start: int = 1
    page_end: int = 1
    text: str
    full_content: str
    kv_evidence: List[str] = Field(default_factory=list)


class PolicyReportSection(BaseModel):
    """One section of the structured 11-part beginner-friendly policy analysis report."""

    key: str
    title: str
    summary: str = NOT_FOUND_IN_POLICY
    items: List[str] = Field(default_factory=list)
    found_in_policy: bool = False
    citations: List[InsuranceCitation] = Field(default_factory=list)


class PolicyAnalysisReport(BaseModel):
    """Complete 11-section breakdown of an uploaded insurance policy PDF."""

    policy: UploadedPolicySummary
    sections: List[PolicyReportSection] = Field(default_factory=list)
    key_facts: Dict[str, str] = Field(default_factory=dict)
    retrieved_evidence: List[InsuranceEvidenceChunk] = Field(default_factory=list)
    ai_summary_markdown: str = ""
    ai_used: bool = False
    warnings: List[str] = Field(default_factory=list)
    error: Optional[str] = None
    disclaimer: str = POLICY_SUITABILITY_DISCLAIMER


class PolicySuitabilityRequest(BaseModel):
    """Request asking about an uploaded policy's terms, limits, or suitability."""

    question: str = Field(..., min_length=3, max_length=1500)
    user_needs: Optional[str] = Field(default=None, max_length=1500)
    top_k: int = Field(default=6, ge=1, le=12)


class PolicySuitabilityResponse(BaseModel):
    """Needs-aware, clause-grounded answer about an uploaded insurance policy."""

    policy_id: str
    question: str
    user_needs: Optional[str] = None
    needs_provided: bool = False
    direct_answer: str = ""
    matching_features: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    exclusions_and_costs: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    questions_for_insurer: List[str] = Field(default_factory=list)
    citations: List[InsuranceCitation] = Field(default_factory=list)
    retrieved_chunks: List[InsuranceEvidenceChunk] = Field(default_factory=list)
    insufficient_evidence: bool = False
    ai_used: bool = False
    warnings: List[str] = Field(default_factory=list)
    error: Optional[str] = None
    disclaimer: str = POLICY_SUITABILITY_DISCLAIMER


class InsuranceChatTurn(BaseModel):
    """One conversational message in an ongoing Insurance Assistant thread."""

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=6000)
    mode: Optional[Literal["general", "guidance", "policy", "combined", "unrelated"]] = None
    timestamp: Optional[str] = None


class InsuranceChatRequest(BaseModel):
    """Multi-turn conversational request for the Insurance AI Assistant."""

    message: str = Field(..., min_length=1, max_length=2500)
    session_id: Optional[str] = Field(default=None, max_length=80)
    policy_id: Optional[str] = Field(default=None, max_length=80)
    policy_category: Optional[
        Literal["health", "term", "life", "motor", "travel", "home", "business", "general"]
    ] = None
    user_needs: Optional[str] = Field(default=None, max_length=1500)
    history: List[InsuranceChatTurn] = Field(default_factory=list)
    top_k: int = Field(default=6, ge=1, le=12)


class InsuranceChatResponse(BaseModel):
    """Conversational answer supporting general, guidance, policy-specific, combined, and off-topic turns."""

    session_id: str
    policy_id: Optional[str] = None
    policy_name: Optional[str] = None
    message: str
    standalone_query: str
    answer_mode: Literal["general", "guidance", "policy", "combined", "unrelated"]
    answer_markdown: str
    policy_findings_summary: Optional[str] = None
    general_or_irdai_summary: Optional[str] = None
    calculation_steps: List[str] = Field(default_factory=list)
    citations: List[InsuranceCitation] = Field(default_factory=list)
    retrieved_chunks: List[InsuranceEvidenceChunk] = Field(default_factory=list)
    history: List[InsuranceChatTurn] = Field(default_factory=list)
    turn_count: int = 1
    insufficient_evidence: bool = False
    ai_used: bool = False
    response_status: Literal[
        "gemini_success",
        "fallback_used",
        "insufficient_evidence",
        "gemini_timeout",
        "quota_exhausted",
        "service_unavailable",
        "retrieval_error",
        "error",
    ] = "gemini_success"
    error_category: Optional[
        Literal[
            "quota_exhausted",
            "timeout",
            "service_unavailable",
            "configuration",
            "retrieval_error",
            "unknown",
        ]
    ] = None
    model_used: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    error: Optional[str] = None
    disclaimer: str = GENERAL_INSURANCE_DISCLAIMER


class InsuranceChatClearResponse(BaseModel):
    """Confirmation returned when clearing an active insurance chat conversation."""

    success: bool = True
    session_id: str
    cleared: bool = True
    message: str
