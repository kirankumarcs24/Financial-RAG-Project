"""Core regulatory answer generation module powered by Google Gen AI (Gemini).

Implements strictly grounded answer generation, inline citation formatting,
multi-attribute citation validation, withdrawn document safeguards,
single-flight retry deduplication, bounded jittered backoff, and abstention logic.
"""

import logging
import os
import random
import re
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from google import genai
from google.genai import types

from config import settings
from src.generation.models import CitationValidationResult, RegulatoryAnswer
from src.generation.prompts import (
    REGULATORY_SYSTEM_INSTRUCTION,
    build_generation_prompt,
)
from src.generation.validator import CitationValidator
from src.retrieval.hybrid_retriever import RetrievedChunk

logger = logging.getLogger(__name__)


def is_transient_error(exc: Exception) -> bool:
    """Determine whether an exception represents a temporary, retryable condition.

    Retryable conditions:
        - HTTP 503 / UNAVAILABLE (upstream model experiencing high demand)
        - HTTP 429 / RESOURCE_EXHAUSTED / Rate limits or quota delays
        - HTTP 502 (Bad Gateway), HTTP 504 (Gateway Timeout)
        - Network timeouts, connection resets, and transient transport errors

    Non-retryable conditions:
        - HTTP 400 (Bad Request / INVALID_ARGUMENT)
        - HTTP 401 (UNAUTHENTICATED / Invalid API Key)
        - HTTP 403 (PERMISSION_DENIED / Forbidden)
        - HTTP 404 (NOT_FOUND / Model or resource not found)
        - Configuration errors, client-side validation errors
    """
    # 1. Check numeric status codes if present on exception
    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if status_code in (400, 401, 403, 404):
        return False

    # 2. String markers that explicitly indicate non-retryable errors
    err_str = str(exc).lower()
    non_retryable_markers = (
        "api_key_invalid",
        "api key not valid",
        "invalid api key",
        "invalid_argument",
        "permission_denied",
        "permission denied",
        "unauthenticated",
        "not found",
        "model not found",
        "invalid model",
        "model is not supported",
        "unsupported model",
    )
    if any(marker in err_str for marker in non_retryable_markers):
        return False

    # 3. Explicit retryable status codes
    if status_code in (429, 500, 502, 503, 504):
        return True

    # 4. Built-in network and timeout exception classes
    if isinstance(exc, (TimeoutError, ConnectionError, ConnectionResetError, ConnectionRefusedError)):
        return True

    # Type-name checks for third-party HTTP transport errors (e.g. httpx)
    exc_type_name = type(exc).__name__
    if any(net_name in exc_type_name for net_name in ("Timeout", "ConnectError", "NetworkError")):
        return True

    # 5. String markers indicating transient provider demand or network issues
    transient_markers = (
        "503",
        "unavailable",
        "high demand",
        "temporarily unavailable",
        "429",
        "resource_exhausted",
        "resource exhausted",
        "rate limit",
        "too many requests",
        "quota exceeded",
        "504",
        "502",
        "gateway timeout",
        "bad gateway",
        "deadline exceeded",
        "timed out",
        "timeout",
        "connection reset",
        "connection refused",
        "try again later",
    )
    if any(marker in err_str for marker in transient_markers):
        return True

    return False


def extract_retry_delay_seconds(exc: Exception) -> Optional[float]:
    """Extract an API-suggested retry delay (in seconds) from an exception if available."""
    for attr in ("retry_after", "retry_delay"):
        val = getattr(exc, attr, None)
        if isinstance(val, (int, float)) and val > 0:
            return float(val)

    resp = getattr(exc, "response", None)
    headers = getattr(resp, "headers", None) if resp is not None else None
    if headers is not None:
        raw_header = headers.get("retry-after") or headers.get("Retry-After")
        if raw_header:
            try:
                parsed = float(str(raw_header).strip())
                if parsed > 0:
                    return parsed
            except ValueError:
                pass

    msg = str(exc)
    patterns = (
        r"(?i)retry(?:\s+again)?\s+(?:in|after)\s+(\d+(?:\.\d+)?)\s*(?:s|sec|secs|second|seconds)\b",
        r"(?i)retry[_-]?after[:=]\s*(\d+(?:\.\d+)?)",
        r"(?i)retryDelay['\"]?\s*[:=]\s*['\"]?(\d+(?:\.\d+)?)s?",
    )
    for pattern in patterns:
        match = re.search(pattern, msg)
        if match:
            try:
                parsed = float(match.group(1))
                if parsed > 0:
                    return parsed
            except ValueError:
                pass

    return None


