"""Tests for ingestion module using real regulatory PDFs."""

from pathlib import Path
from typing import Any, List
import pytest

from config import ONLY_LANGUAGES
from src.ingestion.cleaner import clean_english_page_lines
from src.ingestion.language_detector import detect_page_language, is_page_excluded
from src.ingestion.metadata_extractor import extract_metadata, load_doc_status_map
from src.ingestion.ocr import run_ocr_on_page
from src.ingestion.page_classifier import detect_page_type
from src.ingestion.parser import parse_pdf, save_parsed_doc
from src.ingestion.table_extractor import (
    format_row_records,
    is_valid_table,
)

RAW_PDFS_DIR = Path("data/raw_pdfs")


class DummyPage:
    """Mock PyMuPDF Page for unit testing."""

    def __init__(self, text: str) -> None:
        self._text = text

    def get_text(self, *args: Any, **kwargs: Any) -> str:
        return self._text


def test_detect_page_type_classification() -> None:
    """Verify page classification based on minimum character count."""
    text_page = DummyPage("This is a digitally generated regulatory directive with plenty of text.")
    scanned_page = DummyPage("12345")
    empty_page = DummyPage("")

    assert detect_page_type(text_page, min_char_threshold=30) == "text"
    assert detect_page_type(scanned_page, min_char_threshold=30) == "scanned"
    assert detect_page_type(empty_page, min_char_threshold=30) == "scanned"


def test_language_detector_hindi_english_and_mixed() -> None:
    """Verify language detection on Hindi, English, and mixed strings."""
    # 1. Pure Hindi string
    hindi_text = "बीमा नियामक और विकास प्राधिकरण पॉलिसिधारकों के हितों का संरक्षण नियम 2024"
    assert detect_page_language(hindi_text) == "hi"

    # 2. Pure English string
    english_text = (
        "Insurance Regulatory and Development Authority of India "
        "Protection of Policyholders' Interests Regulations, 2024."
    )
    assert detect_page_language(english_text) == "en"

    # 3. Mixed page with predominant Hindi and no substantial English body text -> classified as 'hi'
    mixed_high_hindi = "भारतीय रिज़र्व बैंक के दिशानिर्देशों के अनुसार नियम।\n" * 8 + "Short note."
    assert detect_page_language(mixed_high_hindi) == "hi"

    # 4. Mixed boundary page: Hindi header/concluding text + substantial English body text -> 'en'
    boundary_page = (
        "THE GAZETTE OF INDIA : EXTRAORDINARY\n"
        "[PART III—SEC.4]\n"
        "58. निरसन और बचत\n"
        "देबाशीष पण्डा, अध्यक्ष\n"
        "INSURANCE REGULATORY AND DEVELOPMENT AUTHORITY OF INDIA NOTIFICATION\n"
        "Hyderabad, the 20th March, 2024\n"
        "Insurance Regulatory and Development Authority of India "
        "(Protection of Policyholders’ Interests, Operations and Allied Matters of Insurers) Regulations, 2024.\n"
        "1. Short Title, Applicability and Commencement: These regulations may be called the Insurance Regulatory and "
        "Development Authority of India Protection of Policyholders Interests Regulations 2024.\n"
    )
    assert detect_page_language(boundary_page) == "en"

    # 5. Mixed page with low Hindi ratio -> classified as 'en'
    mixed_low_hindi = (
        "Securities and Exchange Board of India Master Circular for compliance with LODR Regulations. " * 8
        + "भारत"
    )
    assert detect_page_language(mixed_low_hindi) == "en"

    # 6. Empty / whitespace string defaults to 'en'
    assert detect_page_language("") == "en"
    assert detect_page_language("   \n\t  ") == "en"

    # 7. Exclusion check based on ONLY_LANGUAGES
    assert is_page_excluded("hi") is True
    assert is_page_excluded("en") is False
    assert is_page_excluded("en", allowed_languages=["en"]) is False
    assert is_page_excluded("hi", allowed_languages=["en"]) is True


