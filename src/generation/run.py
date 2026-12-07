"""Command-line interface to execute grounded regulatory answer generation.

Usage:
    python -m src.generation.run --query "What are the KYC norms for bank accounts?" [--regulator RBI] [--include-withdrawn]
"""

import argparse
import json
import logging
import sys

from config import settings
from src.generation.generator import RegulatoryGenerator
from src.retrieval.hybrid_retriever import HybridRetriever

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("src.generation.run")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate strictly grounded financial regulatory answers with citation validation."
    )
    parser.add_argument(
        "--query",
        "-q",
        type=str,
        required=True,
        help="Regulatory question to answer",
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
        help="Number of chunks to retrieve for context (default: 5)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=settings.gemini_model_name,
        help=f"Gemini model name (default: {settings.gemini_model_name})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Output raw JSON response",
    )

    args = parser.parse_args()

    # 1. Retrieve relevant context chunks
    print(f"\n[1/3] Retrieving regulatory context for query: '{args.query}'...")
    regulator_filter = args.regulator.upper() if args.regulator else None
    retriever = HybridRetriever.load_default()
    retrieved_chunks = retriever.retrieve(
        query=args.query,
        top_k=args.top_k,
        regulator=regulator_filter,
        include_withdrawn=args.include_withdrawn,
    )
    print(f"      Retrieved {len(retrieved_chunks)} relevant candidate chunks.")

    # 2. Generate grounded answer
    print(f"\n[2/3] Generating answer via {args.model}...")
    generator = RegulatoryGenerator(model_name=args.model)
    answer = generator.generate_answer(
        question=args.query,
        retrieved_chunks=retrieved_chunks,
    )

    # 3. Output results
    if args.json:
        print(json.dumps(answer.model_dump(), indent=2))
        return 0

    print("\n" + "=" * 70)
    print(f"QUESTION: {answer.question}")
    print("=" * 70)

    if answer.error:
        print(f"\n[CONFIGURATION/RUNTIME ERROR]:\n{answer.error}\n")
        return 1

    if answer.abstained:
        print(f"\n[GENERATOR ABSTAINED]: {answer.answer}")
        if answer.abstention_reason:
            print(f"Reason: {answer.abstention_reason}")
    else:
        print(f"\nANSWER:\n{answer.answer}\n")

    print("-" * 70)
    print(f"VERIFICATION STATUS: {'FULLY VERIFIED (GROUNDED)' if answer.is_fully_verified else 'NOT FULLY VERIFIED'}")
    
    val = answer.citation_validation
    if val:
        print(f"Citations: {val.total_citations} total ({val.valid_citations} valid, {val.invalid_citations} invalid)")
        if val.hallucinated_chunk_ids:
            print(f"Hallucinated chunk IDs: {val.hallucinated_chunk_ids}")
        if val.metadata_mismatches:
            print(f"Metadata mismatches: {val.metadata_mismatches}")
        if val.withdrawn_warnings:
            print("\nWITHDRAWN REGULATORY WARNINGS:")
            for w in val.withdrawn_warnings:
                print(f"  * {w}")

    if answer.citations:
        print("\nSTRUCTURED CITATIONS:")
        for idx, cit in enumerate(answer.citations, 1):
            valid_mark = "[VALID]" if cit.is_valid else "[INVALID]"
            print(f"  {idx}. {valid_mark} Chunk: {cit.chunk_id}")
            print(f"     Doc: {cit.doc_id} | Regulator: {cit.regulator} | Status: {cit.status}")
            print(f"     Section: {cit.section_path} | Clause: {cit.clause or 'N/A'}")
            print(f"     Pages: {cit.page_start}-{cit.page_end}")
            if cit.validation_errors:
                print(f"     Errors: {', '.join(cit.validation_errors)}")

    if answer.warnings:
        print("\nADVISORY WARNINGS:")
        for w in answer.warnings:
            print(f"  ! {w}")

    print("=" * 70 + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
