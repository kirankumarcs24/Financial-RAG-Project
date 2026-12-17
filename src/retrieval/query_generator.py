"""Multi-query generation module for RAG-Fusion retrieval (Phase 1).

Generates up to 3-4 complementary search query formulations for an Indian
financial regulatory question while reusing the existing Gemini client
configured on RegulatoryGenerator, validating/filtering outputs, preserving
regulator and lifecycle filters, and falling back safely to the original
question if query generation fails.
"""

import json
import logging
import re
import time
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Set, Tuple

from google.genai import types
from pydantic import BaseModel, Field

from config import settings

if TYPE_CHECKING:
    from src.generation.generator import RegulatoryGenerator

logger = logging.getLogger(__name__)

MAX_ALTERNATIVE_QUERIES = 4
MIN_QUERY_CHARS = 12
MAX_QUERY_CHARS = 240
MIN_QUERY_TOKENS = 3

_STOPWORDS: Set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "have", "how", "in", "is", "it", "must", "of", "on", "or",
    "shall", "should", "that", "the", "their", "these", "this", "to", "under",
    "what", "when", "where", "which", "who", "will", "with",
}

_REGULATORY_DOMAIN_TERMS: Set[str] = {
    "aml", "audit", "bank", "banks", "beneficial", "board", "cdd", "circular",
    "claim", "claims", "compliance", "customer", "customers", "dd", "diligence",
    "direction", "directions", "director", "directors", "disclosure", "disclosures",
    "document", "documents", "due", "entities", "entity", "fpi", "governance",
    "grievance", "identification", "identify", "identifying", "insurance", "insurer",
    "insurers", "irdai", "kyc", "listed", "listing", "lodr", "master", "monitoring",
    "norm", "norms", "obligation", "obligations", "ovd", "periodic", "policy",
    "policyholder", "policyholders", "pphi", "procedure", "procedures", "record",
    "records", "regulated", "regulation", "regulations", "regulator", "regulatory",
    "reporting", "requirement", "requirements", "retention", "risk", "rbi", "sebi",
    "verification", "verify", "verifying",
}

# Equivalent domain concept groups so valid paraphrases (e.g. "KYC" -> "customer due diligence")
# are recognized as semantically aligned even without identical surface words.
_DOMAIN_EQUIVALENCE_GROUPS: Tuple[Set[str], ...] = (
    {"kyc", "cdd", "diligence", "identity", "identification", "verification", "verify", "verifying", "ovd"},
    {"bank", "banks", "entity", "entities", "regulated", "insurer", "insurers", "listed"},
    {"obligation", "obligations", "requirement", "requirements", "procedure", "procedures", "compliance", "norm", "norms"},
    {"sebi", "lodr", "listing", "disclosure", "disclosures", "secretarial"},
    {"irdai", "pphi", "policyholder", "policyholders", "insurance", "insurer", "claim", "claims"},
    {"rbi", "reserve", "bank", "kyc", "cdd"},
    {"record", "records", "retention", "maintain", "maintaining", "updation", "update", "monitoring"},
)

_META_PREFIXES = (
    "here are",
    "below are",
    "sure",
    "certainly",
    "note:",
    "explanation:",
    "as an ai",
    "i cannot",
    "i can't",
    "unable to",
    "alternative queries",
    "generated queries",
)

_REGULATOR_NAMES = ("rbi", "sebi", "irdai")

MULTI_QUERY_SYSTEM_INSTRUCTION = """You generate alternative search queries for an Indian financial regulatory retrieval system (RBI, SEBI, and IRDAI documents).

Given one user question, generate 3 to 4 distinct search queries that preserve the original intent from complementary regulatory perspectives:
- Regulatory terminology and statutory definitions (e.g., Customer Due Diligence, OVD, LODR disclosures, policyholder obligations)
- Required documents, procedures, or timelines
- Applicability, ongoing compliance, or monitoring duties
- Conditions, thresholds, or exceptions

Rules:
- Keep every query concise, clear, and focused strictly on the same regulatory intent as the user question.
- Do NOT repeat the original question verbatim or produce trivial word-order duplicates.
- Do NOT include commentary, introductions, or markdown explanations.
- Return ONLY a JSON array of 3 to 4 query strings."""


