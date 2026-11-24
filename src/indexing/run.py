"""Command-line interface to execute the full indexing pipeline.

Usage:
    python -m src.indexing.run [--recreate] [--chunks-dir DIR]
"""

import argparse
import logging
from pathlib import Path
import sys

from src.indexing.indexer import RegulatoryIndexer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("src.indexing.run")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Index regulatory child chunks with BM25 (sparse) and Qdrant (dense)."
    )
    parser.add_argument(
        "--chunks-dir",
        type=str,
        default=None,
        help="Path to directory containing *_chunks.json files",
    )
    parser.add_argument(
        "--bm25-dir",
        type=str,
        default=None,
        help="Path to directory to store BM25 index",
    )
    parser.add_argument(
        "--qdrant-path",
        type=str,
        default=None,
        help="Filesystem path for local Qdrant database",
    )
    parser.add_argument(
        "--recreate",
        action="store_true",
        default=False,
        help="Recreate Qdrant collection from scratch (default: False, preserves existing points)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        default=True,
        help="Resume indexing missing chunks only (default: True)",
    )
    parser.add_argument(
        "--no-resume",
        action="store_false",
        dest="resume",
        help="Do not check for existing points; index all chunks",
    )
    parser.add_argument(
        "--inspect",
        action="store_true",
        default=False,
        help="Read-only audit of collection state, genuine BGE-M3 vectors, and fallback counts without indexing",
    )
    parser.add_argument(
        "--dense-only",
        action="store_true",
        default=False,
        help="Rebuild or resume ONLY the dense Qdrant index (does not modify BM25 or parent chunks)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=4,
        help="Batch size for dense embedding and point upserts (default: 4 for CPU)",
    )
    parser.add_argument(
        "--num-threads",
        type=int,
        default=None,
        help="Number of CPU threads for PyTorch (default: min(8, cpu_count))",
    )
    parser.add_argument(
        "--allow-fallback",
        action="store_true",
        default=False,
        help="Allow deterministic fallback if neural model loading fails (default: False)",
    )
    parser.add_argument(
        "--report-path",
        type=str,
        default=None,
        help="Path to save the indexing report JSON",
    )

    args = parser.parse_args()

    logger.info("Initializing RegulatoryIndexer...")
    indexer = RegulatoryIndexer(
        chunks_dir=Path(args.chunks_dir) if args.chunks_dir else None,
        bm25_dir=Path(args.bm25_dir) if args.bm25_dir else None,
        qdrant_path=args.qdrant_path,
    )

    try:
        if args.inspect:
            audit = indexer.inspect_dense_index()
            print("\n" + "=" * 60)
            print("QDRANT COLLECTION AUDIT REPORT")
            print("=" * 60)
            print(f"Collection Name:        {audit['collection_name']}")
            print(f"Collection Exists:      {audit['collection_exists']}")
            print(f"Total Points:           {audit['total_points']}")
            print(f"Genuine BGE-M3 Vectors: {audit['genuine_points']}")
            print(f"Fallback Vectors:       {audit['fallback_points']}")
            print("\nPer-Document Breakdown:")
            for doc, s in audit.get("documents", {}).items():
                print(f"  {doc:35s}: Genuine={s['genuine']:4d} | Fallback={s['fallback']:4d} | Total={s['total']:4d}")
            print("=" * 60 + "\n")
            return 0

        if args.dense_only:
            stats = indexer.build_dense_only(
                recreate=args.recreate,
                resume=args.resume,
                batch_size=args.batch_size,
                allow_fallback=args.allow_fallback,
                num_threads=args.num_threads,
                report_path=args.report_path,
            )
            print("\n" + "=" * 60)
            print("DENSE QDRANT INDEXING COMPLETED (GENUINE BGE-M3)")
            print("=" * 60)
            print(f"Model Name:             {stats['model_name']}")
            print(f"Model Loaded:           {stats['model_loaded']}")
            print(f"Fallback Used:          {stats['fallback_used']}")
            print(f"Embedding Dimensions:   {stats['embedding_dimensions']}")
            print(f"Child Chunks Loaded:    {stats['child_chunks_loaded']}")
            print(f"Total Points in Qdrant: {stats['qdrant_total_points']}")
            print(f"CPU Threads:            {stats.get('cpu_threads')}")
            print(f"Batch Size:             {stats.get('batch_size')}")
            print(f"Qdrant Storage Path:    {stats['qdrant_path']}")
            print("=" * 60 + "\n")
        else:
            stats = indexer.build_all(recreate=args.recreate, dense_batch_size=args.batch_size)
            print("\n" + "=" * 60)
            print("REGULATORY INDEXING PIPELINE COMPLETED SUCCESSFULLY")
            print("=" * 60)
            print(f"Child Chunks Indexed:   {stats['child_chunks_indexed']}")
            print(f"Parent Chunks Stored:   {stats['parent_chunks_indexed']}")
            print(f"Qdrant Vectors Created: {stats['qdrant_points']}")
            print(f"BM25 Index Directory:   {stats['bm25_dir']}")
            print(f"Qdrant Storage Path:    {stats['qdrant_path']}")
            print("=" * 60 + "\n")
        return 0
    except Exception as exc:
        logger.exception("Indexing failed: %s", exc)
        return 1
    finally:
        indexer.close()


if __name__ == "__main__":
    sys.exit(main())
