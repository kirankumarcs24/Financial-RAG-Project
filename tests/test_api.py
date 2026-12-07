"""Offline API endpoint tests via direct router function calls.

The sandbox environment blocks loopback TCP connections, so FastAPI TestClient
(which spawns an ASGI server on localhost) cannot be used here.  Instead, we
call the three router handler functions directly:

    handle_health()      →  GET /health
    handle_ask(body, retriever, generator)   →  POST /ask
    handle_retrieve(body, retriever)         →  POST /retrieve

Pydantic validation is exercised explicitly.  HTTPException propagation is
tested by calling the handlers with mock dependencies that raise exceptions.
Input-validation (422) errors are tested through the Pydantic models directly.

No live Gemini API key, BGE-M3 model, or Qdrant connection is required.
"""

from typing import Any, Dict, List, Optional
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from src.api.models import (
    AskRequest,
    AskResponse,
    ChunkMetadata,
    CitationValidationResponse,
    HealthResponse,
    RetrieveRequest,
    RetrieveResponse,
)
from src.api.router import handle_ask, handle_health, handle_retrieve
from src.generation.models import (
    Citation,
    CitationValidationResult,
    RegulatoryAnswer,
)
from src.retrieval.hybrid_retriever import RetrievedChunk


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _make_chunk(
    chunk_id: str = "rbi_kyc_commercial_banks_2025_c_0042",
    doc_id: str = "rbi_kyc_commercial_banks_2025",
    regulator: str = "RBI",
    status: str = "active",
    title: str = "RBI KYC Directions 2025",
    section_path: str = "Chapter IV / Section 15",
    page_start: int = 14,
    page_end: int = 15,
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        parent_chunk_id=None,
        doc_id=doc_id,
        node_id="node_1",
        regulator=regulator,
        title=title,
        reference_number="RBI/DoR/2024-25/112",
        status=status,
        section_path=section_path,
        clause="15(a)",
        level="clause",
        page_start=page_start,
        page_end=page_end,
        text="Banks shall carry out CDD at account commencement.",
        context_header="[Document: RBI KYC 2025 | Section: Chapter IV / Section 15]",
        full_content="Banks shall carry out CDD at account commencement.",
        rrf_score=0.9,
        final_score=0.9,
    )


def _make_citation(chunk_id: str = "rbi_kyc_commercial_banks_2025_c_0042") -> Citation:
    return Citation(
        chunk_id=chunk_id,
        doc_id="rbi_kyc_commercial_banks_2025",
        regulator="RBI",
        title="RBI KYC Directions 2025",
        section_path="Chapter IV / Section 15",
        page_start=14,
        page_end=15,
        status="active",
        inline_tag=f"[Citation: {chunk_id}]",
        is_valid=True,
        validation_errors=[],
    )


def _make_validation(**overrides: Any) -> CitationValidationResult:
    defaults = dict(
        total_citations=1,
        valid_citations=1,
        invalid_citations=0,
        all_valid=True,
        is_fully_verified=True,
        hallucinated_chunk_ids=[],
        metadata_mismatches=[],
        withdrawn_warnings=[],
    )
    defaults.update(overrides)
    return CitationValidationResult(**defaults)


def _make_grounded_answer(question: str = "What is CDD?") -> RegulatoryAnswer:
    return RegulatoryAnswer(
        question=question,
        answer="Banks must perform CDD at account commencement [Citation: rbi_kyc_commercial_banks_2025_c_0042].",
        citations=[_make_citation()],
        abstained=False,
        is_fully_verified=True,
        citation_validation=_make_validation(),
        retrieved_chunk_ids=["rbi_kyc_commercial_banks_2025_c_0042"],
        model_name="gemini-3.8-flash",
    )


