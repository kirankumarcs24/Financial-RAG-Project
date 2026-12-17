"""Unit tests for grounded regulatory generation and citation validation.

Tests multi-attribute validation, withdrawn-document safeguards, abstention logic,
and Gemini API error handling using offline mock fixtures.
"""

from typing import Any, Dict, List
import pytest

from config import settings
from src.generation.generator import RegulatoryGenerator
from src.generation.models import Citation, CitationValidationResult, RegulatoryAnswer
from src.generation.validator import CitationValidator
from src.retrieval.hybrid_retriever import RetrievedChunk


class MockGeminiClient:
    """Mock Gemini client simulating google.genai.Client for offline testing."""

    def __init__(self, response_text: str = "", raise_exc: Exception = None) -> None:
        self.response_text = response_text
        self.raise_exc = raise_exc
        self.models = self

    def generate_content(self, model: str, contents: str, config: Any = None) -> Any:
        if self.raise_exc:
            raise self.raise_exc

        class MockResponse:
            text = self.response_text

        return MockResponse()


@pytest.fixture
def sample_active_chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="rbi_kyc_commercial_banks_2025_c_0042",
        parent_chunk_id="rbi_kyc_commercial_banks_2025_p_0010",
        doc_id="rbi_kyc_commercial_banks_2025",
        node_id="rbi_kyc_node_42",
        regulator="RBI",
        title="Reserve Bank of India (Know Your Customer) Directions, 2025",
        reference_number="RBI/DoR/2024-25/112",
        status="active",
        section_path="Chapter IV / Customer Due Diligence / Section 15",
        clause="15(a)",
        level="clause",
        page_start=14,
        page_end=15,
        text="Banks shall carry out Customer Due Diligence (CDD) at the time of commencement of an account.",
        context_header="[Document: RBI KYC 2025 | Section: Chapter IV / Section 15]",
        full_content="Banks shall carry out Customer Due Diligence (CDD) at the time of commencement of an account.",
    )


@pytest.fixture
def sample_withdrawn_chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="rbi_kyc_md_2016_withdrawn_c_0012",
        parent_chunk_id="rbi_kyc_md_2016_withdrawn_p_0003",
        doc_id="rbi_kyc_md_2016_withdrawn",
        node_id="rbi_2016_node_12",
        regulator="RBI",
        title="Master Direction - Know Your Customer (KYC) Direction, 2016",
        reference_number="RBI/DBR/2015-16/18",
        status="withdrawn",
        section_path="Chapter III / Section 10",
        clause="10",
        level="clause",
        page_start=8,
        page_end=9,
        text="Simplified measures were applied for low risk customers under the 2016 Direction.",
        context_header="[Document: RBI KYC 2016 Withdrawn | Section: Chapter III]",
        full_content="Simplified measures were applied for low risk customers under the 2016 Direction.",
    )


def test_generation_module_import() -> None:
    """Verify all key generation components can be imported."""
    from src.generation import (
        Citation,
        CitationValidationResult,
        CitationValidator,
        RegulatoryAnswer,
        RegulatoryGenerator,
        build_generation_prompt,
    )
    assert RegulatoryGenerator is not None
    assert RegulatoryAnswer is not None
    assert CitationValidator is not None


def test_missing_api_key_error(sample_active_chunk: RetrievedChunk) -> None:
    """Missing GEMINI_API_KEY must return an explicit configuration error, not an abstention."""
    generator = RegulatoryGenerator(api_key="", client=None)
    generator.has_key = False
    generator.client = None

    answer = generator.generate_answer(
        question="What is the CDD requirement?",
        retrieved_chunks=[sample_active_chunk],
    )

    assert answer.error is not None
    assert "Missing GEMINI_API_KEY" in answer.error
    assert answer.abstained is False
    assert answer.is_fully_verified is False
    assert answer.answer == ""


def test_empty_retrieved_chunks_abstention() -> None:
    """Empty retrieval chunks must trigger model abstention."""
    mock_client = MockGeminiClient(response_text="Some answer")
    generator = RegulatoryGenerator(client=mock_client)

    answer = generator.generate_answer(
        question="What is the capital adequacy ratio?",
        retrieved_chunks=[],
    )

    assert answer.abstained is True
    assert answer.answer == settings.insufficient_evidence_message
    assert answer.abstention_reason == "No regulatory context chunks were provided or retrieved."
    assert answer.is_fully_verified is False
    assert len(answer.retrieved_chunk_ids) == 0


def test_model_abstention_on_insufficient_evidence(sample_active_chunk: RetrievedChunk) -> None:
    """Model returning the standard insufficient evidence message must be marked as abstained."""
    mock_client = MockGeminiClient(response_text=settings.insufficient_evidence_message)
    generator = RegulatoryGenerator(client=mock_client)

    answer = generator.generate_answer(
        question="What are the cryptocurrency regulations in LODR?",
        retrieved_chunks=[sample_active_chunk],
    )

    assert answer.abstained is True
    assert answer.answer == settings.insufficient_evidence_message
    assert "sufficient factual evidence" in answer.abstention_reason.lower()
    assert answer.is_fully_verified is False


def test_grounded_answer_with_valid_citations(sample_active_chunk: RetrievedChunk) -> None:
    """Valid grounded answer with matching citations must be fully verified."""
    response_text = (
        "Banks are required to perform Customer Due Diligence (CDD) when commencing an account "
        "[Citation: rbi_kyc_commercial_banks_2025_c_0042]."
    )
    mock_client = MockGeminiClient(response_text=response_text)
    generator = RegulatoryGenerator(client=mock_client)

    answer = generator.generate_answer(
        question="When must banks perform Customer Due Diligence?",
        retrieved_chunks=[sample_active_chunk],
    )

    assert answer.abstained is False
    assert answer.error is None
    assert answer.is_fully_verified is True
    assert len(answer.citations) == 1

    citation = answer.citations[0]
    assert citation.chunk_id == "rbi_kyc_commercial_banks_2025_c_0042"
    assert citation.is_valid is True
    assert citation.doc_id == "rbi_kyc_commercial_banks_2025"
    assert citation.regulator == "RBI"
    assert citation.page_start == 14
    assert citation.page_end == 15

    assert answer.citation_validation is not None
    assert answer.citation_validation.all_valid is True
    assert answer.citation_validation.total_citations == 1
    assert answer.citation_validation.valid_citations == 1
    assert answer.citation_validation.invalid_citations == 0


def test_hallucinated_chunk_id_detection(sample_active_chunk: RetrievedChunk) -> None:
    """A citation referencing a non-retrieved chunk ID must be flagged as hallucinated and invalid."""
    response_text = (
        "Identity must be verified using official documents "
        "[Citation: non_existent_chunk_9999]."
    )
    mock_client = MockGeminiClient(response_text=response_text)
    generator = RegulatoryGenerator(client=mock_client)

    answer = generator.generate_answer(
        question="What documents are needed?",
        retrieved_chunks=[sample_active_chunk],
    )

    assert answer.is_fully_verified is False
    assert answer.citation_validation.all_valid is False
    assert "non_existent_chunk_9999" in answer.citation_validation.hallucinated_chunk_ids
    assert answer.citations[0].is_valid is False
    assert "Hallucinated chunk ID" in answer.citations[0].validation_errors[0]


