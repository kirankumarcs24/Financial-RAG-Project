"""Core evaluation metrics library for Indian Financial Regulatory RAG.

Provides pure, deterministic, and mathematically rigorous functions for:
1. Information Retrieval (IR): Recall@K, Precision@K, MRR (Reciprocal Rank), nDCG@K
2. Text Generation Quality: Exact Match (EM), Token F1
3. Heuristic Grounding Proxies: Faithfulness Heuristic, Answer Relevancy Heuristic
4. Citation & Safety: Citation Precision, Citation Completeness, Abstention Accuracy

All functions are self-contained, offline-compatible, and handle zero-denominator
and empty-input edge cases safely.
"""

from collections import Counter
import math
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Union


# Standard English stopwords used for lexical overlap heuristics
_COMMON_STOPWORDS: Set[str] = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "aren't", "as", "at", "be", "because", "been", "before", "being",
    "below", "between", "both", "but", "by", "can't", "cannot", "could", "couldn't",
    "did", "didn't", "do", "does", "doesn't", "doing", "don't", "down", "during",
    "each", "few", "for", "from", "further", "had", "hadn't", "has", "hasn't",
    "have", "haven't", "having", "he", "he'd", "he'll", "he's", "her", "here",
    "here's", "hers", "herself", "him", "himself", "his", "how", "how's", "i",
    "i'd", "i'll", "i'm", "i've", "if", "in", "into", "is", "isn't", "it", "it's",
    "its", "itself", "let's", "me", "more", "most", "mustn't", "my", "myself",
    "no", "nor", "not", "of", "off", "on", "once", "only", "or", "other", "ought",
    "our", "ours", "ourselves", "out", "over", "own", "same", "shan't", "she",
    "she'd", "she'll", "she's", "should", "shouldn't", "so", "some", "such",
    "than", "that", "that's", "the", "their", "theirs", "them", "themselves",
    "then", "there", "there's", "these", "they", "they'd", "they'll", "they're",
    "they've", "this", "those", "through", "to", "too", "under", "until", "up",
    "very", "was", "wasn't", "we", "we'd", "we'll", "we're", "we've", "were",
    "weren't", "what", "what's", "when", "when's", "where", "where's", "which",
    "while", "who", "who's", "whom", "why", "why's", "with", "won't", "would",
    "wouldn't", "you", "you'd", "you'll", "you're", "you've", "your", "yours",
    "yourself", "yourselves",
}

_CITATION_TAG_REGEX = re.compile(r"\[Citation:\s*[^\]]+\]", re.IGNORECASE)
_PUNCTUATION_REGEX = re.compile(r"[^\w\s]", re.UNICODE)
_ARTICLES_REGEX = re.compile(r"\b(a|an|the)\b", re.IGNORECASE)
_WHITESPACE_REGEX = re.compile(r"\s+")


# ============================================================================
# 1. RETRIEVAL METRICS
# ============================================================================

def calculate_recall_at_k(
    retrieved_ids: Sequence[str],
    ground_truth_ids: Union[Set[str], Sequence[str]],
    k: int,
) -> float:
    """Calculate Recall@K for a ranked list of retrieved chunk IDs.

    Recall@K measures what proportion of all relevant gold-standard chunks
    were successfully retrieved within the top K results.

    Args:
        retrieved_ids: Ranked list of retrieved chunk IDs from highest to lowest rank.
        ground_truth_ids: Set or list of gold-standard relevant chunk IDs.
        k: Maximum rank depth to evaluate (must be > 0).

    Returns:
        Float in [0.0, 1.0]. Returns 1.0 if ground_truth_ids is empty and no chunks
        were expected; returns 0.0 if k <= 0 or if ground_truth_ids is non-empty
        and no relevant chunks are found in top K.
    """
    if k <= 0:
        return 0.0

    gt_set = set(ground_truth_ids)
    if not gt_set:
        # If no ground truth chunks were required (e.g. out-of-domain query),
        # recall is 1.0 if retriever returned nothing, else 0.0.
        return 1.0 if not retrieved_ids[:k] else 0.0

    # Consider only top-k retrieved items, deduplicated in order of occurrence
    seen: Set[str] = set()
    top_k_unique: List[str] = []
    for cid in retrieved_ids[:k]:
        if cid not in seen:
            seen.add(cid)
            top_k_unique.append(cid)

    hits = sum(1 for cid in top_k_unique if cid in gt_set)
    return min(1.0, hits / len(gt_set))


