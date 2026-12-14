"""Tests for configuration settings and regulatory rules."""

import pytest
from pydantic import ValidationError

from config import ONLY_LANGUAGES, DocumentStatus, Settings, settings


def test_default_config_parameters() -> None:
    """Verify default tunable parameters meet system specifications."""
    assert 500 <= settings.chunk_size <= 800
    assert 50 <= settings.chunk_overlap <= 100
    assert settings.top_k == 25
    assert settings.rerank_top_n == 5
    assert settings.rrf_k == 60
    assert settings.only_languages == ["en"]
    assert ONLY_LANGUAGES == ["en"]


def test_grounding_rejection_string() -> None:
    """Verify exact wording for insufficient evidence rejection."""
    expected = "I could not find enough information in the available official documents to answer this confidently."
    assert settings.insufficient_evidence_message == expected


def test_document_status_enum() -> None:
    """Verify document lifecycle status values."""
    assert DocumentStatus.ACTIVE.value == "active"
    assert DocumentStatus.WITHDRAWN.value == "withdrawn"


def test_chunk_size_validation() -> None:
    """Verify that chunk size out of range raises ValidationError."""
    with pytest.raises(ValidationError):
        Settings(chunk_size=400)

    with pytest.raises(ValidationError):
        Settings(chunk_size=900)


def test_chunk_overlap_validation() -> None:
    """Verify that chunk overlap out of range raises ValidationError."""
    with pytest.raises(ValidationError):
        Settings(chunk_overlap=30)

    with pytest.raises(ValidationError):
        Settings(chunk_overlap=150)
