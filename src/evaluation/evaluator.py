"""Evaluation engine for ReguLens Financial Regulatory RAG.

Executes side-by-side comparative evaluation of:
1. BM25 Sparse Retrieval
2. BGE-M3 Dense Retrieval (Qdrant)
3. Hybrid Retrieval with Reciprocal Rank Fusion (RRF)
4. Optional Grounded Generation with Citation & Abstention Verification

Computes Recall@K, Precision@K, MRR, and nDCG@K, partitions results across
active, withdrawn, and unsupported queries, and generates reproducible JSON
and Markdown benchmark reports.
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

from config import settings
from src.evaluation.metrics import (
    calculate_abstention_accuracy,
    calculate_answer_relevancy_heuristic,
    calculate_citation_completeness,
    calculate_citation_precision,
    calculate_exact_match,
    calculate_faithfulness_heuristic,
    calculate_ndcg_at_k,
    calculate_precision_at_k,
    calculate_recall_at_k,
    calculate_reciprocal_rank,
    calculate_token_f1,
)
from src.generation.generator import RegulatoryGenerator
from src.generation.models import RegulatoryAnswer
from src.retrieval.hybrid_retriever import HybridRetriever, RetrievedChunk

logger = logging.getLogger(__name__)


@dataclass
class ModeRetrievalMetrics:
    """Retrieval metrics for a specific mode on a single test case."""
    retrieved_chunk_ids: List[str]
    hits: List[str]
    recall_at_k: float
    precision_at_k: float
    reciprocal_rank: float
    ndcg_at_k: float


@dataclass
class TestCaseResult:
    """Evaluation result for a single benchmark test case."""
    __test__ = False  # Prevent pytest from collecting this as a test class
    id: str
    category: str
    regulator: Optional[str]
    lifecycle_status: str
    expected_action: str
    question: str
    ground_truth_chunk_ids: List[str]
    ground_truth_answer: str
    bm25: ModeRetrievalMetrics
    dense: ModeRetrievalMetrics
    hybrid: ModeRetrievalMetrics
    generation: Optional[Dict[str, Any]] = None


@dataclass
class AggregateMetrics:
    """Aggregated evaluation metrics for a collection of queries."""
    count: int
    mean_recall_at_k: float
    mean_precision_at_k: float
    mean_mrr: float
    mean_ndcg_at_k: float


@dataclass
class BenchmarkReport:
    """Complete evaluation report data structure."""
    benchmark_name: str
    benchmark_version: str
    timestamp: str
    configuration: Dict[str, Any]
    summary_retrieval: Dict[str, Dict[str, AggregateMetrics]]
    category_retrieval: Dict[str, Dict[str, AggregateMetrics]]
    generation_summary: Optional[Dict[str, float]]
    test_cases: List[TestCaseResult]

    def to_dict(self) -> Dict[str, Any]:
        """Convert report to JSON-serializable dictionary."""
        return asdict(self)

    def to_markdown(self) -> str:
        """Render institutional GitHub-flavored Markdown evaluation report."""
        k = self.configuration.get("top_k", 5)
        lines: List[str] = []

        lines.append(f"# {self.benchmark_name} — Evaluation Report")
        lines.append(f"**Version:** {self.benchmark_version}  |  **Generated:** {self.timestamp}")
        lines.append(f"**Configuration:** Top-K = {k}, RRF k = {self.configuration.get('rrf_k', 60)}, Dense Model = BGE-M3 (1024-dim), Live Generation = {self.configuration.get('live_generation_enabled', False)}")
        lines.append("")
        lines.append("---")
        lines.append("")

        # 1. Executive Summary Table (Retrieval Comparison)
        lines.append("## 1. Retrieval Performance Comparison")
        lines.append(f"Evaluation of **BM25 Sparse**, **BGE-M3 Dense**, and **Hybrid RRF** across {len(self.test_cases)} benchmark queries at $K={k}$:")
        lines.append("")
        lines.append("| Target Query Subset | Evaluated Queries | Retrieval Mode | Recall@K | Precision@K | MRR | nDCG@K |")
        lines.append("| :--- | :--- | :--- | :---: | :---: | :---: | :---: |")

        for subset_key, subset_label in [
            ("active_queries", "Active Regulatory Law"),
            ("historical_queries", "Historical Withdrawn Circulars"),
            ("all_relevant_queries", "All Supported Queries (Active + Historical)"),
        ]:
            if subset_key in self.summary_retrieval:
                modes = self.summary_retrieval[subset_key]
                q_count = modes["hybrid"].count
                for mode_key, mode_label in [("bm25", "BM25 (Sparse)"), ("dense", "BGE-M3 (Dense)"), ("hybrid", "Hybrid (RRF Fusion)")]:
                    m = modes[mode_key]
                    lines.append(
                        f"| {subset_label} | {q_count} | **{mode_label}** | {m.mean_recall_at_k:.4f} | {m.mean_precision_at_k:.4f} | {m.mean_mrr:.4f} | {m.mean_ndcg_at_k:.4f} |"
                    )

        lines.append("")

        # 2. Category-Level Breakdown
        lines.append("## 2. Category-Level Retrieval Breakdown (Hybrid RRF)")
        lines.append("")
        lines.append(f"| Category | Queries | Lifecycle Status | Recall@{k} | Precision@{k} | MRR | nDCG@{k} |")
        lines.append("| :--- | :---: | :--- | :---: | :---: | :---: | :---: |")

        for cat_name, cat_modes in self.category_retrieval.items():
            h = cat_modes["hybrid"]
            status = "withdrawn" if "withdrawn" in cat_name else ("unsupported" if "out_of_domain" in cat_name else "active")
            lines.append(
                f"| `{cat_name}` | {h.count} | `{status}` | {h.mean_recall_at_k:.4f} | {h.mean_precision_at_k:.4f} | {h.mean_mrr:.4f} | {h.mean_ndcg_at_k:.4f} |"
            )

        lines.append("")

        # 3. Unsupported / Abstention Verification Summary
        lines.append("## 3. Abstention & Negative Query Verification")
        ood_cases = [tc for tc in self.test_cases if tc.expected_action == "abstain"]
        lines.append(f"Total Out-of-Domain / Unsupported Queries: **{len(ood_cases)}**")
        lines.append("")
        lines.append("| ID | Query | Expected Action | Ground Truth Chunks | Abstention Observed |")
        lines.append("| :--- | :--- | :---: | :---: | :---: |")
        for tc in ood_cases:
            abstained_str = "Yes (Abstained)" if (tc.generation and tc.generation.get("is_abstained")) else ("N/A (Retrieval Only)" if not tc.generation else "No (False Answer)")
            lines.append(f"| `{tc.id}` | {tc.question[:65]}... | `{tc.expected_action}` | 0 (None) | {abstained_str} |")

        lines.append("")

        # 4. Generation Summary (if executed)
        if self.generation_summary:
            lines.append("## 4. Answer Generation & Citation Quality Summary")
            lines.append("")
            lines.append("| Metric | Value | Interpretation |")
            lines.append("| :--- | :---: | :--- |")
            lines.append(f"| **Citation Precision** | {self.generation_summary.get('mean_citation_precision', 0.0):.4f} | Proportion of citations that reference real retrieved chunks |")
            lines.append(f"| **Citation Completeness** | {self.generation_summary.get('mean_citation_completeness', 0.0):.4f} | Proportion of gold-standard chunks explicitly cited |")
            lines.append(f"| **Abstention Accuracy** | {self.generation_summary.get('mean_abstention_accuracy', 0.0):.4f} | Accurate abstention on unsupported and answering on supported queries |")
            lines.append(f"| **Token F1** | {self.generation_summary.get('mean_token_f1', 0.0):.4f} | Lexical overlap harmonic mean with gold-standard answers |")
            lines.append(f"| **Exact Match** | {self.generation_summary.get('mean_exact_match', 0.0):.4f} | Normalized verbatim match with reference answers |")
            lines.append(f"| **Faithfulness (Heuristic)** | {self.generation_summary.get('mean_faithfulness_heuristic', 0.0):.4f} | Automated lexical grounding proxy of claims in context |")
            lines.append(f"| **Answer Relevancy (Heuristic)** | {self.generation_summary.get('mean_answer_relevancy_heuristic', 0.0):.4f} | Automated keyword grounding proxy of answer to query |")
            lines.append("")
            lines.append("> [!NOTE]")
            lines.append("> Faithfulness and Answer Relevancy are automated lexical overlap proxies, not formal Natural Language Inference (NLI) claims.")
            lines.append("")

        # 5. Detailed Per-Question Results Table
        lines.append("## 5. Detailed Per-Question Retrieval Results")
        lines.append("")
        lines.append(f"| ID | Regulator | Category | BM25 Hits@{k} | Dense Hits@{k} | Hybrid Hits@{k} | Hybrid MRR | Hybrid nDCG@{k} |")
        lines.append("| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |")
        for tc in self.test_cases:
            bm25_h = len(tc.bm25.hits)
            dense_h = len(tc.dense.hits)
            hybrid_h = len(tc.hybrid.hits)
            lines.append(
                f"| `{tc.id}` | {tc.regulator or 'N/A'} | `{tc.category}` | {bm25_h} | {dense_h} | {hybrid_h} | {tc.hybrid.reciprocal_rank:.4f} | {tc.hybrid.ndcg_at_k:.4f} |"
            )

        lines.append("")
        return "\n".join(lines)


class ReguLensEvaluator:
    """Coordinates benchmark evaluation across retrieval modes and answer generation."""

    def __init__(
        self,
        retriever: Optional[HybridRetriever] = None,
        generator: Optional[RegulatoryGenerator] = None,
        top_k: int = 5,
        live_generation: bool = False,
    ) -> None:
        """Initialize the evaluator.

        Args:
            retriever: Initialized HybridRetriever. If None, loaded via load_default().
            generator: Initialized RegulatoryGenerator.
            top_k: Top K depth for retrieval metrics (default: 5).
            live_generation: Whether to execute live Gemini generation (default: False).
        """
        self.retriever = retriever
        self.generator = generator
        self.top_k = top_k
        self.live_generation = live_generation
        self._owns_retriever = False

        # If live generation is requested, validate generator or API key eagerly
        if self.live_generation:
            self._ensure_generator()

    def _ensure_generator(self) -> RegulatoryGenerator:
        """Lazily initialize RegulatoryGenerator or validate API key configuration."""
        if self.generator is not None:
            return self.generator

        generator = RegulatoryGenerator()
        if not generator.has_key:
            raise ValueError(
                "Live generation evaluation requested (live_generation=True), "
                "but GEMINI_API_KEY (or GOOGLE_API_KEY) is not configured in the environment or .env file. "
                "Please configure a valid API key before running live generation."
            )
        self.generator = generator
        return self.generator

    def _ensure_retriever(self) -> HybridRetriever:
        """Lazily initialize or return the existing HybridRetriever."""
        if self.retriever is not None:
            return self.retriever

        logger.info("Loading default HybridRetriever for evaluation...")
        try:
            self.retriever = HybridRetriever.load_default()
            self._owns_retriever = True
            return self.retriever
        except RuntimeError as exc:
            if "already accessed by another instance" in str(exc) or "locked" in str(exc).lower():
                raise RuntimeError(
                    "Qdrant storage folder 'data/qdrant_db' is locked by another running process "
                    "(e.g., Uvicorn server). Please stop the server before running evaluation."
                ) from exc
            raise

    def close(self) -> None:
        """Release retriever connections and filesystem locks if owned."""
        if self._owns_retriever and self.retriever is not None:
            if hasattr(self.retriever, "dense_indexer") and self.retriever.dense_indexer:
                self.retriever.dense_indexer.close()
            self.retriever = None
            self._owns_retriever = False

    @staticmethod
    def load_benchmark(benchmark_path: Union[str, Path]) -> Dict[str, Any]:
        """Load and validate the benchmark dataset JSON."""
        path = Path(benchmark_path)
        if not path.exists():
            raise FileNotFoundError(f"Evaluation benchmark file not found: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if "test_cases" not in data or not isinstance(data["test_cases"], list):
            raise ValueError(f"Invalid benchmark format in {path}: 'test_cases' list missing.")

        return data

    def evaluate_retrieval_mode(
        self,
        query: str,
        regulator: Optional[str],
        include_withdrawn: bool,
        ground_truth_ids: List[str],
        mode: str,
        k: int,
    ) -> ModeRetrievalMetrics:
        """Evaluate a single retrieval mode on a single test case.

        Args:
            query: Natural language query.
            regulator: Filter by regulator.
            include_withdrawn: Include withdrawn documents.
            ground_truth_ids: Target relevant chunk IDs.
            mode: 'bm25', 'dense', or 'hybrid'.
            k: Top K depth.

        Returns:
            ModeRetrievalMetrics dataclass.
        """
        retriever = self._ensure_retriever()

        if mode == "bm25":
            hits = retriever.bm25_indexer.search(
                query=query,
                top_k=k,
                regulator=regulator,
                include_withdrawn=include_withdrawn,
            )
            retrieved_ids = [chunk["chunk_id"] for chunk, score in hits]

        elif mode == "dense":
            hits = retriever.dense_indexer.search(
                query=query,
                top_k=k,
                regulator=regulator,
                include_withdrawn=include_withdrawn,
            )
            retrieved_ids = [payload["chunk_id"] for payload, score in hits]

        elif mode == "hybrid":
            chunks = retriever.retrieve(
                query=query,
                top_k=k,
                regulator=regulator,
                include_withdrawn=include_withdrawn,
            )
            retrieved_ids = [c.chunk_id for c in chunks]

        else:
            raise ValueError(f"Unknown retrieval mode: {mode}")

        gt_set = set(ground_truth_ids)
        matched_hits = [cid for cid in retrieved_ids if cid in gt_set]

        recall = calculate_recall_at_k(retrieved_ids, gt_set, k=k)
        precision = calculate_precision_at_k(retrieved_ids, gt_set, k=k)
        rr = calculate_reciprocal_rank(retrieved_ids, gt_set)
        ndcg = calculate_ndcg_at_k(retrieved_ids, gt_set, k=k)

        return ModeRetrievalMetrics(
            retrieved_chunk_ids=retrieved_ids,
            hits=matched_hits,
            recall_at_k=recall,
            precision_at_k=precision,
            reciprocal_rank=rr,
            ndcg_at_k=ndcg,
        )

    def evaluate_test_case(self, tc: Dict[str, Any], k: int) -> TestCaseResult:
        """Run all three retrieval modes (and optional generation) on a single test case."""
        query = tc["question"]
        regulator = tc.get("regulator")
        category = tc.get("category", "")
        lifecycle = tc.get("lifecycle_status", "active")
        expected_action = tc.get("expected_action", "answer")
        gt_chunk_ids = tc.get("ground_truth_chunk_ids", [])
        gt_answer = tc.get("ground_truth_answer", "")

        # Historical cases must explicitly include withdrawn documents; active and OOD exclude them
        include_withdrawn = (lifecycle == "withdrawn" or category == "historical_withdrawn_2016")

        bm25_res = self.evaluate_retrieval_mode(query, regulator, include_withdrawn, gt_chunk_ids, "bm25", k)
        dense_res = self.evaluate_retrieval_mode(query, regulator, include_withdrawn, gt_chunk_ids, "dense", k)

        # Hybrid retrieval (execute once and retain RetrievedChunk objects for generation)
        retriever = self._ensure_retriever()
        hybrid_chunks = retriever.retrieve(
            query=query,
            top_k=k,
            regulator=regulator,
            include_withdrawn=include_withdrawn,
        )
        hybrid_ids = [c.chunk_id for c in hybrid_chunks]
        gt_set = set(gt_chunk_ids)
        matched_hits = [cid for cid in hybrid_ids if cid in gt_set]

        hybrid_res = ModeRetrievalMetrics(
            retrieved_chunk_ids=hybrid_ids,
            hits=matched_hits,
            recall_at_k=calculate_recall_at_k(hybrid_ids, gt_set, k=k),
            precision_at_k=calculate_precision_at_k(hybrid_ids, gt_set, k=k),
            reciprocal_rank=calculate_reciprocal_rank(hybrid_ids, gt_set),
            ndcg_at_k=calculate_ndcg_at_k(hybrid_ids, gt_set, k=k),
        )

        gen_res: Optional[Dict[str, Any]] = None
        if self.live_generation:
            gen_res = self._evaluate_generation(tc, hybrid_chunks)

        return TestCaseResult(
            id=tc["id"],
            category=category,
            regulator=regulator,
            lifecycle_status=lifecycle,
            expected_action=expected_action,
            question=query,
            ground_truth_chunk_ids=gt_chunk_ids,
            ground_truth_answer=gt_answer,
            bm25=bm25_res,
            dense=dense_res,
            hybrid=hybrid_res,
            generation=gen_res,
        )

    def _evaluate_generation(self, tc: Dict[str, Any], retrieved_chunks: List[RetrievedChunk]) -> Dict[str, Any]:
        """Perform live generation and metric evaluation for a test case using already retrieved chunks."""
        generator = self._ensure_generator()

        answer_obj: RegulatoryAnswer = generator.generate_answer(
            question=tc["question"],
            retrieved_chunks=retrieved_chunks,
        )

        gt_answer = tc.get("ground_truth_answer", "")
        expected_abstain = (tc.get("expected_action") == "abstain")
        gt_chunks = tc.get("ground_truth_chunk_ids", [])

        context_texts = [c.full_content or c.text for c in retrieved_chunks]

        em = calculate_exact_match(answer_obj.answer, gt_answer)
        f1 = calculate_token_f1(answer_obj.answer, gt_answer)
        faith = calculate_faithfulness_heuristic(answer_obj.answer, context_texts)
        relevancy = calculate_answer_relevancy_heuristic(answer_obj.answer, tc["question"])
        cite_prec = calculate_citation_precision(answer_obj.citations, [c.chunk_id for c in retrieved_chunks])
        cite_comp = calculate_citation_completeness(answer_obj.citations, gt_chunks)
        abstain_acc = calculate_abstention_accuracy(answer_obj.abstained, expected_abstain)

        return {
            "answer": answer_obj.answer,
            "is_abstained": answer_obj.abstained,
            "abstention_reason": answer_obj.abstention_reason,
            "is_fully_verified": answer_obj.is_fully_verified,
            "total_citations": len(answer_obj.citations),
            "valid_citations": answer_obj.citation_validation.valid_citations if answer_obj.citation_validation else 0,
            "hallucinated_chunk_ids": answer_obj.citation_validation.hallucinated_chunk_ids if answer_obj.citation_validation else [],
            "exact_match": em,
            "token_f1": f1,
            "faithfulness_heuristic": faith,
            "answer_relevancy_heuristic": relevancy,
            "citation_precision": cite_prec,
            "citation_completeness": cite_comp,
            "abstention_accuracy": abstain_acc,
        }

    @staticmethod
    def _compute_aggregate(metric_objects: List[ModeRetrievalMetrics]) -> AggregateMetrics:
        """Compute mean aggregate metrics from a list of ModeRetrievalMetrics."""
        if not metric_objects:
            return AggregateMetrics(count=0, mean_recall_at_k=0.0, mean_precision_at_k=0.0, mean_mrr=0.0, mean_ndcg_at_k=0.0)

        n = len(metric_objects)
        return AggregateMetrics(
            count=n,
            mean_recall_at_k=sum(m.recall_at_k for m in metric_objects) / n,
            mean_precision_at_k=sum(m.precision_at_k for m in metric_objects) / n,
            mean_mrr=sum(m.reciprocal_rank for m in metric_objects) / n,
            mean_ndcg_at_k=sum(m.ndcg_at_k for m in metric_objects) / n,
        )

    def evaluate_all(
        self,
        benchmark_path: Optional[Union[str, Path]] = None,
        k: Optional[int] = None,
        test_case_ids: Optional[Sequence[str]] = None,
    ) -> BenchmarkReport:
        """Run full evaluation across benchmark test cases.

        Args:
            benchmark_path: Path to evaluation benchmark JSON. Defaults to data/evaluation_benchmark.json.
            k: Top K depth. Defaults to self.top_k.
            test_case_ids: Optional list of test case IDs to evaluate. When None or empty,
                evaluates all benchmark test cases.

        Returns:
            BenchmarkReport object.
        """
        bench_file = Path(benchmark_path or (settings.base_dir / "data" / "evaluation_benchmark.json"))
        bench_data = self.load_benchmark(bench_file)

        eval_k = k if k is not None else self.top_k
        test_cases_raw = bench_data["test_cases"]

        if test_case_ids:
            requested_set = list(dict.fromkeys(test_case_ids))  # preserve order, unique
            available_ids = {tc["id"] for tc in test_cases_raw}
            unknown_ids = [tid for tid in requested_set if tid not in available_ids]
            if unknown_ids:
                raise ValueError(
                    f"Unknown test case ID(s) requested: {unknown_ids}. "
                    f"Available test case IDs in benchmark: {sorted(available_ids)}"
                )
            tc_map = {tc["id"]: tc for tc in test_cases_raw}
            test_cases_raw = [tc_map[tid] for tid in requested_set]

        logger.info("Starting evaluation across %d test cases at K=%d...", len(test_cases_raw), eval_k)

        results: List[TestCaseResult] = []
        for tc in test_cases_raw:
            res = self.evaluate_test_case(tc, eval_k)
            results.append(res)

        # Separate subsets for reporting
        active_cases = [r for r in results if r.lifecycle_status == "active"]
        historical_cases = [r for r in results if r.lifecycle_status == "withdrawn"]
        all_relevant_cases = [r for r in results if r.ground_truth_chunk_ids]
        unsupported_cases = [r for r in results if r.expected_action == "abstain"]

        summary_retrieval: Dict[str, Dict[str, AggregateMetrics]] = {
            "active_queries": {
                "bm25": self._compute_aggregate([r.bm25 for r in active_cases]),
                "dense": self._compute_aggregate([r.dense for r in active_cases]),
                "hybrid": self._compute_aggregate([r.hybrid for r in active_cases]),
            },
            "historical_queries": {
                "bm25": self._compute_aggregate([r.bm25 for r in historical_cases]),
                "dense": self._compute_aggregate([r.dense for r in historical_cases]),
                "hybrid": self._compute_aggregate([r.hybrid for r in historical_cases]),
            },
            "all_relevant_queries": {
                "bm25": self._compute_aggregate([r.bm25 for r in all_relevant_cases]),
                "dense": self._compute_aggregate([r.dense for r in all_relevant_cases]),
                "hybrid": self._compute_aggregate([r.hybrid for r in all_relevant_cases]),
            },
        }

        # Category-level breakdown
        categories: Set[str] = {r.category for r in results}
        category_retrieval: Dict[str, Dict[str, AggregateMetrics]] = {}
        for cat in sorted(categories):
            cat_results = [r for r in results if r.category == cat]
            category_retrieval[cat] = {
                "bm25": self._compute_aggregate([r.bm25 for r in cat_results]),
                "dense": self._compute_aggregate([r.dense for r in cat_results]),
                "hybrid": self._compute_aggregate([r.hybrid for r in cat_results]),
            }

        # Generation summary if live generation was executed
        gen_summary: Optional[Dict[str, float]] = None
        gen_results = [r.generation for r in results if r.generation is not None]
        if gen_results:
            n_gen = len(gen_results)
            gen_summary = {
                "evaluated_count": float(n_gen),
                "mean_exact_match": sum(g["exact_match"] for g in gen_results) / n_gen,
                "mean_token_f1": sum(g["token_f1"] for g in gen_results) / n_gen,
                "mean_faithfulness_heuristic": sum(g["faithfulness_heuristic"] for g in gen_results) / n_gen,
                "mean_answer_relevancy_heuristic": sum(g["answer_relevancy_heuristic"] for g in gen_results) / n_gen,
                "mean_citation_precision": sum(g["citation_precision"] for g in gen_results) / n_gen,
                "mean_citation_completeness": sum(g["citation_completeness"] for g in gen_results) / n_gen,
                "mean_abstention_accuracy": sum(g["abstention_accuracy"] for g in gen_results) / n_gen,
            }

        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        report = BenchmarkReport(
            benchmark_name=bench_data.get("benchmark_name", "ReguLens Evaluation Benchmark"),
            benchmark_version=bench_data.get("version", "1.0.0"),
            timestamp=now_str,
            configuration={
                "top_k": eval_k,
                "rrf_k": settings.rrf_k,
                "dense_model": "BAAI/bge-m3",
                "gemini_model": settings.gemini_model_name,
                "live_generation_enabled": self.live_generation,
                "total_queries_evaluated": len(results),
            },
            summary_retrieval=summary_retrieval,
            category_retrieval=category_retrieval,
            generation_summary=gen_summary,
            test_cases=results,
        )

        return report

    @staticmethod
    def save_report(
        report: BenchmarkReport,
        json_path: Optional[Union[str, Path]] = None,
        md_path: Optional[Union[str, Path]] = None,
    ) -> Tuple[Path, Path]:
        """Save report to JSON and Markdown files on disk."""
        base_dir = settings.base_dir
        out_json = Path(json_path or (base_dir / "data" / "evaluation_report.json"))
        out_md = Path(md_path or (base_dir / "data" / "evaluation_report.md"))

        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_md.parent.mkdir(parents=True, exist_ok=True)

        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(report.to_dict(), f, indent=2, ensure_ascii=False)

        with open(out_md, "w", encoding="utf-8") as f:
            f.write(report.to_markdown())

        logger.info("Saved evaluation JSON report to: %s", out_json)
        logger.info("Saved evaluation Markdown report to: %s", out_md)
        return out_json, out_md
