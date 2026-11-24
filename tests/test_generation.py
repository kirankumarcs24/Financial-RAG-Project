"""Unit tests for grounded regulatory generation and citation validation.

Tests multi-attribute validation, withdrawn-document safeguards, abstention logic,
and Gemini API error handling using offline mock fixtures.
"""

from typing import Any, List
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
    generator = RegulatoryGenerator(client=mock_client)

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
        model_name="gemini-2.5-flash",
    )

    dumped_dict = answer.model_dump()
    assert dumped_dict["question"] == "Test query?"
    assert dumped_dict["is_fully_verified"] is True
    assert len(dumped_dict["citations"]) == 1

    json_str = answer.model_dump_json()
    assert "rbi_kyc_commercial_banks_2025_c_0042" in json_str
