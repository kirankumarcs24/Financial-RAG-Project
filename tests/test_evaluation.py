"""Comprehensive unit tests for the core evaluation metrics library.

Verifies:
- Retrieval metrics: Recall@K, Precision@K, Reciprocal Rank, nDCG@K
- Text QA metrics: normalize_text, Exact Match, Token F1
- Heuristic grounding proxies: Faithfulness, Answer Relevancy
- Citation & safety metrics: Citation Precision, Citation Completeness, Abstention Accuracy
- Edge cases: empty lists, zero denominators, negative K, duplicate IDs, out-of-domain
"""

import math
import pytest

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
from src.generation.models import Citation


def test_evaluation_module_import() -> None:
    """Verify evaluation module and all metrics import properly."""
    import src.evaluation as ev
    assert hasattr(ev, "calculate_recall_at_k")
    assert hasattr(ev, "calculate_precision_at_k")
    assert hasattr(ev, "calculate_reciprocal_rank")
    assert hasattr(ev, "calculate_ndcg_at_k")
    assert hasattr(ev, "calculate_exact_match")
    assert hasattr(ev, "calculate_token_f1")
    assert hasattr(ev, "calculate_faithfulness_heuristic")
    assert hasattr(ev, "calculate_answer_relevancy_heuristic")
    assert hasattr(ev, "calculate_citation_precision")
    assert hasattr(ev, "calculate_citation_completeness")
    assert hasattr(ev, "calculate_abstention_accuracy")


# ============================================================================
# 1. RETRIEVAL METRICS TESTS
# ============================================================================

class TestRecallAtK:
    def test_perfect_recall(self) -> None:
        retrieved = ["c1", "c2", "c3", "c4"]
        ground_truth = {"c1", "c2"}
        assert calculate_recall_at_k(retrieved, ground_truth, k=2) == 1.0

    def test_partial_recall(self) -> None:
        retrieved = ["c1", "c5", "c6"]
        ground_truth = {"c1", "c2"}
        # 1 out of 2 found
        assert calculate_recall_at_k(retrieved, ground_truth, k=3) == 0.5

    def test_zero_recall(self) -> None:
        retrieved = ["c8", "c9"]
        ground_truth = {"c1", "c2"}
        assert calculate_recall_at_k(retrieved, ground_truth, k=2) == 0.0

    def test_k_cutoff_excludes_later_hits(self) -> None:
        retrieved = ["c8", "c9", "c1"]
        ground_truth = {"c1"}
        # Hit is at rank 3, but k=2
        assert calculate_recall_at_k(retrieved, ground_truth, k=2) == 0.0
        assert calculate_recall_at_k(retrieved, ground_truth, k=3) == 1.0

    def test_duplicate_retrieved_ids_do_not_double_count(self) -> None:
        retrieved = ["c1", "c1", "c1"]
        ground_truth = {"c1", "c2"}
        # Only 1 unique hit
        assert calculate_recall_at_k(retrieved, ground_truth, k=3) == 0.5

    def test_empty_and_negative_inputs(self) -> None:
        assert calculate_recall_at_k([], {"c1"}, k=5) == 0.0
        assert calculate_recall_at_k(["c1"], {"c1"}, k=0) == 0.0
        assert calculate_recall_at_k(["c1"], {"c1"}, k=-1) == 0.0
        # Empty ground truth (no chunks required)
        assert calculate_recall_at_k([], set(), k=5) == 1.0
        assert calculate_recall_at_k(["c1"], set(), k=5) == 0.0


class TestPrecisionAtK:
    def test_perfect_precision(self) -> None:
        retrieved = ["c1", "c2"]
        ground_truth = {"c1", "c2", "c3"}
        assert calculate_precision_at_k(retrieved, ground_truth, k=2) == 1.0

    def test_partial_precision(self) -> None:
        retrieved = ["c1", "c9", "c8", "c7", "c6"]
        ground_truth = {"c1"}
        # 1 hit out of k=5 -> 1/5 = 0.2
        assert calculate_precision_at_k(retrieved, ground_truth, k=5) == 0.2

    def test_denominator_is_strictly_k(self) -> None:
        retrieved = ["c1", "c2"]
        ground_truth = {"c1", "c2"}
        # Retrieved only 2 items, but evaluated at k=4 -> 2/4 = 0.5
        assert calculate_precision_at_k(retrieved, ground_truth, k=4) == 0.5

    def test_empty_and_zero_inputs(self) -> None:
        assert calculate_precision_at_k([], {"c1"}, k=5) == 0.0
        assert calculate_precision_at_k(["c1"], set(), k=5) == 0.0
        assert calculate_precision_at_k(["c1"], {"c1"}, k=0) == 0.0
        assert calculate_precision_at_k(["c1"], {"c1"}, k=-3) == 0.0


