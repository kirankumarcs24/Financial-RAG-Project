"""Tests for Phase 2 Company Document Processing and Selective KV-ER Representation."""

from pathlib import Path
import pymupdf
import pytest

from src.company.doc_processor import (
    detect_currency_and_unit,
    extract_kv_er_for_narrative_block,
    extract_kv_er_for_table_row,
    process_company_pages,
    process_company_pdf,
)


def _create_sample_annual_report_pdf(pdf_path: Path) -> Path:
    """Create a real multi-page PDF with narrative commentary and a clean financial table."""
    doc = pymupdf.open()

    # Page 1: Management commentary + explicit narrative paragraph (no forced KV)
    p1 = doc.new_page()
    p1.insert_text(
        (50, 60),
        "Management Discussion and Analysis\n"
        "The company delivered steady performance across core digital cloud services.\n"
        "Client spending remained focused on operational efficiency and AI modernization.\n"
        "Key Financial Highlights (in INR crore):\n"
        "Revenue from operations: ₹25,000 crore\n",
        fontsize=11,
    )

    # Page 2: Drawn financial table with clear borders so pdfplumber extracts structured rows
    p2 = doc.new_page()
    p2.insert_text((50, 45), "Consolidated Financial Summary (in INR crore)", fontsize=11)

    # Draw a 3-row x 3-column table grid cleanly for pdfplumber detection
    x_cols = [50, 230, 360, 490]
    y_rows = [70, 100, 130, 160]
    for y in y_rows:
        p2.draw_line((x_cols[0], y), (x_cols[-1], y))
    for x in x_cols:
        p2.draw_line((x, y_rows[0]), (x, y_rows[-1]))

    grid = [
        ["Particulars", "FY2025", "FY2024"],
        ["Revenue from operations", "25,000", "22,500"],
        ["Net Profit", "4,100", "-"],
    ]
    for r_idx, row in enumerate(grid):
        for c_idx, cell in enumerate(row):
            p2.insert_text((x_cols[c_idx] + 8, y_rows[r_idx] + 20), cell, fontsize=10)

    # Page 3: Blank/scanned page without selectable text to verify OCR fallback path
    p3 = doc.new_page()
    p3.draw_rect(pymupdf.Rect(50, 50, 200, 150), color=(0, 0, 0), fill=(0.9, 0.9, 0.9))

    doc.save(pdf_path)
    doc.close()
    return pdf_path


def test_pdf_extraction_table_preservation_and_ocr_fallback(tmp_path: Path) -> None:
    """Extracts text, exact page metadata, table structure, and runs OCR fallback on scanned pages."""
    pdf_file = _create_sample_annual_report_pdf(tmp_path / "sample_company_ar_2025.pdf")

    ocr_called_pages = []

    def fake_ocr(page: object) -> tuple[str, str]:
        ocr_called_pages.append(1)
        return ("Risk Factors\nForeign exchange volatility may affect operating margins.", "scanned")

    doc_rec, chunks, stats = process_company_pdf(
        pdf_file,
        symbol="INFY",
        company_name="Infosys Limited",
        title="Annual Report 2024-25",
        doc_type="Annual Report",
        fiscal_year="FY2025",
        reporting_period="Year ended March 31, 2025",
        ocr_fn=fake_ocr,
    )

    assert doc_rec.symbol == "INFY"
    assert doc_rec.fiscal_year == "FY2025"
    assert stats["total_pages"] == 3
    assert stats["ocr_pages"] == 1
    assert len(ocr_called_pages) == 1
    assert stats["tables_extracted"] >= 1

    table_chunks = [c for c in chunks if c.chunk_type == "table" and not c.is_parent]
    assert len(table_chunks) >= 1
    tbl_chunk = table_chunks[0]
    assert tbl_chunk.page_start == 2
    assert tbl_chunk.currency == "INR"
    assert tbl_chunk.unit == "crore"
    assert "Revenue from operations" in tbl_chunk.text
    assert "FY2025" in tbl_chunk.text

    # KV and ER evidence preserve units and never fabricate missing '-' values
    assert any("Revenue from operations (FY2025) = ₹25,000 crore" in kv for kv in tbl_chunk.kv_evidence)
    assert not any("Net Profit (FY2024)" in kv for kv in tbl_chunk.kv_evidence)
    assert any(
        er.company == "Infosys Limited"
        and "Revenue from operations" in er.relation
        and er.value == "₹25,000 crore"
        for er in tbl_chunk.er_evidence
    )
    assert "[Original Source Text]" in tbl_chunk.full_content


def test_ordinary_narrative_paragraphs_are_not_forced_into_kv() -> None:
    """Plain qualitative prose must keep kv_evidence and er_evidence empty."""
    narrative_pages = [
        {
            "page_no": 4,
            "type": "text",
            "text": (
                "Risk Factors\n"
                "Our global delivery model exposes us to geopolitical uncertainty and wage inflation.\n"
                "Customer concentration in financial services may impact project pipelines."
            ),
        }
    ]
    _, chunks = process_company_pages(
        pages=narrative_pages,
        tables=[],
        symbol="INFY",
        company_name="Infosys Limited",
        title="Annual Report",
        fiscal_year="FY2025",
    )
    child_chunks = [c for c in chunks if not c.is_parent]
    assert len(child_chunks) == 1
    assert child_chunks[0].kv_evidence == []
    assert child_chunks[0].er_evidence == []
    assert "[Key-Value Evidence]" not in child_chunks[0].full_content
    assert "geopolitical uncertainty" in child_chunks[0].text


def test_kv_er_extractors_and_unit_detection() -> None:
    """Explicit metric lines and table rows preserve exact units without inventing values."""
    assert detect_currency_and_unit("Consolidated figures (₹ in crores)") == ("INR", "crore")
    assert detect_currency_and_unit("Amounts in $ million") == ("USD", "million")
    assert detect_currency_and_unit("Plain commentary without units") == (None, None)

    kv, er = extract_kv_er_for_table_row(
        {"Particulars": "Revenue", "FY25": "25,000", "FY24": ""},
        company_name="Infosys",
        symbol="INFY",
        fiscal_year="FY2025",
        currency="INR",
        unit="crore",
    )
    assert kv == ["Revenue (FY25) = ₹25,000 crore"]
    assert len(er) == 1
    assert er[0].company == "Infosys"
    assert er[0].value == "₹25,000 crore"

    p_kv, p_er = extract_kv_er_for_narrative_block(
        "Operating Cash Flow: ₹35,694 crore\nGeneral qualitative note without numbers.",
        company_name="Infosys",
        symbol="INFY",
        fiscal_year="FY2025",
        currency="INR",
        unit="crore",
    )
    assert p_kv == ["Operating Cash Flow = ₹35,694 crore"]
    assert len(p_er) == 1


def test_missing_and_corrupted_pdf_handling(tmp_path: Path) -> None:
    """Missing or unreadable/corrupted PDFs fail cleanly without fabricating content."""
    missing = tmp_path / "does_not_exist.pdf"
    with pytest.raises(FileNotFoundError):
        process_company_pdf(missing, symbol="INFY", company_name="Infosys Limited")

    corrupt = tmp_path / "corrupt.pdf"
    corrupt.write_text("NOT A REAL PDF FILE", encoding="utf-8")
    with pytest.raises(ValueError, match="Unreadable or corrupted PDF"):
        process_company_pdf(corrupt, symbol="INFY", company_name="Infosys Limited")
