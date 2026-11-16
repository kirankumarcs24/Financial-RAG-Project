"""Unified Multimodal Document Parser conforming to ICCA-RAG Algorithm 1.

Processes regulatory PDF documents by separating text vs scanned pages,
executing optional OCR fallback, extracting structured tables with pdfplumber,
and combining domain metadata.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import pymupdf

from config import ONLY_LANGUAGES
from src.ingestion.cleaner import clean_english_page_lines
from src.ingestion.language_detector import detect_page_language, is_page_excluded
from src.ingestion.metadata_extractor import extract_metadata
from src.ingestion.ocr import run_ocr_on_page
from src.ingestion.page_classifier import detect_page_type
from src.ingestion.table_extractor import extract_tables_from_pdf


def parse_pdf(
    pdf_path: Union[str, Path],
    max_pages: Optional[int] = None,
    doc_status_path: Optional[Union[str, Path]] = None,
    allowed_languages: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Parse a single PDF into structured text pages, tables, and metadata.

    Implements ICCA-RAG Algorithm 1 workflow:
    - Identifies page type ('text' vs 'scanned')
    - Extracts digital text or applies OCR fallback
    - Detects page language ('hi' vs 'en') and flags excluded pages
    - Extracts structured tables and captions
    - Assembles regulatory metadata with language metrics

    Args:
        pdf_path: Absolute or relative path to the PDF document.
        max_pages: Optional maximum pages to parse (useful for testing).
        doc_status_path: Optional path to doc_status.json.
        allowed_languages: Optional list of allowed languages (defaults to ONLY_LANGUAGES).

    Returns:
        Dictionary with keys 'metadata', 'pages', and 'tables'.
    """
    path_obj = Path(pdf_path)
    if not path_obj.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    # 1. Extract text and classify pages with PyMuPDF
    doc = pymupdf.open(path_obj)
    total_pages = len(doc)
    pages_to_process = total_pages if max_pages is None else min(max_pages, total_pages)

    pages: List[Dict[str, Any]] = []
    page_langs: List[str] = []

    for idx in range(pages_to_process):
        page = doc[idx]
        page_no = idx + 1
        initial_type = detect_page_type(page)

        if initial_type == "text":
            text = page.get_text("text") or ""
            final_type = "text"
        else:
            # Scanned page - run OCR or flag needs_ocr
            ocr_text, final_type = run_ocr_on_page(page)
            text = ocr_text

        lang = detect_page_language(text)
        page_langs.append(lang)
        excluded = is_page_excluded(lang, allowed_languages or ONLY_LANGUAGES)

        # On pages kept as English, remove Devanagari lines, running headers/footers, and bare page numbers
        if not excluded and lang == "en":
            cleaned_text, removed_lines = clean_english_page_lines(text)
            page_text = cleaned_text
        else:
            page_text = text
            removed_lines = []

        pages.append({
            "page_no": page_no,
            "type": final_type,
            "text": page_text,
            "language": lang,
            "excluded": excluded,
            "removed_lines": removed_lines,
        })

    doc.close()

    # 2. Extract tables with pdfplumber
    tables = extract_tables_from_pdf(path_obj, max_pages=max_pages)

    # 3. Extract regulatory metadata
    # If partial parsing (max_pages), compute page_languages for processed range
    metadata = extract_metadata(
        path_obj,
        doc_status_path=doc_status_path,
        page_languages=page_langs if max_pages is None else None,
    )
    if max_pages is not None:
        metadata["parsed_pages"] = pages_to_process

    return {
        "metadata": metadata,
        "pages": pages,
        "tables": tables,
    }


def save_parsed_doc(
    parsed_doc: Dict[str, Any],
    output_dir: Union[str, Path] = "data/processed",
) -> Path:
    """Save parsed document dictionary to JSON file.

    Args:
        parsed_doc: Dictionary produced by parse_pdf.
        output_dir: Directory where JSON files should be stored.

    Returns:
        Path to the saved JSON file.
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    doc_id = parsed_doc["metadata"]["doc_id"]
    file_path = out_path / f"{doc_id}.json"

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(parsed_doc, f, indent=2, ensure_ascii=False)

    return file_path
