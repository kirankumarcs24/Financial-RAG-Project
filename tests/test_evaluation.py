"""Tests for evaluation module."""

import importlib


def test_evaluation_module_import() -> None:
    """Verify evaluation module imports properly."""
    mod = importlib.import_module("src.evaluation")
    assert mod is not None
