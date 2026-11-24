"""High-level indexing coordinator for regulatory child chunks.

Loads processed chunks across all regulatory documents, separates child chunks
for retrieval indexing and parent chunks for contextual expansion, and builds
both sparse BM25 and dense Qdrant vector indexes.
"""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from config import settings
from src.indexing.bm25_indexer import BM25Indexer
from src.indexing.dense_indexer import DenseIndexer

logger = logging.getLogger(__name__)

DEFAULT_CHUNKS_DIR = settings.data_processed_dir / "chunks"
DEFAULT_BM25_DIR = settings.base_dir / "data" / "bm25_index"


class RegulatoryIndexer:
    """Orchestrates sparse (BM25) and dense (Qdrant) indexing across all regulatory documents."""

    def __init__(
        self,
        chunks_dir: Optional[Path] = None,
        bm25_dir: Optional[Path] = None,
        qdrant_path: Optional[str] = None,
    ) -> None:
        """Initialize RegulatoryIndexer.

        Args:
            chunks_dir: Path to processed chunks directory.
            bm25_dir: Path to directory for persisting BM25 index.
            qdrant_path: Filesystem path or ':memory:' for Qdrant storage.
        """
        self.chunks_dir = Path(chunks_dir) if chunks_dir else DEFAULT_CHUNKS_DIR
        self.bm25_dir = Path(bm25_dir) if bm25_dir else DEFAULT_BM25_DIR
        self.qdrant_path = qdrant_path or str(settings.qdrant_path)

        self.bm25_indexer = BM25Indexer()
        self.dense_indexer: Optional[DenseIndexer] = None

        self.child_chunks: List[Dict[str, Any]] = []
        self.parent_chunks: Dict[str, Dict[str, Any]] = {}

    def get_dense_indexer(
        self,
        allow_fallback: bool = True,
        num_threads: Optional[int] = None,
    ) -> DenseIndexer:
        """Get or lazily initialize DenseIndexer, avoiding redundant client locking.

        Args:
            allow_fallback: Whether fallback embeddings are allowed.
            num_threads: Optional CPU thread count for PyTorch.

        Returns:
            DenseIndexer instance.
        """
        if self.dense_indexer is None:
            self.dense_indexer = DenseIndexer(
                qdrant_path=self.qdrant_path,
                allow_fallback=allow_fallback,
                num_threads=num_threads,
            )
        else:
            self.dense_indexer.allow_fallback = allow_fallback
            if num_threads:
                self.dense_indexer.num_threads = num_threads
        return self.dense_indexer

    def inspect_dense_index(self) -> Dict[str, Any]:
        """Audit existing Qdrant collection points, genuine vectors, and fallback status."""
        dense = self.get_dense_indexer(allow_fallback=True)
        return dense.inspect_collection()

    def close(self) -> None:
        """Close indexer client connections."""
        if self.dense_indexer is not None:
            self.dense_indexer.close()

    def load_chunks(
        self,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        """Load and partition all chunks from chunk JSON files in chunks_dir.

        Returns:
            Tuple of (list_of_child_chunks, dict_of_parent_chunks_by_id).
        """
        if not self.chunks_dir.exists():
            raise FileNotFoundError(f"Chunks directory not found: {self.chunks_dir}")

        chunk_files = [
            f
            for f in sorted(self.chunks_dir.glob("*_chunks.json"))
            if f.name != "parent_chunks.json"
        ]
        if not chunk_files:
            raise FileNotFoundError(f"No chunk files found in {self.chunks_dir}")

        all_children: List[Dict[str, Any]] = []
        all_parents: Dict[str, Dict[str, Any]] = {}

        logger.info("Found %d chunk files in %s", len(chunk_files), self.chunks_dir)
        for chunk_file in chunk_files:
            logger.info("Reading chunks from: %s", chunk_file.name)
            with open(chunk_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            file_chunks = data.get("chunks", [])
            for c in file_chunks:
                if c.get("is_parent"):
                    all_parents[c["chunk_id"]] = c
                else:
                    all_children.append(c)

        logger.info(
            "Loaded total %d child chunks and %d parent chunks.",
            len(all_children),
            len(all_parents),
        )

        self.child_chunks = all_children
        self.parent_chunks = all_parents
        return self.child_chunks, self.parent_chunks

    def build_all(
        self,
        recreate: bool = True,
        dense_batch_size: int = 64,
    ) -> Dict[str, Any]:
        """Build both BM25 and Qdrant indexes and persist parent chunks.

        Args:
            recreate: Whether to recreate the Qdrant collection.
            dense_batch_size: Batch size for dense embedding and upsert.

        Returns:
            Dictionary with indexing summary statistics.
        """
        if not self.child_chunks or not self.parent_chunks:
            self.load_chunks()

        # 1. Build and save BM25 index
        logger.info("Building BM25 index over %d child chunks...", len(self.child_chunks))
        self.bm25_indexer.build_index(self.child_chunks, self.parent_chunks)
        self.bm25_indexer.save(self.bm25_dir)

        # 2. Build dense Qdrant index
        logger.info("Building Qdrant dense index in %s...", self.qdrant_path)
        dense = self.get_dense_indexer(allow_fallback=True)
        upserted_count = dense.index_chunks(
            chunks=self.child_chunks,
            batch_size=dense_batch_size,
            recreate=recreate,
        )

        # 3. Save parent chunks map in chunks dir as well for standalone access
        parent_map_path = self.chunks_dir / "parent_chunks.json"
        with open(parent_map_path, "w", encoding="utf-8") as f:
            json.dump(self.parent_chunks, f, indent=2, ensure_ascii=False)
        logger.info("Saved parent chunks map to: %s", parent_map_path)

        stats = {
            "child_chunks_indexed": len(self.child_chunks),
            "parent_chunks_indexed": len(self.parent_chunks),
            "qdrant_points": upserted_count,
            "bm25_dir": str(self.bm25_dir),
            "qdrant_path": str(self.qdrant_path),
        }
        logger.info("Indexing complete: %s", stats)
        return stats

    def build_dense_only(
        self,
        recreate: bool = False,
        resume: bool = True,
        batch_size: int = 4,
        allow_fallback: bool = False,
        num_threads: Optional[int] = None,
        report_path: Optional[Union[str, Path]] = None,
    ) -> Dict[str, Any]:
        """Rebuild or resume ONLY the persistent Qdrant dense vector index.

        Ensures genuine BAAI/bge-m3 embeddings are used without modifying BM25,
        source PDFs, processed chunk JSONs, or parent chunk maps.

        Args:
            recreate: Whether to recreate the Qdrant collection from scratch (default: False).
            resume: Whether to resume and index only missing/fallback chunks (default: True).
            batch_size: Batch size for dense embedding and upsert (default: 4 for CPU).
            allow_fallback: Whether fallback embeddings are allowed (default: False).
            num_threads: Optional CPU thread count for PyTorch.
            report_path: Path to save the indexing report JSON.

        Returns:
            Dictionary with dense indexing report and statistics.
        """
        if not self.child_chunks:
            self.load_chunks()

        # Get or initialize DenseIndexer with strict fallback policy and CPU thread config
        dense = self.get_dense_indexer(
            allow_fallback=allow_fallback,
            num_threads=num_threads,
        )

        logger.info(
            "Starting dense indexing in '%s' (recreate=%s, resume=%s, batch_size=%d, allow_fallback=%s, CPU threads=%d)...",
            self.qdrant_path,
            recreate,
            resume,
            batch_size,
            allow_fallback,
            dense.num_threads,
        )

        final_count = dense.index_chunks(
            chunks=self.child_chunks,
            batch_size=batch_size,
            recreate=recreate,
            resume=resume,
        )

        # Build indexing report
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "model_name": dense.model_name,
            "model_loaded": dense.model_loaded,
            "fallback_used": dense.fallback_used,
            "embedding_dimensions": dense.vector_size,
            "child_chunks_loaded": len(self.child_chunks),
            "qdrant_total_points": final_count,
            "collection_name": dense.collection_name,
            "qdrant_path": str(self.qdrant_path),
            "cpu_threads": dense.num_threads,
            "batch_size": batch_size,
        }

        # Save report
        out_report_path = (
            Path(report_path)
            if report_path
            else Path(settings.base_dir / "data" / "dense_indexing_report.json")
        )
        out_report_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        logger.info("Saved dense indexing report to: %s", out_report_path)

        return report
