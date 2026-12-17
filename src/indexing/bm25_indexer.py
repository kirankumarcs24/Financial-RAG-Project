"""BM25 sparse lexical indexing module for regulatory child chunks.

Uses rank_bm25 (BM25Okapi) to index child chunks with exact keyword and clause matching,
enabling fast retrieval of circular references, section numbers, dates, and regulatory terms.
"""

import json
import logging
from pathlib import Path
import pickle
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)


def tokenize_for_bm25(text: str) -> List[str]:
    """Tokenize regulatory text into lowercase alphanumeric tokens for BM25.

    Args:
        text: Input string (clause text or query).

    Returns:
        List of lowercase tokens.
    """
    if not text:
        return []
    return re.findall(r"\w+", text.lower())


class BM25Indexer:
    """Manages creation, serialization, loading, and querying of BM25 lexical index."""

    def __init__(self) -> None:
        self.bm25: Optional[BM25Okapi] = None
        self.chunks: List[Dict[str, Any]] = []
        self.parent_chunks: Dict[str, Dict[str, Any]] = {}
        self.corpus_tokens: List[List[str]] = []

    def build_index(
        self,
        chunks: List[Dict[str, Any]],
        parent_chunks: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> BM25Okapi:
        """Build BM25Okapi index over child chunks.

        Args:
            chunks: List of child chunk dictionaries (is_parent == False).
            parent_chunks: Mapping of parent_chunk_id to parent chunk dictionary.

        Returns:
            Fitted BM25Okapi instance.
        """
        self.chunks = chunks
        self.parent_chunks = parent_chunks or {}
        self.corpus_tokens = []

        logger.info("Tokenizing %d child chunks for BM25 indexing...", len(chunks))
        for c in chunks:
            # Tokenize full_content which includes context_header and substantive text
            content_to_index = c.get("full_content") or f"{c.get('context_header', '')}\n\n{c.get('text', '')}"
            tokens = tokenize_for_bm25(content_to_index)
            self.corpus_tokens.append(tokens)

        self.bm25 = BM25Okapi(self.corpus_tokens)
        logger.info("BM25 index successfully built across %d documents.", len(self.chunks))
        return self.bm25

    def save(self, index_dir: Union[str, Path]) -> Path:
        """Persist BM25 model, indexed child chunks, and parent chunk map to disk.

        Args:
            index_dir: Target directory path.

        Returns:
            Path to saved index directory.
        """
        out_dir = Path(index_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        if self.bm25 is None or not self.chunks:
            raise ValueError("Cannot save empty BM25 index")

        # 1. Save BM25 model
        model_file = out_dir / "bm25_model.pkl"
        with open(model_file, "wb") as f:
            pickle.dump(self.bm25, f)

        # 2. Save indexed child chunks
        chunks_file = out_dir / "indexed_chunks.json"
        with open(chunks_file, "w", encoding="utf-8") as f:
            json.dump(self.chunks, f, indent=2, ensure_ascii=False)

        # 3. Save parent chunks map
        parents_file = out_dir / "parent_chunks.json"
        with open(parents_file, "w", encoding="utf-8") as f:
            json.dump(self.parent_chunks, f, indent=2, ensure_ascii=False)

        logger.info("BM25 index and chunk metadata saved to: %s", out_dir)
        return out_dir

    def load(self, index_dir: Union[str, Path]) -> "BM25Indexer":
        """Load BM25 model, indexed child chunks, and parent chunk map from disk.

        Args:
            index_dir: Path to directory containing persisted BM25 files.

        Returns:
            Self loaded with BM25 model and chunk maps.
        """
        in_dir = Path(index_dir)
        model_file = in_dir / "bm25_model.pkl"
        chunks_file = in_dir / "indexed_chunks.json"
        parents_file = in_dir / "parent_chunks.json"

        if not model_file.exists() or not chunks_file.exists():
            raise FileNotFoundError(f"BM25 index files not found in: {in_dir}")

        with open(model_file, "rb") as f:
            self.bm25 = pickle.load(f)

        with open(chunks_file, "r", encoding="utf-8") as f:
            self.chunks = json.load(f)

        if parents_file.exists():
            with open(parents_file, "r", encoding="utf-8") as f:
                self.parent_chunks = json.load(f)
        else:
            self.parent_chunks = {}

        logger.info("Loaded BM25 index with %d chunks from %s", len(self.chunks), in_dir)
        return self

    def search(
        self,
        query: str,
        top_k: int = 25,
        regulator: Optional[str] = None,
        include_withdrawn: bool = False,
    ) -> List[Tuple[Dict[str, Any], float]]:
        """Search BM25 index with regulatory lifecycle and regulator filtering.

        Args:
            query: Natural language query string.
            top_k: Maximum number of candidate chunks to return.
            regulator: Optional regulator filter ('RBI', 'SEBI', 'IRDAI').
            include_withdrawn: Whether to include withdrawn regulations (default False).

        Returns:
            List of (chunk_dict, bm25_score) tuples ordered by descending score.
        """
        if self.bm25 is None or not self.chunks:
            raise RuntimeError("BM25 index is not initialized or loaded.")

        query_tokens = tokenize_for_bm25(query)
        if not query_tokens:
            return []

        raw_scores = self.bm25.get_scores(query_tokens)

        # Pair scores with chunks and apply filters
        scored_candidates: List[Tuple[Dict[str, Any], float]] = []
        regulator_filter = regulator.strip().upper() if regulator else None

        for chunk, score in zip(self.chunks, raw_scores):
            # Only consider actual term matches
            if score <= 0.0:
                continue

            # Lifecycle filter: exclude withdrawn/superseded documents unless explicitly enabled
            chunk_status = str(chunk.get("metadata", {}).get("status", "active")).lower()
            if not include_withdrawn and chunk_status in {"withdrawn", "superseded"}:
                continue

            # Regulator filter
            if regulator_filter:
                chunk_reg = (chunk.get("metadata", {}).get("regulator") or "").upper()
                if chunk_reg != regulator_filter:
                    continue

            scored_candidates.append((chunk, float(score)))

        # Sort descending by BM25 score
        scored_candidates.sort(key=lambda x: x[1], reverse=True)
        return scored_candidates[:top_k]