class MockRetriever:
    """Mock HybridRetriever that records calls and returns configurable chunks."""

    def __init__(
        self,
        chunks: Optional[List[RetrievedChunk]] = None,
        raise_exc: Optional[Exception] = None,
    ) -> None:
        self.chunks = chunks if chunks is not None else [_make_chunk()]
        self.raise_exc = raise_exc
        self.last_call: Dict[str, Any] = {}

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        regulator: Optional[str] = None,
        include_withdrawn: bool = False,
        **kwargs: Any,
    ) -> List[RetrievedChunk]:
        self.last_call = {
            "query": query,
            "top_k": top_k,
            "regulator": regulator,
            "include_withdrawn": include_withdrawn,
        }
        if self.raise_exc:
            raise self.raise_exc
        return self.chunks


class MockGenerator:
    """Mock RegulatoryGenerator that returns a configurable RegulatoryAnswer."""

    def __init__(
        self,
        answer: Optional[RegulatoryAnswer] = None,
        raise_exc: Optional[Exception] = None,
    ) -> None:
        self.answer = answer or _make_grounded_answer()
        self.raise_exc = raise_exc

    def generate_answer(
        self,
        question: str,
        retrieved_chunks: List[RetrievedChunk],
    ) -> RegulatoryAnswer:
        if self.raise_exc:
            raise self.raise_exc
        return self.answer.model_copy(update={"question": question})


# ---------------------------------------------------------------------------
# /health  (handle_health)
# ---------------------------------------------------------------------------

class TestHealth:
    def test_health_returns_health_response(self) -> None:
        result = handle_health()
        assert isinstance(result, HealthResponse)

    def test_health_status_is_ok_or_degraded(self) -> None:
        result = handle_health()
        assert result.status in ("ok", "degraded")

    def test_health_schema_has_required_fields(self) -> None:
        result = handle_health()
        assert hasattr(result, "gemini_configured")
        assert hasattr(result, "gemini_model")
        assert hasattr(result, "bm25_index_exists")
        assert hasattr(result, "qdrant_db_exists")
        assert hasattr(result, "documents")
        assert hasattr(result, "warnings")

    def test_health_does_not_expose_api_key(self) -> None:
        """Secret value must never appear in the serialised response."""
        import os
        os.environ["GEMINI_API_KEY"] = "sk-secret-test-key-12345"
        try:
            result = handle_health()
            serialised = result.model_dump_json()
            assert "sk-secret-test-key-12345" not in serialised
        finally:
            os.environ.pop("GEMINI_API_KEY", None)

    def test_health_gemini_configured_bool(self) -> None:
        result = handle_health()
        assert isinstance(result.gemini_configured, bool)

    def test_health_bm25_true_when_index_exists(self) -> None:
        """BM25 index was built during chunking — must be True."""
        result = handle_health()
        assert result.bm25_index_exists is True

    def test_health_qdrant_true_when_db_exists(self) -> None:
        """Qdrant DB was built during dense indexing — must be True."""
        result = handle_health()
        assert result.qdrant_db_exists is True

    def test_health_documents_list_non_empty(self) -> None:
        result = handle_health()
        assert isinstance(result.documents, list)
        assert len(result.documents) > 0

    def test_health_warnings_is_list(self) -> None:
        result = handle_health()
        assert isinstance(result.warnings, list)

    def test_health_no_key_adds_warning(self) -> None:
        """When GEMINI_API_KEY is unset a warning must be included."""
        import os
        # Ensure the key is definitely absent for this test
        old = os.environ.pop("GEMINI_API_KEY", None)
        old_google = os.environ.pop("GOOGLE_API_KEY", None)
        try:
            # Patch settings directly to simulate missing key
            from config import settings
            orig = settings.gemini_api_key
            object.__setattr__(settings, "gemini_api_key", "")
            result = handle_health()
            assert any("GEMINI_API_KEY" in w for w in result.warnings)
        finally:
            object.__setattr__(settings, "gemini_api_key", orig)
            if old is not None:
                os.environ["GEMINI_API_KEY"] = old
            if old_google is not None:
                os.environ["GOOGLE_API_KEY"] = old_google


# ---------------------------------------------------------------------------
# POST /ask  (handle_ask)
# ---------------------------------------------------------------------------

