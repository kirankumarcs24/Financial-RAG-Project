"""CLI entry point for structure-aware parent-child chunking.

Parses hierarchy trees and document metadata into parent-child chunks:
Parent Chunks: Provision-level context containers (sections, regulations, paragraphs).
Child Chunks: Retrieval units (clauses, subclauses, definition items).

Usage:
    python -m src.structure.run_chunking
    python -m src.structure.run_chunking --doc-id rbi_kyc_commercial_banks_2025
"""

import argparse
import json
import logging
from pathlib import Path
import sys
from typing import Dict, List

from config import settings
from src.structure.chunking import (
    Chunk,
    create_chunks_from_tree,
    save_chunks_to_json,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("structure.chunking")


def print_document_chunk_summary(doc_id: str, chunks: List[Chunk]) -> None:
    """Print parent-child statistics, token distribution, and sample chunks."""
    parents = [c for c in chunks if c.is_parent]
    children = [c for c in chunks if not c.is_parent]

    child_full_tokens = [c.token_count for c in children]
    child_text_tokens = [c.text_token_count for c in children]

    print("\n" + "=" * 115)
    print(f"DOCUMENT CHUNKING: {doc_id}  |  Total Chunks: {len(chunks)}")
    print("=" * 115)
    print(f"Parent Provisions: {len(parents):>4d}")
    print(f"Child Retrieval Units: {len(children):>4d}")
    if children:
        print("\nChild Chunk Token Stats (with Song et al. Context Header):")
        print(f"  - Min Tokens: {min(child_full_tokens):>4d}")
        print(f"  - Max Tokens: {max(child_full_tokens):>4d}")
        print(f"  - Avg Tokens: {sum(child_full_tokens) / len(child_full_tokens):>6.1f}")
        print("\nChild Pure Text Tokens (Original Regulatory Clause Text):")
        print(f"  - Min Tokens: {min(child_text_tokens):>4d}")
        print(f"  - Max Tokens: {max(child_text_tokens):>4d}")
        print(f"  - Avg Tokens: {sum(child_text_tokens) / len(child_text_tokens):>6.1f}")

    print("\nSample Chunks (First 5 Children):")
    header = f"  {'#':<3s} | {'Chunk ID':<35s} | {'Parent ID':<35s} | {'Tokens':<8s} | {'Path / Clause'}"
    print(header)
    print("  " + "-" * 110)

    for i, c in enumerate(children[:5]):
        path_str = f"[{c.clause or '—'}] {c.section_path}"
        if len(path_str) > 40:
            path_str = path_str[:37] + "..."
        row = f"  {i+1:02d}  | {c.chunk_id:<35s} | {str(c.parent_chunk_id):<35s} | {c.token_count:>4d} tok | {path_str}"
        print(row)
    print("=" * 115 + "\n")


def main() -> None:
    """Execute parent-child chunking across all processed regulatory documents."""
    parser = argparse.ArgumentParser(
        description="Structure-aware parent-child chunking for Indian financial regulations."
    )
    parser.add_argument(
        "--input-hierarchy",
        type=str,
        default="data/processed/hierarchy",
        help="Directory containing hierarchy tree JSON files.",
    )
    parser.add_argument(
        "--input-processed",
        type=str,
        default="data/processed",
        help="Directory containing processed document JSON files.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/processed/chunks",
        help="Directory to save generated chunk JSON files.",
    )
    parser.add_argument(
        "--doc-id",
        type=str,
        default=None,
        help="Optional specific doc_id to process.",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=settings.chunk_size,
        help=f"Maximum chunk size in tokens (default: {settings.chunk_size}).",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=settings.chunk_overlap,
        help=f"Token overlap for split long leaves (default: {settings.chunk_overlap}).",
    )

    args = parser.parse_args()
    hier_dir = Path(args.input_hierarchy)
    proc_dir = Path(args.input_processed)
    out_dir = Path(args.output)

    if not hier_dir.exists():
        logger.error("Hierarchy directory not found: %s", hier_dir)
        sys.exit(1)

    tree_files = sorted(hier_dir.glob("*_tree.json"))
    if args.doc_id:
        tree_files = [f for f in tree_files if f.name == f"{args.doc_id}_tree.json"]

    if not tree_files:
        logger.error("No hierarchy tree JSON files found in %s", hier_dir)
        sys.exit(1)

    logger.info("Found %d hierarchy tree(s) to chunk.", len(tree_files))
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_records = []

    for tree_file in tree_files:
        doc_id = tree_file.stem.replace("_tree", "")
        doc_proc_file = proc_dir / f"{doc_id}.json"

        if not doc_proc_file.exists():
            logger.warning("Processed document file not found: %s, skipping", doc_proc_file)
            continue

        logger.info("Chunking document: %s ...", doc_id)
        with open(tree_file, "r", encoding="utf-8") as f:
            tree_data = json.load(f)
        with open(doc_proc_file, "r", encoding="utf-8") as f:
            doc_data = json.load(f)

        chunks = create_chunks_from_tree(
            doc_data=doc_data,
            tree_data=tree_data,
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
        )

        out_file = save_chunks_to_json(chunks, output_dir=out_dir)
        logger.info("Saved %d chunks to: %s", len(chunks), out_file)
        print_document_chunk_summary(doc_id, chunks)

        parents = [c for c in chunks if c.is_parent]
        children = [c for c in chunks if not c.is_parent]
        summary_records.append({
            "doc_id": doc_id,
            "status": doc_data["metadata"]["status"],
            "total_chunks": len(chunks),
            "parent_chunks": len(parents),
            "child_chunks": len(children),
        })

    print("\n" + "=" * 90)
    print("PARENT-CHILD CHUNKING OVERALL SUMMARY")
    print("=" * 90)
    header = f"{'Document ID':<35s} | {'Status':<10s} | {'Parents':<8s} | {'Children':<9s} | {'Total'}"
    print(header)
    print("-" * 90)
    for rec in summary_records:
        print(
            f"{rec['doc_id']:<35s} | {rec['status']:<10s} | {rec['parent_chunks']:>7d}  | {rec['child_chunks']:>8d}  | {rec['total_chunks']:>6d}"
        )
    print("=" * 90 + "\n")


if __name__ == "__main__":
    main()
