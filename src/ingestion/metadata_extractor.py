"""Metadata extraction module using regex and regulatory domain heuristics.

Extracts regulator, document type, reference numbers, dates, titles,
and lifecycle status (active vs withdrawn) from regulatory PDFs.
"""

import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Union
import pymupdf

from src.ingestion.language_detector import detect_page_language

logger = logging.getLogger(__name__)


def load_doc_status_map(status_path: Optional[Union[str, Path]] = None) -> Dict[str, str]:
    """Load document lifecycle status mapping from JSON file.

    Args:
        status_path: Path to status JSON file. Defaults to data/doc_status.json.

    Returns:
        Mapping of filename to status ('active' | 'withdrawn').
    """
    if status_path is None:
        # Default relative to project root
        current_dir = Path(__file__).resolve().parent
        status_path = current_dir.parent.parent / "data" / "doc_status.json"

    p = Path(status_path)
    if not p.exists():
        return {}

    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def infer_regulator(filename: str, header_text: str, page_one_text: str) -> Optional[str]:
    """Infer the regulatory authority (RBI, SEBI, IRDAI).

    Args:
        filename: Name of the PDF file.
        header_text: Aggregate text from initial pages.
        page_one_text: Text from the first page of the PDF.

    Returns:
        One of 'RBI', 'SEBI', 'IRDAI', or None if unknown.
    """
    fn_lower = filename.lower()

    # Prioritize filename hints
    if "irdai" in fn_lower or "pphi" in fn_lower:
        return "IRDAI"
    if "sebi" in fn_lower:
        return "SEBI"
    if "rbi" in fn_lower:
        return "RBI"

    # Check page one issuer header
    p1_lower = page_one_text.lower()
    if (
        "insurance regulatory and development authority" in p1_lower
        or "भारतीय बीमा विनियामक" in page_one_text
    ):
        return "IRDAI"
    if (
        "securities and exchange board of india" in p1_lower
        or "sebi" in p1_lower
    ):
        return "SEBI"
    if (
        "reserve bank of india" in p1_lower
        or "भारतीय रिज़र्व बैंक" in page_one_text
        or "भारतीय įरज़वर् बैंक" in page_one_text
    ):
        return "RBI"

    # Broader search fallback
    h_lower = header_text.lower()
    if "insurance regulatory and development authority" in h_lower:
        return "IRDAI"
    if "securities and exchange board of india" in h_lower:
        return "SEBI"
    if "reserve bank of india" in h_lower:
        return "RBI"

    return None


def extract_reference_number(text: str) -> Optional[str]:
    """Extract official regulatory reference or circular number.

    Args:
        text: Searchable document text.

    Returns:
        Matched reference number string, or None.
    """
    patterns = [
        r"(RBI/(?:[A-Za-z0-9_\-]+/)+\d+)",
        r"(DOR\.[A-Za-z0-9_\.\-/]+)",
        r"(DBR\.[A-Za-z0-9_\.\-/]+)",
        r"(SEBI/[A-Za-z0-9_\-/]+)",
        r"(F\.\s*No\.\s*[A-Za-z0-9_\-/]+)",
        r"(IRDAI/[A-Za-z0-9_\-/]+)",
    ]
    for pattern in patterns:
        m = re.search(pattern, text)
        if m:
            return m.group(1).strip()
    return None


def extract_title(filename: str, text: str, page_one_text: str) -> Optional[str]:
    """Extract the formal title of the regulatory document.

    Args:
        filename: PDF filename.
        text: Full or initial text content.
        page_one_text: First page text.

    Returns:
        Document title string, or None.
    """
    # 1. Check for specific known patterns
    # IRDAI Regulations
    irdai_m = re.search(
        r"called\s+(The Insurance Regulatory and Development Authority of India\s*\([^\)]+\)\s*Regulations,\s*\d{4})",
        text,
        re.IGNORECASE,
    )
    if irdai_m:
        return " ".join(irdai_m.group(1).split())

    # RBI Directions
    rbi_dir_m = re.search(
        r"(Reserve Bank of India \([^\)]+\) Directions,\s*\d{4})",
        page_one_text,
    )
    if rbi_dir_m:
        return " ".join(rbi_dir_m.group(1).split())

    # RBI Master Direction
    rbi_md_m = re.search(
        r"(Master Direction\s*[-–]\s*Know Your Customer[^\n]+)",
        page_one_text,
    )
    if rbi_md_m:
        return " ".join(rbi_md_m.group(1).split())

    # SEBI Master Circular Subject
    sebi_sub_m = re.search(r"Sub:\s*([^\n]+(?:\n[^\n]+){1,3})", page_one_text)
    if sebi_sub_m:
        raw = sebi_sub_m.group(1)
        cleaned = re.sub(r"(\b\w)\s+(\w\b)", r"\1\2", raw)
        for _ in range(5):
            cleaned = re.sub(r"(\b\w+)\s+(\w\b)", r"\1\2", cleaned)
        return " ".join(cleaned.split())

    # Heuristic fallback: first prominent line on page one
    lines = [line.strip() for line in page_one_text.split("\n") if line.strip()]
    if lines:
        return lines[0]

    return None