class TestAskHappyPath:
    def _ask(self, question: str = "What is CDD?", **extra: Any) -> AskResponse:
        body = AskRequest(question=question, **extra)
        return handle_ask(body, MockRetriever(), MockGenerator())

    def test_ask_returns_ask_response(self) -> None:
        assert isinstance(self._ask(), AskResponse)

    def test_ask_reflects_question(self) -> None:
        result = self._ask("When must banks perform CDD?")
        assert result.question == "When must banks perform CDD?"

    def test_ask_has_answer_text(self) -> None:
        result = self._ask()
        assert isinstance(result.answer, str)
        assert len(result.answer) > 0

    def test_ask_has_citations_list(self) -> None:
        result = self._ask()
        assert isinstance(result.citations, list)
        assert len(result.citations) > 0

    def test_ask_citation_has_full_metadata(self) -> None:
        result = self._ask()
        cit = result.citations[0]
        assert cit.chunk_id
        assert cit.doc_id
        assert cit.regulator
        assert cit.title
        assert cit.section_path
        assert cit.page_start >= 1
        assert cit.page_end >= cit.page_start
        assert cit.status in ("active", "withdrawn")

    def test_ask_citation_validation_present(self) -> None:
        result = self._ask()
        assert result.citation_validation is not None

    def test_ask_citation_validation_fields(self) -> None:
        result = self._ask()
        cv = result.citation_validation
        assert isinstance(cv.total_citations, int)
        assert isinstance(cv.valid_citations, int)
        assert isinstance(cv.invalid_citations, int)
        assert isinstance(cv.all_valid, bool)
        assert isinstance(cv.is_fully_verified, bool)
        assert isinstance(cv.hallucinated_chunk_ids, list)
        assert isinstance(cv.metadata_mismatches, list)
        assert isinstance(cv.withdrawn_warnings, list)

    def test_ask_is_fully_verified_for_grounded_answer(self) -> None:
        result = self._ask()
        assert result.is_fully_verified is True

    def test_ask_not_abstained_for_grounded_answer(self) -> None:
        result = self._ask()
        assert result.abstained is False

    def test_ask_model_name_present(self) -> None:
        result = self._ask()
        assert result.model_name

    def test_ask_retrieved_chunk_ids_list(self) -> None:
        result = self._ask()
        assert isinstance(result.retrieved_chunk_ids, list)


class TestAskWithdrawnFilter:
    def test_ask_excludes_withdrawn_by_default(self) -> None:
        """Retriever must receive include_withdrawn=False when not specified."""
        mock_ret = MockRetriever()
        body = AskRequest(question="What is CDD?")
        handle_ask(body, mock_ret, MockGenerator())
        assert mock_ret.last_call["include_withdrawn"] is False

    def test_ask_allows_withdrawn_when_explicit(self) -> None:
        """include_withdrawn=True must pass through to the retriever."""
        mock_ret = MockRetriever()
        body = AskRequest(question="Historical CDD rules?", include_withdrawn=True)
        handle_ask(body, mock_ret, MockGenerator())
        assert mock_ret.last_call["include_withdrawn"] is True

    def test_ask_passes_regulator_filter(self) -> None:
        mock_ret = MockRetriever()
        body = AskRequest(question="CDD rules", regulator="RBI")
        handle_ask(body, mock_ret, MockGenerator())
        assert mock_ret.last_call["regulator"] == "RBI"

    def test_ask_top_k_passed_to_retriever(self) -> None:
        mock_ret = MockRetriever()
        body = AskRequest(question="CDD rules", top_k=3)
        handle_ask(body, mock_ret, MockGenerator())
        assert mock_ret.last_call["top_k"] == 3


class TestAskInputValidation:
    def test_empty_question_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            AskRequest(question="")

    def test_whitespace_only_question_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            AskRequest(question="   ")

    def test_missing_question_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            AskRequest()  # type: ignore[call-arg]

    def test_invalid_regulator_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            AskRequest(question="CDD?", regulator="FAKEBANK")

    def test_top_k_above_max_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            AskRequest(question="CDD?", top_k=100)

    def test_top_k_zero_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            AskRequest(question="CDD?", top_k=0)

    def test_valid_regulators_accepted(self) -> None:
        for reg in ("RBI", "SEBI", "IRDAI"):
            req = AskRequest(question="CDD?", regulator=reg)
            assert req.regulator == reg

    def test_regulator_lowercased_is_normalised(self) -> None:
        """Lowercase regulator names must be normalised to uppercase."""
        req = AskRequest(question="CDD?", regulator="rbi")
        assert req.regulator == "RBI"


