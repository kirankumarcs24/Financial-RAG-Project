"""CLI runner for the ReguLens Financial Regulatory Evaluation Suite.

Usage:
    # 1. Standard offline retrieval evaluation (BM25 vs Dense vs Hybrid)
    python -m src.evaluation.run

    # 2. Evaluation with custom top-K depth
    python -m src.evaluation.run --top-k 10

    # 3. Optional live answer generation & citation validation (requires GEMINI_API_KEY)
    python -m src.evaluation.run --live-generation
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

# Add project root to path if executed directly
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from config import settings
from src.evaluation.evaluator import ReguLensEvaluator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("src.evaluation.run")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run comprehensive evaluation of ReguLens Indian Financial Regulatory RAG."
    )
    parser.add_argument(
        "--benchmark",
        "-b",
        type=str,
        default=str(settings.base_dir / "data" / "evaluation_benchmark.json"),
        help="Path to evaluation benchmark JSON file (default: data/evaluation_benchmark.json)",
    )
    parser.add_argument(
        "--top-k",
        "-k",
        type=int,
        default=5,
        help="Top-K candidates to evaluate for retrieval metrics (default: 5)",
    )
    parser.add_argument(
        "--live-generation",
        action="store_true",
        default=False,
        help="Enable live Gemini answer generation and citation verification (default: False, retrieval-only)",
    )
    parser.add_argument(
        "--test-case-ids",
        "-t",
        nargs="+",
        type=str,
        default=None,
        help="Optional list of specific test case IDs to evaluate (e.g. -t TC-RBI-001 TC-SEBI-003 or comma-separated).",
    )
    parser.add_argument(
        "--output-json",
        type=str,
        default=str(settings.base_dir / "data" / "evaluation_report.json"),
        help="Path to output JSON report (default: data/evaluation_report.json)",
    )
    parser.add_argument(
        "--output-md",
        type=str,
        default=str(settings.base_dir / "data" / "evaluation_report.md"),
        help="Path to output Markdown report (default: data/evaluation_report.md)",
    )
    return parser.parse_args()


def print_console_summary(report: Any, k: int) -> None:
    """Print readable ASCII summary tables to console."""
    sep = "=" * 80
    print("\n" + sep)
    print("REGULENS FINANCIAL REGULATORY RAG — EVALUATION RESULTS")
    print(sep)
    print(f"Benchmark:      {report.benchmark_name} (v{report.benchmark_version})")
    print(f"Timestamp:      {report.timestamp}")
    print(f"Top-K Depth:    {k}")
    print(f"Queries Tested: {report.configuration.get('total_queries_evaluated', len(report.test_cases))}")
    print(f"Live Gen:       {report.configuration.get('live_generation_enabled', False)}")
    print(sep)

    print("\n[1] RETRIEVAL COMPARISON (BM25 vs. Dense vs. Hybrid RRF)")
    print("-" * 80)
    print(f"{'Subset':<28} | {'Mode':<18} | {'Recall@K':<10} | {'Prec@K':<10} | {'MRR':<8} | {'nDCG@K':<8}")
    print("-" * 80)

    for subset_key, subset_label in [
        ("active_queries", "Active Regulatory Law"),
        ("historical_queries", "Historical Withdrawn"),
        ("all_relevant_queries", "All Supported Queries"),
    ]:
        if subset_key in report.summary_retrieval:
            modes = report.summary_retrieval[subset_key]
            for mode_key, mode_label in [("bm25", "BM25 (Sparse)"), ("dense", "BGE-M3 (Dense)"), ("hybrid", "Hybrid (RRF)")]:
                m = modes[mode_key]
                print(
                    f"{subset_label:<28} | {mode_label:<18} | {m.mean_recall_at_k:<10.4f} | {m.mean_precision_at_k:<10.4f} | {m.mean_mrr:<8.4f} | {m.mean_ndcg_at_k:<8.4f}"
                )
            print("-" * 80)

    print("\n[2] CATEGORY BREAKDOWN (HYBRID RRF)")
    print("-" * 80)
    print(f"{'Category':<28} | {'Count':<5} | {'Recall@K':<10} | {'Prec@K':<10} | {'MRR':<8} | {'nDCG@K':<8}")
    print("-" * 80)
    for cat_name, modes in report.category_retrieval.items():
        h = modes["hybrid"]
        print(f"{cat_name:<28} | {h.count:<5} | {h.mean_recall_at_k:<10.4f} | {h.mean_precision_at_k:<10.4f} | {h.mean_mrr:<8.4f} | {h.mean_ndcg_at_k:<8.4f}")
    print("-" * 80)

    if report.generation_summary:
        print("\n[3] GENERATION & CITATION QUALITY")
        print("-" * 80)
        gs = report.generation_summary
        print(f"Citation Precision:          {gs.get('mean_citation_precision', 0.0):.4f}")
        print(f"Citation Completeness:       {gs.get('mean_citation_completeness', 0.0):.4f}")
        print(f"Abstention Accuracy:         {gs.get('mean_abstention_accuracy', 0.0):.4f}")
        print(f"Token F1:                    {gs.get('mean_token_f1', 0.0):.4f}")
        print(f"Exact Match:                 {gs.get('mean_exact_match', 0.0):.4f}")
        print(f"Faithfulness (Heuristic):    {gs.get('mean_faithfulness_heuristic', 0.0):.4f}")
        print(f"Answer Relevancy (Heuristic):{gs.get('mean_answer_relevancy_heuristic', 0.0):.4f}")
        print("-" * 80)

    print(sep + "\n")


def main() -> int:
    args = parse_args()
    logger.info("Initializing ReguLens evaluator (Top-K=%d, live_generation=%s)...", args.top_k, args.live_generation)

    test_case_ids: Optional[list[str]] = None
    if args.test_case_ids:
        test_case_ids = []
        for item in args.test_case_ids:
            for tid in item.split(","):
                cleaned = tid.strip()
                if cleaned and cleaned not in test_case_ids:
                    test_case_ids.append(cleaned)

    evaluator = ReguLensEvaluator(
        top_k=args.top_k,
        live_generation=args.live_generation,
    )

    try:
        report = evaluator.evaluate_all(
            benchmark_path=args.benchmark,
            k=args.top_k,
            test_case_ids=test_case_ids,
        )
        json_out, md_out = evaluator.save_report(
            report=report,
            json_path=args.output_json,
            md_path=args.output_md,
        )
        print_console_summary(report, args.top_k)
        print(f"Evaluation report successfully written to:\n  - JSON: {json_out}\n  - Markdown: {md_out}\n")
        return 0
    except Exception as exc:
        logger.error("Evaluation failed: %s", exc, exc_info=True)
        return 1
    finally:
        evaluator.close()


if __name__ == "__main__":
    sys.exit(main())
