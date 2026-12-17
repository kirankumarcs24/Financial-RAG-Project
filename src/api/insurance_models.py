"""FastAPI request and response schemas for Insurance Analysis (/insurance/*)."""

from typing import Optional
from pydantic import BaseModel, Field

from src.insurance.models import (
    GeneralInsuranceAnswerResponse,
    GeneralInsuranceQuestionRequest,
    InsuranceChatClearResponse,
    InsuranceChatRequest,
    InsuranceChatResponse,
    InsuranceChatTurn,
    PolicyAnalysisReport,
    PolicySuitabilityRequest,
    PolicySuitabilityResponse,
    UploadedPolicySummary,
)


class InsurancePolicyUploadJsonRequest(BaseModel):
    """Base64 PDF payload for browser-safe JSON upload without external multipart deps."""

    filename: str = Field(..., min_length=1, max_length=255)
    content_base64: str = Field(..., min_length=1)
    policy_name: Optional[str] = Field(default=None, max_length=180)
    insurer_name: Optional[str] = Field(default=None, max_length=180)
    policy_type: Optional[str] = Field(default=None, max_length=80)


class InsurancePolicyUploadResponse(BaseModel):
    """Result returned immediately after parsing and in-memory indexing a policy PDF."""

    success: bool = True
    policy: UploadedPolicySummary
    extracted_facts: dict[str, str] = Field(default_factory=dict)


class InsurancePolicyAnalyzeRequest(BaseModel):
    """Optional overrides when building the 11-section report."""

    use_ai: bool = Field(default=True, description="Whether to optionally request Gemini simple-English synthesis.")


class InsurancePolicyDeleteResponse(BaseModel):
    """Confirmation returned after removing an uploaded policy session from memory."""

    success: bool = True
    policy_id: str
    deleted: bool = True
    message: str


__all__ = [
    "GeneralInsuranceAnswerResponse",
    "GeneralInsuranceQuestionRequest",
    "InsuranceChatClearResponse",
    "InsuranceChatRequest",
    "InsuranceChatResponse",
    "InsuranceChatTurn",
    "InsurancePolicyAnalyzeRequest",
    "InsurancePolicyDeleteResponse",
    "InsurancePolicyUploadJsonRequest",
    "InsurancePolicyUploadResponse",
    "PolicyAnalysisReport",
    "PolicySuitabilityRequest",
    "PolicySuitabilityResponse",
    "UploadedPolicySummary",
]
