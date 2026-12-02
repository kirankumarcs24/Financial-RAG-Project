"""Evaluation module: evaluation datasets, citation verification, and faithfulness benchmarks."""

from src.evaluation.metrics import (
    calculate_recall_at_k,
    calculate_precision_at_k,
    calculate_reciprocal_rank,
    calculate_ndcg_at_k,
    normalize_text,
    calculate_exact_match,
    calculate_token_f1,
    calculate_faithfulness_heuristic,
    calculate_answer_relevancy_heuristic,
    calculate_citation_precision,
    calculate_citation_completeness,
    calculate_abstention_accuracy,
)
from src.evaluation.evaluator import (
    ReguLensEvaluator,
    BenchmarkReport,
    TestCaseResult,
    AggregateMetrics,
    ModeRetrievalMetrics,
)

__all__ = [
    "calculate_recall_at_k",
    "calculate_precision_at_k",
    "calculate_reciprocal_rank",
    "calculate_ndcg_at_k",
    "normalize_text",
    "calculate_exact_match",
    "calculate_token_f1",
    "calculate_faithfulness_heuristic",
    "calculate_answer_relevancy_heuristic",
    "calculate_citation_precision",
    "calculate_citation_completeness",
    "calculate_abstention_accuracy",
    "ReguLensEvaluator",
    "BenchmarkReport",
    "TestCaseResult",
    "AggregateMetrics",
    "ModeRetrievalMetrics",
]