def infer_doc_type(title: Optional[str], text: str) -> Optional[str]:
    """Classify the regulatory document type.

    Allowed: Master Direction, Master Circular, Circular, Regulation, Directions, Notification

    Args:
        title: Extracted document title.
        text: Document text scope.

    Returns:
        One of the allowed document type strings, or None.
    """
    search_scope = f"{title or ''} {text[:2500]}"

    if re.search(r"\bMaster Direction\b", search_scope, re.IGNORECASE):
        return "Master Direction"
    if re.search(r"\bMaster Circular\b", search_scope, re.IGNORECASE):
        return "Master Circular"
    if re.search(r"\bDirections\b", search_scope, re.IGNORECASE):
        return "Directions"
    if re.search(r"\bRegulations?\b", search_scope, re.IGNORECASE):
        return "Regulation"
    if re.search(r"\bCircular\b", search_scope, re.IGNORECASE):
        return "Circular"
    if re.search(r"\bNotification\b", search_scope, re.IGNORECASE):
        return "Notification"

    return None


def extract_dates(text: str) -> Dict[str, Optional[str]]:
    """Extract publication, last updated, and effective dates.

    Args:
        text: Searchable document text.

    Returns:
        Dictionary containing publication_date, last_updated_date, effective_date.
    """
    pub_date: Optional[str] = None
    upd_date: Optional[str] = None
    eff_date: Optional[str] = None

    # Last Updated Date (e.g. Updated as on October 1, 2026)
    upd_m = re.search(r"Updated\s+as\s+on\s+([A-Za-z]+\s+\d{1,2},\s+\d{4})", text)
    if upd_m:
        upd_date = upd_m.group(1)

    # Effective Date
    eff_m = re.search(
        r"(?:effective\s+from|came\s+into\s+effect\s+from|force\s+on)\s+([A-Za-z]+\s+\d{1,2},\s+\d{4}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+,?\s+\d{4})",
        text,
        re.IGNORECASE,
    )
    if eff_m:
        eff_date = eff_m.group(1)

    # Publication Date: First valid date not matching update or effective
    all_dates = re.findall(
        r"(?:(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}|\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|July|August|September|October|November|December),?\s+\d{4})",
        text,
    )
    for d in all_dates:
        if upd_date and d in upd_date:
            continue
        if eff_date and d in eff_date:
            continue
        pub_date = d
        break

    return {
        "publication_date": pub_date,
        "last_updated_date": upd_date,
        "effective_date": eff_date,
    }


def extract_metadata(
    pdf_path: Union[str, Path],
    doc_status_path: Optional[Union[str, Path]] = None,
    page_languages: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Extract comprehensive regulatory metadata from a PDF file.

    Args:
        pdf_path: Path to the target PDF file.
        doc_status_path: Optional path to doc_status.json.
        page_languages: Optional precomputed list of page languages ('en', 'hi').

    Returns:
        Dictionary conforming to metadata requirements:
        - regulator
        - doc_type
        - reference_number
        - title
        - publication_date
        - last_updated_date
        - effective_date
        - status ('active' | 'withdrawn')
        - source_url
        - page_count
        - language ('en', 'hi', or 'bilingual (hi, en)')
        - english_page_count
        - hindi_page_count
        - first_english_page
        - warning (if fewer than 3 English pages)
    """
    path_obj = Path(pdf_path)
    if not path_obj.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    filename = path_obj.name
    doc_id = path_obj.stem

    doc = pymupdf.open(path_obj)
    page_count = len(doc)

    page_one_text = doc[0].get_text("text") if page_count > 0 else ""
    # Sample up to first 25 pages to locate English content / regulatory notices
    sample_pages = [doc[i].get_text("text") for i in range(min(25, page_count))]
    header_text = "\n".join(sample_pages)

    # 1. Lifecycle Status
    status_map = load_doc_status_map(doc_status_path)
    # Check filename in status map
    status = status_map.get(filename)
    if not status:
        # Check normalized alternatives
        if "2016" in filename and "withdrawn" in filename:
            status = "withdrawn"
        elif "rbi_kyc_md" in filename and "commercial" not in filename:
            status = "withdrawn"
        else:
            status = "active"

    # 2. Regulator
    regulator = infer_regulator(filename, header_text, page_one_text)

    # 3. Reference Number
    reference_number = extract_reference_number(header_text)

    # 4. Title
    title = extract_title(filename, header_text, page_one_text)

    # 5. Doc Type
    doc_type = infer_doc_type(title, header_text)

    # 6. Dates
    dates = extract_dates(header_text)

    # 7. Language and Page Distribution
    if page_languages is None:
        langs = [detect_page_language(doc[i].get_text("text")) for i in range(page_count)]
    else:
        langs = page_languages

    english_page_count = sum(1 for l in langs if l == "en")
    hindi_page_count = sum(1 for l in langs if l == "hi")
    first_english_page = next((i + 1 for i, l in enumerate(langs) if l == "en"), None)

    if hindi_page_count > 0 and english_page_count > 0:
        doc_language = "bilingual (hi, en)"
    elif hindi_page_count > 0:
        doc_language = "hi"
    else:
        doc_language = "en"

    warning: Optional[str] = None
    if english_page_count < 3:
        warning = f"Document has fewer than 3 English pages (found {english_page_count})."
        logger.warning("%s: %s", filename, warning)

    doc.close()

    return {
        "doc_id": doc_id,
        "filename": filename,
        "regulator": regulator,
        "doc_type": doc_type,
        "reference_number": reference_number,
        "title": title,
        "publication_date": dates["publication_date"],
        "last_updated_date": dates["last_updated_date"],
        "effective_date": dates["effective_date"],
        "status": status,
        "source_url": None,
        "page_count": page_count,
        "language": doc_language,
        "english_page_count": english_page_count,
        "hindi_page_count": hindi_page_count,
        "first_english_page": first_english_page,
        "warning": warning,
    }