def resolve_gemini_api_key(explicit_api_key: Optional[str] = None) -> str:
    """Resolve the Gemini API key safely from an explicit override or environment.

    Respects explicit empty-string overrides (including ``api_key=""`` or empty
    ``GEMINI_API_KEY=""`` / ``GOOGLE_API_KEY=""`` in ``os.environ``) and strips
    surrounding whitespace so blank values never pass as configured keys.
    """
    if explicit_api_key is not None:
        return explicit_api_key.strip()

    if "GEMINI_API_KEY" in os.environ or "GOOGLE_API_KEY" in os.environ:
        env_key = os.getenv("GEMINI_API_KEY", "").strip()
        if env_key:
            return env_key
        google_key = os.getenv("GOOGLE_API_KEY", "").strip()
        if google_key:
            return google_key
        return ""

    return (settings.gemini_api_key or "").strip()


def resolve_gemini_model_name(explicit_model_name: Optional[str] = None) -> str:
    """Resolve the Gemini model name from explicit override, environment, or config default."""
    if explicit_model_name is not None and explicit_model_name.strip():
        return explicit_model_name.strip()
    env_model = os.getenv("GEMINI_MODEL_NAME", "").strip()
    if env_model:
        return env_model
    return (settings.gemini_model_name or "gemini-3.5-flash").strip()


def sanitize_error_message(msg: str, api_key: Optional[str] = None) -> str:
    """Sanitize error messages so API keys and secret tokens are never exposed."""
    if not msg:
        return ""
    sanitized = msg
    if api_key and len(api_key) > 5:
        sanitized = sanitized.replace(api_key, "[REDACTED_API_KEY]")
    # Redact Google GenAI / Gemini API keys (AIza...) and generic sk-... tokens
    sanitized = re.sub(r"AIza[0-9A-Za-z\-_]{20,}", "[REDACTED_API_KEY]", sanitized)
    sanitized = re.sub(r"sk-[0-9A-Za-z\-_]{20,}", "[REDACTED_API_KEY]", sanitized)
    # Redact HTTP headers carrying keys or bearer tokens
    sanitized = re.sub(
        r"(?i)(x-goog-api-key)\s*[:=]\s*([^\s,;'\"]+)",
        r"\1=[REDACTED]",
        sanitized,
    )
    sanitized = re.sub(
        r"(?i)(authorization)\s*[:=]\s*Bearer\s+([^\s,;'\"]+)",
        r"\1=Bearer [REDACTED]",
        sanitized,
    )
    # Redact query parameter or header patterns like key=... or api_key=...
    sanitized = re.sub(
        r"(?i)(key|api_key|token|secret|password)=([a-zA-Z0-9_\-]+)",
        r"\1=[REDACTED]",
        sanitized,
    )
    return sanitized


class _InFlightCall:
    """Single-flight coordination state for concurrent identical generation requests."""

    def __init__(self) -> None:
        self.event = threading.Event()
        self.result: Optional[RegulatoryAnswer] = None
        self.exc: Optional[Exception] = None


