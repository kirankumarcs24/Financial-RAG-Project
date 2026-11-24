"""Optional Cross-Encoder reranking module.

Provides semantic reranking using cross-encoders (e.g. BAAI/bge-reranker-v2-m3).
Disabled by default; gracefully falls back to reciprocal rank fusion (RRF) scores
when offline or when the model is disabled.
"""

import logging
from typing import Any, List, Optional

logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    """Reranker using cross-encoder architecture to refine hybrid retrieval rankings."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-reranker-v2-m3",
        enabled: bool = False,
    ) -> None:
        """Initialize CrossEncoderReranker.

        Args:
            model_name: HuggingFace model identifier for cross-encoder.
            enabled: Whether reranking is active (default: False).
        """
        self.model_name = model_name
        self.enabled = enabled
        self._model: Optional[Any] = None
        self._load_attempted = False

    def _init_model(self) -> None:
        """Lazily load cross-encoder model if enabled."""
        if self._load_attempted:
            return
        self._load_attempted = True

        if not self.enabled:
            return

        try:
            from sentence_transformers import CrossEncoder

            self._model = CrossEncoder(self.model_name, local_files_only=True)
            logger.info("Loaded CrossEncoder model: %s", self.model_name)
        except Exception as exc:
            logger.info(
                "CrossEncoder %s unavailable locally (%s). Disabling reranker.",
                self.model_name,
                exc,
            )
            self._model = None
            self.enabled = False

    def rerank(
        self,
        query: str,
        candidates: List[Any],
        top_n: int = 5,
    ) -> List[Any]:
        """Rerank candidate chunks according to cross-encoder score.

        Args:
            query: User search query.
            candidates: List of RetrievedChunk objects.
            top_n: Number of top candidates to return.

        Returns:
            Reranked list of RetrievedChunk objects.
        """
        if not candidates:
            return []

        if not self.enabled:
            return candidates[:top_n]

        self._init_model()
        if self._model is None:
            return candidates[:top_n]

        try:
            pairs = [[query, c.full_content] for c in candidates]
            scores = self._model.predict(pairs)
            for c, s in zip(candidates, scores):
                c.final_score = float(s)

            reranked = sorted(candidates, key=lambda x: x.final_score, reverse=True)
            return reranked[:top_n]
        except Exception as exc:
            logger.warning("Reranking failed (%s); retaining RRF rank.", exc)
            return candidates[:top_n]