def calculate_precision_at_k(
    retrieved_ids: Sequence[str],
    ground_truth_ids: Union[Set[str], Sequence[str]],
    k: int,
) -> float:
    """Calculate Precision@K for a ranked list of retrieved chunk IDs.

    Precision@K measures what proportion of the top K retrieved items
    are relevant gold-standard chunks.

    Args:
        retrieved_ids: Ranked list of retrieved chunk IDs.
        ground_truth_ids: Set or list of gold-standard relevant chunk IDs.
        k: Number of retrieved results to evaluate (must be > 0).

    Returns:
        Float in [0.0, 1.0]. The denominator is strictly k (standard IR convention).
        Returns 0.0 if k <= 0 or if retrieved_ids is empty.
    """
    if k <= 0 or not retrieved_ids:
        return 0.0

    gt_set = set(ground_truth_ids)
    if not gt_set:
        return 0.0

    # Evaluate top-k retrieved candidates
    top_k_ids = retrieved_ids[:k]
    hits = sum(1 for cid in top_k_ids if cid in gt_set)
    return min(1.0, hits / float(k))


def calculate_reciprocal_rank(
    retrieved_ids: Sequence[str],
    ground_truth_ids: Union[Set[str], Sequence[str]],
) -> float:
    """Calculate Reciprocal Rank (RR) for a single query.

    The Mean Reciprocal Rank (MRR) across a benchmark is the mean of RR scores.
    RR is 1.0 / rank of the first relevant chunk found in retrieved_ids (1-based).

    Args:
        retrieved_ids: Ranked list of retrieved chunk IDs.
        ground_truth_ids: Set or list of gold-standard relevant chunk IDs.

    Returns:
        Float in [0.0, 1.0]. Returns 1.0 if the top-ranked item is relevant,
        0.5 if the second item is the first relevant one, etc. Returns 0.0
        if no relevant chunks appear in retrieved_ids or inputs are empty.
    """
    if not retrieved_ids or not ground_truth_ids:
        return 0.0

    gt_set = set(ground_truth_ids)
    for rank, cid in enumerate(retrieved_ids, start=1):
        if cid in gt_set:
            return 1.0 / float(rank)

    return 0.0


def calculate_ndcg_at_k(
    retrieved_ids: Sequence[str],
    relevance_scores: Union[Dict[str, float], Set[str], Sequence[str]],
    k: int,
) -> float:
    """Calculate Normalized Discounted Cumulative Gain at rank K (nDCG@K).

    Evaluates ranking quality by rewarding relevant items appearing at higher ranks
    with logarithmic discounting: DCG = sum_{i=1}^K (2^{rel_i} - 1) / log2(i + 1).

    Args:
        retrieved_ids: Ranked list of retrieved chunk IDs.
        relevance_scores: Either:
            - A dict mapping chunk_id to non-negative numeric grade (e.g. {'c1': 2.0, 'c2': 1.0})
            - A set/list of relevant chunk IDs (treated as binary relevance grade 1.0).
        k: Maximum rank depth to evaluate (must be > 0).

    Returns:
        Float in [0.0, 1.0]. Returns 1.0 if ideal ranking is achieved or if no
        relevant items were expected; returns 0.0 if k <= 0 or if no relevant
        items are retrieved.
    """
    if k <= 0:
        return 0.0

    # Build numeric grade mapping
    if isinstance(relevance_scores, dict):
        rel_map: Dict[str, float] = {
            cid: float(score) for cid, score in relevance_scores.items() if float(score) > 0.0
        }
    else:
        rel_map = {cid: 1.0 for cid in relevance_scores if cid}

    if not rel_map:
        # No relevant items expected
        return 1.0 if not retrieved_ids[:k] else 0.0

    # 1. Compute Discounted Cumulative Gain (DCG@K)
    top_k_ids = retrieved_ids[:k]
    dcg = 0.0
    for i, cid in enumerate(top_k_ids, start=1):
        rel = rel_map.get(cid, 0.0)
        if rel > 0.0:
            dcg += (math.pow(2.0, rel) - 1.0) / math.log2(i + 1.0)

    # 2. Compute Ideal Discounted Cumulative Gain (IDCG@K)
    ideal_rels = sorted(rel_map.values(), reverse=True)[:k]
    idcg = 0.0
    for i, rel in enumerate(ideal_rels, start=1):
        idcg += (math.pow(2.0, rel) - 1.0) / math.log2(i + 1.0)

    if idcg == 0.0:
        return 1.0 if dcg == 0.0 else 0.0

    return min(1.0, dcg / idcg)


# ============================================================================
# 2. TEXT NORMALIZATION & QA GENERATION METRICS
# ============================================================================