class TestAskGeminiNotConfigured:
    def test_missing_api_key_error_field_not_abstention(self) -> None:
        """Missing API key must produce an error field — not an abstention."""
        error_answer = RegulatoryAnswer(
            question="CDD?",
            answer="",
            abstained=False,
            is_fully_verified=False,
            retrieved_chunk_ids=["rbi_kyc_commercial_banks_2025_c_0042"],
            model_name="gemini-3.8-flash",
            error=(
                "Missing GEMINI_API_KEY environment variable. "
                "Please set GEMINI_API_KEY in your environment or .env file to enable generation."
            ),
            warnings=["GEMINI_API_KEY is not configured."],
        )
        body = AskRequest(question="CDD?")
        result = handle_ask(body, MockRetriever(), MockGenerator(answer=error_answer))
        assert result.error is not None
        assert "GEMINI_API_KEY" in result.error
        assert result.abstained is False

    def test_error_field_absent_on_success(self) -> None:
        body = AskRequest(question="CDD?")
        result = handle_ask(body, MockRetriever(), MockGenerator())
        assert result.error is None


class TestAskAbstention:
    def test_abstained_response_propagates(self) -> None:
        from config import settings
        abstained_answer = RegulatoryAnswer(
            question="Crypto?",
            answer=settings.insufficient_evidence_message,
            citations=[],
            abstained=True,
            abstention_reason="No relevant context found.",
            is_fully_verified=False,
            citation_validation=CitationValidationResult(),
            retrieved_chunk_ids=[],
            model_name="gemini-3.8-flash",
        )
        body = AskRequest(question="Crypto rules?")
        result = handle_ask(body, MockRetriever(), MockGenerator(answer=abstained_answer))
        assert result.abstained is True
        assert result.abstention_reason == "No relevant context found."
        assert result.is_fully_verified is False
        assert result.citations == []


class TestAskServiceErrors:
    def test_retrieval_exception_raises_http_503(self) -> None:
        broken_ret = MockRetriever(raise_exc=RuntimeError("BM25 index not loaded"))
        body = AskRequest(question="CDD?")
        with pytest.raises(HTTPException) as exc_info:
            handle_ask(body, broken_ret, MockGenerator())
        assert exc_info.value.status_code == 503
        assert "Retrieval service error" in exc_info.value.detail

    def test_generation_exception_raises_http_503(self) -> None:
        broken_gen = MockGenerator(raise_exc=RuntimeError("Gemini timeout"))
        body = AskRequest(question="CDD?")
        with pytest.raises(HTTPException) as exc_info:
            handle_ask(body, MockRetriever(), broken_gen)
        assert exc_info.value.status_code == 503
        assert "Generation service error" in exc_info.value.detail

    def test_retrieval_connection_error_raises_http_503(self) -> None:
        broken_ret = MockRetriever(raise_exc=ConnectionError("Qdrant unreachable"))
        body = AskRequest(question="CDD?")
        with pytest.raises(HTTPException) as exc_info:
            handle_ask(body, broken_ret, MockGenerator())
        assert exc_info.value.status_code == 503


# ---------------------------------------------------------------------------
# POST /retrieve  (handle_retrieve)
# ---------------------------------------------------------------------------

