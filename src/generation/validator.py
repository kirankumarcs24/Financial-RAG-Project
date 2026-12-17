"""Citation validation module for financial regulatory answer verification.

Performs multi-attribute validation of citations against retrieved regulatory chunks,
verifies document lifecycle status, flags hallucinations, and enforces strict
withdrawn-document safeguards.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from src.generation.models import Citation, CitationValidationResult
from src.retrieval.hybrid_retriever import RetrievedChunk

logger = logging.getLogger(__name__)

# Pattern for inline citation tags: e.g. [Citation: chunk_id | key=val]
CITATION_TAG_PATTERN = re.compile(r"\[Citation:\s*([^\]]+)\]", re.IGNORECASE)

# Withdrawn disclaimer terms that must accompany references to withdrawn regulations
WITHDRAWN_DISCLAIMER_TERMS = [
    "withdrawn",
    "superseded",
    "repealed",
    "not current law",
    "no longer in force",
    "not in force",
    "obsolete",
    "historical document",
    "former direction",
    "prior direction",
]


class CitationValidator:
    """Validates citations in generated regulatory answers against actual retrieved chunks."""

    @staticmethod
    def parse_citation_tag(raw_content: str, full_tag: str) -> Citation:
        """Parse raw inner citation string into a Citation object.
        
        Supports formats:
        - [Citation: <chunk_id>]
        - [Citation: <chunk_id> | doc_id=<doc_id> | pages=<start>-<end> | ...]
        - [Citation: chunk_id=<chunk_id>, doc_id=<doc_id>, ...]
        """
        raw_content = raw_content.strip()
        
        # Check if delimiter is pipe or comma
        delimiter = "|" if "|" in raw_content else ("," if "," in raw_content else None)
        parts = [p.strip() for p in raw_content.split(delimiter)] if delimiter else [raw_content]
        
        chunk_id = ""
        claimed_attrs: Dict[str, Any] = {}
        
        first_part = parts[0]
        if "=" in first_part or ":" in first_part:
            # key-value format in first part
            split_char = "=" if "=" in first_part else ":"
            k, v = first_part.split(split_char, 1)
            if k.strip().lower() in ("chunk_id", "id", "chunk"):
                chunk_id = v.strip()
            else:
                chunk_id = first_part.strip()
        else:
            chunk_id = first_part.strip()
            parts = parts[1:]

        for part in parts:
            if not part:
                continue
            split_char = "=" if "=" in part else (":" if ":" in part else None)
            if split_char:
                k, v = part.split(split_char, 1)
                k = k.strip().lower()
                v = v.strip()
                claimed_attrs[k] = v

        doc_id = claimed_attrs.get("doc_id", "")
        regulator = claimed_attrs.get("regulator", "")
        title = claimed_attrs.get("title", "")
        section_path = claimed_attrs.get("section", claimed_attrs.get("section_path", ""))
        clause = claimed_attrs.get("clause")
        status = claimed_attrs.get("status", "")
        
        page_start = 1
        page_end = 1
        if "pages" in claimed_attrs:
            page_val = claimed_attrs["pages"]
            if "-" in page_val:
                p_parts = page_val.split("-")
                try:
                    page_start = int(p_parts[0].strip())
                    page_end = int(p_parts[1].strip())
                except ValueError:
                    pass
            else:
                try:
                    page_start = page_end = int(page_val.strip())
                except ValueError:
                    pass
        else:
            if "page_start" in claimed_attrs:
                try:
                    page_start = int(claimed_attrs["page_start"])
                except ValueError:
                    pass
            if "page_end" in claimed_attrs:
                try:
                    page_end = int(claimed_attrs["page_end"])
                except ValueError:
                    pass

        return Citation(
            chunk_id=chunk_id,
            doc_id=doc_id,
            regulator=regulator,
            title=title,
            section_path=section_path,
            clause=clause,
            page_start=page_start,
            page_end=page_end,
            status=status,
            inline_tag=full_tag,
            is_valid=False,
            validation_errors=[],
        )

    @classmethod
    def extract_citations(cls, answer_text: str) -> List[Citation]:
        """Extract all inline [Citation: ...] tags from answer text."""
        citations: List[Citation] = []
        for match in CITATION_TAG_PATTERN.finditer(answer_text):
            full_tag = match.group(0)
            inner_content = match.group(1)
            citation = cls.parse_citation_tag(inner_content, full_tag)
            if citation.chunk_id:
                citations.append(citation)
        return citations

    @classmethod
    def check_withdrawn_safeguard(
        cls,
        chunk: RetrievedChunk,
        answer_text: str,
    ) -> Tuple[bool, Optional[str]]:
        """Verify that any reference to a withdrawn regulation satisfies strict safeguards.
        
        Requirements:
        1. Strip citation tags from answer text to evaluate the model's actual prose.
        2. Identify the specific withdrawn document (not just generic words).
        3. Verify that the answer explicitly links this specific document to its withdrawn /
           superseded status and does not imply it represents current law.
        """
        if chunk.status.lower() not in {"withdrawn", "superseded"}:
            return True, None

        # Strip citation tags so we inspect the actual prose written by the LLM
        prose_text = CITATION_TAG_PATTERN.sub("", answer_text).lower()

        # Build document-specific identifiers
        doc_identifiers = [chunk.doc_id.lower()]
        if chunk.reference_number:
            doc_identifiers.append(chunk.reference_number.lower())
        if chunk.title:
            doc_identifiers.append(chunk.title.lower())
            cleaned_title = re.sub(r"\(withdrawn\)", "", chunk.title, flags=re.IGNORECASE).strip().lower()
            if cleaned_title:
                doc_identifiers.append(cleaned_title)

        # Check if the prose explicitly references the specific withdrawn document
        doc_mentioned = any(ident in prose_text for ident in doc_identifiers)

        if not doc_mentioned:
            err = (
                f"Withdrawn document safeguard violation: Chunk '{chunk.chunk_id}' belongs to "
                f"withdrawn document '{chunk.title}' ({chunk.doc_id}, Ref: {chunk.reference_number}), "
                f"but the generated answer fails to specifically identify this document in its prose."
            )
            return False, err

        # Check if the prose explicitly qualifies this document as withdrawn/superseded/not current law
        disclaimer_present = any(term in prose_text for term in WITHDRAWN_DISCLAIMER_TERMS)
        if not disclaimer_present:
            err = (
                f"Withdrawn document safeguard violation: Chunk '{chunk.chunk_id}' belongs to "
                f"withdrawn document '{chunk.title}' ({chunk.doc_id}), but the answer prose does "
                f"not explicitly state that this regulation is withdrawn, superseded, or not current law."
            )
            return False, err

        return True, None

    @classmethod
    def validate(
        cls,
        citations: List[Citation],
        retrieved_chunks: List[RetrievedChunk],
        answer_text: str = "",
    ) -> CitationValidationResult:
        """Perform multi-attribute validation on all citations against retrieved chunks."""
        chunk_map: Dict[str, RetrievedChunk] = {c.chunk_id: c for c in retrieved_chunks}
        
        total_citations = len(citations)
        valid_citations = 0
        invalid_citations = 0
        hallucinated_chunk_ids: List[str] = []
        metadata_mismatches: List[Dict[str, Any]] = []
        withdrawn_warnings: List[str] = []

        for citation in citations:
            errors: List[str] = []
            c_id = citation.chunk_id

            # 1. Existence check
            if c_id not in chunk_map:
                err = f"Hallucinated chunk ID: '{c_id}' does not exist in retrieved context."
                errors.append(err)
                hallucinated_chunk_ids.append(c_id)
                metadata_mismatches.append({"chunk_id": c_id, "error": "hallucinated_chunk_id"})
                citation.is_valid = False
                citation.validation_errors = errors
                invalid_citations += 1
                continue

            actual_chunk = chunk_map[c_id]

            # 2. Multi-attribute checks
            # Check doc_id if claimed
            if citation.doc_id and citation.doc_id.strip() != actual_chunk.doc_id.strip():
                err = (
                    f"doc_id mismatch for chunk '{c_id}': claimed '{citation.doc_id}', "
                    f"actual '{actual_chunk.doc_id}'"
                )
                errors.append(err)
                metadata_mismatches.append({
                    "chunk_id": c_id,
                    "field": "doc_id",
                    "claimed": citation.doc_id,
                    "actual": actual_chunk.doc_id,
                })

            # Check regulator if claimed
            if citation.regulator and citation.regulator.strip().upper() != actual_chunk.regulator.strip().upper():
                err = (
                    f"regulator mismatch for chunk '{c_id}': claimed '{citation.regulator}', "
                    f"actual '{actual_chunk.regulator}'"
                )
                errors.append(err)
                metadata_mismatches.append({
                    "chunk_id": c_id,
                    "field": "regulator",
                    "claimed": citation.regulator,
                    "actual": actual_chunk.regulator,
                })

            # Check status if claimed
            if citation.status and citation.status.strip().lower() != actual_chunk.status.strip().lower():
                err = (
                    f"status mismatch for chunk '{c_id}': claimed '{citation.status}', "
                    f"actual '{actual_chunk.status}'"
                )
                errors.append(err)
                metadata_mismatches.append({
                    "chunk_id": c_id,
                    "field": "status",
                    "claimed": citation.status,
                    "actual": actual_chunk.status,
                })

            # Check page bounds if explicitly claimed
            if citation.page_start > 1 or citation.page_end > 1:
                # Claimed page range must fall within actual chunk bounds [page_start, page_end]
                if citation.page_start < actual_chunk.page_start or citation.page_end > actual_chunk.page_end:
                    err = (
                        f"page range mismatch for chunk '{c_id}': claimed [{citation.page_start}, {citation.page_end}], "
                        f"actual chunk bounds [{actual_chunk.page_start}, {actual_chunk.page_end}]"
                    )
                    errors.append(err)
                    metadata_mismatches.append({
                        "chunk_id": c_id,
                        "field": "pages",
                        "claimed": [citation.page_start, citation.page_end],
                        "actual": [actual_chunk.page_start, actual_chunk.page_end],
                    })

            # Check section path if claimed
            if citation.section_path:
                claimed_sec = citation.section_path.strip().lower()
                actual_sec = actual_chunk.section_path.strip().lower()
                # Section path must match or be a valid sub-path
                if claimed_sec not in actual_sec and actual_sec not in claimed_sec:
                    err = (
                        f"section_path mismatch for chunk '{c_id}': claimed '{citation.section_path}', "
                        f"actual '{actual_chunk.section_path}'"
                    )
                    errors.append(err)
                    metadata_mismatches.append({
                        "chunk_id": c_id,
                        "field": "section_path",
                        "claimed": citation.section_path,
                        "actual": actual_chunk.section_path,
                    })

            # 3. Withdrawn / superseded document safeguard check
            if actual_chunk.status.lower() in {"withdrawn", "superseded"}:
                label = actual_chunk.status.upper()
                warning_msg = (
                    f"Cited chunk '{c_id}' belongs to {label} document: '{actual_chunk.title}' "
                    f"({actual_chunk.doc_id}, Ref: {actual_chunk.reference_number}). "
                    f"It does not represent current law."
                )
                withdrawn_warnings.append(warning_msg)

                is_safe, safeguard_err = cls.check_withdrawn_safeguard(actual_chunk, answer_text)
                if not is_safe and safeguard_err:
                    errors.append(safeguard_err)
                    metadata_mismatches.append({
                        "chunk_id": c_id,
                        "field": "withdrawn_safeguard",
                        "error": safeguard_err,
                    })

            # Populate canonical metadata on citation from actual chunk
            if not citation.doc_id:
                citation.doc_id = actual_chunk.doc_id
            if not citation.regulator:
                citation.regulator = actual_chunk.regulator
            if not citation.title:
                citation.title = actual_chunk.title
            if not citation.reference_number:
                citation.reference_number = actual_chunk.reference_number
            if not citation.section_path:
                citation.section_path = actual_chunk.section_path
            if citation.clause is None:
                citation.clause = actual_chunk.clause
            citation.status = actual_chunk.status
            if citation.page_start == 1 and citation.page_end == 1 and actual_chunk.page_start > 1:
                citation.page_start = actual_chunk.page_start
                citation.page_end = actual_chunk.page_end

            # 4. Final verification state for this citation
            if errors:
                citation.is_valid = False
                citation.validation_errors = errors
                invalid_citations += 1
            else:
                citation.is_valid = True
                citation.validation_errors = []
                valid_citations += 1

        all_valid = (total_citations > 0 and invalid_citations == 0 and len(hallucinated_chunk_ids) == 0)
        is_fully_verified = all_valid

        return CitationValidationResult(
            total_citations=total_citations,
            valid_citations=valid_citations,
            invalid_citations=invalid_citations,
            all_valid=all_valid,
            is_fully_verified=is_fully_verified,
            hallucinated_chunk_ids=hallucinated_chunk_ids,
            metadata_mismatches=metadata_mismatches,
            withdrawn_warnings=withdrawn_warnings,
        )
