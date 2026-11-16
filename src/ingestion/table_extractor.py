"""Table extraction module using pdfplumber.

Identifies tables within PDF pages, finds nearest preceding headings/captions,
filters out empty or tiny noise tables, and formats tables as lists of row records.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import pdfplumber


def is_valid_table(
    raw_data: Optional[List[List[Optional[str]]]],
    min_rows: int = 2,
    min_cols: int = 2,
    min_cells: int = 3,
) -> bool:
    """Validate whether an extracted table is meaningful and non-trivial.

    Args:
        raw_data: Raw 2D grid of cell texts.
        min_rows: Minimum non-empty rows required.
        min_cols: Minimum columns required.
        min_cells: Minimum total populated cells required.

    Returns:
        True if the table exceeds threshold dimensions and content, False otherwise.
    """
    if not raw_data or len(raw_data) < min_rows:
        return False

    # Filter out completely blank rows
    non_blank_rows = [
        row for row in raw_data if any(str(c or "").strip() for c in row)
    ]
    if len(non_blank_rows) < min_rows:
        return False

    max_cols = max(len(row) for row in non_blank_rows)
    if max_cols < min_cols:
        return False

    filled_cells = sum(
        1 for row in non_blank_rows for c in row if str(c or "").strip()
    )
    return filled_cells >= min_cells


def find_caption_above(page: Any, table_bbox: Tuple[float, float, float, float]) -> Optional[str]:
    """Find the nearest heading or caption line directly above a table bbox.

    Args:
        page: The pdfplumber page instance.
        table_bbox: Bounding box tuple (x0, top, x1, bottom).

    Returns:
        The nearest caption/heading text line above the table, or None.
    """
    top = table_bbox[1]
    if top <= 10:
        return None

    try:
        above_crop = page.crop((0, 0, page.width, top))
        extracted_text = above_crop.extract_text()
        if not extracted_text:
            return None

        lines = [line.strip() for line in extracted_text.split("\n") if line.strip()]
        if not lines:
            return None

        # Return the last line directly preceding the table
        return lines[-1]
    except Exception:
        return None


def format_row_records(raw_data: List[List[Optional[str]]]) -> List[Dict[str, str]]:
    """Format raw 2D table grid into a list of row records (column_name -> value).

    Args:
        raw_data: Raw 2D list of extracted table cells.

    Returns:
        List of dictionaries representing each data row.
    """
    if not raw_data:
        return []

    # First row is treated as header
    header_row = raw_data[0]
    headers: List[str] = []
    seen: Dict[str, int] = {}

    for idx, col in enumerate(header_row):
        col_name = str(col or "").strip().replace("\n", " ")
        if not col_name:
            col_name = f"column_{idx + 1}"
        if col_name in seen:
            seen[col_name] += 1
            col_name = f"{col_name}_{seen[col_name]}"
        else:
            seen[col_name] = 1
        headers.append(col_name)

    records: List[Dict[str, str]] = []
    for row in raw_data[1:]:
        if not any(str(c or "").strip() for c in row):
            continue

        record: Dict[str, str] = {}
        for idx, header in enumerate(headers):
            cell_val = str(row[idx] or "").strip().replace("\n", " ") if idx < len(row) else ""
            record[header] = cell_val
        records.append(record)

    return records


def extract_tables_from_pdf(
    pdf_path: Union[str, Path],
    max_pages: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Extract all valid tables from a PDF using pdfplumber.

    Args:
        pdf_path: Path to the target PDF file.
        max_pages: Optional maximum number of pages to inspect.

    Returns:
        List of table dictionaries containing page_no, caption, and rows.
    """
    path_obj = Path(pdf_path)
    if not path_obj.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    extracted_tables: List[Dict[str, Any]] = []

    with pdfplumber.open(path_obj) as pdf:
        pages_to_process = pdf.pages[:max_pages] if max_pages else pdf.pages

        for page_idx, page in enumerate(pages_to_process, start=1):
            try:
                tables = page.find_tables()
            except Exception:
                continue

            for tbl in tables:
                raw_data = tbl.extract()
                if not is_valid_table(raw_data):
                    continue

                caption = find_caption_above(page, tbl.bbox)
                row_records = format_row_records(raw_data)

                extracted_tables.append({
                    "page_no": page_idx,
                    "caption": caption,
                    "rows": row_records,
                })

    return extracted_tables
