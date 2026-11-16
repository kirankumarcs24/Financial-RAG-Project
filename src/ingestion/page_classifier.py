"""Page classification module.

Determines whether a PDF page contains digital extractable text
or represents a scanned page requiring OCR processing.
"""

from typing import Any
import pymupdf


def detect_page_type(page: Any, min_char_threshold: int = 30) -> str:
    """Classify a PDF page as 'text' or 'scanned'.

    Args:
        page: A PyMuPDF fitz.Page object or compatible page extractor.
        min_char_threshold: Minimum number of stripped text characters
            required to consider the page digitally text-based. Defaults to 30.

    Returns:
        'text' if extracted character count is >= min_char_threshold,
        otherwise 'scanned'.
    """
    if hasattr(page, "get_text"):
        extracted = page.get_text("text") or ""
    elif hasattr(page, "extract_text"):
        extracted = page.extract_text() or ""
    else:
        raise TypeError(f"Unsupported page object type: {type(page)}")

    clean_text = extracted.strip()
    if len(clean_text) >= min_char_threshold:
        return "text"
    return "scanned"