def test_metadata_mismatch_detection(sample_active_chunk: RetrievedChunk) -> None:
    """Citation claiming wrong doc_id or page range must fail validation with specific errors."""
    response_text = (
        "CDD must be conducted [Citation: rbi_kyc_commercial_banks_2025_c_0042 | doc_id=wrong_doc | pages=90-95]."
    )
    mock_client = MockGeminiClient(response_text=response_text)
    generator = RegulatoryGenerator(client=mock_client)

    answer = generator.generate_answer(
        question="What is the CDD process?",
        retrieved_chunks=[sample_active_chunk],
    )

    assert answer.is_fully_verified is False
    assert answer.citation_validation.all_valid is False
    assert answer.citation_validation.invalid_citations == 1
    
    citation = answer.citations[0]
    assert citation.is_valid is False
    assert any("doc_id mismatch" in err for err in citation.validation_errors)
    assert any("page range mismatch" in err for err in citation.validation_errors)


def test_withdrawn_document_safeguard_violation_no_disclaimer(sample_withdrawn_chunk: RetrievedChunk) -> None:
    """Citing a withdrawn chunk without naming the document and stating it is withdrawn fails validation."""
    response_text = (
        "Simplified measures can be applied for low risk accounts "
        "[Citation: rbi_kyc_md_2016_withdrawn_c_0012]."
    )
    mock_client = MockGeminiClient(response_text=response_text)
    generator = RegulatoryGenerator(client=mock_client)

    answer = generator.generate_answer(
        question="Can simplified measures be applied?",
        retrieved_chunks=[sample_withdrawn_chunk],
    )

    assert answer.is_fully_verified is False
    assert answer.citation_validation.all_valid is False
    assert len(answer.citation_validation.withdrawn_warnings) > 0
    # Must explicitly identify the withdrawn title/doc_id in warning
    assert "rbi_kyc_md_2016_withdrawn" in answer.citation_validation.withdrawn_warnings[0]
    assert sample_withdrawn_chunk.title in answer.citation_validation.withdrawn_warnings[0]


def test_withdrawn_document_safeguard_violation_generic_word_only(sample_withdrawn_chunk: RetrievedChunk) -> None:
    """Using a generic word without identifying the specific withdrawn document fails safeguard."""
    response_text = (
        "Historically this was allowed [Citation: rbi_kyc_md_2016_withdrawn_c_0012]."
    )
    mock_client = MockGeminiClient(response_text=response_text)
    generator = RegulatoryGenerator(client=mock_client)

    answer = generator.generate_answer(
        question="Was this allowed?",
        retrieved_chunks=[sample_withdrawn_chunk],
    )

    assert answer.is_fully_verified is False
    assert answer.citations[0].is_valid is False
    assert any("Withdrawn document safeguard violation" in err for err in answer.citations[0].validation_errors)


def test_withdrawn_document_safeguard_compliant(sample_withdrawn_chunk: RetrievedChunk) -> None:
    """Citing a withdrawn document while explicitly identifying it and its withdrawn status is valid."""
    response_text = (
        "Under the Master Direction - Know Your Customer (KYC) Direction, 2016 (rbi_kyc_md_2016_withdrawn), "
        "which is a withdrawn regulation and not current law, simplified measures were permitted for low risk customers "
        "[Citation: rbi_kyc_md_2016_withdrawn_c_0012]."
    )
    mock_client = MockGeminiClient(response_text=response_text)
    generator = RegulatoryGenerator(client=mock_client)

    answer = generator.generate_answer(
        question="What did the 2016 KYC direction specify?",
        retrieved_chunks=[sample_withdrawn_chunk],
    )

    assert answer.citations[0].is_valid is True
    assert answer.citation_validation.all_valid is True
    assert answer.is_fully_verified is True
    # The advisory warning must still exist to alert downstream consumers
    assert len(answer.citation_validation.withdrawn_warnings) > 0


def test_gemini_api_exception_handling(sample_active_chunk: RetrievedChunk) -> None:
    """Runtime exceptions during Gemini API calls must return structured error response."""
    mock_client = MockGeminiClient(raise_exc=RuntimeError("Google GenAI Rate limit 429"))
    generator = RegulatoryGenerator(client=mock_client, base_backoff_seconds=0.0)

    answer = generator.generate_answer(
        question="What is CDD?",
        retrieved_chunks=[sample_active_chunk],
    )

    assert answer.error is not None
    assert "Rate limit 429" in answer.error
    assert answer.abstained is False
    assert answer.is_fully_verified is False


def test_pydantic_schema_serialization(sample_active_chunk: RetrievedChunk) -> None:
    """Verify RegulatoryAnswer can be serialized to and from dict/json."""
    val_result = CitationValidationResult(
        total_citations=1,
        valid_citations=1,
        invalid_citations=0,
        all_valid=True,
        is_fully_verified=True,
    )
    answer = RegulatoryAnswer(
        question="Test query?",
        answer="Grounded answer text [Citation: rbi_kyc_commercial_banks_2025_c_0042].",
        citations=[
            Citation(
                chunk_id="rbi_kyc_commercial_banks_2025_c_0042",
                doc_id="rbi_kyc_commercial_banks_2025",
                regulator="RBI",
                title="RBI KYC 2025",
                section_path="Section 1",
                page_start=14,
                page_end=15,
                status="active",
                inline_tag="[Citation: rbi_kyc_commercial_banks_2025_c_0042]",
                is_valid=True,
            )
        ],
        abstained=False,
        is_fully_verified=True,
        citation_validation=val_result,
        retrieved_chunk_ids=["rbi_kyc_commercial_banks_2025_c_0042"],
        model_name="gemini-3.8-flash",
    )

    dumped_dict = answer.model_dump()
    assert dumped_dict["question"] == "Test query?"
    assert dumped_dict["is_fully_verified"] is True
    assert len(dumped_dict["citations"]) == 1

    json_str = answer.model_dump_json()
    assert "rbi_kyc_commercial_banks_2025_c_0042" in json_str


