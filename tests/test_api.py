"""Tests for API module."""

import importlib


def test_api_module_import() -> None:
    """Verify API module imports properly."""
    mod = importlib.import_module("src.api")
    assert mod is not None
