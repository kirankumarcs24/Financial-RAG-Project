"""Command-line interface to execute hybrid retrieval queries.

Usage:
    python -m src.retrieval.run --query "What is Customer Due Diligence?" [--regulator RBI] [--include-withdrawn]
"""

import argparse
import logging
import sys

from src.retrieval.hybrid_retriever import HybridRetriever

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("src.retrieval.run")


def format_snippet(text: str, max_len: int = 250) -> str:
    """Truncate text cleanly with ellipsis if exceeding max length."""
    if not text:
        return ""
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[:max_len] + "..."


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Query the Indian Financial Regulatory Hybrid Retrieval Pipeline."
    )
    parser.add_argument(
        "--query",
        "-q",
        type=str,
        required=True,
        help="Natural language regulatory question or search query",
    )
    parser.add_argument(
        "--regulator",
        "-r",
        type=str,
        default=None,
        choices=["RBI", "SEBI", "IRDAI", "rbi", "sebi", "irdai"],
        help="Optional regulator filter (RBI, SEBI, IRDAI)",
    )
    parser.add_argument(
        "--include-withdrawn",
        action="store_true",
        default=False,
        help="Include withdrawn regulations (e.g. RBI KYC 2016)",
    )
    parser.add_argument(
        "--top-k",
        "-k",
        type=int,
        default=5,
        help="Number of chunks to return (default: 5)",
    )
    parser.add_argument(
        "--rerank",
        action="store_true",
        default=False,
        help="Enable cross-encoder reranking (BAAI/bge-reranker-v2-m3)",
    )

    args = parser.parse_args()

    regulator_filter = args.regulator.upper() if args.regulator else None

    print("\n" + "=" * 80)
    print("STRUCTURE-AWARE HYBRID RETRIEVAL")
    print("=" * 80)
    print(f"Query:              '{args.query}'")
    print(f"Regulator Filter:   {regulator_filter or 'All Regulators'}")
    print(f"Include Withdrawn:  {args.include_withdrawn}")
    print(f"Top K:              {args.top_k}")
    print(f"Rerank Active:      {args.rerank}")
    print("=" * 80 + "\n")

    try:
        retriever = HybridRetriever.load_default()
        results = retriever.retrieve(
            query=args.query,
            top_k=args.top_k,
            regulator=regulator_filter,
            include_withdrawn=args.include_withdrawn,
            rerank=args.rerank,
        )

        if not results:
            print("No matching regulatory chunks found.")
            return 0

        for idx, r in enumerate(results, start=1):
            status_indicator = f"[{r.status.upper()}]" if r.status == "withdrawn" else f"[{r.status}]"
            print(f"Result #{idx} | {status_indicator} {r.regulator} | Chunk ID: {r.chunk_id}")
            print(f"  RRF Score:    {r.rrf_score:.5f} (Final Score: {r.final_score:.5f})")
            bm25_info = f"Rank {r.bm25_rank} (score: {r.bm25_score:.2f})" if r.bm25_rank else "Not in top BM25"
            dense_info = f"Rank {r.dense_rank} (score: {r.dense_score:.4f})" if r.dense_rank else "Not in top Dense"
            print(f"  Component:    BM25: {bm25_info} | Dense: {dense_info}")
            print(f"  Document:     {r.title} ({r.doc_id})")
            if r.reference_number:
                print(f"  Reference:    {r.reference_number}")
            print(f"  Section Path: {r.section_path}")
            if r.clause:
                print(f"  Clause:       {r.clause}")
            print(f"  Pages:        {r.page_start} - {r.page_end} | Node ID: {r.node_id}")
            if r.context_header:
                print(f"  Context Hdr:  {format_snippet(r.context_header, 140)}")
            print(f"  Text:         {format_snippet(r.text, 260)}")
            if r.parent_context:
                print(f"  Parent Ctx:   {format_snippet(r.parent_context, 200)} [Parent ID: {r.parent_chunk_id}]")
            print("-" * 80)

        return 0
    except Exception as exc:
        logger.exception("Retrieval failed: %s", exc)
        print(f"Error during retrieval: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