def normalize_text(text: str) -> str:
    """Normalize text for invariant Exact Match and Token F1 comparisons.

    Performs:
    1. Lowercase conversion.
    2. Removal of inline [Citation: ...] tags.
    3. Punctuation removal.
    4. English articles ('a', 'an', 'the') removal.
    5. Consecutive whitespace collapsing.

    Args:
        text: Raw text string.

    Returns:
        Cleaned, normalized string.
    """
    if not text:
        return ""

    # Strip inline citation tags so citation syntax doesn't distort text equality
    text = _CITATION_TAG_REGEX.sub(" ", text)

    # Lowercase
    text = text.lower()

    # Remove punctuation
    text = _PUNCTUATION_REGEX.sub(" ", text)

    # Remove articles
    text = _ARTICLES_REGEX.sub(" ", text)

    # Collapse whitespace
    text = _WHITESPACE_REGEX.sub(" ", text).strip()
    return text


def calculate_exact_match(prediction: str, ground_truth: str) -> float:
    """Calculate Exact Match (EM) score between prediction and ground truth.

    Args:
        prediction: Generated answer string.
        ground_truth: Reference gold-standard answer string.

    Returns:
        1.0 if normalized strings are identical, else 0.0.
    """
    norm_pred = normalize_text(prediction)
    norm_gt = normalize_text(ground_truth)
    return 1.0 if norm_pred == norm_gt else 0.0


def calculate_token_f1(prediction: str, ground_truth: str) -> float:
    """Calculate word-level Token F1 score between prediction and ground truth.

    Computes the harmonic mean of token precision and recall based on the
    multiset intersection of words.

    Args:
        prediction: Generated answer string.
        ground_truth: Reference gold-standard answer string.

    Returns:
        Float in [0.0, 1.0]. Returns 1.0 if both normalized strings are empty;
        returns 0.0 if either is empty while the other is non-empty.
    """
    norm_pred = normalize_text(prediction)
    norm_gt = normalize_text(ground_truth)

    pred_tokens = norm_pred.split()
    gt_tokens = norm_gt.split()

    if not pred_tokens and not gt_tokens:
        return 1.0
    if not pred_tokens or not gt_tokens:
        return 0.0

    pred_counter = Counter(pred_tokens)
    gt_counter = Counter(gt_tokens)

    # Multiset intersection count
    common_tokens = sum((pred_counter & gt_counter).values())
    if common_tokens == 0:
        return 0.0

    precision = common_tokens / len(pred_tokens)
    recall = common_tokens / len(gt_tokens)

    if precision + recall == 0.0:
        return 0.0

    return (2.0 * precision * recall) / (precision + recall)


# ============================================================================
# 3. HEURISTIC GROUNDING & RELEVANCY PROXIES
# ============================================================================

def calculate_faithfulness_heuristic(
    answer: str,
    context_chunks: Sequence[str],
    min_overlap_ratio: float = 0.5,
) -> float:
    """Calculate a deterministic lexical overlap proxy for Answer Faithfulness.

    NOTE: This is an automated lexical-overlap proxy/heuristic, NOT a substitute
    for full NLI (natural language inference) or human validation. It measures
    what proportion of substantive claims in the answer share vocabulary with
    the provided context chunks.

    Args:
        answer: Generated answer text.
        context_chunks: List of retrieved context chunk text strings.
        min_overlap_ratio: Minimum fraction of substantive words in a sentence
            that must appear in the context for the sentence to be considered supported
            (default: 0.5).

    Returns:
        Float in [0.0, 1.0]. Fraction of answer sentences supported by context.
        Returns 1.0 if answer is empty; returns 0.0 if context is empty and answer is non-empty.
    """
    clean_answer = _CITATION_TAG_REGEX.sub(" ", answer).strip()
    if not clean_answer:
        return 1.0

    if not context_chunks:
        return 0.0

    # Build set of normalized substantive context terms (len >= 3, non-stopword)
    context_vocab: Set[str] = set()
    for chunk in context_chunks:
        norm_chunk = normalize_text(chunk)
        for w in norm_chunk.split():
            if len(w) >= 3 and w not in _COMMON_STOPWORDS:
                context_vocab.add(w)

    if not context_vocab:
        return 0.0

    # Split answer into sentence blocks
    raw_sentences = re.split(r"(?<=[.!?])\s+|\n+", clean_answer)
    substantive_sentences: List[List[str]] = []

    for s in raw_sentences:
        norm_s = normalize_text(s)
        words = [w for w in norm_s.split() if len(w) >= 3 and w not in _COMMON_STOPWORDS]
        if words:
            substantive_sentences.append(words)

    if not substantive_sentences:
        return 1.0

    supported_count = 0
    for words in substantive_sentences:
        overlap = sum(1 for w in words if w in context_vocab)
        overlap_ratio = overlap / len(words)
        if overlap_ratio >= min_overlap_ratio:
            supported_count += 1

    return supported_count / len(substantive_sentences)


