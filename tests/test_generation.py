"""Tests for generation module."""

import importlib


def test_generation_module_import() -> None:
    """Verify generation module imports properly."""
    mod = importlib.import_module("src.generation")
    assert mod is not None
