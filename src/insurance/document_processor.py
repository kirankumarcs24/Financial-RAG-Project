"""Lightweight, isolated PDF processor for uploaded insurance policy documents.

Reuses ReguLens's existing page classification and OCR fallback helpers strictly
in memory without persisting uploaded personal policies to regulatory or company
directories and without loading heavyweight dense embedding models.
"""

from datetime import datetime, timezone
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
import uuid

import pymupdf

from src.ingestion.ocr import run_ocr_on_page
from src.ingestion.page_classifier import detect_page_type
from src.insurance.models import (
    NOT_FOUND_IN_POLICY,
    PolicyChunk,
    UploadedPolicySummary,
)

logger = logging.getLogger(__name__)


class PolicyValidationError(ValueError):
    """Raised when an uploaded insurance policy file fails validation or PDF parsing."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


_HEADING_KEYWORDS = (
    "policy schedule",
    "policy wordings",
    "benefit illustration",
    "definitions",
    "benefits",
    "coverage",
    "what is covered",
    "exclusions",
    "what is not covered",
    "waiting period",
    "pre-existing disease",
    "co-payment",
    "copayment",
    "deductible",
    "sub-limit",
    "room rent",
    "claim procedure",
    "claims",
    "renewal",
    "cancellation",
    "free look",
    "grace period",
    "grievance",
    "ombudsman",
    "general conditions",
    "standard terms",
)

_KEY_FACT_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    (
        "insurer",
        re.compile(
            r"(?:insurer|underwritten\s+by|company\s+name)\s*[:\-]\s*([^\n]{3,110})"
            r"|([A-Z][A-Za-z&.,\s]{2,80}(?:Insurance|Assurance)\s+(?:Company\s+)?(?:Limited|Ltd\.?))",
            re.IGNORECASE,
        ),
    ),
    (
        "policy_type",
        re.compile(
            r"(?:plan\s+type|policy\s+type|product\s+type|category)\s*[:\-]\s*([^\n]{3,90})"
            r"|((?:health|mediclaim|term\s+life|term\s+insurance|life\s+insurance|endowment|ulip|motor|comprehensive\s+motor)\s+(?:policy|plan|insurance))",
            re.IGNORECASE,
        ),
    ),
    (
        "sum_insured",
        re.compile(
            r"(?:sum\s+insured|sum\s+assured|coverage\s+amount|cover\s+amount|idv)\s*[:\-]?\s*((?:INR|Rs\.?|₹)\s*[\d,]+(?:\.\d+)?(?:\s*(?:lakh|lakhs|crore|crores))?)",
            re.IGNORECASE,
        ),
    ),
    (
        "premium",
        re.compile(
            r"(?:total\s+premium|annual\s+premium|gross\s+premium|modal\s+premium|premium\s+payable|premium)\s*[:\-]?\s*((?:INR|Rs\.?|₹)\s*[\d,]+(?:\.\d+)?(?:\s*(?:per\s+annum|p\.a\.|yearly|monthly|annually))?)",
            re.IGNORECASE,
        ),
    ),
    (
        "policy_term",
        re.compile(
            r"(?:policy\s+term|policy\s+period|coverage\s+term|tenure)\s*[:\-]?\s*([^\n.;]{2,80})",
            re.IGNORECASE,
        ),
    ),
    (
        "waiting_period",
        re.compile(
            r"((?:initial|specific(?:\s+illness)?|pre-existing\s+disease|ped)?\s*waiting\s+period(?:\s+of)?\s*[:\-]?\s*(?:is\s+)?\d+\s*(?:days?|months?|years?)[^\n.;]{0,70})",
            re.IGNORECASE,
        ),
    ),
    (
        "co_payment",
        re.compile(
            r"(?:co-?payment|copay)\s*(?:of|is|applicable|:|\-)?\s*([^\n.;]{2,90})",
            re.IGNORECASE,
        ),
    ),
    (
        "deductible",
        re.compile(
            r"(?:deductible|compulsory\s+deductible|voluntary\s+deductible)\s*(?:of|is|:|\-)?\s*([^\n.;]{2,90})",
            re.IGNORECASE,
        ),
    ),
    (
        "room_rent_limit",
        re.compile(
            r"(?:room\s+rent(?:\s+(?:limit|cap|eligibility))?)\s*(?:is|up\s+to|:|\-)?\s*([^\n.;]{3,90})",
            re.IGNORECASE,
        ),
    ),
    (
        "free_look_period",
        re.compile(
            r"(?:free[-\s]?look\s+period(?:\s+of)?)\s*[:\-]?\s*([^\n.;]{3,80})",
            re.IGNORECASE,
        ),
    ),
    (
        "grace_period",
        re.compile(
            r"(?:grace\s+period(?:\s+of)?)\s*[:\-]?\s*([^\n.;]{3,80})",
            re.IGNORECASE,
        ),
    ),
]


def _normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def sanitize_filename(filename: str) -> str:
    """Return a safe single-segment filename ending in .pdf."""
    base = Path(filename or "policy.pdf").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._") or "policy.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned


def validate_policy_pdf_bytes(
    raw_bytes: bytes,
    filename: str,
    max_bytes: int,
) -> str:
    """Validate uploaded PDF bytes, file extension, and size limit strictly."""
    safe_name = sanitize_filename(filename)
    if not (filename or "").strip().lower().endswith(".pdf"):
        raise PolicyValidationError(
            "Only PDF (.pdf) insurance policy documents are supported.",
            status_code=422,
        )
    if not raw_bytes:
        raise PolicyValidationError("Uploaded PDF file is empty.", status_code=422)
    if len(raw_bytes) > max_bytes:
        limit_mb = max(1, round(max_bytes / (1024 * 1024)))
        raise PolicyValidationError(
            f"Uploaded PDF exceeds the {limit_mb} MB file size limit.",
            status_code=413,
        )
    if not raw_bytes.lstrip().startswith(b"%PDF-"):
        raise PolicyValidationError(
            "The uploaded file does not appear to be a valid PDF document.",
            status_code=422,
        )
    return safe_name


def _detect_heading(lines: List[str], current_section: str) -> str:
    for line in lines[:12]:
        stripped = line.strip(" :-\t")
        if len(stripped) < 4 or len(stripped) > 95:
            continue
        low = stripped.lower()
        if any(kw in low for kw in _HEADING_KEYWORDS):
            return stripped
        if re.match(r"^(?:section|part|clause|schedule|annexure)\s+[A-Z0-9IVX]+", stripped, re.IGNORECASE):
            return stripped
        if stripped.isupper() and len(stripped.split()) <= 10 and any(c.isalpha() for c in stripped):
            return stripped.title()
    return current_section


def _extract_tables_markdown(page: Any) -> List[str]:
    """Extract readable pipe-separated tables from a PyMuPDF page, preserving headers."""
    rendered: List[str] = []
    if not hasattr(page, "find_tables"):
        return rendered
    try:
        finder = page.find_tables()
        tables = getattr(finder, "tables", None) or []
    except Exception:
        return rendered

    for tbl in tables[:6]:
        try:
            rows = tbl.extract() or []
        except Exception:
            continue
        clean_rows: List[List[str]] = []
        for row in rows:
            cells = [re.sub(r"\s+", " ", (c or "").strip()) for c in row]
            if any(cells):
                clean_rows.append(cells)
        if len(clean_rows) < 2:
            continue
        headers = clean_rows[0]
        lines = [
            "Table Header: " + " | ".join(h or "-" for h in headers),
        ]
        for body_row in clean_rows[1:25]:
            pairs = [
                f"{headers[idx] or f'Col {idx + 1}'}: {val}"
                for idx, val in enumerate(body_row)
                if idx < len(headers) and val
            ]
            if pairs:
                lines.append("Row: " + " ; ".join(pairs))
        if len(lines) > 1:
            rendered.append("\n".join(lines))
    return rendered


def _extract_kv_evidence_from_text(text: str, page_num: int) -> Tuple[List[str], Dict[str, str]]:
    """Extract deterministic key-value facts from one page's verified text."""
    kv_list: List[str] = []
    facts: Dict[str, str] = {}
    for field_name, pattern in _KEY_FACT_PATTERNS:
        m = pattern.search(text)
        if not m:
            continue
        raw_val = next((g for g in m.groups() if g and g.strip()), "")
        val = re.sub(r"\s+", " ", raw_val).strip(" .:-,")
        if len(val) < 2:
            continue
        label = field_name.replace("_", " ").title()
        kv_list.append(f"{label}: {val} (p. {page_num})")
        if field_name not in facts:
            facts[field_name] = val
    return kv_list, facts


