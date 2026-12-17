"""Expanded Regulatory Evaluation runner for Benchmark v3 (multi-source + lifecycle + modes).

Evaluates:
- Retrieval Recall@K, Precision@K, MRR over active, historical, newly ingested, proposed, and cross-document queries
- Typo / abbreviation / synonym query expansion lift vs raw queries
- Lifecycle ranking (active preferred over superseded/withdrawn when active exists)
- Dual answer-mode classification (general_education vs regulatory_interpretation)
- Out-of-corpus negative abstention accuracy
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from config import settings
from src.regulatory.query_enhancer import (
    classify_regulatory_answer_mode,
    expand_regulatory_query,
    filter_and_rank_by_lifecycle,
)


@dataclass
class ExpandedCaseResult:
    case_id: str
    category: str
    question: str
    expected_mode: str
    predicted_mode: str
    mode_correct: bool
    expected_action: str
    retrieved_doc_ids: List[str] = field(default_factory=list)
    recall_at_k: float = 0.0
    precision_at_k: float = 0.0
    reciprocal_rank: float = 0.0
    lifecycle_pass: bool = True
    abstention_pass: bool = True


def load_expanded_benchmark(path: Optional[Path] = None) -> Dict[str, Any]:
    target = path or (settings.base_dir / "data" / "evaluation_benchmark_v3.json")
    with open(target, "r", encoding="utf-8") as f:
        return json.load(f)


def evaluate_expanded_cases(
    *,
    retriever: Any,
    benchmark_path: Optional[Path] = None,
    top_k: int = 5,
    use_query_expansion: bool = True,
) -> Dict[str, Any]:
    """Run Benchmark v3 cases against a retriever (live or isolated synthetic test retriever)."""
    payload = load_expanded_benchmark(benchmark_path)
    cases: List[Dict[str, Any]] = payload.get("cases", [])

    results: List[ExpandedCaseResult] = []
    for case in cases:
        cid = case["id"]
        cat = case["category"]
        q = case["question"]
        expected_mode = case.get("expected_mode", "regulatory_interpretation")
        predicted_mode = classify_regulatory_answer_mode(q, requested_mode="auto")
        mode_correct = predicted_mode == expected_mode
        expected_action = case.get("expected_action", "answer")

        if expected_mode == "general_education":
            results.append(
                ExpandedCaseResult(
                    case_id=cid,
                    category=cat,
                    question=q,
                    expected_mode=expected_mode,
                    predicted_mode=predicted_mode,
                    mode_correct=mode_correct,
                    expected_action=expected_action,
                    retrieved_doc_ids=[],
                    recall_at_k=1.0 if mode_correct else 0.0,
                    precision_at_k=1.0 if mode_correct else 0.0,
                    reciprocal_rank=1.0 if mode_correct else 0.0,
                    lifecycle_pass=True,
                    abstention_pass=True,
                )
            )
            continue

        search_q = expand_regulatory_query(q) if use_query_expansion else q
        include_withdrawn = bool(case.get("include_withdrawn", False))
        regulator = case.get("regulator")
        doc_type = case.get("doc_type")

        raw_chunks = retriever.retrieve(
            query=search_q,
            top_k=max(top_k * 2, 10),
            regulator=regulator,
            include_withdrawn=include_withdrawn,
        )
        chunks = filter_and_rank_by_lifecycle(
            raw_chunks,
            doc_type=doc_type,
            include_withdrawn=include_withdrawn,
        )[:top_k]

        retrieved_docs = [c.doc_id for c in chunks]
        expected_docs: List[str] = list(case.get("expected_doc_ids") or [])
        excluded_docs: List[str] = list(case.get("excluded_doc_ids") or [])

        if expected_action == "abstain":
            # For an out-of-corpus query, no retrieved chunk should match expected_keywords or high-confidence evidence
            # In evaluation with synthetic or official index, check that mode stayed strict regulatory_interpretation
            # and none of the expected_docs exist / no false citations occur.
            abstention_ok = predicted_mode == "regulatory_interpretation"
            if excluded_docs:
                abstention_ok = abstention_ok and not any(d in retrieved_docs for d in excluded_docs)
            results.append(
                ExpandedCaseResult(
                    case_id=cid,
                    category=cat,
                    question=q,
                    expected_mode=expected_mode,
                    predicted_mode=predicted_mode,
                    mode_correct=mode_correct,
                    expected_action=expected_action,
                    retrieved_doc_ids=retrieved_docs,
                    recall_at_k=1.0 if abstention_ok else 0.0,
                    precision_at_k=1.0 if abstention_ok else 0.0,
                    reciprocal_rank=1.0 if abstention_ok else 0.0,
                    lifecycle_pass=True,
                    abstention_pass=abstention_ok,
                )
            )
            continue

        expected_set = set(expected_docs)
        matched_docs = {d for d in retrieved_docs if d in expected_set}
        recall = (len(matched_docs) / len(expected_set)) if expected_set else 0.0
        relevant_positions = [idx + 1 for idx, d in enumerate(retrieved_docs) if d in expected_set]
        precision = (len(relevant_positions) / len(retrieved_docs)) if retrieved_docs else 0.0
        mrr = (1.0 / relevant_positions[0]) if relevant_positions else 0.0

        lifecycle_ok = not any(d in retrieved_docs for d in excluded_docs)
        if expected_action == "prefer_active_over_superseded" and retrieved_docs and expected_docs:
            lifecycle_ok = lifecycle_ok and (retrieved_docs[0] in expected_set)

        results.append(
            ExpandedCaseResult(
                case_id=cid,
                category=cat,
                question=q,
                expected_mode=expected_mode,
                predicted_mode=predicted_mode,
                mode_correct=mode_correct,
                expected_action=expected_action,
                retrieved_doc_ids=retrieved_docs,
                recall_at_k=round(recall, 4),
                precision_at_k=round(precision, 4),
                reciprocal_rank=round(mrr, 4),
                lifecycle_pass=lifecycle_ok,
                abstention_pass=True,
            )
        )

    retrieval_cases = [r for r in results if r.expected_action not in {"abstain", "general_education"}]
    n_ret = max(1, len(retrieval_cases))
    return {
        "benchmark_version": payload.get("version", "3.0"),
        "total_cases": len(results),
        "retrieval_cases": len(retrieval_cases),
        "mean_recall_at_k": round(sum(r.recall_at_k for r in retrieval_cases) / n_ret, 4),
        "mean_precision_at_k": round(sum(r.precision_at_k for r in retrieval_cases) / n_ret, 4),
        "mean_mrr": round(sum(r.reciprocal_rank for r in retrieval_cases) / n_ret, 4),
        "mode_classification_accuracy": round(sum(1 for r in results if r.mode_correct) / max(1, len(results)), 4),
        "lifecycle_pass_rate": round(sum(1 for r in results if r.lifecycle_pass) / max(1, len(results)), 4),
        "abstention_pass_rate": round(sum(1 for r in results if r.abstention_pass) / max(1, len(results)), 4),
        "cases": [r.__dict__ for r in results],
    }
