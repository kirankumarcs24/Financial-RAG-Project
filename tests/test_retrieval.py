"""Tests for retrieval module."""

import importlib


def test_retrieval_module_import() -> None:
    """Verify retrieval module imports properly."""
    mod = importlib.import_module("src.retrieval")
    assert mod is not None
