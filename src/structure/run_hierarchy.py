"""CLI entry point for document hierarchy extraction.

Parses processed regulatory JSONs into document trees:
Document -> Chapter/Part -> Section/Regulation/Paragraph -> Clause -> Sub-clause.

Usage:
    python -m src.structure.run_hierarchy
    python -m src.structure.run_hierarchy --input data/processed --output data/processed/hierarchy
"""

import argparse
import logging
from pathlib import Path
import sys
from typing import List

from src.structure.hierarchy import (
    build_document_hierarchy,
    count_nodes_by_level,
    flatten_tree,
    save_hierarchy_tree,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("structure.hierarchy")


def print_document_hierarchy_summary(doc_id: str, tree) -> None:
    """Print level counts and the first 15 nodes for a document tree."""
    flat = flatten_tree(tree)
    counts = count_nodes_by_level(tree)

    print("\n" + "=" * 115)
    print(f"DOCUMENT: {doc_id}  |  Total Nodes: {len(flat)}")
    print("=" * 115)
    print("Node Count by Level:")
    for lvl, cnt in sorted(counts.items(), key=lambda x: x[1], reverse=True):
        print(f"  - {lvl:<15s}: {cnt:>4d}")

    print("\nFirst 15 Nodes:")
    header = f"  {'#':<3s} | {'Level':<13s} | {'Number':<16s} | {'Title / Heading':<48s} | {'Pages':<10s}"
    print(header)
    print("  " + "-" * 110)

    for i, n in enumerate(flat[:15]):
        num_str = str(n.number or "—")
        title_str = str(n.title or "")
        if len(title_str) > 46:
            title_str = title_str[:43] + "..."
        page_str = f"pp.{n.page_start}-{n.page_end}"
        row = f"  {i+1:02d}  | {n.level:<13s} | {num_str:<16s} | {title_str:<48s} | {page_str:<10s}"
        print(row)
    print("=" * 115 + "\n")


def main() -> None:
    """Execute hierarchy extraction across processed documents."""
    parser = argparse.ArgumentParser(
        description="Extract regulatory document hierarchy trees (ICCA-RAG / Song et al.)."
    )
    parser.add_argument(
        "--input",
        type=str,
        default="data/processed",
        help="Input directory containing processed JSON files.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/processed/hierarchy",
        help="Output directory to store hierarchy trees.",
    )
    parser.add_argument(
        "--doc-id",
        type=str,
        default=None,
        help="Optional specific doc_id to process.",
    )

    args = parser.parse_args()
    input_dir = Path(args.input)
    output_dir = Path(args.output)

    if not input_dir.exists():
        logger.error("Input directory not found: %s", input_dir)
        sys.exit(1)

    # Collect valid document JSON files (ignoring subdirectories like hierarchy/)
    json_files: List[Path] = [
        f for f in input_dir.glob("*.json")
        if f.is_file() and not f.name.endswith("_tree.json")
    ]

    if args.doc_id:
        json_files = [f for f in json_files if f.stem == args.doc_id]

    if not json_files:
        logger.error("No processed document JSON files found in %s", input_dir)
        sys.exit(1)

    logger.info("Found %d document(s) to parse into hierarchy trees.", len(json_files))
    output_dir.mkdir(parents=True, exist_ok=True)

    for json_file in sorted(json_files):
        logger.info("Building hierarchy tree for: %s ...", json_file.name)
        tree = build_document_hierarchy(json_file)
        out_file = save_hierarchy_tree(tree, output_dir=output_dir)
        logger.info("Saved hierarchy tree to: %s", out_file)
        print_document_hierarchy_summary(tree.node_id.split("#")[0], tree)


if __name__ == "__main__":
    main()