class TestReciprocalRank:
    def test_first_rank_hit(self) -> None:
        retrieved = ["c1", "c2", "c3"]
        ground_truth = {"c1"}
        assert calculate_reciprocal_rank(retrieved, ground_truth) == 1.0

    def test_second_rank_hit(self) -> None:
        retrieved = ["c9", "c1", "c3"]
        ground_truth = {"c1"}
        assert calculate_reciprocal_rank(retrieved, ground_truth) == 0.5

    def test_fourth_rank_hit(self) -> None:
        retrieved = ["c7", "c8", "c9", "c1"]
        ground_truth = {"c1"}
        assert calculate_reciprocal_rank(retrieved, ground_truth) == 0.25

    def test_no_hits(self) -> None:
        retrieved = ["c7", "c8", "c9"]
        ground_truth = {"c1"}
        assert calculate_reciprocal_rank(retrieved, ground_truth) == 0.0

    def test_empty_inputs(self) -> None:
        assert calculate_reciprocal_rank([], {"c1"}) == 0.0
        assert calculate_reciprocal_rank(["c1"], set()) == 0.0


class TestNDCGAtK:
    def test_ideal_binary_ranking(self) -> None:
        retrieved = ["c1", "c2", "c3"]
        ground_truth = {"c1", "c2"}
        # Top 2 items are the 2 relevant items
        assert calculate_ndcg_at_k(retrieved, ground_truth, k=2) == 1.0
        assert calculate_ndcg_at_k(retrieved, ground_truth, k=3) == 1.0

    def test_suboptimal_binary_ranking(self) -> None:
        # Ideal: c1 at rank 1, c9 at rank 2
        # Actual: c9 at rank 1 (irrelevant), c1 at rank 2 (relevant)
        retrieved = ["c9", "c1"]
        ground_truth = {"c1"}
        # Actual DCG: 1.0 / log2(3) ≈ 0.6309
        # Ideal IDCG: 1.0 / log2(2) = 1.0
        ndcg = calculate_ndcg_at_k(retrieved, ground_truth, k=2)
        expected = (1.0 / math.log2(3)) / (1.0 / math.log2(2))
        assert math.isclose(ndcg, expected, rel_tol=1e-5)
        assert ndcg < 1.0

    def test_graded_relevance_ranking(self) -> None:
        # Graded relevance: c1 is highly relevant (2.0), c2 is relevant (1.0)
        relevance_grades = {"c1": 2.0, "c2": 1.0}
        ideal_order = ["c1", "c2"]
        reversed_order = ["c2", "c1"]

        ideal_ndcg = calculate_ndcg_at_k(ideal_order, relevance_grades, k=2)
        reversed_ndcg = calculate_ndcg_at_k(reversed_order, relevance_grades, k=2)

        assert ideal_ndcg == 1.0
        assert reversed_ndcg < 1.0

    def test_zero_and_empty_inputs(self) -> None:
        assert calculate_ndcg_at_k(["c1"], {"c1": 1.0}, k=0) == 0.0
        assert calculate_ndcg_at_k(["c1"], {"c1": 1.0}, k=-1) == 0.0
        assert calculate_ndcg_at_k([], {"c1": 1.0}, k=5) == 0.0
        assert calculate_ndcg_at_k([], {}, k=5) == 1.0


# ============================================================================
# 2. TEXT NORMALIZATION & QA GENERATION METRICS
# ============================================================================

class TestTextNormalization:
    def test_strips_articles_and_punctuation(self) -> None:
        raw = "The customer shall provide a Passport, or an Aadhaar card!"
        normalized = normalize_text(raw)
        assert normalized == "customer shall provide passport or aadhaar card"

    def test_strips_citation_tags(self) -> None:
        raw = "CDD is required [Citation: rbi_kyc_commercial_banks_2025#c42]."
        assert normalize_text(raw) == "cdd is required"

    def test_handles_empty_and_whitespace(self) -> None:
        assert normalize_text("") == ""
        assert normalize_text("   \n\t  ") == ""


class TestExactMatch:
    def test_exact_match_success(self) -> None:
        pred = "60 days from the end of the financial year."
        gt = "60 days from end of financial year"
        # Normalization removes 'the' and punctuation
        assert calculate_exact_match(pred, gt) == 1.0

    def test_exact_match_mismatch(self) -> None:
        pred = "30 days"
        gt = "60 days"
        assert calculate_exact_match(pred, gt) == 0.0

    def test_empty_strings(self) -> None:
        assert calculate_exact_match("", "") == 1.0
        assert calculate_exact_match("something", "") == 0.0