def _split_into_child_texts(text: str, max_words: int = 190, overlap_words: int = 35) -> List[str]:
    """Split page text cleanly into overlapping child windows at sentence/word boundaries."""
    words = text.split()
    if len(words) <= max_words:
        return [text] if text.strip() else []

    chunks: List[str] = []
    step = max(40, max_words - overlap_words)
    start = 0
    while start < len(words):
        end = min(len(words), start + max_words)
        snippet = " ".join(words[start:end]).strip()
        if snippet:
            chunks.append(snippet)
        if end >= len(words):
            break
        start += step
    return chunks


def _infer_policy_type(all_text: str, hint: Optional[str]) -> str:
    if hint and hint.strip() and hint.strip().lower() != "auto":
        return hint.strip()
    low = all_text.lower()
    if any(k in low for k in ("cashless hospital", "hospitalisation", "hospitalization", "room rent", "ayush", "pre-existing disease", "mediclaim")):
        return "Health Insurance"
    if any(k in low for k in ("sum assured on death", "term plan", "term assurance", "pure risk", "death benefit", "level term")):
        return "Term Life Insurance"
    if any(k in low for k in ("unit linked", "ulip", "fund value", "surrender value", "bonus", "endowment", "maturity benefit", "paid-up")):
        return "Life / Savings Insurance"
    if any(k in low for k in ("insured declared value", "idv", "no claim bonus", "own damage", "third party liability", "engine number", "chassis")):
        return "Motor Insurance"
    return "Insurance Policy"