def test_prompt_whitelist_integrity(sample_active_chunk: RetrievedChunk) -> None:
    """Verify that build_generation_prompt includes strictly retrieved chunk IDs in whitelist."""
    from src.generation.prompts import build_generation_prompt, REGULATORY_SYSTEM_INSTRUCTION

    chunk2 = RetrievedChunk(
        chunk_id="sebi_lodr_master_circular_2024#c2",
        parent_chunk_id="sebi_lodr_master_circular_2024#p1",
        doc_id="sebi_lodr_master_circular_2024",
        node_id="node_sebi_2",
        regulator="SEBI",
        title="SEBI LODR Circular 2024",
        reference_number="SEBI/2024/0155",
        status="active",
        section_path="Chapter I",
        clause="2",
        level="clause",
        page_start=1,
        page_end=3,
        text="Listed entities must comply with uniform listing agreement.",
        context_header="[Document: SEBI LODR 2024 | Chapter I]",
        full_content="Listed entities must comply with uniform listing agreement.",
        parent_context="Preamble and broad governance provisions under parent chunk p1.",
    )

    prompt = build_generation_prompt(
        question="What are the secretarial audit rules?",
        retrieved_chunks=[sample_active_chunk, chunk2],
    )

    # 1. Only retrieved chunk IDs appear in the permitted whitelist
    assert "'rbi_kyc_commercial_banks_2025_c_0042'" in prompt
    assert "'sebi_lodr_master_circular_2024#c2'" in prompt

    # 2. Parent context does NOT introduce parent chunk IDs into permitted whitelist
    assert "'sebi_lodr_master_circular_2024#p1'" not in prompt
    assert "'rbi_kyc_commercial_banks_2025_p_0010'" not in prompt

    # 3. Unretrieved chunks (like #c4) do not appear in permitted whitelist
    assert "'sebi_lodr_master_circular_2024#c4'" not in prompt

    # 4. Prompt explicitly forbids invented, extrapolated, or guessed IDs
    assert "PERMITTED CHUNK IDS FOR CITATIONS (STRICT WHITELIST)" in prompt
    assert "Do NOT invent, extrapolate, or guess any other chunk IDs" in prompt

    # 5. System instructions contain strict negative constraints
    assert "STRICT WHITELIST RULE" in REGULATORY_SYSTEM_INSTRUCTION
    assert "PROHIBITION ON FABRICATED IDS" in REGULATORY_SYSTEM_INSTRUCTION
    assert "PARENT CONTEXT ATTRIBUTION" in REGULATORY_SYSTEM_INSTRUCTION


def test_hallucination_rejection_and_partial_verification(sample_active_chunk: RetrievedChunk) -> None:
    """Verify that validator rejects unretrieved chunk IDs and flags answer as partially verified."""
    mock_response = (
        "Banks must conduct CDD [Citation: rbi_kyc_commercial_banks_2025_c_0042]. "
        "Also secretarial audit is required [Citation: sebi_lodr_master_circular_2024#c4]."
    )
    mock_client = MockGeminiClient(response_text=mock_response)
    generator = RegulatoryGenerator(client=mock_client)

    answer = generator.generate_answer(
        question="What are KYC and secretarial audit requirements?",
        retrieved_chunks=[sample_active_chunk],  # Only sample_active_chunk is retrieved
    )

    # Must NOT be fully verified due to hallucinated chunk ID
    assert answer.is_fully_verified is False
    assert answer.citation_validation.all_valid is False
    assert answer.citation_validation.valid_citations == 1
    assert answer.citation_validation.invalid_citations == 1
    assert "sebi_lodr_master_circular_2024#c4" in answer.citation_validation.hallucinated_chunk_ids
    assert any("sebi_lodr_master_circular_2024#c4" in w for w in answer.warnings)

    # Valid citation is preserved
    valid_cites = [c for c in answer.citations if c.is_valid]
    assert len(valid_cites) == 1
    assert valid_cites[0].chunk_id == "rbi_kyc_commercial_banks_2025_c_0042"

    # Invalid citation is flagged
    invalid_cites = [c for c in answer.citations if not c.is_valid]
    assert len(invalid_cites) == 1
    assert invalid_cites[0].chunk_id == "sebi_lodr_master_circular_2024#c4"
    assert "Hallucinated chunk ID" in invalid_cites[0].validation_errors[0]


class MockMultiCallGeminiClient:
    """Mock Gemini client supporting sequential outcomes (exceptions or text responses) per call."""

    def __init__(self, sequence: List[Any]) -> None:
        self.sequence = list(sequence)
        self.call_count = 0
        self.models = self

    def generate_content(self, model: str, contents: str, config: Any = None) -> Any:
        if self.call_count < len(self.sequence):
            outcome = self.sequence[self.call_count]
        else:
            outcome = self.sequence[-1]
        self.call_count += 1

        if isinstance(outcome, Exception):
            raise outcome

        class MockResponse:
            text = outcome

        return MockResponse()