def calculate_answer_relevancy_heuristic(answer: str, question: str) -> float:
    """Calculate a deterministic lexical grounding proxy for Answer Relevancy.

    NOTE: This is an automated keyword-coverage heuristic/proxy. It evaluates
    whether the generated answer actively addresses the primary question entities
    and intent terms without drifting into generic or off-topic prose.

    Args:
        answer: Generated answer text.
        question: User query string.

    Returns:
        Float in [0.0, 1.0]. Harmonic mean of query-term coverage and answer-focus.
        Returns 1.0 if question has no substantive keywords; returns 0.0 if answer is empty.
    """
    clean_ans = _CITATION_TAG_REGEX.sub(" ", answer).strip()
    norm_q = normalize_text(question)
    norm_a = normalize_text(clean_ans)

    if not norm_a:
        return 0.0

    # Extract substantive query keywords
    q_words = [w for w in norm_q.split() if len(w) >= 3 and w not in _COMMON_STOPWORDS]
    if not q_words:
        return 1.0

    ans_word_set = set(norm_a.split())
    q_word_set = set(q_words)

    # 1. Query term recall in answer: how many question keywords are addressed?
    covered_q = sum(1 for w in q_word_set if w in ans_word_set)
    coverage = covered_q / len(q_word_set)

    # 2. Answer focus: Jaccard similarity between query n-grams and answer vocabulary
    overlap = len(q_word_set.intersection(ans_word_set))
    union = len(q_word_set.union(ans_word_set))
    jaccard = overlap / union if union > 0 else 0.0

    # Combine with emphasis on coverage (70% coverage, 30% Jaccard focus)
    score = (0.7 * coverage) + (0.3 * jaccard)
    return min(1.0, max(0.0, score))


# ============================================================================
# 4. CITATION & ABSTENTION ACCURACY METRICS
# ============================================================================

def calculate_citation_precision(
    citations: Sequence[Any],
    retrieved_chunk_ids: Union[Set[str], Sequence[str]],
) -> float:
    """Calculate Citation Precision for generated citations.

    Measures what proportion of cited chunk IDs were actually part of the
    retrieved regulatory context (freedom from hallucinated citations).

    Args:
        citations: List of Citation objects (with `.chunk_id` attribute)
            or list of chunk ID strings.
        retrieved_chunk_ids: Set or list of retrieved chunk IDs provided as context.

    Returns:
        Float in [0.0, 1.0]. Valid citations divided by total citations.
        Returns 1.0 if citations is empty (no false claims made).
    """
    if not citations:
        return 1.0

    valid_pool = set(retrieved_chunk_ids)
    valid_count = 0

    for item in citations:
        cid = getattr(item, "chunk_id", None)
        if cid is None:
            cid = str(item)
        if cid in valid_pool:
            valid_count += 1

    return valid_count / len(citations)


def calculate_citation_completeness(
    citations: Sequence[Any],
    essential_chunk_ids: Union[Set[str], Sequence[str]],
) -> float:
    """Calculate Citation Completeness (Citation Recall).

    Measures what proportion of the essential gold-standard chunks required
    to verify the answer were explicitly cited.

    Args:
        citations: List of Citation objects (with `.chunk_id` attribute)
            or list of chunk ID strings.
        essential_chunk_ids: Set or list of essential ground-truth chunk IDs.

    Returns:
        Float in [0.0, 1.0]. Returns 1.0 if essential_chunk_ids is empty
        (e.g., out-of-domain abstention questions where no chunks should be cited).
        Returns 0.0 if essential_chunk_ids is non-empty and citations is empty.
    """
    essential_set = set(essential_chunk_ids)
    if not essential_set:
        return 1.0

    if not citations:
        return 0.0

    cited_ids: Set[str] = set()
    for item in citations:
        cid = getattr(item, "chunk_id", None)
        if cid is None:
            cid = str(item)
        if cid:
            cited_ids.add(cid)

    hits = sum(1 for cid in essential_set if cid in cited_ids)
    return hits / len(essential_set)


def calculate_abstention_accuracy(
    is_abstained: bool,
    expected_abstention: bool,
) -> float:
    """Calculate binary Abstention Accuracy.

    Verifies whether the system correctly abstained when evidence was missing
    (out-of-domain), and correctly proceeded to answer when evidence was present.

    Args:
        is_abstained: Whether the generation pipeline abstained.
        expected_abstention: Whether the ground truth benchmark dictates abstention.

    Returns:
        1.0 if is_abstained == expected_abstention, else 0.0.
    """
    return 1.0 if bool(is_abstained) == bool(expected_abstention) else 0.0
