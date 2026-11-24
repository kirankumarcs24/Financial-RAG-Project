"""CLI entry point for document hierarchy extraction.

Parses processed regulatory JSONs into document trees:
Document -> Preamble / Chapter / Part / Annexure -> Section / Regulation / Paragraph -> Clause -> Sub-clause.

Usage:
    python -m src.structure.run_hierarchy
    python -m src.structure.run_hierarchy --input data/processed --output data/processed/hierarchy
"""

import argparse
import json
import logging
from pathlib import Path
import sys
from typing import Any, Dict, List

from src.structure.hierarchy import (
    HierarchyNode,
    build_document_hierarchy,
    calculate_document_coverage,
    count_nodes_by_level,
    flatten_tree,
    save_hierarchy_tree,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("structure.hierarchy")


def print_document_hierarchy_summary(
    doc_id: str,
    tree: HierarchyNode,
    coverage: Dict[str, Any],
) -> None:
    """Print hierarchy statistics, coverage metrics, and the first 15 nodes."""
    flat = flatten_tree(tree)
    counts = count_nodes_by_level(tree)

    print("\n" + "=" * 120)
    print(f"DOCUMENT: {doc_id}  |  Total Nodes: {len(flat)}")
    print("=" * 120)

    # Coverage Report
    cov_pct = coverage["coverage_percentage"]
    target_str = "PASSED (>= 95%)" if coverage["meets_target"] else "FLAGGED (< 95%)"
    print(f"Text Coverage: {cov_pct:.2f}%  [{target_str}]")
    print(f"  - Cleaned Page Chars: {coverage['total_page_chars']:,}")
    print(f"  - Parsed Node Chars:  {coverage['total_node_chars']:,}")
    if coverage.get("missing_samples"):
        print("  - Sample Unmatched / Noise Text Blocks:")
        for sample in coverage["missing_samples"][:5]:
            print(f"      * {sample}")

    print("\nNode Count by Level:")
    for lvl, cnt in sorted(counts.items(), key=lambda x: x[1], reverse=True):
        print(f"  - {lvl:<18s}: {cnt:>4d}")

    print("\nFirst 15 Nodes:")
    header = f"  {'#':<3s} | {'Level':<15s} | {'Number':<14s} | {'Section Path / Title':<55s} | {'Pages':<10s}"
    print(header)
    print("  " + "-" * 115)

    for i, n in enumerate(flat[:15]):
        num_str = str(n.number or "—")
        path_or_title = n.section_path or n.title or ""
        if len(path_or_title) > 53:
            path_or_title = path_or_title[:50] + "..."
        page_str = f"pp.{n.page_start}-{n.page_end}"
        row = f"  {i+1:02d}  | {n.level:<15s} | {num_str:<14s} | {path_or_title:<55s} | {page_str:<10s}"
        print(row)
    print("=" * 120 + "\n")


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

    # Collect valid document JSON files (ignoring subdirectories and existing trees)
    json_files: List[Path] = [
        f for f in input_dir.glob("*.json")
        if f.is_file() and not f.name.endswith("_tree.json") and f.name != "doc_status.json"
    ]

    if args.doc_id:
        json_files = [f for f in json_files if f.stem == args.doc_id]

    if not json_files:
        logger.error("No processed document JSON files found in %s", input_dir)
        sys.exit(1)

    logger.info("Found %d document(s) to parse into hierarchy trees.", len(json_files))
    output_dir.mkdir(parents=True, exist_ok=True)

    coverage_summary: Dict[str, Dict[str, Any]] = {}

    for json_file in sorted(json_files):
        logger.info("Building hierarchy tree for: %s ...", json_file.name)
        with open(json_file, "r", encoding="utf-8") as f:
            doc_data = json.load(f)

        tree = build_document_hierarchy(doc_data)
        cov_info = calculate_document_coverage(doc_data, tree)
        coverage_summary[json_file.stem] = cov_info

        out_file = save_hierarchy_tree(tree, output_dir=output_dir, coverage_info=cov_info)
        logger.info("Saved hierarchy tree to: %s", out_file)
        print_document_hierarchy_summary(tree.node_id.split("#")[0], tree, cov_info)

    print("\n" + "=" * 90)
    print("HIERARCHY EXTRACTION OVERALL COVERAGE SUMMARY")
    print("=" * 90)
    header = f"{'Document ID':<38s} | {'Page Chars':<12s} | {'Node Chars':<12s} | {'Coverage':<10s} | {'Status'}"
    print(header)
    print("-" * 90)
    for doc_id, cov in sorted(coverage_summary.items()):
        status = "PASS" if cov["meets_target"] else "FLAGGED (<95%)"
        print(
            f"{doc_id:<38s} | {cov['total_page_chars']:>10,d}   | {cov['total_node_chars']:>10,d}   | {cov['coverage_percentage']:>8.2f}% | {status}"
        )
    print("=" * 90 + "\n")


if __name__ == "__main__":
    main()
