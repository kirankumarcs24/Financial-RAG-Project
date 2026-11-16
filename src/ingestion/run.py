"""CLI entry point for PDF regulatory document ingestion.

Usage:
    python -m src.ingestion.run --input data/raw_pdfs
    python -m src.ingestion.run --input data/raw_pdfs --output data/processed
"""

import argparse
import logging
from pathlib import Path
import sys
from typing import List

from src.ingestion.parser import parse_pdf, save_parsed_doc

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingestion.run")


def collect_pdf_files(input_path: Path) -> List[Path]:
    """Gather all PDF files from directory or single file input.

    Args:
        input_path: Target folder or file path.

    Returns:
        List of Path objects representing unique existing PDF files.
    """
    if input_path.is_file():
        if input_path.suffix.lower() == ".pdf":
            return [input_path]
        return []
    elif input_path.is_dir():
        # Deduplicate paths (Windows glob is case-insensitive)
        seen = {}
        for p in input_path.iterdir():
            if p.is_file() and p.suffix.lower() == ".pdf":
                seen[p.name.lower()] = p
        return sorted(list(seen.values()), key=lambda x: x.name.lower())
    return []


def main() -> None:
    """Execute ingestion CLI."""
    parser = argparse.ArgumentParser(
        description="Ingest Indian financial regulations PDFs into structured JSONs (ICCA-RAG Algorithm 1)."
    )
    parser.add_argument(
        "--input",
        type=str,
        default="data/raw_pdfs",
        help="Input folder containing PDF documents or single PDF path.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/processed",
        help="Output folder to store parsed JSON files.",
    )
    parser.add_argument(
        "--status-file",
        type=str,
        default="data/doc_status.json",
        help="Path to document status JSON mapping.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Optional page limit per document (for fast smoke tests).",
    )

    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)
    status_file = Path(args.status_file)

    pdf_files = collect_pdf_files(input_path)
    if not pdf_files:
        logger.error("No PDF files found at %s", input_path)
        sys.exit(1)

    logger.info("Found %d PDF file(s) to process from %s", len(pdf_files), input_path)
    output_path.mkdir(parents=True, exist_ok=True)

    summary_rows = []

    for pdf_file in pdf_files:
        logger.info("Parsing: %s ...", pdf_file.name)
        try:
            parsed = parse_pdf(
                pdf_file,
                max_pages=args.max_pages,
                doc_status_path=status_file,
            )
            out_file = save_parsed_doc(parsed, output_dir=output_path)
            meta = parsed["metadata"]
            pages = parsed["pages"]
            tables = parsed["tables"]

            eng_pages = meta.get("english_page_count", sum(1 for p in pages if p.get("language") == "en"))
            hi_pages = meta.get("hindi_page_count", sum(1 for p in pages if p.get("language") == "hi"))
            first_en = meta.get("first_english_page")
            first_en_str = str(first_en) if first_en is not None else "-"

            summary_rows.append({
                "pdf": pdf_file.name,
                "total_pages": meta.get("page_count", len(pages)),
                "english_pages": eng_pages,
                "hindi_pages": hi_pages,
                "first_english_page": first_en_str,
                "tables": len(tables),
                "regulator": meta.get("regulator"),
                "doc_type": meta.get("doc_type"),
                "status": meta.get("status"),
            })

            logger.info(
                "Successfully saved %s -> %s (Total: %d, English: %d, Hindi: %d, First En: %s, Tables: %d, Regulator: %s, Status: %s)",
                pdf_file.name,
                out_file.name,
                meta.get("page_count", len(pages)),
                eng_pages,
                hi_pages,
                first_en_str,
                len(tables),
                meta.get("regulator"),
                meta.get("status"),
            )
        except Exception as exc:
            logger.exception("Failed to process %s: %s", pdf_file.name, exc)

    # Print summary
    print("\n" + "=" * 120)
    print(
        f"{'PDF File':<35} | {'Total':<5} | {'English':<7} | {'Hindi':<5} | {'First En':<8} | {'Tables':<6} | {'Regulator':<9} | {'Doc Type':<16} | {'Status':<9}"
    )
    print("=" * 120)
    for row in summary_rows:
        print(
            f"{row['pdf']:<35} | {row['total_pages']:<5} | {row['english_pages']:<7} | {row['hindi_pages']:<5} | {row['first_english_page']:<8} | {row['tables']:<6} | {str(row['regulator']):<9} | {str(row['doc_type']):<16} | {str(row['status']):<9}"
        )
    print("=" * 120 + "\n")


if __name__ == "__main__":
    main()