def test_clean_english_page_lines_removes_gazette_noise_and_devanagari() -> None:
    """Verify line-level cleaning strips Devanagari lines, running headers, and bare page numbers."""
    raw_sample = (
        "18  \n"
        "THE GAZETTE OF INDIA : EXTRAORDINARY \n"
        "   [PART III—SEC.4] \n"
        "58. निरसन और बचत \n"
        "देबाशीष पण्डा, अध्यक्ष \n"
        "INSURANCE REGULATORY AND DEVELOPMENT AUTHORITY OF INDIA \n"
        "NOTIFICATION \n"
        "1. \n"
        "Short Title and Commencement \n"
        "(1) \n"
        "These regulations may be called the Regulations 2024. \n"
        "(2) \n"
        "These regulations shall be applicable to all insurers. \n"
    )

    cleaned, removed = clean_english_page_lines(raw_sample)

    # Bare page number, Gazette headers, and Hindi lines must be removed
    assert "18  " in removed
    assert "THE GAZETTE OF INDIA : EXTRAORDINARY " in removed
    assert "   [PART III—SEC.4] " in removed
    assert "58. निरसन और बचत " in removed
    assert "देबाशीष पण्डा, अध्यक्ष " in removed

    # Cleaned text must start with English notification and keep legal clauses
    assert "INSURANCE REGULATORY AND DEVELOPMENT AUTHORITY OF INDIA" in cleaned
    assert "1." in cleaned
    assert "Short Title and Commencement" in cleaned
    assert "(1)" in cleaned
    assert "(2)" in cleaned
    assert "निरसन" not in cleaned
    assert "GAZETTE OF INDIA" not in cleaned


def test_ocr_optional_fallback() -> None:
    """Verify OCR execution falls back to 'needs_ocr' if libraries fail or are missing."""
    empty_page = DummyPage("")
    ocr_text, page_type = run_ocr_on_page(empty_page)
    assert page_type in ("scanned", "needs_ocr")
    assert isinstance(ocr_text, str)


def test_table_validation_and_formatting() -> None:
    """Verify filtering of tiny/empty tables and conversion to row records."""
    empty_grid: List[List[Any]] = []
    tiny_grid = [["Col1"], ["Val1"]]
    blank_grid = [["", ""], ["  ", None]]
    valid_grid = [
        ["Regulator", "Year", "Directive"],
        ["RBI", "2025", "Commercial Banks KYC"],
        ["SEBI", "2024", "LODR Master Circular"],
    ]

    assert not is_valid_table(empty_grid)
    assert not is_valid_table(tiny_grid)
    assert not is_valid_table(blank_grid)
    assert is_valid_table(valid_grid)

    records = format_row_records(valid_grid)
    assert len(records) == 2
    assert records[0]["Regulator"] == "RBI"
    assert records[0]["Year"] == "2025"
    assert records[1]["Directive"] == "LODR Master Circular"