class TestTokenF1:
    def test_identical_f1(self) -> None:
        pred = "Banks shall carry out Customer Due Diligence"
        gt = "Banks shall carry out Customer Due Diligence"
        assert calculate_token_f1(pred, gt) == 1.0

    def test_partial_overlap_f1(self) -> None:
        # After normalization: 'cdd is required within 30 days' vs 'cdd is required within 60 days'
        # 5 common words ('cdd', 'is', 'required', 'within', 'days') out of 6 words each
        pred = "CDD is required within 30 days"
        gt = "CDD is required within 60 days"
        # precision = 5/6, recall = 5/6 -> F1 = 5/6 ≈ 0.8333
        f1 = calculate_token_f1(pred, gt)
        assert math.isclose(f1, 5.0 / 6.0, rel_tol=1e-4)

    def test_disjoint_tokens_zero_f1(self) -> None:
        pred = "completely different words"
        gt = "something else entirely"
        assert calculate_token_f1(pred, gt) == 0.0

    def test_empty_f1_cases(self) -> None:
        assert calculate_token_f1("", "") == 1.0
        assert calculate_token_f1("answer", "") == 0.0
        assert calculate_token_f1("", "reference") == 0.0


# ============================================================================
# 3. HEURISTIC GROUNDING & RELEVANCY PROXIES
# ============================================================================

class TestFaithfulnessHeuristic:
    def test_fully_supported_answer(self) -> None:
        context = [
            "Every policyholder of life and new individual health insurance policies shall be provided a free look period of 30 days."
        ]
        answer = "A free look period of 30 days is provided for life and individual health insurance policies."
        score = calculate_faithfulness_heuristic(answer, context)
        assert score == 1.0

    def test_hallucinated_sentence_penalized(self) -> None:
        context = [
            "Banks shall carry out periodic KYC updation once in every two years for high-risk customers."
        ]
        answer = (
            "Banks must perform periodic KYC updation every two years for high-risk customers. "
            "Additionally, cryptocurrency transactions are strictly permitted without any verification."
        )
        score = calculate_faithfulness_heuristic(answer, context)
        # First sentence is grounded, second sentence is completely ungrounded -> 0.5
        assert score == 0.5

    def test_empty_answer_and_context(self) -> None:
        assert calculate_faithfulness_heuristic("", ["some context"]) == 1.0
        assert calculate_faithfulness_heuristic("some claim", []) == 0.0


class TestAnswerRelevancyHeuristic:
    def test_relevant_answer(self) -> None:
        question = "What is the free look period for health insurance policies?"
        answer = "The free look period for health insurance policies is 30 days from document receipt."
        score = calculate_answer_relevancy_heuristic(answer, question)
        # High term overlap
        assert score >= 0.7

    def test_off_topic_answer(self) -> None:
        question = "What is the capital adequacy ratio for commercial banks?"
        answer = "The voting results must be submitted within two working days of the general meeting."
        score = calculate_answer_relevancy_heuristic(answer, question)
        assert score <= 0.2

    def test_empty_answer(self) -> None:
        assert calculate_answer_relevancy_heuristic("", "What is CDD?") == 0.0


# ============================================================================
# 4. CITATION & ABSTENTION ACCURACY METRICS
# ============================================================================

class TestCitationPrecision:
    def test_all_valid_citations(self) -> None:
        citations = ["rbi_c1", "rbi_c2"]
        retrieved = {"rbi_c1", "rbi_c2", "rbi_c3"}
        assert calculate_citation_precision(citations, retrieved) == 1.0

    def test_hallucinated_citation_detected(self) -> None:
        citations = ["rbi_c1", "hallucinated_chunk_id"]
        retrieved = {"rbi_c1", "rbi_c2"}
        assert calculate_citation_precision(citations, retrieved) == 0.5

    def test_supports_citation_objects(self) -> None:
        c1 = Citation(
            chunk_id="sebi#c154",
            doc_id="sebi_lodr",
            inline_tag="[Citation: sebi#c154]",
        )
        c2 = Citation(
            chunk_id="sebi#c999",
            doc_id="sebi_lodr",
            inline_tag="[Citation: sebi#c999]",
        )
        retrieved = {"sebi#c154"}
        assert calculate_citation_precision([c1, c2], retrieved) == 0.5

    def test_empty_citations(self) -> None:
        assert calculate_citation_precision([], {"c1"}) == 1.0