class MultiQueryResult(BaseModel):
    """Structured result of Phase 1 multi-query generation."""

    original_question: str = Field(
        description="Exact original user question, preserved unchanged."
    )
    alternative_queries: List[str] = Field(
        default_factory=list,
        description="Up to 3-4 validated, unique, relevant alternative search queries.",
    )
    queries: List[str] = Field(
        default_factory=list,
        description="Original question followed by validated alternative queries.",
    )
    regulator: Optional[str] = Field(
        default=None,
        description="Preserved regulator filter (RBI, SEBI, IRDAI, or None).",
    )
    include_withdrawn: bool = Field(
        default=False,
        description="Preserved withdrawn-document filter flag.",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Preserved request metadata.",
    )
    used_fallback: bool = Field(
        default=False,
        description="True when multi-query generation fell back safely to the original question.",
    )
    model_name: str = Field(
        default="",
        description="Gemini model name used for query expansion (empty when fallback without call).",
    )
    latency_ms: float = Field(
        default=0.0,
        description="Elapsed time in milliseconds for multi-query generation.",
    )
    error: Optional[str] = Field(
        default=None,
        description="Sanitized error detail if query generation failed and fell back safely.",
    )


def _stem_simple(token: str) -> str:
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def _tokenize_content(text: str, stem: bool = False) -> List[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    filtered = [t for t in tokens if t not in _STOPWORDS and len(t) > 1]
    return [_stem_simple(t) for t in filtered] if stem else filtered


def _normalize_for_dedup(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", text.lower())
    return " ".join(cleaned.split())


def _clean_candidate_line(raw: str) -> str:
    s = raw.strip()
    # Strip leading numbering/bullets like "1. ", "1) ", "- ", "* ", "Q1:"
    s = re.sub(r"^(?:[-*•]+|\(?\d+\)?[.):]|q\d+\s*[:.-])\s*", "", s, flags=re.IGNORECASE).strip()
    # Strip matching surrounding quotes
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        s = s[1:-1].strip()
    # Collapse internal whitespace
    return " ".join(s.split())


def parse_generated_queries(raw_text: str) -> List[str]:
    """Parse generated queries from JSON array/object or numbered/bulleted lines."""
    if not raw_text or not raw_text.strip():
        return []

    text = raw_text.strip()
    # Strip markdown code fences if present
    fenced = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()

    # 1. Try JSON parsing (direct array, {"queries": [...]}, or embedded JSON array)
    json_candidates = [fenced]
    array_match = re.search(r"\[.*\]", fenced, flags=re.DOTALL)
    if array_match:
        json_candidates.append(array_match.group(0))

    for candidate in json_candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                for key in ("queries", "alternative_queries", "questions"):
                    if isinstance(parsed.get(key), list):
                        parsed = parsed[key]
                        break
            if isinstance(parsed, list):
                items = [_clean_candidate_line(str(item)) for item in parsed if isinstance(item, (str, int, float))]
                return [item for item in items if item]
        except Exception:
            pass

    # 2. Fallback to line-by-line parsing
    lines: List[str] = []
    for raw_line in fenced.splitlines():
        cleaned = _clean_candidate_line(raw_line)
        if cleaned:
            lines.append(cleaned)
    return lines


def _is_relevant_query(
    candidate: str,
    original_question: str,
    regulator: Optional[str] = None,
) -> bool:
    """Validate that a candidate query is non-meta, on-topic, and respects regulator scope."""
    lower = candidate.lower()
    if any(lower.startswith(prefix) for prefix in _META_PREFIXES):
        return False

    # Reject syntax artifacts left over from broken JSON or prompts
    if any(tok in candidate for tok in ("{", "}", "```", "[Citation")):
        return False

    if len(candidate) < MIN_QUERY_CHARS or len(candidate) > MAX_QUERY_CHARS:
        return False

    cand_tokens = _tokenize_content(candidate)
    if len(cand_tokens) < MIN_QUERY_TOKENS:
        return False

    # If a specific regulator filter is active, reject queries explicitly naming a different regulator
    if regulator:
        reg_lower = regulator.strip().lower()
        mentioned_regs = {r for r in _REGULATOR_NAMES if re.search(rf"\b{r}\b", lower)}
        if mentioned_regs and reg_lower not in mentioned_regs:
            return False

    orig_tokens = set(_tokenize_content(original_question))
    cand_token_set = set(cand_tokens)

    # 1. Direct lexical overlap with original question
    if orig_tokens & cand_token_set:
        return True

    # 2. Concept-group overlap (e.g., "KYC" <-> "customer due diligence")
    for group in _DOMAIN_EQUIVALENCE_GROUPS:
        if (orig_tokens & group) and (cand_token_set & group):
            return True

    # 3. General regulatory domain relevance when query is short/idiomatic
    if cand_token_set & _REGULATORY_DOMAIN_TERMS and not orig_tokens:
        return True

    return False


def validate_generated_queries(
    candidates: List[str],
    original_question: str,
    max_alternatives: int = MAX_ALTERNATIVE_QUERIES,
    regulator: Optional[str] = None,
) -> List[str]:
    """Filter empty, duplicate, near-duplicate, and irrelevant queries, capped at max_alternatives."""
    cap = min(MAX_ALTERNATIVE_QUERIES, max(1, int(max_alternatives)))
    orig_norm = _normalize_for_dedup(original_question)
    orig_content = set(_tokenize_content(original_question, stem=True))

    seen_norms: Set[str] = {orig_norm} if orig_norm else set()
    kept_token_sets: List[Set[str]] = [orig_content] if orig_content else []
    validated: List[str] = []

    for raw in candidates:
        cleaned = _clean_candidate_line(raw)
        if not cleaned:
            continue

        norm = _normalize_for_dedup(cleaned)
        if not norm or norm in seen_norms:
            continue

        if not _is_relevant_query(cleaned, original_question, regulator=regulator):
            continue

        cand_set = set(_tokenize_content(cleaned, stem=True))
        # Reject near-exact paraphrases (e.g. differing only in a stopword, plural, or punctuation)
        is_near_dup = False
        for existing_set in kept_token_sets:
            union = existing_set | cand_set
            if union and (len(existing_set & cand_set) / len(union)) >= 0.85:
                is_near_dup = True
                break
        if is_near_dup:
            continue

        seen_norms.add(norm)
        kept_token_sets.append(cand_set)
        validated.append(cleaned)
        if len(validated) >= cap:
            break

    return validated


def build_multi_query_prompt(
    question: str,
    num_queries: int = MAX_ALTERNATIVE_QUERIES,
    regulator: Optional[str] = None,
    include_withdrawn: bool = False,
) -> str:
    """Build the multi-query expansion prompt preserving regulator & lifecycle scope."""
    scope_parts: List[str] = []
    if regulator:
        scope_parts.append(f"Regulator Scope: {regulator.upper()}")
    if include_withdrawn:
        scope_parts.append("Lifecycle Scope: Include historical/withdrawn context if relevant")
    scope_line = "\n".join(scope_parts)

    prompt = (
        f"Original User Question: {question}\n"
        f"{scope_line + chr(10) if scope_line else ''}"
        f"Generate exactly {num_queries} alternative search queries (maximum {num_queries}) "
        f"that preserve the original question's meaning from distinct regulatory retrieval perspectives.\n"
        f'Return ONLY a JSON array of strings, e.g. ["query 1", "query 2", "query 3"].'
    )
    return prompt


class MultiQueryGenerator:
    """Generates validated alternative search queries reusing RegulatoryGenerator's Gemini client."""

    def __init__(
        self,
        generator: Optional["RegulatoryGenerator"] = None,
        max_queries: Optional[int] = None,
        timeout_seconds: Optional[float] = None,
    ) -> None:
        """Initialize MultiQueryGenerator.

        Reuses an existing RegulatoryGenerator (and its single genai.Client) when
        provided, avoiding creation of a duplicate LLM client.
        """
        if generator is None:
            from src.generation.generator import RegulatoryGenerator

            generator = RegulatoryGenerator()
        self._generator = generator
        raw_max = (
            max_queries
            if max_queries is not None
            else getattr(settings, "multi_query_count", MAX_ALTERNATIVE_QUERIES)
        )
        self.max_queries = min(MAX_ALTERNATIVE_QUERIES, max(1, int(raw_max)))
        self.timeout_seconds = max(
            1.0,
            float(
                timeout_seconds
                if timeout_seconds is not None
                else getattr(settings, "multi_query_timeout_seconds", 10.0)
            ),
        )

    @property
    def client(self) -> Any:
        return self._generator.client

    @property
    def has_key(self) -> bool:
        return bool(self._generator.has_key)

    @property
    def model_name(self) -> str:
        return self._generator.model_name

    def generate_queries(
        self,
        question: str,
        regulator: Optional[str] = None,
        include_withdrawn: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
        max_queries: Optional[int] = None,
    ) -> MultiQueryResult:
        """Generate 3-4 validated alternative queries, falling back safely to [question] on any error."""
        start_time = time.monotonic()
        preserved_meta = dict(metadata) if metadata is not None else {}
        norm_regulator = regulator.strip().upper() if isinstance(regulator, str) and regulator.strip() else None
        target_count = min(
            MAX_ALTERNATIVE_QUERIES,
            max(1, int(max_queries if max_queries is not None else self.max_queries)),
        )

        def elapsed_ms() -> float:
            return round((time.monotonic() - start_time) * 1000.0, 2)

        def fallback_result(error_msg: Optional[str] = None, model_used: str = "") -> MultiQueryResult:
            return MultiQueryResult(
                original_question=question,
                alternative_queries=[],
                queries=[question] if question.strip() else [],
                regulator=norm_regulator,
                include_withdrawn=include_withdrawn,
                metadata=preserved_meta,
                used_fallback=True,
                model_name=model_used,
                latency_ms=elapsed_ms(),
                error=error_msg,
            )

        if not question or not question.strip():
            return fallback_result(error_msg="Empty question provided for multi-query generation.")

        if not self.has_key or self.client is None:
            return fallback_result(
                error_msg="Missing GEMINI_API_KEY configuration; using original question only."
            )

        prompt = build_multi_query_prompt(
            question=question.strip(),
            num_queries=target_count,
            regulator=norm_regulator,
            include_withdrawn=include_withdrawn,
        )

        config = types.GenerateContentConfig(
            system_instruction=MULTI_QUERY_SYSTEM_INSTRUCTION,
            temperature=0.2,
            http_options=types.HttpOptions(timeout=max(1000, int(self.timeout_seconds * 1000))),
        )

        models_to_try = [self.model_name]
        for fb in getattr(self._generator, "fallback_models", []) or []:
            if fb and fb not in models_to_try:
                models_to_try.append(fb)

        from src.generation.generator import (
            extract_retry_delay_seconds,
            is_transient_error,
            sanitize_error_message,
        )

        raw_text = ""
        last_exc: Optional[Exception] = None
        used_model = self.model_name

        for idx, candidate_model in enumerate(models_to_try):
            if hasattr(self._generator, "is_in_quota_cooldown") and self._generator.is_in_quota_cooldown(candidate_model):
                continue
            used_model = candidate_model
            try:
                response = self.client.models.generate_content(
                    model=candidate_model,
                    contents=prompt,
                    config=config,
                )
                raw_text = (response.text or "").strip()
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
                if hasattr(self._generator, "record_model_error"):
                    self._generator.record_model_error(candidate_model, exc)
                sanitized = sanitize_error_message(str(exc), self._generator.api_key)
                logger.warning(
                    "Multi-query generation failed on model '%s': %s",
                    candidate_model,
                    sanitized,
                )
                # Do not iterate through fallback models on auth/config errors or multi-hour quota stops
                if not is_transient_error(exc):
                    break
                hint = extract_retry_delay_seconds(exc)
                if hint is not None and hint > 60.0 and idx == len(models_to_try) - 1:
                    break

        if last_exc is not None:
            sanitized = sanitize_error_message(str(last_exc), self._generator.api_key)
            return fallback_result(
                error_msg=f"Multi-query generation unavailable ({sanitized}); using original question.",
                model_used=used_model,
            )
        if not raw_text:
            return fallback_result(
                error_msg="Multi-query generation paused during quota cooldown; using original question.",
                model_used=used_model,
            )

        parsed = parse_generated_queries(raw_text)
        alternatives = validate_generated_queries(
            parsed,
            original_question=question.strip(),
            max_alternatives=target_count,
            regulator=norm_regulator,
        )

        if not alternatives:
            return fallback_result(
                error_msg="Generated queries were empty or failed validation; using original question.",
                model_used=used_model,
            )

        return MultiQueryResult(
            original_question=question,
            alternative_queries=alternatives,
            queries=[question] + alternatives,
            regulator=norm_regulator,
            include_withdrawn=include_withdrawn,
            metadata=preserved_meta,
            used_fallback=False,
            model_name=used_model,
            latency_ms=elapsed_ms(),
            error=None,
        )