def test_metadata_extraction_real_pdfs() -> None:
    """Verify metadata extraction across all 4 real regulatory PDFs."""
    pdf_files = list(RAW_PDFS_DIR.glob("*.pdf"))
    assert len(pdf_files) == 4, f"Expected 4 PDFs, found {len(pdf_files)}"

    status_map = load_doc_status_map()
    assert "rbi_kyc_commercial_banks_2025.pdf" in status_map
    assert status_map["rbi_kyc_commercial_banks_2025.pdf"] == "active"
    assert status_map["rbi_kyc_md_2016_withdrawn.pdf"] == "withdrawn"
    assert status_map["sebi_lodr_master_circular_2024.pdf"] == "active"
    assert status_map["irdai_pphi_2024.pdf"] == "active"
    assert "irdai_pphi_2017.pdf" not in status_map

    for pdf_path in pdf_files:
        meta = extract_metadata(pdf_path)
        assert meta["page_count"] > 0
        assert meta["regulator"] in ("RBI", "SEBI", "IRDAI")
        assert meta["status"] in ("active", "withdrawn")
        assert meta["reference_number"] is not None
        assert meta["title"] is not None
        assert meta["english_page_count"] >= 3
        assert meta["first_english_page"] is not None

        if "withdrawn" in pdf_path.name.lower():
            assert meta["status"] == "withdrawn"

    # Specific check for IRDAI 2024 bilingual structure
    irdai_meta = extract_metadata(RAW_PDFS_DIR / "irdai_pphi_2024.pdf")
    assert irdai_meta["regulator"] == "IRDAI"
    assert irdai_meta["doc_type"] == "Regulation"
    assert irdai_meta["status"] == "active"
    assert irdai_meta["language"] == "bilingual (hi, en)"
    assert irdai_meta["first_english_page"] == 18
    assert irdai_meta["hindi_page_count"] == 17
    assert irdai_meta["english_page_count"] == 15


def test_real_pdfs_ingestion_summary_table(tmp_path: Path) -> None:
    """Ingest sample pages from all real PDFs and verify language exclusion flags."""
    pdf_files = sorted(list(RAW_PDFS_DIR.glob("*.pdf")))
    assert len(pdf_files) == 4

    summary_rows = []

    # Ingest sample pages per PDF to verify parsing, table extraction, and output schema
    for pdf_path in pdf_files:
        parsed = parse_pdf(pdf_path, max_pages=20)
        assert "metadata" in parsed
        assert "pages" in parsed
        assert "tables" in parsed

        # Verify saving JSON output
        out_file = save_parsed_doc(parsed, output_dir=tmp_path)
        assert out_file.exists()

        meta = parsed["metadata"]
        pages = parsed["pages"]
        tables = parsed["tables"]

        # Verify page-level language detection, exclusion flags, and line cleaning
        for p in pages:
            assert "language" in p
            assert p["language"] in ("en", "hi")
            assert "excluded" in p
            assert "removed_lines" in p
            assert isinstance(p["removed_lines"], list)
            if p["language"] in ONLY_LANGUAGES:
                assert p["excluded"] is False
                # English body text must have no Devanagari characters after line-level cleaning
                dev_chars = [c for c in p["text"] if "\u0900" <= c <= "\u097f"]
                assert len(dev_chars) == 0, f"Found Devanagari characters on English page {p['page_no']}"
            else:
                assert p["excluded"] is True

        eng_pages = sum(1 for p in pages if p["language"] == "en")
        hi_pages = sum(1 for p in pages if p["language"] == "hi")
        first_en = next((p["page_no"] for p in pages if p["language"] == "en"), None)

        summary_rows.append({
            "pdf": pdf_path.name,
            "total_pages": meta["page_count"],
            "english_pages": meta.get("english_page_count", eng_pages),
            "hindi_pages": meta.get("hindi_page_count", hi_pages),
            "first_english_page": meta.get("first_english_page", first_en),
            "tables": len(tables),
            "regulator": meta["regulator"],
            "doc_type": meta["doc_type"],
            "status": meta["status"],
        })

    # Print summary table
    header = (
        f"\n{'='*120}\n"
        f"{'PDF File':<35} | {'Total':<5} | {'English':<7} | {'Hindi':<5} | {'First En':<8} | {'Tables':<6} | {'Regulator':<9} | {'Doc Type':<16} | {'Status':<9}\n"
        f"{'='*120}"
    )
    print(header)
    for r in summary_rows:
        row_str = (
            f"{r['pdf']:<35} | {r['total_pages']:<5} | {r['english_pages']:<7} | {r['hindi_pages']:<5} | "
            f"{str(r['first_english_page']):<8} | {r['tables']:<6} | {str(r['regulator']):<9} | {str(r['doc_type']):<16} | {str(r['status']):<9}"
        )
        print(row_str)
    print("=" * 120 + "\n")