class TestRetrieve:
    def _retrieve(self, question: str = "What is CDD?", **extra: Any) -> RetrieveResponse:
        body = RetrieveRequest(question=question, **extra)
        return handle_retrieve(body, MockRetriever())

    def test_retrieve_returns_retrieve_response(self) -> None:
        assert isinstance(self._retrieve(), RetrieveResponse)

    def test_retrieve_question_echoed(self) -> None:
        result = self._retrieve("KYC norms?")
        assert result.question == "KYC norms?"

    def test_retrieve_total_matches_chunks_len(self) -> None:
        result = self._retrieve()
        assert result.total_retrieved == len(result.chunks)

    def test_retrieve_returns_chunks(self) -> None:
        result = self._retrieve()
        assert len(result.chunks) > 0

    def test_retrieve_chunk_has_full_metadata(self) -> None:
        result = self._retrieve()
        chunk = result.chunks[0]
        assert isinstance(chunk, ChunkMetadata)
        assert chunk.chunk_id
        assert chunk.doc_id
        assert chunk.regulator
        assert chunk.title
        assert chunk.status
        assert chunk.section_path
        assert chunk.page_start >= 1
        assert chunk.page_end >= chunk.page_start
        assert isinstance(chunk.text, str)
        assert isinstance(chunk.rrf_score, float)
        assert isinstance(chunk.final_score, float)

    def test_retrieve_regulator_filter_reflected(self) -> None:
        mock_ret = MockRetriever()
        body = RetrieveRequest(question="SEBI rules", regulator="SEBI")
        result = handle_retrieve(body, mock_ret)
        assert result.regulator_filter == "SEBI"
        assert mock_ret.last_call["regulator"] == "SEBI"

    def test_retrieve_exclude_withdrawn_by_default(self) -> None:
        mock_ret = MockRetriever()
        body = RetrieveRequest(question="CDD?")
        handle_retrieve(body, mock_ret)
        assert mock_ret.last_call["include_withdrawn"] is False

    def test_retrieve_include_withdrawn_propagated(self) -> None:
        withdrawn_chunk = _make_chunk(
            status="withdrawn",
            doc_id="rbi_kyc_md_2016_withdrawn",
        )
        mock_ret = MockRetriever(chunks=[withdrawn_chunk])
        body = RetrieveRequest(question="2016 KYC", include_withdrawn=True)
        result = handle_retrieve(body, mock_ret)
        assert result.include_withdrawn is True
        assert result.chunks[0].status == "withdrawn"

    def test_retrieve_top_k_passed_to_retriever(self) -> None:
        mock_ret = MockRetriever()
        body = RetrieveRequest(question="CDD?", top_k=3)
        handle_retrieve(body, mock_ret)
        assert mock_ret.last_call["top_k"] == 3

    def test_retrieve_generator_not_called(self) -> None:
        """handle_retrieve must not invoke the generator at all."""
        # Pass only retriever — no generator argument; function signature enforces this.
        body = RetrieveRequest(question="CDD?")
        result = handle_retrieve(body, MockRetriever())
        assert isinstance(result, RetrieveResponse)

    def test_retrieve_service_error_raises_http_503(self) -> None:
        broken_ret = MockRetriever(raise_exc=ConnectionError("Qdrant unreachable"))
        body = RetrieveRequest(question="CDD?")
        with pytest.raises(HTTPException) as exc_info:
            handle_retrieve(body, broken_ret)
        assert exc_info.value.status_code == 503
        assert "Retrieval service error" in exc_info.value.detail


class TestRetrieveInputValidation:
    def test_empty_question_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            RetrieveRequest(question="")

    def test_whitespace_question_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            RetrieveRequest(question="   ")

    def test_invalid_regulator_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            RetrieveRequest(question="CDD?", regulator="BADBANK")

    def test_top_k_above_max_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            RetrieveRequest(question="CDD?", top_k=100)

    def test_valid_regulators_accepted(self) -> None:
        for reg in ("RBI", "SEBI", "IRDAI"):
            req = RetrieveRequest(question="CDD?", regulator=reg)
            assert req.regulator == reg

    def test_regulator_lowercased_is_normalised(self) -> None:
        req = RetrieveRequest(question="CDD?", regulator="sebi")
        assert req.regulator == "SEBI"


# ---------------------------------------------------------------------------
# API module smoke test (keeps backward compatibility)
# ---------------------------------------------------------------------------