class DummyAPIError(Exception):
    """Custom exception with HTTP status code attribute simulating google.genai.errors.APIError."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(f"{code} {message}")
        self.code = code
        self.message = message


def test_is_transient_error_classification() -> None:
    """Verify is_transient_error correctly classifies retryable and non-retryable conditions."""
    from src.generation.generator import is_transient_error

    # Transient: HTTP 503 UNAVAILABLE / high demand
    assert is_transient_error(DummyAPIError(503, "This model is currently experiencing high demand.")) is True
    # Transient: HTTP 429 RESOURCE_EXHAUSTED / rate limits
    assert is_transient_error(DummyAPIError(429, "Resource has been exhausted (rate limit).")) is True
    # Transient: HTTP 502 / 504 gateway errors
    assert is_transient_error(DummyAPIError(502, "Bad Gateway")) is True
    assert is_transient_error(DummyAPIError(504, "Gateway Timeout")) is True
    # Transient: standard socket and timeout errors
    assert is_transient_error(TimeoutError("Request timed out")) is True
    assert is_transient_error(ConnectionResetError("Connection reset by peer")) is True
    assert is_transient_error(RuntimeError("503 UNAVAILABLE: high demand")) is True

    # Non-transient: HTTP 400 Bad Request / INVALID_ARGUMENT
    assert is_transient_error(DummyAPIError(400, "INVALID_ARGUMENT: Invalid model name")) is False
    # Non-transient: HTTP 401 UNAUTHENTICATED / Invalid API Key
    assert is_transient_error(DummyAPIError(401, "API_KEY_INVALID: API key not valid")) is False
    # Non-transient: HTTP 403 PERMISSION_DENIED
    assert is_transient_error(DummyAPIError(403, "PERMISSION_DENIED: Access forbidden")) is False
    # Non-transient: HTTP 404 NOT_FOUND
    assert is_transient_error(DummyAPIError(404, "NOT_FOUND: models/unknown not found")) is False
    # Non-transient: internal programming errors
    assert is_transient_error(ValueError("Invalid argument format")) is False
    assert is_transient_error(TypeError("Unexpected type")) is False


def test_sanitize_error_message() -> None:
    """Verify API keys and sensitive tokens are completely scrubbed from error messages."""
    from src.generation.generator import sanitize_error_message

    test_key = "AIzaSyTestSecret1234567890abcdef12345"
    raw_error = f"Request to https://generativelanguage.googleapis.com?key={test_key} failed: 503 UNAVAILABLE"

    sanitized = sanitize_error_message(raw_error, api_key=test_key)
    assert test_key not in sanitized
    assert "[REDACTED" in sanitized

    # Clean message should be preserved
    clean = "503 UNAVAILABLE: Model is busy."
    assert sanitize_error_message(clean) == clean


def test_transient_error_retry_success(sample_active_chunk: RetrievedChunk) -> None:
    """A transient 503 on first attempt must succeed on retry 1 with exponential backoff delay recorded."""
    valid_text = (
        "Banks must conduct CDD at account commencement "
        "[Citation: rbi_kyc_commercial_banks_2025_c_0042]."
    )
    mock_client = MockMultiCallGeminiClient([
        DummyAPIError(503, "This model is currently experiencing high demand"),
        valid_text,
    ])

    recorded_delays: List[float] = []

    def mock_sleep(seconds: float) -> None:
        recorded_delays.append(seconds)

    generator = RegulatoryGenerator(
        client=mock_client,
        max_retries=2,
        base_backoff_seconds=1.0,
        jitter_ratio=0.0,
        sleep_fn=mock_sleep,
    )

    answer = generator.generate_answer(
        question="When is CDD required?",
        retrieved_chunks=[sample_active_chunk],
    )

    # 1. Verification of retry attempts and delays
    assert mock_client.call_count == 2  # initial attempt + 1 retry
    assert recorded_delays == [1.0]      # first backoff delay = 1.0s

    # 2. Answer successfully produced on retry
    assert answer.error is None
    assert answer.abstained is False
    assert answer.is_fully_verified is True
    assert len(answer.citations) == 1
    assert answer.citations[0].chunk_id == "rbi_kyc_commercial_banks_2025_c_0042"


def test_transient_error_exhausts_retries(sample_active_chunk: RetrievedChunk) -> None:
    """A persistent 503 must exhaust exactly 2 retries (3 calls total) and preserve retrieved chunks."""
    err = DummyAPIError(503, "This model is currently experiencing high demand")
    mock_client = MockMultiCallGeminiClient([err, err, err, err])

    recorded_delays: List[float] = []

    def mock_sleep(seconds: float) -> None:
        recorded_delays.append(seconds)

    generator = RegulatoryGenerator(
        client=mock_client,
        max_retries=2,
        base_backoff_seconds=1.0,
        jitter_ratio=0.0,
        sleep_fn=mock_sleep,
    )

    answer = generator.generate_answer(
        question="When is CDD required?",
        retrieved_chunks=[sample_active_chunk],
    )

    # 1. Total attempts must be 1 initial + 2 retries = 3 calls
    assert mock_client.call_count == 3
    # 2. Exponential backoff: 1.0s on retry 1, 2.0s on retry 2
    assert recorded_delays == [1.0, 2.0]

    # 3. Informative error message and warnings
    assert answer.error is not None
    assert "temporarily unavailable after 2 retries" in answer.error
    assert "high demand" in answer.error
    assert any("temporary AI model unavailability" in w for w in answer.warnings)

    # 4. Retrieved evidence chunks are preserved
    assert answer.retrieved_chunk_ids == ["rbi_kyc_commercial_banks_2025_c_0042"]
    assert answer.abstained is False
    assert answer.is_fully_verified is False


def test_non_retryable_auth_error_aborts_immediately(sample_active_chunk: RetrievedChunk) -> None:
    """Authentication or invalid key errors (HTTP 401/403) must abort immediately with 0 retries."""
    auth_err = DummyAPIError(401, "API_KEY_INVALID: The provided API key is expired or invalid")
    mock_client = MockMultiCallGeminiClient([auth_err, auth_err])

    recorded_delays: List[float] = []

    generator = RegulatoryGenerator(
        client=mock_client,
        max_retries=2,
        base_backoff_seconds=1.0,
        jitter_ratio=0.0,
        sleep_fn=lambda s: recorded_delays.append(s),
    )

    answer = generator.generate_answer(
        question="When is CDD required?",
        retrieved_chunks=[sample_active_chunk],
    )

    # Must abort on the initial attempt: exactly 1 call, 0 retries, 0 sleep delays
    assert mock_client.call_count == 1
    assert recorded_delays == []
    assert answer.error is not None
    assert "Gemini API call failed" in answer.error
    assert "API_KEY_INVALID" in answer.error
    # Retrieved chunks are preserved even on auth failure
    assert answer.retrieved_chunk_ids == ["rbi_kyc_commercial_banks_2025_c_0042"]


def test_non_retryable_invalid_argument_aborts_immediately(sample_active_chunk: RetrievedChunk) -> None:
    """Invalid parameter / 400 Bad Request errors must abort immediately with 0 retries."""
    arg_err = DummyAPIError(400, "INVALID_ARGUMENT: Unknown model configuration option")
    mock_client = MockMultiCallGeminiClient([arg_err, arg_err])

    recorded_delays: List[float] = []

    generator = RegulatoryGenerator(
        client=mock_client,
        max_retries=2,
        base_backoff_seconds=1.0,
        jitter_ratio=0.0,
        sleep_fn=lambda s: recorded_delays.append(s),
    )

    answer = generator.generate_answer(
        question="When is CDD required?",
        retrieved_chunks=[sample_active_chunk],
    )

    # Exactly 1 call, 0 retries, no delay
    assert mock_client.call_count == 1
    assert recorded_delays == []
    assert answer.error is not None
    assert "INVALID_ARGUMENT" in answer.error


def test_api_key_redacted_in_generator_error(sample_active_chunk: RetrievedChunk) -> None:
    """If an exception contains an API key, the generator must redact it before returning."""
    fake_key = "AIzaSySecretApiKeyForRegulatoryTesting1234"
    leaky_err = RuntimeError(f"Failed to connect to backend with key={fake_key}: 503 UNAVAILABLE")
    mock_client = MockMultiCallGeminiClient([leaky_err, leaky_err, leaky_err])

    generator = RegulatoryGenerator(
        api_key=fake_key,
        client=mock_client,
        max_retries=1,
        base_backoff_seconds=0.0,
    )

    answer = generator.generate_answer(
        question="When is CDD required?",
        retrieved_chunks=[sample_active_chunk],
    )

    assert answer.error is not None
    assert fake_key not in answer.error
    assert "[REDACTED" in answer.error


def test_consolidated_single_answer_from_multiple_passages() -> None:
    """Multiple retrieved chunks must yield one consolidated answer with unified citations."""
    from src.generation.prompts import REGULATORY_SYSTEM_INSTRUCTION, build_generation_prompt

    chunks = [
        RetrievedChunk(
            chunk_id=f"rbi_kyc_commercial_banks_2025#c{i}",
            parent_chunk_id="rbi_kyc_commercial_banks_2025#p10",
            doc_id="rbi_kyc_commercial_banks_2025",
            node_id=f"node_{i}",
            regulator="RBI",
            title="Reserve Bank of India (Commercial Banks – Know Your Customer) Directions, 2025",
            reference_number="RBI/DOR/2025-26/169",
            status="active",
            section_path=f"Chapter III > Section {i}",
            clause=str(i),
            level="clause",
            page_start=10 + i,
            page_end=10 + i,
            text=f"Requirement {i}: Regulated entities must verify customer identity and records.",
            context_header=f"[Document: RBI KYC 2025 | Clause {i}]",
            full_content=f"Requirement {i}: Regulated entities must verify customer identity and records.",
        )
        for i in range(1, 4)
    ]

    prompt = build_generation_prompt("What are the KYC requirements?", chunks)
    assert "Synthesize ONE single consolidated, coherent answer" in prompt
    assert "Do NOT write separate answers for each passage" in prompt
    assert "ONE CONSOLIDATED ANSWER" in REGULATORY_SYSTEM_INSTRUCTION

    consolidated_text = (
        "Banks must verify customer identity and maintain up-to-date KYC records across onboarding and monitoring.\n\n"
        "### Core Requirements\n"
        "1. Verify customer identity before opening an account [Citation: rbi_kyc_commercial_banks_2025#c1].\n"
        "2. Conduct ongoing due diligence and transaction monitoring [Citation: rbi_kyc_commercial_banks_2025#c2].\n"
        "3. Preserve verified records for statutory retention periods [Citation: rbi_kyc_commercial_banks_2025#c3]."
    )
    mock_client = MockGeminiClient(response_text=consolidated_text)
    generator = RegulatoryGenerator(client=mock_client)

    answer = generator.generate_answer("What are the KYC requirements?", chunks)

    assert answer.error is None
    assert answer.abstained is False
    assert answer.is_fully_verified is True
    assert answer.answer.startswith("Banks must verify customer identity")
    assert len(answer.citations) == 3
    assert {c.chunk_id for c in answer.citations} == {
        "rbi_kyc_commercial_banks_2025#c1",
        "rbi_kyc_commercial_banks_2025#c2",
        "rbi_kyc_commercial_banks_2025#c3",
    }
    assert answer.retrieved_chunk_ids == [
        "rbi_kyc_commercial_banks_2025#c1",
        "rbi_kyc_commercial_banks_2025#c2",
        "rbi_kyc_commercial_banks_2025#c3",
    ]


def test_429_rate_limit_retries_and_recovers(sample_active_chunk: RetrievedChunk) -> None:
    """HTTP 429 rate-limit error must retry with backoff and succeed if subsequent attempt passes."""
    valid_text = "Banks must perform CDD [Citation: rbi_kyc_commercial_banks_2025_c_0042]."
    mock_client = MockMultiCallGeminiClient([
        DummyAPIError(429, "RESOURCE_EXHAUSTED: Rate limit exceeded"),
        DummyAPIError(429, "RESOURCE_EXHAUSTED: Rate limit exceeded"),
        valid_text,
    ])
    recorded_delays: List[float] = []
    generator = RegulatoryGenerator(
        client=mock_client,
        max_retries=2,
        base_backoff_seconds=1.0,
        jitter_ratio=0.0,
        sleep_fn=lambda s: recorded_delays.append(s),
    )

    answer = generator.generate_answer("When is CDD required?", [sample_active_chunk])

    assert mock_client.call_count == 3
    assert recorded_delays == [1.0, 2.0]
    assert answer.error is None
    assert answer.is_fully_verified is True


def test_timeout_error_retries_and_preserves_evidence(sample_active_chunk: RetrievedChunk) -> None:
    """Network TimeoutError must retry twice then return error while preserving retrieved evidence."""
    timeout_err = TimeoutError("The read operation timed out")
    mock_client = MockMultiCallGeminiClient([timeout_err, timeout_err, timeout_err])
    recorded_delays: List[float] = []
    generator = RegulatoryGenerator(
        client=mock_client,
        max_retries=2,
        base_backoff_seconds=0.5,
        jitter_ratio=0.0,
        sleep_fn=lambda s: recorded_delays.append(s),
    )

    answer = generator.generate_answer("When is CDD required?", [sample_active_chunk])

    assert mock_client.call_count == 3
    assert recorded_delays == [0.5, 1.0]
    assert answer.error is not None
    assert "temporarily unavailable after 2 retries" in answer.error
    assert answer.answer == ""
    assert answer.abstained is False
    assert answer.retrieved_chunk_ids == ["rbi_kyc_commercial_banks_2025_c_0042"]


def test_not_found_model_config_error_aborts_without_retry(sample_active_chunk: RetrievedChunk) -> None:
    """HTTP 404 NOT_FOUND (retired/invalid model config) must fail fast with 0 retries."""
    not_found_err = DummyAPIError(404, "NOT_FOUND: models/unknown-model is not found")
    mock_client = MockMultiCallGeminiClient([not_found_err, not_found_err])
    recorded_delays: List[float] = []
    generator = RegulatoryGenerator(
        client=mock_client,
        max_retries=2,
        base_backoff_seconds=1.0,
        jitter_ratio=0.0,
        sleep_fn=lambda s: recorded_delays.append(s),
    )

    answer = generator.generate_answer("When is CDD required?", [sample_active_chunk])

    assert mock_client.call_count == 1
    assert recorded_delays == []
    assert answer.error is not None
    assert "404" in answer.error
    assert answer.retrieved_chunk_ids == ["rbi_kyc_commercial_banks_2025_c_0042"]


def test_client_receives_http_timeout_options(monkeypatch: pytest.MonkeyPatch) -> None:
    """RegulatoryGenerator must pass configured timeout (in ms) via HttpOptions to genai.Client."""
    captured: Dict[str, Any] = {}

    class DummyClient:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

    monkeypatch.setattr("src.generation.generator.genai.Client", DummyClient)
    gen = RegulatoryGenerator(api_key="test-key-value", timeout_seconds=45.0)
    assert gen.has_key is True
    assert captured["api_key"] == "test-key-value"
    assert captured["http_options"].timeout == 45000


def test_fallback_model_used_when_primary_exhausts_503(sample_active_chunk: RetrievedChunk) -> None:
    """When primary model exhausts transient 503 retries, configured fallback model succeeds."""
    valid_text = "Banks must perform CDD [Citation: rbi_kyc_commercial_banks_2025_c_0042]."
    err_503 = DummyAPIError(503, "This model is currently experiencing high demand")
    mock_client = MockMultiCallGeminiClient([err_503, err_503, valid_text])

    generator = RegulatoryGenerator(
        model_name="gemini-3.5-flash",
        client=mock_client,
        max_retries=1,
        base_backoff_seconds=0.0,
        fallback_models=["gemini-3.6-flash"],
        sleep_fn=lambda _: None,
    )

    answer = generator.generate_answer("When is CDD required?", [sample_active_chunk])

    assert mock_client.call_count == 3  # 2 primary attempts + 1 fallback attempt
    assert answer.error is None
    assert answer.is_fully_verified is True
    assert answer.model_name == "gemini-3.6-flash"


def test_exponential_backoff_with_jitter_and_max_retry_cap(sample_active_chunk: RetrievedChunk) -> None:
    """Jitter adds bounded extra delay and max_retries is strictly capped at 2."""
    err_503 = DummyAPIError(503, "UNAVAILABLE")
    mock_client = MockMultiCallGeminiClient([err_503, err_503, err_503, err_503, err_503])
    recorded_delays: List[float] = []

    generator = RegulatoryGenerator(
        client=mock_client,
        max_retries=5,  # must be capped at 2 retries after initial attempt
        base_backoff_seconds=1.0,
        jitter_ratio=0.2,
        jitter_fn=lambda base: base * 0.1,
        sleep_fn=lambda s: recorded_delays.append(s),
    )

    answer = generator.generate_answer("When is CDD required?", [sample_active_chunk])

    assert generator.max_retries == 2
    assert mock_client.call_count == 3
    assert recorded_delays == [pytest.approx(1.1), pytest.approx(2.2)]
    assert answer.retry_attempts == 2
    assert answer.generation_time_ms is not None and answer.generation_time_ms >= 0.0


def test_respects_api_suggested_retry_delay_bounded(sample_active_chunk: RetrievedChunk) -> None:
    """429 API retry hints (e.g. 'Please retry in 3.5s') are honored up to max_retry_delay_seconds."""
    valid_text = "Banks must perform CDD [Citation: rbi_kyc_commercial_banks_2025_c_0042]."
    err_429 = DummyAPIError(429, "RESOURCE_EXHAUSTED: Quota exceeded. Please retry in 3.5s.")
    mock_client = MockMultiCallGeminiClient([err_429, valid_text])
    recorded_delays: List[float] = []

    generator = RegulatoryGenerator(
        client=mock_client,
        max_retries=2,
        base_backoff_seconds=1.0,
        jitter_ratio=0.0,
        max_retry_delay_seconds=10.0,
        sleep_fn=lambda s: recorded_delays.append(s),
    )

    answer = generator.generate_answer("When is CDD required?", [sample_active_chunk])

    assert mock_client.call_count == 2
    assert recorded_delays == [pytest.approx(3.5)]
    assert answer.error is None
    assert answer.retry_attempts == 1


def test_single_flight_prevents_concurrent_duplicate_retry_loops(
    sample_active_chunk: RetrievedChunk,
) -> None:
    """Concurrent identical generation calls share one execution instead of spawning duplicate retry loops."""
    import concurrent.futures
    import threading

    started = threading.Event()
    release = threading.Event()

    class SlowMockClient:
        def __init__(self) -> None:
            self.call_count = 0
            self.models = self

        def generate_content(self, model: str, contents: str, config: Any = None) -> Any:
            self.call_count += 1
            started.set()
            release.wait(timeout=3.0)

            class Resp:
                text = "Banks must perform CDD [Citation: rbi_kyc_commercial_banks_2025_c_0042]."

            return Resp()

    slow_client = SlowMockClient()
    generator = RegulatoryGenerator(client=slow_client)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(generator.generate_answer, "When is CDD required?", [sample_active_chunk])
        assert started.wait(timeout=2.0)
        f2 = pool.submit(generator.generate_answer, "When is CDD required?", [sample_active_chunk])
        # Give thread 2 a moment to attach to the in-flight entry
        import time as _t
        _t.sleep(0.05)
        release.set()
        res1 = f1.result(timeout=5.0)
        res2 = f2.result(timeout=5.0)

    assert slow_client.call_count == 1
    assert res1.answer == res2.answer
    assert res1.is_fully_verified is True
    assert res2.is_fully_verified is True


def test_total_timeout_budget_stops_unbounded_retries(
    sample_active_chunk: RetrievedChunk,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When elapsed time approaches total_timeout_seconds, retries stop cleanly instead of hanging."""
    fake_clock = [0.0]

    def mock_monotonic() -> float:
        return fake_clock[0]

    class SlowTimeoutClient:
        def __init__(self) -> None:
            self.call_count = 0
            self.models = self

        def generate_content(self, model: str, contents: str, config: Any = None) -> Any:
            self.call_count += 1
            fake_clock[0] += 18.0  # simulate an 18s timeout per attempt
            raise TimeoutError("504 DEADLINE_EXCEEDED")

    monkeypatch.setattr("src.generation.generator.time.monotonic", mock_monotonic)
    slow_client = SlowTimeoutClient()
    generator = RegulatoryGenerator(
        client=slow_client,
        max_retries=2,
        base_backoff_seconds=1.0,
        jitter_ratio=0.0,
        timeout_seconds=18.0,
        total_timeout_seconds=38.0,
        sleep_fn=lambda d: fake_clock.__setitem__(0, fake_clock[0] + d),
    )

    answer = generator.generate_answer("When is CDD required?", [sample_active_chunk])

    # Attempt 1 (18s) -> sleep 1s (19s) -> Attempt 2 (37s) -> remaining=1s (<3s), so stops cleanly!
    assert slow_client.call_count == 2
    assert answer.error is not None
    assert answer.retrieved_chunk_ids == ["rbi_kyc_commercial_banks_2025_c_0042"]


