"""Core regulatory answer generation module powered by Google Gen AI (Gemini).

Implements strictly grounded answer generation, inline citation formatting,
multi-attribute citation validation, withdrawn document safeguards, and
abstention logic.
"""

import logging
import os
from typing import Any, List, Optional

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


class RegulatoryGenerator:
    """Generates strictly grounded regulatory answers with validated citations using Gemini."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        client: Optional[Any] = None,
    ) -> None:
        """Initialize the RegulatoryGenerator.
        
        Args:
            api_key: Google Gemini API key. Defaults to GEMINI_API_KEY or GOOGLE_API_KEY.
            model_name: Gemini model name (default: gemini-2.5-flash).
            client: Optional injected GenAI client for testing.
        """
        self.api_key = (
            api_key
            or settings.gemini_api_key
            or os.getenv("GEMINI_API_KEY", os.getenv("GOOGLE_API_KEY", ""))
        )
        self.model_name = (
            model_name
            or settings.gemini_model_name
            or "gemini-2.5-flash"
        )
        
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

        # 3. Call Gemini
        prompt = build_generation_prompt(question, retrieved_chunks)
        try:
            config = types.GenerateContentConfig(
                system_instruction=REGULATORY_SYSTEM_INSTRUCTION,
                temperature=0.0,
            )
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=config,
            )
            raw_answer = (response.text or "").strip()
        except Exception as exc:
            logger.error("Failed to generate answer via Gemini API: %s", exc)
            return RegulatoryAnswer(
                question=question,
                answer="",
                abstained=False,
                is_fully_verified=False,
                retrieved_chunk_ids=retrieved_ids,
                model_name=self.model_name,
                error=f"Gemini API call failed: {str(exc)}",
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