class TestCitationCompleteness:
    def test_all_essential_chunks_cited(self) -> None:
        citations = ["c1", "c2", "c3"]
        essential = {"c1", "c2"}
        assert calculate_citation_completeness(citations, essential) == 1.0

    def test_partial_essential_chunks_cited(self) -> None:
        citations = ["c1"]
        essential = {"c1", "c2"}
        assert calculate_citation_completeness(citations, essential) == 0.5

    def test_zero_essential_chunks_cited(self) -> None:
        citations = ["c3", "c4"]
        essential = {"c1", "c2"}
        assert calculate_citation_completeness(citations, essential) == 0.0

    def test_empty_inputs(self) -> None:
        # When no chunks were essential (e.g. out-of-domain abstention), completeness is 1.0
        assert calculate_citation_completeness([], set()) == 1.0
        assert calculate_citation_completeness([], {"c1"}) == 0.0


class TestAbstentionAccuracy:
    def test_correct_abstention(self) -> None:
        # Model abstained when it was supposed to abstain
        assert calculate_abstention_accuracy(is_abstained=True, expected_abstention=True) == 1.0

    def test_correct_answer_generation(self) -> None:
        # Model answered when evidence was present
        assert calculate_abstention_accuracy(is_abstained=False, expected_abstention=False) == 1.0

    def test_false_abstention(self) -> None:
        # Model incorrectly abstained on supported question
        assert calculate_abstention_accuracy(is_abstained=True, expected_abstention=False) == 0.0

    def test_hallucination_instead_of_abstention(self) -> None:
        # Model generated answer when it should have abstained
        assert calculate_abstention_accuracy(is_abstained=False, expected_abstention=True) == 0.0


# ============================================================================
# 5. EVALUATOR LOGIC & REPORTING TESTS (MOCK FIXTURES)
# ============================================================================

from pathlib import Path
import json
from src.evaluation.evaluator import ReguLensEvaluator, BenchmarkReport, TestCaseResult
from src.retrieval.hybrid_retriever import RetrievedChunk


class MockBM25Indexer:
    def __init__(self, hits=None):
        self.hits = hits or []
        self.last_withdrawn = None

    def search(self, query, top_k=25, regulator=None, include_withdrawn=False):
        self.last_withdrawn = include_withdrawn
        return self.hits[:top_k]


class MockDenseIndexer:
    def __init__(self, hits=None):
        self.hits = hits or []
        self.last_withdrawn = None

    def search(self, query, top_k=25, regulator=None, include_withdrawn=False):
        self.last_withdrawn = include_withdrawn
        return self.hits[:top_k]


class MockHybridRetriever:
    def __init__(self, bm25_hits=None, dense_hits=None, hybrid_chunks=None):
        self.bm25_indexer = MockBM25Indexer(bm25_hits)
        self.dense_indexer = MockDenseIndexer(dense_hits)
        self.hybrid_chunks = hybrid_chunks or []
        self.last_withdrawn = None
        self.retrieve_call_count = 0

    def retrieve(self, query, top_k=None, regulator=None, include_withdrawn=False):
        self.retrieve_call_count += 1
        self.last_withdrawn = include_withdrawn
        k = top_k or 5
        return self.hybrid_chunks[:k]


from src.generation.models import RegulatoryAnswer, CitationValidationResult


class MockRegulatoryGenerator:
    def __init__(self, answer="Default Answer [Citation: c1]", abstained=False, citations=None, has_key=True):
        self.answer = answer
        self.abstained = abstained
        self.citations = citations or []
        self.has_key = has_key
        self.calls = []

    def generate_answer(self, question, retrieved_chunks):
        self.calls.append({
            "question": question,
            "retrieved_chunks": retrieved_chunks,
        })
        c_list = self.citations if self.citations else [Citation(chunk_id=c.chunk_id, is_valid=True) for c in retrieved_chunks[:1]]
        return RegulatoryAnswer(
            question=question,
            answer=self.answer,
            citations=c_list,
            abstained=self.abstained,
            abstention_reason="Insufficient evidence" if self.abstained else None,
            is_fully_verified=True,
            citation_validation=CitationValidationResult(
                total_citations=len(c_list),
                valid_citations=len(c_list),
                invalid_citations=0,
                all_valid=True,
                is_fully_verified=True,
            ),
            retrieved_chunk_ids=[c.chunk_id for c in retrieved_chunks],
        )


def _make_dummy_chunk(chunk_id: str) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        parent_chunk_id=None,
        doc_id="doc1",
        node_id="n1",
        regulator="RBI",
        title="RBI Circular",
        reference_number="REF/01",
        status="active",
        section_path="Section 1",
        clause=None,
        level="clause",
        page_start=1,
        page_end=2,
        text="Sample provision content",
        context_header="[Header]",
        full_content="Sample provision content",
    )