def test_long_daily_quota_retry_delay_skips_useless_sleep(sample_active_chunk: RetrievedChunk) -> None:
    """When API reports a multi-hour daily quota retryDelay (>60s), skip sleeping and fail fast."""
    daily_quota_err = DummyAPIError(
        429,
        "RESOURCE_EXHAUSTED: Generate content requests per day limit exceeded. Please retry in 3600s.",
    )
    mock_client = MockMultiCallGeminiClient([daily_quota_err, daily_quota_err])
    recorded_delays: List[float] = []

    generator = RegulatoryGenerator(
        client=mock_client,
        max_retries=2,
        sleep_fn=lambda s: recorded_delays.append(s),
    )
    answer = generator.generate_answer("When is CDD required?", [sample_active_chunk])

    assert mock_client.call_count == 1
    assert recorded_delays == []
    assert answer.error is not None
    assert answer.retrieved_chunk_ids == ["rbi_kyc_commercial_banks_2025_c_0042"]


def test_fallback_failure_records_combined_error_and_last_model(
    sample_active_chunk: RetrievedChunk,
) -> None:
    """When primary hits 429 daily quota and fallback hits 503, model_name and error record both accurately."""
    err_429 = DummyAPIError(
        429,
        "RESOURCE_EXHAUSTED: Free tier daily quota exceeded. Please retry in 3600s.",
    )
    err_503 = DummyAPIError(503, "UNAVAILABLE: high demand")
    mock_client = MockMultiCallGeminiClient([err_429, err_503])

    generator = RegulatoryGenerator(
        model_name="gemini-3.5-flash",
        client=mock_client,
        max_retries=2,
        fallback_models=["gemini-3.5-flash-lite"],
        sleep_fn=lambda _: None,
    )
    answer = generator.generate_answer("When is CDD required?", [sample_active_chunk])

    assert mock_client.call_count == 2
    assert answer.model_name == "gemini-3.5-flash-lite"
    assert answer.error is not None
    assert "gemini-3.5-flash:" in answer.error
    assert "429" in answer.error
    assert "gemini-3.5-flash-lite:" in answer.error
    assert "503" in answer.error
    assert answer.retrieved_chunk_ids == ["rbi_kyc_commercial_banks_2025_c_0042"]


