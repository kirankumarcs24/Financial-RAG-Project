"""Core regulatory answer generation module powered by Google Gen AI (Gemini).

Implements strictly grounded answer generation, inline citation formatting,
multi-attribute citation validation, withdrawn document safeguards, and
abstention logic.
"""

import logging
import os
import re
import time
from typing import Any, Callable, List, Optional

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


def sanitize_error_message(msg: str, api_key: Optional[str] = None) -> str:
    """Sanitize error messages so API keys and secret tokens are never exposed."""
    if not msg:
        return ""
    sanitized = msg
    if api_key and len(api_key) > 5:
        sanitized = sanitized.replace(api_key, "[REDACTED_API_KEY]")
    # Redact Google GenAI / Gemini API keys (standard AIzaSy... pattern)
    sanitized = re.sub(r"AIza[0-9A-Za-z\-_]{35}", "[REDACTED_API_KEY]", sanitized)
    # Redact query parameter or header patterns like key=... or api_key=...
    sanitized = re.sub(
        r"(?i)(key|api_key|token|secret|password)=([a-zA-Z0-9_\-]+)",
        r"\1=[REDACTED]",
        sanitized,
    )
    return sanitized


class RegulatoryGenerator:
    """Generates strictly grounded regulatory answers with validated citations using Gemini."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        client: Optional[Any] = None,
        max_retries: Optional[int] = None,
        base_backoff_seconds: Optional[float] = None,
        sleep_fn: Optional[Callable[[float], None]] = None,
    ) -> None:
        """Initialize the RegulatoryGenerator.

        Args:
            api_key: Google Gemini API key. Defaults to GEMINI_API_KEY or GOOGLE_API_KEY.
            model_name: Gemini model name (default: gemini-3.8-flash).
            client: Optional injected GenAI client for testing.
            max_retries: Maximum retries after initial attempt (default from settings: 2).
            base_backoff_seconds: Base delay in seconds for exponential backoff (default from settings: 1.0).
            sleep_fn: Optional sleep callable for test injection.
        """
        self.api_key = (
            api_key
            or settings.gemini_api_key
            or os.getenv("GEMINI_API_KEY", os.getenv("GOOGLE_API_KEY", ""))
        )
        self.model_name = (
            model_name
            or settings.gemini_model_name
            or "gemini-3.8-flash"
        )
        self.max_retries = (
            max_retries
            if max_retries is not None
            else getattr(settings, "gemini_max_retries", 2)
        )
        self.base_backoff_seconds = (
            base_backoff_seconds
            if base_backoff_seconds is not None
            else getattr(settings, "gemini_retry_backoff_seconds", 1.0)
        )
        self._sleep_fn = sleep_fn if sleep_fn is not None else time.sleep

        if client is not None:
            self.client = client
            self.has_key = True
        elif self.api_key:
            self.client = genai.Client(api_key=self.api_key)
            self.has_key = True
        else:
            self.client = None
            self.has_key = False
            logger.warning(
                "RegulatoryGenerator initialized without GEMINI_API_KEY. "
                "Generation calls will return a missing key error."
            )

    def generate_answer(
        self,
        question: str,
        retrieved_chunks: List[RetrievedChunk],
    ) -> RegulatoryAnswer:
        """Generate a grounded regulatory answer with validated citations.
        
        Args:
            question: The user query to answer.
            retrieved_chunks: List of retrieved context chunks from the retrieval engine.
            
        Returns:
            RegulatoryAnswer object with parsed citations, validation status, and warnings.
        """
        retrieved_ids = [c.chunk_id for c in retrieved_chunks]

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
            )

        # 3. Call Gemini with controlled retries for transient provider/network errors
        prompt = build_generation_prompt(question, retrieved_chunks)
        config = types.GenerateContentConfig(
            system_instruction=REGULATORY_SYSTEM_INSTRUCTION,
            temperature=0.0,
        )

        raw_answer = ""
        last_exc: Optional[Exception] = None
        total_attempts = 1 + max(0, self.max_retries)

        for attempt in range(total_attempts):
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=config,
                )
                raw_answer = (response.text or "").strip()
                last_exc = None
                if attempt > 0:
                    logger.info(
                        "Gemini API generation succeeded on retry attempt %d/%d",
                        attempt,
                        self.max_retries,
                    )
                break
            except Exception as exc:
                last_exc = exc
                is_transient = is_transient_error(exc)
                sanitized_msg = sanitize_error_message(str(exc), self.api_key)

                if is_transient and attempt < self.max_retries:
                    delay = self.base_backoff_seconds * (2 ** attempt)
                    logger.warning(
                        "Gemini API transient error (attempt %d/%d): %s. Retrying in %.1fs...",
                        attempt + 1,
                        total_attempts,
                        sanitized_msg,
                        delay,
                    )
                    self._sleep_fn(delay)
                    continue
                else:
                    if is_transient:
                        logger.error(
                            "Gemini API transient error persisted after %d retries (%d attempts): %s",
                            self.max_retries,
                            total_attempts,
                            sanitized_msg,
                        )
                    else:
                        logger.error(
                            "Gemini API non-retryable error (attempt %d/%d): %s",
                            attempt + 1,
                            total_attempts,
                            sanitized_msg,
                        )
                    break

        if last_exc is not None:
            sanitized_err = sanitize_error_message(str(last_exc), self.api_key)
            is_transient = is_transient_error(last_exc)

            if is_transient and self.max_retries > 0:
                err_prefix = f"Gemini API temporarily unavailable after {self.max_retries} retries"
            else:
                err_prefix = "Gemini API call failed"

            warning_msg = (
                "Answer generation could not complete due to temporary AI model unavailability, "
                "but relevant regulatory evidence chunks were successfully retrieved."
                if is_transient
                else "Answer generation failed, but relevant regulatory evidence chunks were successfully retrieved."
            )

            return RegulatoryAnswer(
                question=question,
                answer="",
                abstained=False,
                is_fully_verified=False,
                retrieved_chunk_ids=retrieved_ids,
                model_name=self.model_name,
                warnings=[warning_msg],
                error=f"{err_prefix}: {sanitized_err}",
            )

        # 4. Check for model abstention
        standard_abstention = settings.insufficient_evidence_message.strip()
        if (
            standard_abstention.lower() in raw_answer.lower()
            or raw_answer == standard_abstention
            or not raw_answer
        ):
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
                model_name=self.model_name,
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
            model_name=self.model_name,
        )
