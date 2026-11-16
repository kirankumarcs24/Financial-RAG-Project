"""Tests for indexing module."""

import importlib


def test_indexing_module_import() -> None:
    """Verify indexing module imports properly."""
    mod = importlib.import_module("src.indexing")
    assert mod is not None
