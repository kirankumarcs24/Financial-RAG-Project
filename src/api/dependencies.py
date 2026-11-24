"""FastAPI dependency injection for lazy-loaded retriever and generator singletons.

Both services are initialised on first use, not at import time, so importing
the FastAPI application does not trigger BGE-M3 loading or require a Gemini
API key to be present.  Tests override these dependencies via app.dependency_overrides.
"""

import logging
from typing import Optional

from src.generation.generator import RegulatoryGenerator
from src.retrieval.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level singletons (None until first request)
# ---------------------------------------------------------------------------
_retriever: Optional[HybridRetriever] = None
_generator: Optional[RegulatoryGenerator] = None


def get_retriever() -> HybridRetriever:
    """Return the shared HybridRetriever, loading it on first call."""
    global _retriever
    if _retriever is None:
        logger.info("Initialising HybridRetriever (first request) …")
        _retriever = HybridRetriever.load_default()
        logger.info("HybridRetriever ready.")
    return _retriever


def get_generator() -> RegulatoryGenerator:
    """Return the shared RegulatoryGenerator, initialising it on first call."""
    global _generator
    if _generator is None:
        logger.info("Initialising RegulatoryGenerator (first request) …")
        _generator = RegulatoryGenerator()
        logger.info("RegulatoryGenerator ready (has_key=%s).", _generator.has_key)
    return _generator


def reset_singletons() -> None:
    """Reset cached singletons — used only during testing."""
    global _retriever, _generator
    _retriever = None
    _generator = None
