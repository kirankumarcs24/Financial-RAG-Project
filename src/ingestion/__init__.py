"""Ingestion package for financial regulations hybrid RAG.

Provides PDF parsing, page classification, OCR fallback handling,
table extraction via pdfplumber, and regulatory metadata extraction.
"""

from src.ingestion.cleaner import clean_english_page_lines
from src.ingestion.language_detector import (
    detect_page_language,
    is_page_excluded,
)
from src.ingestion.metadata_extractor import (
    extract_metadata,
    load_doc_status_map,
)
from src.ingestion.ocr import run_ocr_on_page
from src.ingestion.page_classifier import detect_page_type
from src.ingestion.parser import parse_pdf, save_parsed_doc
from src.ingestion.table_extractor import (
    extract_tables_from_pdf,
    format_row_records,
    is_valid_table,
)

__all__ = [
    "clean_english_page_lines",
    "detect_page_language",
    "is_page_excluded",
    "detect_page_type",
    "run_ocr_on_page",
    "extract_tables_from_pdf",
    "format_row_records",
    "is_valid_table",
    "extract_metadata",
    "load_doc_status_map",
    "parse_pdf",
    "save_parsed_doc",
]