def test_explicit_empty_or_whitespace_api_key_treated_as_missing(
    sample_active_chunk: RetrievedChunk,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Explicitly blank or whitespace-only GEMINI_API_KEY must be treated as missing."""
    monkeypatch.setenv("GEMINI_API_KEY", "   ")
    monkeypatch.setenv("GOOGLE_API_KEY", "")

    gen_from_env = RegulatoryGenerator()
    assert gen_from_env.has_key is False
    assert gen_from_env.client is None

    # Explicit api_key="" must NOT fall back to settings.gemini_api_key
    gen_explicit_empty = RegulatoryGenerator(api_key="")
    assert gen_explicit_empty.has_key is False
    assert gen_explicit_empty.client is None

    answer = gen_explicit_empty.generate_answer("What is CDD?", [sample_active_chunk])
    assert answer.error is not None
    assert "Missing GEMINI_API_KEY" in answer.error
    assert answer.abstained is False


def test_model_name_reads_from_gemini_model_name_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """GEMINI_MODEL_NAME environment variable must configure RegulatoryGenerator.model_name."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("GEMINI_MODEL_NAME", "gemini-3.6-flash")

    gen = RegulatoryGenerator()
    assert gen.model_name == "gemini-3.6-flash"


def test_sanitize_error_message_redacts_headers_and_tokens() -> None:
    """Error sanitization must scrub x-goog-api-key headers, Bearer tokens, and query keys."""
    from src.generation.generator import sanitize_error_message

    dummy_aiza = "AIzaSyDummyKeyValueForRedactionCheck12345"
    raw = (
        f"Header x-goog-api-key: {dummy_aiza}; "
        "Authorization: Bearer tok-secret-99999; "
        "url=https://example.test?api_key=dummy_param_secret"
    )
    cleaned = sanitize_error_message(raw, api_key=dummy_aiza)
    assert dummy_aiza not in cleaned
    assert "tok-secret-99999" not in cleaned
    assert "dummy_param_secret" not in cleaned
    assert "[REDACTED" in cleaned


def test_simple_english_prompt_structure_and_rules(sample_active_chunk: RetrievedChunk) -> None:
    """Prompts must require simple English headings, plain term explanations, and strict grounding."""
    from src.generation.prompts import REGULATORY_SYSTEM_INSTRUCTION, build_generation_prompt

    for required in (
        "no legal, regulatory, or financial background",
        "### Simple answer",
        "### What this means",
        "### What you need to know",
        "### Example",
        "### Source",
        "Illustrative example (not an official regulatory requirement)",
        "NEVER repeat the user's question",
        "WITHDRAWN REGULATORY SAFEGUARD",
    ):
        assert required in REGULATORY_SYSTEM_INSTRUCTION

    assert (
        settings.insufficient_evidence_message
        == "I could not find enough information in the available official documents to answer this confidently."
    )
    assert settings.insufficient_evidence_message in REGULATORY_SYSTEM_INSTRUCTION

    prompt = build_generation_prompt("What documents does a bank need?", [sample_active_chunk])
    for required_prompt in (
        "### Simple answer",
        "### What this means",
        "### What you need to know",
        "### Source",
        "explain technical terms plainly",
        "PERMITTED CHUNK IDS FOR CITATIONS (STRICT WHITELIST)",
    ):
        assert required_prompt in prompt


def test_structured_simple_english_answer_preserves_citations_and_validation(
    sample_active_chunk: RetrievedChunk,
) -> None:
    """Structured plain-English answer must preserve verified citations and page metadata."""
    structured = (
        "### Simple answer\n"
        "A bank must verify who a customer is before opening a new account "
        "[Citation: rbi_kyc_commercial_banks_2025_c_0042].\n\n"
        "### What this means\n"
        "Customer Due Diligence (CDD) simply means checking official identity documents so banks know "
        "who they are doing business with [Citation: rbi_kyc_commercial_banks_2025_c_0042].\n\n"
        "### What you need to know\n"
        "- Banks must check customer identity at the start of any account-based relationship "
        "[Citation: rbi_kyc_commercial_banks_2025_c_0042].\n\n"
        "### Example\n"
        "Illustrative example (not an official regulatory requirement): When you open a savings account, "
        "the bank checks your official ID before activating full services.\n\n"
        "### Source\n"
        "- Reserve Bank of India, RBI KYC Directions 2025, Chapter IV / Section 15 (Active), Pages 14-15 "
        "[Citation: rbi_kyc_commercial_banks_2025_c_0042]."
    )
    mock_client = MockGeminiClient(response_text=structured)
    generator = RegulatoryGenerator(api_key="dummy-key", client=mock_client)
    result = generator.generate_answer("What does a bank check when opening an account?", [sample_active_chunk])

    assert result.abstained is False
    assert result.is_fully_verified is True
    assert len(result.citations) >= 4
    assert all(c.is_valid for c in result.citations)
    assert result.citations[0].page_start == 14
    assert result.citations[0].page_end == 15


def test_simple_english_withdrawn_safeguard_enforced_in_prose(
    sample_withdrawn_chunk: RetrievedChunk,
) -> None:
    """Withdrawn rules formatted in simple English must explicitly state superseded/withdrawn status."""
    cid = sample_withdrawn_chunk.chunk_id
    unsafe_simple = (
        "### Simple answer\n"
        f"Simplified checks apply when opening small accounts [Citation: {cid}].\n\n"
        "### Source\n"
        f"- Reserve Bank of India (Page 10) [Citation: {cid}]."
    )
    mock_unsafe = MockGeminiClient(response_text=unsafe_simple)
    gen_unsafe = RegulatoryGenerator(api_key="dummy-key", client=mock_unsafe)
    res_unsafe = gen_unsafe.generate_answer("What simplified checks exist?", [sample_withdrawn_chunk])

    assert res_unsafe.is_fully_verified is False
    assert res_unsafe.citation_validation is not None
    assert len(res_unsafe.citation_validation.withdrawn_warnings) >= 1

    safe_simple = (
        "### Simple answer\n"
        f"Historically, the {sample_withdrawn_chunk.title} described simplified rules, "
        "but that document has been withdrawn and superseded and is not current law "
        f"[Citation: {cid}].\n\n"
        "### Source\n"
        f"- {sample_withdrawn_chunk.title} (Withdrawn, Page 10) "
        f"[Citation: {cid}]."
    )
    mock_safe = MockGeminiClient(response_text=safe_simple)
    gen_safe = RegulatoryGenerator(api_key="dummy-key", client=mock_safe)
    res_safe = gen_safe.generate_answer("What simplified checks applied in 2016?", [sample_withdrawn_chunk])

    assert res_safe.abstained is False
    assert res_safe.citations[0].is_valid is True
    assert any("withdrawn" in w.lower() for w in res_safe.warnings)


def test_gemini_deadline_never_falls_below_10s_minimum(
    sample_active_chunk: RetrievedChunk,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Generator must never send <10s HttpOptions deadlines and must skip retries below 10s remaining."""
    fake_clock = [0.0]
    seen_timeouts: List[Any] = []

    class _RecordingClient:
        def __init__(self) -> None:
            self.models = self

        def generate_content(self, model: str, contents: str, config: Any = None) -> Any:
            if config and getattr(config, "http_options", None):
                seen_timeouts.append(getattr(config.http_options, "timeout", None))
            fake_clock[0] += 36.0
            raise TimeoutError("504 DEADLINE_EXCEEDED")

    monkeypatch.setattr("src.generation.generator.time.monotonic", lambda: fake_clock[0])
    gen = RegulatoryGenerator(
        client=_RecordingClient(),
        timeout_seconds=18.0,
        total_timeout_seconds=45.0,
        max_retries=2,
        fallback_models=["gemini-3.5-flash-lite"],
        sleep_fn=lambda d: fake_clock.__setitem__(0, fake_clock[0] + d),
    )
    ans = gen.generate_answer("What is CDD?", [sample_active_chunk])
    # First attempt sends 18000ms; remaining is 9s (<10s), so retries/fallback skip instead of sending 7s!
    assert seen_timeouts == [18000]
    assert ans.error is not None
    assert "400" not in ans.error


def test_classify_gemini_error_distinguishes_429_503_and_504() -> None:
    """Error classifier must distinguish quota exhaustion (429), service unavailable (503), and timeout (504)."""
    from src.generation.generator import classify_gemini_error

    assert classify_gemini_error(RuntimeError("429 RESOURCE_EXHAUSTED: Free tier quota exceeded")) == "quota_exhausted"
    assert classify_gemini_error(RuntimeError("503 UNAVAILABLE: High demand")) == "service_unavailable"
    assert classify_gemini_error(RuntimeError("504 DEADLINE_EXCEEDED: Deadline expired")) == "timeout"
    assert classify_gemini_error(TimeoutError("The read operation timed out")) == "timeout"
    assert classify_gemini_error(RuntimeError("401 UNAUTHENTICATED: API key invalid")) == "configuration"


def test_quota_cooldown_pauses_repeated_calls_until_expiry(
    sample_active_chunk: RetrievedChunk,
) -> None:
    """429 quota failure pauses repeated Gemini requests until cooldown expires; 503/504 do not."""
    fake_clock = [100.0]

    class _CountingClient:
        def __init__(self) -> None:
            self.models = self
            self.calls: List[str] = []
            self.mode = "429"

        def generate_content(self, model: str, contents: str, config: Any = None) -> Any:
            self.calls.append(model)
            if self.mode == "429":
                raise RuntimeError("429 RESOURCE_EXHAUSTED: Please retry in 72000s")
            if self.mode == "503":
                raise RuntimeError("503 UNAVAILABLE: high demand")

            class _Resp:
                text = f"Verified answer [Citation: {sample_active_chunk.chunk_id}]."

            return _Resp()

    client = _CountingClient()
    gen = RegulatoryGenerator(
        client=client,
        max_retries=0,
        quota_cooldown_seconds=120.0,
        max_quota_cooldown_seconds=180.0,
        time_fn=lambda: fake_clock[0],
        fallback_models=[],
    )

    # 1. Initial 429 triggers cooldown
    ans1 = gen.generate_answer("What is KYC?", [sample_active_chunk])
    assert ans1.error is not None and "429" in ans1.error
    assert len(client.calls) == 1
    assert gen.is_in_quota_cooldown() is True

    # 2. Subsequent requests during cooldown skip Gemini completely (0 extra API calls!)
    fake_clock[0] += 30.0
    text2, _m, cat2, err2 = gen.generate_text("Explain FY2025 results")
    ans2 = gen.generate_answer("What is KYC?", [sample_active_chunk])
    assert text2 == "" and cat2 == "quota_exhausted" and err2 is not None
    assert ans2.error is not None and "429" in ans2.error
    assert len(client.calls) == 1

    # 3. After cooldown expires cleanly, Gemini is called again; 503 does NOT trigger quota cooldown
    fake_clock[0] += 200.0
    assert gen.is_in_quota_cooldown() is False
    client.mode = "503"
    _t3, _m3, cat3, _e3 = gen.generate_text("Retry during 503")
    assert len(client.calls) == 2
    assert cat3 == "service_unavailable"
    assert gen.is_in_quota_cooldown() is False

    # 4. Immediate retry after 503 succeeds
    client.mode = "ok"
    text4, _m4, cat4, err4 = gen.generate_text("Retry after 503")
    assert len(client.calls) == 3
    assert cat4 is None and err4 is None and "Verified answer" in text4


def test_generate_text_retries_503_504_bounded_and_skips_429_retries() -> None:
    """Shared generate_text must do bounded retries on 503/504, and never retry 429 repeatedly."""
    recorded_delays: List[float] = []
    fake_clock = [0.0]

    def _sleep(sec: float) -> None:
        recorded_delays.append(sec)
        fake_clock[0] += sec

    # 1. 503 then 504 then success on attempt 3
    mock_transient = MockMultiCallGeminiClient([
        DummyAPIError(503, "503 UNAVAILABLE: High demand"),
        TimeoutError("504 DEADLINE_EXCEEDED"),
        "Infosys FY2025 summary [Citation: infy_1].",
    ])
    gen_transient = RegulatoryGenerator(
        client=mock_transient,
        max_retries=2,
        base_backoff_seconds=1.0,
        jitter_ratio=0.0,
        sleep_fn=_sleep,
        time_fn=lambda: fake_clock[0],
        fallback_models=[],
    )
    txt, _model, cat, err = gen_transient.generate_text("Summarize FY2025")
    assert mock_transient.call_count == 3
    assert recorded_delays == [1.0, 2.0]
    assert cat is None and err is None
    assert "Infosys FY2025 summary" in txt

    # 2. 429 quota error must NOT retry repeatedly even with max_retries=2
    mock_429 = MockMultiCallGeminiClient([
        DummyAPIError(429, "429 RESOURCE_EXHAUSTED: Free tier quota exceeded"),
        "Should never reach attempt 2",
    ])
    delays_429: List[float] = []
    gen_429 = RegulatoryGenerator(
        client=mock_429,
        max_retries=2,
        base_backoff_seconds=1.0,
        sleep_fn=lambda s: delays_429.append(s),
        fallback_models=[],
    )
    txt2, _model2, cat2, err2 = gen_429.generate_text("Summarize FY2025")
    assert mock_429.call_count == 1
    assert delays_429 == []
    assert txt2 == "" and cat2 == "quota_exhausted"
    assert err2 is not None and "429" in err2
    assert gen_429.is_in_quota_cooldown() is True