def extract_policy_document(
    raw_bytes: bytes,
    filename: str,
    *,
    policy_id: Optional[str] = None,
    policy_name_hint: Optional[str] = None,
    insurer_hint: Optional[str] = None,
    policy_type_hint: Optional[str] = None,
    max_bytes: int = 25 * 1024 * 1024,
) -> Tuple[UploadedPolicySummary, List[PolicyChunk], Dict[int, str], Dict[str, str]]:
    """Parse an uploaded insurance PDF strictly in memory with page-level provenance."""
    safe_name = validate_policy_pdf_bytes(raw_bytes, filename, max_bytes=max_bytes)
    pid = policy_id or uuid.uuid4().hex[:12]

    try:
        doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
    except Exception as exc:
        raise PolicyValidationError(
            f"Unable to open PDF document: {type(exc).__name__}",
            status_code=422,
        )

    try:
        if getattr(doc, "needs_pass", False) or getattr(doc, "is_encrypted", False):
            raise PolicyValidationError(
                "Password-protected or encrypted PDFs cannot be analysed. Please upload an unlocked copy.",
                status_code=422,
            )

        page_count = len(doc)
        if page_count == 0:
            raise PolicyValidationError("The uploaded PDF contains zero pages.", status_code=422)

        digital_pages = 0
        ocr_pages = 0
        needs_ocr_pages = 0
        page_texts: Dict[int, str] = {}
        chunks: List[PolicyChunk] = []
        aggregated_facts: Dict[str, str] = {}
        current_section = "Policy Document"
        combined_text_parts: List[str] = []

        for page_idx in range(page_count):
            page_num = page_idx + 1
            page = doc[page_idx]
            ptype = detect_page_type(page)

            if ptype == "text":
                raw_text = page.get_text("text") or ""
                digital_pages += 1
            else:
                ocr_text, ocr_status = run_ocr_on_page(page)
                raw_text = ocr_text or (page.get_text("text") or "")
                if ocr_status == "scanned" and raw_text.strip():
                    ocr_pages += 1
                else:
                    needs_ocr_pages += 1

            table_blocks = _extract_tables_markdown(page)
            normalized_page_text = _normalize_whitespace(raw_text)
            if table_blocks:
                table_joined = "\n\n".join(table_blocks)
                if table_joined not in normalized_page_text:
                    normalized_page_text = (
                        f"{normalized_page_text}\n\n{table_joined}".strip()
                        if normalized_page_text
                        else table_joined
                    )

            page_texts[page_num] = normalized_page_text
            if not normalized_page_text:
                continue

            combined_text_parts.append(normalized_page_text)
            lines = [ln.strip() for ln in normalized_page_text.splitlines() if ln.strip()]
            current_section = _detect_heading(lines, current_section)
            kv_evidence, page_facts = _extract_kv_evidence_from_text(normalized_page_text, page_num)
            for k, v in page_facts.items():
                aggregated_facts.setdefault(k, v)

            parent_id = f"ins_{pid}_p{page_num}_parent"
            parent_header = f"Policy: {safe_name} | Section: {current_section} | Page {page_num}"
            parent_chunk = PolicyChunk(
                chunk_id=parent_id,
                parent_chunk_id=None,
                is_parent=True,
                policy_id=pid,
                filename=safe_name,
                section_path=current_section,
                clause=f"Page {page_num}",
                page_start=page_num,
                page_end=page_num,
                text=normalized_page_text,
                full_content=f"{parent_header}\n\n{normalized_page_text}",
                kv_evidence=kv_evidence,
            )
            chunks.append(parent_chunk)

            child_texts = _split_into_child_texts(normalized_page_text)
            for c_idx, child_body in enumerate(child_texts, start=1):
                child_id = f"ins_{pid}_p{page_num}_c{c_idx}"
                child_chunk = PolicyChunk(
                    chunk_id=child_id,
                    parent_chunk_id=parent_id,
                    is_parent=False,
                    policy_id=pid,
                    filename=safe_name,
                    section_path=current_section,
                    clause=f"Page {page_num}",
                    page_start=page_num,
                    page_end=page_num,
                    text=child_body,
                    full_content=f"{parent_header}\n\n{child_body}",
                    kv_evidence=kv_evidence if c_idx == 1 else [],
                )
                chunks.append(child_chunk)
    finally:
        doc.close()

    extraction_warnings: List[str] = []
    child_count = sum(1 for c in chunks if not c.is_parent)
    if needs_ocr_pages > 0:
        extraction_warnings.append(
            f"{needs_ocr_pages} of {page_count} page(s) appear scanned without readable text; "
            "information on those pages may be unavailable."
        )
    if child_count == 0:
        extraction_warnings.append(
            "No readable text could be extracted from this PDF. If it is a scanned copy, "
            "upload a text-based PDF or enable an OCR engine."
        )

    all_text = "\n".join(combined_text_parts[:20])
    inferred_type = _infer_policy_type(all_text, policy_type_hint)
    aggregated_facts.setdefault("policy_type", inferred_type)

    insurer = (insurer_hint or "").strip() or aggregated_facts.get("insurer") or NOT_FOUND_IN_POLICY
    if insurer != NOT_FOUND_IN_POLICY:
        aggregated_facts["insurer"] = insurer

    policy_name = (
        (policy_name_hint or "").strip()
        or Path(safe_name).stem.replace("_", " ").replace("-", " ").strip()
        or "Uploaded Insurance Policy"
    )

    summary = UploadedPolicySummary(
        policy_id=pid,
        filename=safe_name,
        policy_name=policy_name,
        insurer_name=insurer,
        policy_type=inferred_type,
        page_count=page_count,
        digital_pages=digital_pages,
        ocr_pages=ocr_pages,
        needs_ocr_pages=needs_ocr_pages,
        chunk_count=child_count,
        uploaded_at=datetime.now(timezone.utc).isoformat(),
        extraction_warnings=extraction_warnings,
    )
    return summary, chunks, page_texts, aggregated_facts