class TestEvaluatorLogic:
    def test_load_benchmark_validation(self, tmp_path: Path) -> None:
        valid_file = tmp_path / "valid.json"
        valid_file.write_text(json.dumps({"test_cases": [{"id": "TC-1", "question": "Q?"}]}), encoding="utf-8")
        loaded = ReguLensEvaluator.load_benchmark(valid_file)
        assert len(loaded["test_cases"]) == 1

        missing_file = tmp_path / "missing.json"
        with pytest.raises(FileNotFoundError):
            ReguLensEvaluator.load_benchmark(missing_file)

        invalid_file = tmp_path / "invalid.json"
        invalid_file.write_text(json.dumps({"name": "benchmark"}), encoding="utf-8")
        with pytest.raises(ValueError, match="'test_cases' list missing"):
            ReguLensEvaluator.load_benchmark(invalid_file)

    def test_evaluate_retrieval_modes(self) -> None:
        bm25_hits = [({"chunk_id": "c1"}, 2.5), ({"chunk_id": "c2"}, 1.8)]
        dense_hits = [({"chunk_id": "c2"}, 0.95), ({"chunk_id": "c3"}, 0.85)]
        hybrid_chunks = [_make_dummy_chunk("c1"), _make_dummy_chunk("c2")]

        mock_retriever = MockHybridRetriever(bm25_hits, dense_hits, hybrid_chunks)
        evaluator = ReguLensEvaluator(retriever=mock_retriever, top_k=2)

        tc = {
            "id": "TC-TEST-001",
            "category": "rbi_kyc_2025",
            "regulator": "RBI",
            "lifecycle_status": "active",
            "expected_action": "answer",
            "question": "What is CDD?",
            "ground_truth_chunk_ids": ["c1", "c2"],
            "ground_truth_answer": "CDD answer",
        }

        res = evaluator.evaluate_test_case(tc, k=2)

        # BM25: retrieved [c1, c2] -> 2 hits out of 2 -> recall=1.0, precision=1.0, MRR=1.0
        assert res.bm25.recall_at_k == 1.0
        assert res.bm25.precision_at_k == 1.0
        assert res.bm25.reciprocal_rank == 1.0

        # Dense: retrieved [c2, c3] -> 1 hit ('c2') -> recall=0.5, precision=0.5, MRR=1.0
        assert res.dense.recall_at_k == 0.5
        assert res.dense.precision_at_k == 0.5
        assert res.dense.reciprocal_rank == 1.0

        # Hybrid: retrieved [c1, c2] -> 2 hits -> recall=1.0
        assert res.hybrid.recall_at_k == 1.0

    def test_withdrawn_routing_preserves_safeguards(self) -> None:
        mock_retriever = MockHybridRetriever([], [], [])
        evaluator = ReguLensEvaluator(retriever=mock_retriever, top_k=5)

        active_tc = {
            "id": "TC-ACT",
            "category": "rbi_kyc_2025",
            "regulator": "RBI",
            "lifecycle_status": "active",
            "expected_action": "answer",
            "question": "Active question?",
            "ground_truth_chunk_ids": ["c1"],
        }
        evaluator.evaluate_test_case(active_tc, k=5)
        # Active cases must NOT include withdrawn documents
        assert mock_retriever.last_withdrawn is False
        assert mock_retriever.bm25_indexer.last_withdrawn is False

        withdrawn_tc = {
            "id": "TC-HIST",
            "category": "historical_withdrawn_2016",
            "regulator": "RBI",
            "lifecycle_status": "withdrawn",
            "expected_action": "historical_only",
            "question": "Historical question?",
            "ground_truth_chunk_ids": ["c_hist_1"],
        }
        evaluator.evaluate_test_case(withdrawn_tc, k=5)
        # Historical cases must explicitly include withdrawn documents
        assert mock_retriever.last_withdrawn is True
        assert mock_retriever.bm25_indexer.last_withdrawn is True

    def test_unsupported_abstention_case(self) -> None:
        # For unsupported cases, ground truth is empty
        mock_retriever = MockHybridRetriever(
            bm25_hits=[({"chunk_id": "irrelevant_c1"}, 0.5)],
            dense_hits=[],
            hybrid_chunks=[],
        )
        evaluator = ReguLensEvaluator(retriever=mock_retriever, top_k=5)

        ood_tc = {
            "id": "TC-OOD",
            "category": "out_of_domain_abstention",
            "regulator": "RBI",
            "lifecycle_status": "unsupported",
            "expected_action": "abstain",
            "question": "What is crypto tax?",
            "ground_truth_chunk_ids": [],
            "ground_truth_answer": "Insufficient evidence",
        }
        res = evaluator.evaluate_test_case(ood_tc, k=5)
        # Irrelevant chunks must NOT be counted as hits
        assert res.hybrid.hits == []
        assert res.bm25.hits == []

    def test_full_evaluation_and_report_generation(self, tmp_path: Path) -> None:
        benchmark_file = tmp_path / "bench.json"
        benchmark_data = {
            "benchmark_name": "Test Benchmark",
            "version": "1.0",
            "test_cases": [
                {
                    "id": "TC-1",
                    "category": "rbi_kyc_2025",
                    "regulator": "RBI",
                    "lifecycle_status": "active",
                    "expected_action": "answer",
                    "question": "Question 1?",
                    "ground_truth_chunk_ids": ["c1"],
                    "ground_truth_answer": "Answer 1",
                },
                {
                    "id": "TC-2",
                    "category": "historical_withdrawn_2016",
                    "regulator": "RBI",
                    "lifecycle_status": "withdrawn",
                    "expected_action": "historical_only",
                    "question": "Question 2?",
                    "ground_truth_chunk_ids": ["c2"],
                    "ground_truth_answer": "Answer 2",
                },
                {
                    "id": "TC-3",
                    "category": "out_of_domain_abstention",
                    "regulator": None,
                    "lifecycle_status": "unsupported",
                    "expected_action": "abstain",
                    "question": "Question 3?",
                    "ground_truth_chunk_ids": [],
                    "ground_truth_answer": "Abstain",
                },
            ],
        }
        benchmark_file.write_text(json.dumps(benchmark_data), encoding="utf-8")

        mock_retriever = MockHybridRetriever(
            bm25_hits=[({"chunk_id": "c1"}, 2.0)],
            dense_hits=[({"chunk_id": "c1"}, 0.9)],
            hybrid_chunks=[_make_dummy_chunk("c1")],
        )
        evaluator = ReguLensEvaluator(retriever=mock_retriever, top_k=3)

        report = evaluator.evaluate_all(benchmark_path=benchmark_file, k=3)
        assert report.benchmark_name == "Test Benchmark"
        assert len(report.test_cases) == 3

        # Verify JSON report export
        json_path = tmp_path / "report.json"
        md_path = tmp_path / "report.md"
        out_json, out_md = evaluator.save_report(report, json_path=json_path, md_path=md_path)

        assert out_json.exists()
        assert out_md.exists()

        # Check JSON loadable
        with open(out_json, encoding="utf-8") as f:
            saved_dict = json.load(f)
        assert saved_dict["benchmark_name"] == "Test Benchmark"
        assert "summary_retrieval" in saved_dict

        # Check Markdown readable
        md_content = out_md.read_text(encoding="utf-8")
        assert "# Test Benchmark — Evaluation Report" in md_content
        assert "**BM25 (Sparse)**" in md_content
        assert "**BGE-M3 (Dense)**" in md_content
        assert "**Hybrid (RRF Fusion)**" in md_content

    def test_live_generation_invoked_and_not_skipped(self) -> None:
        """Verify that live generation is not silently skipped when enabled."""
        mock_retriever = MockHybridRetriever(
            bm25_hits=[({"chunk_id": "c1"}, 1.0)],
            dense_hits=[({"chunk_id": "c1"}, 1.0)],
            hybrid_chunks=[_make_dummy_chunk("c1")],
        )
        mock_gen = MockRegulatoryGenerator(answer="Answer for KYC [Citation: c1]")
        evaluator = ReguLensEvaluator(
            retriever=mock_retriever,
            generator=mock_gen,
            top_k=5,
            live_generation=True,
        )

        tc = {
            "id": "TC-LIVE-1",
            "category": "rbi_kyc_2025",
            "regulator": "RBI",
            "lifecycle_status": "active",
            "expected_action": "answer",
            "question": "What is KYC?",
            "ground_truth_chunk_ids": ["c1"],
            "ground_truth_answer": "Answer for KYC",
        }
        res = evaluator.evaluate_test_case(tc, k=5)

        # Live generation must NOT be skipped
        assert res.generation is not None
        assert res.generation["answer"] == "Answer for KYC [Citation: c1]"
        assert len(mock_gen.calls) == 1
        assert mock_gen.calls[0]["question"] == "What is KYC?"
        assert [c.chunk_id for c in mock_gen.calls[0]["retrieved_chunks"]] == ["c1"]

    def test_no_redundant_retrieval_during_generation(self) -> None:
        """Verify that hybrid retrieval is called only ONCE per test case."""
        mock_retriever = MockHybridRetriever(
            bm25_hits=[({"chunk_id": "c1"}, 1.0)],
            dense_hits=[({"chunk_id": "c1"}, 1.0)],
            hybrid_chunks=[_make_dummy_chunk("c1")],
        )
        mock_gen = MockRegulatoryGenerator()
        evaluator = ReguLensEvaluator(
            retriever=mock_retriever,
            generator=mock_gen,
            top_k=5,
            live_generation=True,
        )

        tc = {
            "id": "TC-NO-REDUNDANT",
            "category": "rbi_kyc_2025",
            "regulator": "RBI",
            "lifecycle_status": "active",
            "expected_action": "answer",
            "question": "What is CDD?",
            "ground_truth_chunk_ids": ["c1"],
            "ground_truth_answer": "CDD",
        }
        evaluator.evaluate_test_case(tc, k=5)

        # Exactly 1 retrieve() call on hybrid retriever, not 2
        assert mock_retriever.retrieve_call_count == 1

    def test_missing_api_key_raises_error_when_live_generation_enabled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Verify that live_generation=True with no generator and no API key raises ValueError."""
        monkeypatch.setattr(settings, "gemini_api_key", "")
        monkeypatch.setenv("GEMINI_API_KEY", "")
        monkeypatch.setenv("GOOGLE_API_KEY", "")

        mock_retriever = MockHybridRetriever([], [], [])
        with pytest.raises(ValueError, match="GEMINI_API_KEY .* is not configured"):
            ReguLensEvaluator(
                retriever=mock_retriever,
                top_k=5,
                live_generation=True,
            )

    def test_retrieval_only_mode_works_without_api_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Verify that live_generation=False does NOT require GEMINI_API_KEY."""
        monkeypatch.setattr(settings, "gemini_api_key", "")
        monkeypatch.setenv("GEMINI_API_KEY", "")
        monkeypatch.setenv("GOOGLE_API_KEY", "")

        mock_retriever = MockHybridRetriever([], [], [])
        # Must initialize without raising error
        evaluator = ReguLensEvaluator(
            retriever=mock_retriever,
            top_k=5,
            live_generation=False,
        )
        assert evaluator.live_generation is False
        assert evaluator.generator is None

        tc = {
            "id": "TC-OFFLINE",
            "category": "rbi_kyc_2025",
            "regulator": "RBI",
            "lifecycle_status": "active",
            "expected_action": "answer",
            "question": "Offline query?",
            "ground_truth_chunk_ids": ["c1"],
        }
        res = evaluator.evaluate_test_case(tc, k=5)
        assert res.generation is None

    def test_test_case_filtering_selects_exact_ids(self, tmp_path: Path) -> None:
        """Verify that test_case_ids filters to exactly the requested benchmark IDs."""
        benchmark_file = tmp_path / "bench.json"
        benchmark_data = {
            "benchmark_name": "Test Benchmark",
            "version": "1.0",
            "test_cases": [
                {"id": "TC-1", "category": "rbi_kyc_2025", "regulator": "RBI", "lifecycle_status": "active", "expected_action": "answer", "question": "Q1?", "ground_truth_chunk_ids": ["c1"]},
                {"id": "TC-2", "category": "rbi_kyc_2025", "regulator": "RBI", "lifecycle_status": "active", "expected_action": "answer", "question": "Q2?", "ground_truth_chunk_ids": ["c2"]},
                {"id": "TC-3", "category": "rbi_kyc_2025", "regulator": "RBI", "lifecycle_status": "active", "expected_action": "answer", "question": "Q3?", "ground_truth_chunk_ids": ["c3"]},
            ],
        }
        benchmark_file.write_text(json.dumps(benchmark_data), encoding="utf-8")

        mock_retriever = MockHybridRetriever([], [], [])
        evaluator = ReguLensEvaluator(retriever=mock_retriever, top_k=2)

        # Select only TC-3 and TC-1
        report = evaluator.evaluate_all(
            benchmark_path=benchmark_file,
            test_case_ids=["TC-3", "TC-1"],
        )

        assert len(report.test_cases) == 2
        assert [tc.id for tc in report.test_cases] == ["TC-3", "TC-1"]
        assert report.configuration["total_queries_evaluated"] == 2

    def test_unknown_test_case_id_rejected(self, tmp_path: Path) -> None:
        """Verify that requesting an unknown test_case_id raises a clear ValueError."""
        benchmark_file = tmp_path / "bench.json"
        benchmark_data = {
            "benchmark_name": "Test Benchmark",
            "version": "1.0",
            "test_cases": [
                {"id": "TC-1", "category": "rbi_kyc_2025", "regulator": "RBI", "lifecycle_status": "active", "expected_action": "answer", "question": "Q1?", "ground_truth_chunk_ids": ["c1"]},
            ],
        }
        benchmark_file.write_text(json.dumps(benchmark_data), encoding="utf-8")

        mock_retriever = MockHybridRetriever([], [], [])
        evaluator = ReguLensEvaluator(retriever=mock_retriever, top_k=2)

        with pytest.raises(ValueError, match="Unknown test case ID.*TC-UNKNOWN"):
            evaluator.evaluate_all(
                benchmark_path=benchmark_file,
                test_case_ids=["TC-1", "TC-UNKNOWN"],
            )

    def test_run_cli_parse_args(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Verify that CLI parser correctly parses --test-case-ids and --live-generation flags."""
        from src.evaluation.run import parse_args
        monkeypatch.setattr("sys.argv", ["run.py", "--test-case-ids", "TC-RBI-001", "TC-SEBI-003", "--live-generation"])
        args = parse_args()
        assert args.live_generation is True
        assert args.test_case_ids == ["TC-RBI-001", "TC-SEBI-003"]


# ============================================================================
# 6. BENCHMARK DATASET INTEGRITY TESTS
# ============================================================================

from config import settings


class TestBenchmarkIntegrity:
    """Verify evaluation benchmark dataset consistency with production indices."""

    def test_benchmark_all_gold_chunks_exist_in_searchable_index(self) -> None:
        """Verify that every ground_truth_chunk_id exists in the searchable child index
        and does not reference unindexed parent chunks."""
        benchmark_path = settings.base_dir / "data" / "evaluation_benchmark.json"
        indexed_chunks_path = settings.base_dir / "data" / "bm25_index" / "indexed_chunks.json"
        parent_chunks_path = settings.base_dir / "data" / "bm25_index" / "parent_chunks.json"

        assert benchmark_path.exists(), f"Benchmark file missing: {benchmark_path}"
        assert indexed_chunks_path.exists(), f"Searchable chunks index missing: {indexed_chunks_path}"

        with open(benchmark_path, "r", encoding="utf-8") as f:
            bench_data = json.load(f)

        with open(indexed_chunks_path, "r", encoding="utf-8") as f:
            indexed_data = json.load(f)
        searchable_chunk_ids = {c["chunk_id"] for c in indexed_data}

        parent_ids = set()
        if parent_chunks_path.exists():
            with open(parent_chunks_path, "r", encoding="utf-8") as f:
                parent_data = json.load(f)
            parent_ids = set(parent_data.keys())

        for tc in bench_data["test_cases"]:
            tc_id = tc["id"]
            gt_ids = tc.get("ground_truth_chunk_ids", [])

            for cid in gt_ids:
                # 1. Must be a searchable child chunk, never an unindexed parent chunk
                assert "#p" not in cid, (
                    f"Test case {tc_id} references unindexed parent chunk in retrieval ground truth: {cid}. "
                    f"Retrieval targets must be searchable child chunks."
                )
                assert "#c" in cid, (
                    f"Test case {tc_id} references non-child chunk: {cid}."
                )

                # 2. Must exist in the indexed child chunks
                assert cid in searchable_chunk_ids, (
                    f"Test case {tc_id} references chunk {cid} not found in searchable index."
                )

            # If contextual parent chunks are recorded, verify they are valid parent chunks
            context_parents = tc.get("context_parent_chunk_ids", [])
            for pid in context_parents:
                assert "#p" in pid, f"Context parent {pid} must be a parent chunk ID with #p."
                if parent_ids:
                    assert pid in parent_ids, f"Context parent {pid} not found in parent chunks index."

    def test_tc_rbi_004_specific_structure(self) -> None:
        """Verify TC-RBI-004 has child c341 as retrieval ground truth and p340 as context."""
        benchmark_path = settings.base_dir / "data" / "evaluation_benchmark.json"
        with open(benchmark_path, "r", encoding="utf-8") as f:
            bench_data = json.load(f)

        tc_4 = next(tc for tc in bench_data["test_cases"] if tc["id"] == "TC-RBI-004")
        assert tc_4["ground_truth_chunk_ids"] == ["rbi_kyc_commercial_banks_2025#c341"]
        assert "rbi_kyc_commercial_banks_2025#p340" in tc_4.get("context_parent_chunk_ids", [])