def test_api_module_import() -> None:
    """Verify that the API module and all public exports can be imported."""
    import importlib
    mod = importlib.import_module("src.api")
    assert mod is not None
    assert hasattr(mod, "app")
    assert hasattr(mod, "AskRequest")
    assert hasattr(mod, "AskResponse")
    assert hasattr(mod, "RetrieveRequest")
    assert hasattr(mod, "RetrieveResponse")
    assert hasattr(mod, "HealthResponse")


def test_handle_ask_preserves_evidence_on_generation_error_response() -> None:
    """When generator returns a transient/config error RegulatoryAnswer, handle_ask preserves retrieved IDs."""
    chunks = [_make_chunk(chunk_id=f"rbi_kyc_commercial_banks_2025#c{i}") for i in range(1, 8)]
    err_answer = RegulatoryAnswer(
        question="What are CDD requirements?",
        answer="",
        abstained=False,
        is_fully_verified=False,
        retrieved_chunk_ids=[c.chunk_id for c in chunks],
        warnings=["Answer generation could not complete due to temporary AI model unavailability."],
        model_name="gemini-3.5-flash-lite",
        error="Gemini API temporarily unavailable after 2 retries: 503 UNAVAILABLE",
    )
    body = AskRequest(question="What are CDD requirements?", regulator="RBI", top_k=7)
    result = handle_ask(body, MockRetriever(chunks=chunks), MockGenerator(answer=err_answer))

    assert result.error is not None
    assert "503" in result.error
    assert result.answer == ""
    assert result.abstained is False
    assert len(result.retrieved_chunk_ids) == 7
    assert result.retrieval_time_ms is not None and result.retrieval_time_ms >= 0.0


def test_handle_generate_reuses_verified_chunks_without_repeating_retrieval() -> None:
    """handle_generate must resolve chunks by ID without invoking retriever.retrieve."""
    from src.api.models import GenerateRequest
    from src.api.router import handle_generate

    chunk = _make_chunk(chunk_id="rbi_kyc_commercial_banks_2025#c1")
    withdrawn = _make_chunk(
        chunk_id="rbi_kyc_md_2016_withdrawn#c1",
        doc_id="rbi_kyc_md_2016_withdrawn",
        status="withdrawn",
    )

    class LookupOnlyRetriever(MockRetriever):
        def retrieve(self, *args: Any, **kwargs: Any) -> List[RetrievedChunk]:
            raise AssertionError("retriever.retrieve must NOT be called during /generate retry")

        def get_chunks_by_ids(
            self, chunk_ids: List[str], include_withdrawn: bool = False
        ) -> List[RetrievedChunk]:
            pool = [chunk, withdrawn]
            return [
                c
                for c in pool
                if c.chunk_id in chunk_ids and (include_withdrawn or c.status != "withdrawn")
            ]

    grounded = _make_grounded_answer("What is CDD?")
    grounded.generation_time_ms = 420.5
    grounded.retry_attempts = 1

    body = GenerateRequest(
        question="What is CDD?",
        chunk_ids=[chunk.chunk_id, withdrawn.chunk_id],
        include_withdrawn=False,
    )
    result = handle_generate(body, LookupOnlyRetriever(), MockGenerator(answer=grounded))

    assert result.retrieval_time_ms == 0.0
    assert result.generation_time_ms == 420.5
    assert result.retry_attempts == 1
    assert result.is_fully_verified is True


def test_health_reads_model_name_from_env_and_treats_whitespace_key_as_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GET /health must honor GEMINI_MODEL_NAME, reject blank keys, and never leak key values."""
    monkeypatch.setenv("GEMINI_API_KEY", "   ")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("GEMINI_MODEL_NAME", "gemini-3.6-flash")

    res_missing = handle_health()
    assert res_missing.gemini_configured is False
    assert res_missing.gemini_model == "gemini-3.6-flash"
    assert any("GEMINI_API_KEY" in w for w in res_missing.warnings)

    dummy_secret = "AIzaSyDummyHealthTestSecretDoNotUse12345"
    monkeypatch.setenv("GEMINI_API_KEY", dummy_secret)
    res_present = handle_health()
    assert res_present.gemini_configured is True
    assert dummy_secret not in res_present.model_dump_json()


