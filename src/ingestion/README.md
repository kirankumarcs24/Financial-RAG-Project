# Ingestion Module (`src/ingestion`)

The ingestion module implements the **Unified Multimodal Parsing Workflow** based on **Algorithm 1 of ICCA-RAG (Hu et al., 2025)**.

## Capabilities & Architecture
1. **Page Classification (`page_classifier.py`)**:
   - `detect_page_type(page, min_char_threshold=30)` classifies each page as `"text"` or `"scanned"`.
2. **Text Extraction**:
   - PyMuPDF (`pymupdf`) extracts raw text from digital pages while tracking 1-based page numbers.
3. **Optional OCR Fallback (`ocr.py`)**:
   - Tries `pytesseract` first, falls back to `PaddleOCR`.
   - If no OCR library is available, flags the page type as `"needs_ocr"` and proceeds without crashing.
4. **Per-Page Language Detection & Exclusion (`language_detector.py`)**:
   - Identifies Devanagari character share among alphabetic characters after filtering mostly-Hindi lines.
   - Pages with substantial English body text (e.g., bilingual Gazette boundary pages such as IRDAI Page 18 where English regulations begin under concluding Hindi text) stay `"en"`.
   - Pages in other languages stay in the processed JSON for completeness but are flagged `"excluded": True` to be safely skipped by downstream chunking and indexing.
5. **Line-Level Cleaning & Traceability (`cleaner.py`)**:
   - On pages kept as English, strips lines containing Devanagari characters, Gazette of India running headers/footers (`THE GAZETTE OF INDIA: EXTRAORDINARY`, `[PART III—SEC.4]`, `भारत का राजपत्र`, etc.), and bare page numbers.
   - Preserves legal clause numbers (e.g., `(1)`, `(2)`) and section headings.
   - Retains all removed lines under a page-level `"removed_lines": [...]` list for complete auditability.
6. **Table Extraction (`table_extractor.py`)**:
   - Extracts tables using `pdfplumber`.
   - Locates nearest heading/caption above each table.
   - Skips trivial or empty tables (`< 2` rows, `< 2` columns, or empty cells).
   - Formats table data as row records (list of dicts mapping column headers to values).
7. **Metadata Extraction (`metadata_extractor.py`)**:
   - Regulatory authority: `RBI`, `SEBI`, or `IRDAI`.
   - Document type: `Master Direction`, `Master Circular`, `Directions`, `Regulation`, `Circular`, `Notification`.
   - Reference number: circular and regulation identifiers.
   - Dates: publication date, last updated date, effective date.
   - Lifecycle status: mapped from `data/doc_status.json` (`active` vs `withdrawn`).
   - Language breakdown: `language` (`en`, `hi`, `bilingual (hi, en)`), `english_page_count`, `hindi_page_count`, `first_english_page`, and warning for $< 3$ English pages.
8. **JSON Output**:
   - Emits structured JSON to `data/processed/{doc_id}.json` with schema `{metadata, pages, tables}`.

## CLI Usage
```bash
# Ingest all PDFs in data/raw_pdfs
python -m src.ingestion.run --input data/raw_pdfs

# Ingest with custom output and page limit
python -m src.ingestion.run --input data/raw_pdfs --output data/processed --max-pages 10
```