class RegulatoryGenerator:
    """Generates strictly grounded regulatory answers with validated citations using Gemini."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        client: Optional[Any] = None,
        max_retries: Optional[int] = None,
        base_backoff_seconds: Optional[float] = None,
        jitter_ratio: Optional[float] = None,
        max_retry_delay_seconds: Optional[float] = None,
        timeout_seconds: Optional[float] = None,
        total_timeout_seconds: Optional[float] = None,
        fallback_models: Optional[List[str]] = None,
        sleep_fn: Optional[Callable[[float], None]] = None,
        jitter_fn: Optional[Callable[[float], float]] = None,
    ) -> None:
        """Initialize the RegulatoryGenerator.

        Args:
            api_key: Google Gemini API key. Defaults to GEMINI_API_KEY or GOOGLE_API_KEY.
            model_name: Gemini model name (default: gemini-3.5-flash).
            client: Optional injected GenAI client for testing.
            max_retries: Maximum retries after initial attempt (capped at 2; default from settings: 2).
            base_backoff_seconds: Base delay in seconds for exponential backoff (default from settings: 1.0).
            jitter_ratio: Maximum random jitter fraction added to backoff delay (default: 0.15).
            max_retry_delay_seconds: Maximum single sleep delay in seconds (default: 15.0).
            timeout_seconds: Per-request HTTP timeout in seconds (default from settings: 25.0).
            total_timeout_seconds: Overall budget in seconds across retries and fallbacks (default: 55.0).
            fallback_models: Fallback model names used only if primary exhausts transient retries.
            sleep_fn: Optional sleep callable for test injection.
            jitter_fn: Optional jitter callable `(base_delay) -> extra_seconds` for test injection.
        """
        self.api_key = resolve_gemini_api_key(api_key)
        self.model_name = resolve_gemini_model_name(model_name)
        raw_retries = (
            max_retries
            if max_retries is not None
            else getattr(settings, "gemini_max_retries", 2)
        )
        # Hard cap at 2 retries after initial attempt (max 3 total calls per model)
        self.max_retries = min(2, max(0, int(raw_retries)))
        self.base_backoff_seconds = max(
            0.0,
            float(
                base_backoff_seconds
                if base_backoff_seconds is not None
                else getattr(settings, "gemini_retry_backoff_seconds", 1.0)
            ),
        )
        self.jitter_ratio = max(
            0.0,
            float(
                jitter_ratio
                if jitter_ratio is not None
                else getattr(settings, "gemini_retry_jitter_ratio", 0.15)
            ),
        )
        self.max_retry_delay_seconds = max(
            0.1,
            float(
                max_retry_delay_seconds
                if max_retry_delay_seconds is not None
                else getattr(settings, "gemini_max_retry_delay_seconds", 15.0)
            ),
        )
        self.timeout_seconds = max(
            1.0,
            float(
                timeout_seconds
                if timeout_seconds is not None
                else getattr(settings, "gemini_timeout_seconds", 18.0)
            ),
        )
        self.total_timeout_seconds = max(
            self.timeout_seconds,
            float(
                total_timeout_seconds
                if total_timeout_seconds is not None
                else getattr(settings, "gemini_total_timeout_seconds", 45.0)
            ),
        )
        if fallback_models is not None:
            raw_fallbacks = fallback_models
        elif client is not None:
            # Keep injected mock tests deterministic on the single primary model unless explicitly passed
            raw_fallbacks = []
        else:
            raw_fallbacks = list(getattr(settings, "gemini_fallback_models", []))
        self.fallback_models = [m for m in raw_fallbacks if m and m != self.model_name]
        self._sleep_fn = sleep_fn if sleep_fn is not None else time.sleep
        self._jitter_fn = jitter_fn

        self._inflight_lock = threading.Lock()
        self._inflight_calls: Dict[Tuple[str, Tuple[str, ...], str], _InFlightCall] = {}

        if client is not None:
            self.client = client
            self.has_key = True
        elif self.api_key:
            timeout_ms = max(1000, int(self.timeout_seconds * 1000))
            self.client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
            self.has_key = True
        else:
            self.client = None
            self.has_key = False
            logger.warning(
                "RegulatoryGenerator initialized without GEMINI_API_KEY. "
                "Generation calls will return a missing key error."
            )

    def _compute_retry_delay(self, attempt: int, exc: Exception, remaining_budget: float) -> float:
        """Compute bounded exponential backoff with jitter, honoring API retry hints."""
        base_delay = self.base_backoff_seconds * (2 ** attempt)
        if self._jitter_fn is not None:
            jitter = max(0.0, float(self._jitter_fn(base_delay)))
        elif base_delay > 0 and self.jitter_ratio > 0:
            jitter = random.uniform(0.0, base_delay * self.jitter_ratio)
        else:
            jitter = 0.0

        delay = base_delay + jitter
        suggested = extract_retry_delay_seconds(exc)
        if suggested is not None:
            delay = max(delay, suggested)

        delay = min(delay, self.max_retry_delay_seconds)
        if remaining_budget > 0:
            delay = min(delay, max(0.0, remaining_budget - 0.1))
        else:
            delay = 0.0
        return delay

    def generate_answer(
        self,
        question: str,
        retrieved_chunks: List[RetrievedChunk],
    ) -> RegulatoryAnswer:
        """Generate a grounded regulatory answer with single-flight retry protection."""
        retrieved_ids = [c.chunk_id for c in retrieved_chunks]
        flight_key = (question.strip(), tuple(retrieved_ids), self.model_name)

        is_leader = False
        with self._inflight_lock:
            existing = self._inflight_calls.get(flight_key)
            if existing is None:
                entry = _InFlightCall()
                self._inflight_calls[flight_key] = entry
                is_leader = True
            else:
                entry = existing

        if not is_leader:
            logger.info(
                "Coalescing duplicate concurrent generation request for question='%s' (%d chunks)",
                question[:60],
                len(retrieved_ids),
            )
            completed = entry.event.wait(timeout=self.total_timeout_seconds + 5.0)
            if completed and entry.result is not None:
                return entry.result.model_copy(deep=True)
            if completed and entry.exc is not None:
                raise entry.exc
            # Safety fallback if leader timed out unexpectedly
            return RegulatoryAnswer(
                question=question,
                answer="",
                abstained=False,
                is_fully_verified=False,
                retrieved_chunk_ids=retrieved_ids,
                model_name=self.model_name,
                generation_time_ms=round(self.total_timeout_seconds * 1000.0, 2),
                retry_attempts=0,
                warnings=[
                    "Answer generation could not complete within the allowed time budget, "
                    "but relevant regulatory evidence chunks were successfully retrieved."
                ],
                error="Gemini API call timed out while waiting for an identical in-flight request.",
            )

        try:
            result = self._execute_generation(question, retrieved_chunks, retrieved_ids)
            entry.result = result
            return result
        except Exception as exc:
            entry.exc = exc
            raise
        finally:
            entry.event.set()
            with self._inflight_lock:
                self._inflight_calls.pop(flight_key, None)

    def _execute_generation(
        self,
        question: str,
        retrieved_chunks: List[RetrievedChunk],
        retrieved_ids: List[str],
    ) -> RegulatoryAnswer:
        """Execute grounded generation with bounded retries, fallbacks, and timing."""
        start_time = time.monotonic()

        def elapsed_ms() -> float:
            return round((time.monotonic() - start_time) * 1000.0, 2)

        # 1. Check API Key configuration
        if not self.has_key or self.client is None:
            return RegulatoryAnswer(
                question=question,
                answer="",
                abstained=False,
                abstention_reason=None,
                is_fully_verified=False,
                retrieved_chunk_ids=retrieved_ids,
                warnings=["GEMINI_API_KEY is not configured."],
                model_name=self.model_name,
                generation_time_ms=elapsed_ms(),
                retry_attempts=0,
                error=(
                    "Missing GEMINI_API_KEY environment variable. "
                    "Please set GEMINI_API_KEY in your environment or .env file to enable generation."
                ),
            )

        # 2. Check for empty retrieval chunks
        if not retrieved_chunks:
            return RegulatoryAnswer(
                question=question,
                answer=settings.insufficient_evidence_message,
                citations=[],
                abstained=True,
                abstention_reason="No regulatory context chunks were provided or retrieved.",
                is_fully_verified=False,
                citation_validation=CitationValidationResult(),
                retrieved_chunk_ids=[],
                warnings=["Retrieval returned 0 chunks."],
                model_name=self.model_name,
                generation_time_ms=elapsed_ms(),
                retry_attempts=0,
            )

        # 3. Call Gemini with controlled retries for transient provider/network errors
        prompt = build_generation_prompt(question, retrieved_chunks)

        def make_call_config() -> types.GenerateContentConfig:
            remaining = self.total_timeout_seconds - (time.monotonic() - start_time)
            # Google GenAI rejects any deadline shorter than 10s with 400 INVALID_ARGUMENT
            call_timeout_ms = max(10_000, int(min(self.timeout_seconds, max(10.0, remaining)) * 1000))
            return types.GenerateContentConfig(
                system_instruction=REGULATORY_SYSTEM_INSTRUCTION,
                temperature=0.0,
                http_options=types.HttpOptions(timeout=call_timeout_ms),
            )

        raw_answer = ""
        last_exc: Optional[Exception] = None
        used_model = self.model_name
        total_attempts = 1 + self.max_retries
        retries_used = 0

        for attempt in range(total_attempts):
            remaining_before_call = self.total_timeout_seconds - (time.monotonic() - start_time)
            if attempt > 0 and remaining_before_call < 10.0:
                logger.warning(
                    "Stopping retries before attempt %d/%d due to remaining budget < 10s (total=%.1fs)",
                    attempt + 1,
                    total_attempts,
                    self.total_timeout_seconds,
                )
                break

            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=make_call_config(),
                )
                raw_answer = (response.text or "").strip()
                last_exc = None
                if attempt > 0:
                    logger.info(
                        "Gemini API generation succeeded on retry attempt %d/%d (elapsed=%.1f ms)",
                        attempt,
                        self.max_retries,
                        elapsed_ms(),
                    )
                break
            except Exception as exc:
                last_exc = exc
                is_transient = is_transient_error(exc)
                sanitized_msg = sanitize_error_message(str(exc), self.api_key)
                remaining_budget = self.total_timeout_seconds - (time.monotonic() - start_time)

                if is_transient and attempt < self.max_retries and remaining_budget > 10.5:
                    suggested_hint = extract_retry_delay_seconds(exc)
                    if suggested_hint is not None and suggested_hint > 60.0:
                        logger.warning(
                            "API suggested retry delay %.1fs exceeds short-retry threshold; skipping further retries on '%s'.",
                            suggested_hint,
                            self.model_name,
                        )
                        break
                    delay = self._compute_retry_delay(attempt, exc, remaining_budget)
                    if remaining_budget - delay < 10.0:
                        logger.warning(
                            "Remaining timeout budget (%.2fs) insufficient for >=10s Gemini deadline; stopping retries.",
                            remaining_budget,
                        )
                        break
                    retries_used += 1
                    logger.warning(
                        "Gemini API transient error (attempt %d/%d, model=%s): %s. Retrying in %.2fs...",
                        attempt + 1,
                        total_attempts,
                        self.model_name,
                        sanitized_msg,
                        delay,
                    )
                    if delay > 0:
                        self._sleep_fn(delay)
                    continue
                else:
                    if is_transient:
                        logger.error(
                            "Gemini API transient error persisted after %d retries (%d attempts, elapsed=%.1f ms): %s",
                            retries_used,
                            attempt + 1,
                            elapsed_ms(),
                            sanitized_msg,
                        )
                    else:
                        logger.error(
                            "Gemini API non-retryable error (attempt %d/%d, elapsed=%.1f ms): %s",
                            attempt + 1,
                            total_attempts,
                            elapsed_ms(),
                            sanitized_msg,
                        )
                    break

        # If the primary model exhausted retries on a transient error (e.g. 503 high demand),
        # try configured fallback models once each while sufficient budget remains.
        attempt_errors: List[str] = []
        if last_exc is not None:
            attempt_errors.append(f"{self.model_name}: {sanitize_error_message(str(last_exc), self.api_key)}")

        if last_exc is not None and is_transient_error(last_exc) and self.fallback_models:
            for fb_model in self.fallback_models:
                remaining_for_fb = self.total_timeout_seconds - (time.monotonic() - start_time)
                if remaining_for_fb < 10.0:
                    logger.warning(
                        "Skipping fallback Gemini model '%s' (remaining budget %.2fs < 10.0s minimum API deadline).",
                        fb_model,
                        remaining_for_fb,
                    )
                    break
                try:
                    logger.warning(
                        "Trying fallback Gemini model '%s' after transient failure on '%s'.",
                        fb_model,
                        self.model_name,
                    )
                    used_model = fb_model
                    response = self.client.models.generate_content(
                        model=fb_model,
                        contents=prompt,
                        config=make_call_config(),
                    )
                    raw_answer = (response.text or "").strip()
                    last_exc = None
                    break
                except Exception as fb_exc:
                    last_exc = fb_exc
                    sanitized_fb = sanitize_error_message(str(fb_exc), self.api_key)
                    attempt_errors.append(f"{fb_model}: {sanitized_fb}")
                    logger.warning(
                        "Fallback Gemini model '%s' failed (elapsed=%.1f ms): %s",
                        fb_model,
                        elapsed_ms(),
                        sanitized_fb,
                    )
                    if not is_transient_error(fb_exc):
                        break

        if last_exc is not None:
            gen_ms = elapsed_ms()
            sanitized_err = (
                " | ".join(attempt_errors)
                if len(attempt_errors) > 1
                else sanitize_error_message(str(last_exc), self.api_key)
            )
            is_transient = is_transient_error(last_exc)

            if is_transient and self.max_retries > 0:
                err_prefix = f"Gemini API temporarily unavailable after {retries_used} retries"
            else:
                err_prefix = "Gemini API call failed"

            warning_msg = (
                "Answer generation could not complete due to temporary AI model unavailability, "
                "but relevant regulatory evidence chunks were successfully retrieved."
                if is_transient
                else "Answer generation failed, but relevant regulatory evidence chunks were successfully retrieved."
            )

            logger.error(
                "Generation failed in %.1f ms (model=%s, retries=%d, transient=%s)",
                gen_ms,
                used_model,
                retries_used,
                is_transient,
            )

            return RegulatoryAnswer(
                question=question,
                answer="",
                abstained=False,
                is_fully_verified=False,
                retrieved_chunk_ids=retrieved_ids,
                model_name=used_model,
                generation_time_ms=gen_ms,
                retry_attempts=retries_used,
                warnings=[warning_msg],
                error=f"{err_prefix}: {sanitized_err}",
            )

        # 4. Check for model abstention
        standard_abstention = settings.insufficient_evidence_message.strip()
        legacy_abstention = "i could not find sufficient information in the available regulatory documents"
        if (
            standard_abstention.lower() in raw_answer.lower()
            or legacy_abstention in raw_answer.lower()
            or raw_answer == standard_abstention
            or not raw_answer
        ):
            gen_ms = elapsed_ms()
            logger.info(
                "Generation abstained in %.1f ms (model=%s, retries=%d)",
                gen_ms,
                used_model,
                retries_used,
            )
            return RegulatoryAnswer(
                question=question,
                answer=standard_abstention,
                citations=[],
                abstained=True,
                abstention_reason="The retrieved regulatory context does not contain sufficient factual evidence.",
                is_fully_verified=False,
                citation_validation=CitationValidationResult(),
                retrieved_chunk_ids=retrieved_ids,
                warnings=[],
                model_name=used_model,
                generation_time_ms=gen_ms,
                retry_attempts=retries_used,
            )

        # 5. Extract citations and run multi-attribute validation
        citations = CitationValidator.extract_citations(raw_answer)
        validation_result = CitationValidator.validate(
            citations=citations,
            retrieved_chunks=retrieved_chunks,
            answer_text=raw_answer,
        )

        # 6. Aggregate warnings and determine overall verification status
        warnings: List[str] = list(validation_result.withdrawn_warnings)

        if not citations:
            warnings.append("Answer contains no citation tags despite factual assertions.")
            is_fully_verified = False
        else:
            is_fully_verified = validation_result.is_fully_verified

        if validation_result.invalid_citations > 0:
            warnings.append(
                f"Answer contains {validation_result.invalid_citations} invalid citation(s)."
            )
        if validation_result.hallucinated_chunk_ids:
            warnings.append(
                f"Answer contains hallucinated chunk IDs: {validation_result.hallucinated_chunk_ids}"
            )

        gen_ms = elapsed_ms()
        logger.info(
            "Generation completed in %.1f ms (model=%s, retries=%d, citations=%d, verified=%s)",
            gen_ms,
            used_model,
            retries_used,
            len(citations),
            is_fully_verified,
        )

        return RegulatoryAnswer(
            question=question,
            answer=raw_answer,
            citations=citations,
            abstained=False,
            abstention_reason=None,
            is_fully_verified=is_fully_verified,
            citation_validation=validation_result,
            retrieved_chunk_ids=retrieved_ids,
            warnings=warnings,
            model_name=used_model,
            generation_time_ms=gen_ms,
            retry_attempts=retries_used,
        )
