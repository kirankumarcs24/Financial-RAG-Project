"""Offline unit tests for Phase 1 Multi-Query Generation (RAG-Fusion preparation).

All Gemini calls are mocked — zero network requests or live API calls are executed.
"""

import json
from typing import Any, List, Optional

import pytest

from src.api.dependencies import get_generator, get_query_generator, reset_singletons
from src.generation.generator import RegulatoryGenerator
from src.retrieval.query_generator import (
    MultiQueryGenerator,
    MultiQueryResult,
    parse_generated_queries,
    validate_generated_queries,
)


class _DummyResponse:
    def __init__(self, text: str) -> None:
        self.text = text


class _MockGeminiModels:
    def __init__(self, outcomes: List[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls: List[dict] = []

    def generate_content(self, model: str, contents: str, config: Any = None) -> _DummyResponse:
        self.calls.append({"model": model, "contents": contents, "config": config})
        idx = min(len(self.calls) - 1, len(self._outcomes) - 1)
        outcome = self._outcomes[idx]
        if isinstance(outcome, Exception):
            raise outcome
        return _DummyResponse(str(outcome))


class _MockGeminiClient:
    def __init__(self, outcomes: List[Any]) -> None:
        self.models = _MockGeminiModels(outcomes)


class _DummyAPIError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


def _make_query_gen(
    outcomes: List[Any],
    *,
    api_key: str = "dummy-test-key-value",
    max_queries: int = 4,
    fallback_models: Optional[List[str]] = None,
) -> tuple[MultiQueryGenerator, _MockGeminiClient, RegulatoryGenerator]:
    mock_client = _MockGeminiClient(outcomes)
    reg_gen = RegulatoryGenerator(
        api_key=api_key,
        model_name="gemini-3.5-flash",
        client=mock_client,
        fallback_models=fallback_models or [],
    )
    mq_gen = MultiQueryGenerator(generator=reg_gen, max_queries=max_queries)
    return mq_gen, mock_client, reg_gen


def test_successful_multi_query_generation_json_and_client_reuse() -> None:
    """Generates 3-4 distinct queries from JSON output while reusing RegulatoryGenerator's client."""
    original = "What are the KYC requirements for bank customers?"
    payload = json.dumps([
        "What customer due diligence procedures must banks follow?",
        "What documents are required for customer identity verification?",
        "What are the requirements for identifying and verifying customers?",
        "What ongoing due diligence and monitoring obligations apply to banks?",
    ])
    mq_gen, mock_client, reg_gen = _make_query_gen([payload])

    assert mq_gen.client is reg_gen.client

    res = mq_gen.generate_queries(
        original,
        regulator="RBI",
        include_withdrawn=True,
        metadata={"request_id": "req-01"},
    )

    assert isinstance(res, MultiQueryResult)
    assert res.original_question == original
    assert res.used_fallback is False
    assert res.error is None
    assert len(res.alternative_queries) == 4
    assert res.queries[0] == original
    assert res.queries[1:] == res.alternative_queries
    assert res.regulator == "RBI"
    assert res.include_withdrawn is True
    assert res.metadata == {"request_id": "req-01"}
    assert len(mock_client.models.calls) == 1


def test_successful_generation_caps_at_four_alternatives_from_numbered_lines() -> None:
    """Caps generated alternatives at 4 even when model emits >4 numbered lines or higher cap."""
    original = "What are the KYC requirements for bank customers?"
    numbered = "\n".join([
        "1. What customer due diligence procedures must banks follow?",
        "2. What documents are required for customer identity verification?",
        "3. What are the requirements for identifying and verifying beneficial owners?",
        "4. What ongoing due diligence and monitoring obligations apply to banks?",
        "5. What periodic KYC updation timelines apply to high risk bank customers?",
        "6. How must banks preserve customer identification records?",
    ])
    mq_gen, _, _ = _make_query_gen([numbered], max_queries=8)
    assert mq_gen.max_queries == 4

    res = mq_gen.generate_queries(original, max_queries=10)
    assert res.used_fallback is False
    assert len(res.alternative_queries) == 4
    assert res.queries[0] == original


def test_filters_duplicates_and_near_duplicates() -> None:
    """Removes exact duplicates of original question, repeated alternatives, and near-duplicates."""
    original = "What are the KYC requirements for bank customers?"
    candidates = [
        original,
        "what are the kyc requirements for bank customers",  # case/punctuation duplicate
        "What customer due diligence procedures must banks follow?",
        "What customer due diligence procedures must banks follow",  # duplicate without ?
        "What customer due diligence procedure must banks follow?",  # near-identical token overlap
        "What documents are required for customer identity verification?",
        "What ongoing due diligence and monitoring obligations apply to banks?",
    ]

    filtered = validate_generated_queries(candidates, original_question=original, max_alternatives=4)
    assert filtered == [
        "What customer due diligence procedures must banks follow?",
        "What documents are required for customer identity verification?",
        "What ongoing due diligence and monitoring obligations apply to banks?",
    ]


def test_filters_invalid_empty_meta_and_irrelevant_queries() -> None:
    """Drops empty lines, meta chatter, malformed JSON fragments, off-topic and wrong-regulator text."""
    original = "What are the KYC requirements for bank customers?"
    raw_output = """
    Here are 4 alternative search queries:
    1.
    2. ok
    3. {"broken": "json fragment"
    4. What is the best pasta recipe in Mumbai today?
    5. What are the IRDAI policyholder grievance turnaround times for insurers?
    6. What customer due diligence procedures must banks follow?
    7. What documents are required for customer identity verification?
    8. What ongoing due diligence and monitoring obligations apply to banks?
    """
    mq_gen, _, _ = _make_query_gen([raw_output])
    res = mq_gen.generate_queries(original, regulator="RBI")

    assert res.used_fallback is False
    assert res.alternative_queries == [
        "What customer due diligence procedures must banks follow?",
        "What documents are required for customer identity verification?",
        "What ongoing due diligence and monitoring obligations apply to banks?",
    ]


def test_parse_generated_queries_handles_fenced_json_and_dict_wrapper() -> None:
    """Handles fenced JSON arrays and {"queries": [...]} wrappers cleanly."""
    fenced = '```json\n{"queries": ["1. Query one about KYC norms?", "- Query two about OVD?"]}\n```'
    assert parse_generated_queries(fenced) == [
        "Query one about KYC norms?",
        "Query two about OVD?",
    ]


def test_api_failure_falls_back_safely_to_original_question_and_redacts_secrets() -> None:
    """503/429/Timeout exceptions must fall back to [original_question] with sanitized errors."""
    original = "What are the disclosure requirements under SEBI LODR?"
    secret_key = "AIzaSySecretKeyNeverExposeInErrors12345"
    err = _DummyAPIError(503, f"503 UNAVAILABLE for key={secret_key}: model high demand")

    mq_gen, _, _ = _make_query_gen([err], api_key=secret_key)
    res = mq_gen.generate_queries(
        original,
        regulator="SEBI",
        include_withdrawn=False,
        metadata={"trace": "t1"},
    )

    assert res.original_question == original
    assert res.alternative_queries == []
    assert res.queries == [original]
    assert res.used_fallback is True
    assert res.regulator == "SEBI"
    assert res.include_withdrawn is False
    assert res.metadata == {"trace": "t1"}
    assert res.error is not None
    assert secret_key not in res.error
    assert "[REDACTED" in res.error


def test_invalid_or_empty_model_output_falls_back_safely() -> None:
    """When model returns garbage or only irrelevant text, fallback cleanly to original question."""
    original = "What are the disclosure requirements under SEBI LODR?"
    mq_gen, _, _ = _make_query_gen(["Sure, here are some queries:\n\nWhat is the weather tomorrow?"])

    res = mq_gen.generate_queries(original, regulator="SEBI")

    assert res.used_fallback is True
    assert res.alternative_queries == []
    assert res.queries == [original]
    assert res.error is not None


def test_missing_api_key_falls_back_without_calling_client(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing GEMINI_API_KEY skips remote call and falls back cleanly to original question."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")

    reg_gen = RegulatoryGenerator(api_key="")
    mq_gen = MultiQueryGenerator(generator=reg_gen)

    original = "What is the periodic KYC updation rule for low-risk customers?"
    res = mq_gen.generate_queries(original, regulator="RBI")

    assert res.used_fallback is True
    assert res.queries == [original]
    assert res.alternative_queries == []
    assert res.error is not None
    assert "Missing GEMINI_API_KEY" in res.error


def test_dependency_reuses_singleton_generator_client(monkeypatch: pytest.MonkeyPatch) -> None:
    """get_query_generator() must share get_generator()'s Gemini client instead of creating a second one."""
    reset_singletons()
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    try:
        g = get_generator()
        qg = get_query_generator()
        assert qg._generator is g
        assert qg.client is g.client
    finally:
        reset_singletons()
