"""Official Annual Report / Filing acquisition and idempotent RAG ingestion (Phase 5B).

Respects website access controls strictly:
- Uses direct, documented official Investor Relations PDF URLs only.
- Never attempts to bypass 403/401, WAF, anti-bot walls, or login gates.
- Records every attempted download (success, blocked, or failed) with source URL,
  title, publication date, fiscal year, download timestamp, SHA-256 hash, and reason.
- Supports idempotent/resumable PDF ingestion via SHA-256 + doc_id checks and clean
  manual PDF ingestion fallback when an IR portal restricts automated downloads.
"""

from dataclasses import dataclass
from datetime import date
import hashlib
import json
import logging
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pymupdf

from config import settings
from src.company.company_rag import CompanyRAG
from src.company.database import CompanyDatabase
from src.company.doc_processor import (
    process_company_pdf,
    save_company_processed_chunks,
)
from src.company.models import (
    AcquisitionRecord,
    CompanyChunkRecord,
    CompanyDocumentRecord,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OfficialReportSource:
    """Verified official corporate filing / annual report metadata entry."""

    symbol: str
    company_name: str
    fiscal_year: str
    reporting_period: str
    report_title: str
    doc_type: str
    source_name: str
    source_url: str
    publication_date: Optional[str] = None
    filename: str = ""
    notes: str = ""


# Curated official IR filing URLs for the 5 priority Phase 5B companies.
# Portal-gated / dynamic-URL documents are marked honestly if automated download returns non-PDF / 403.
OFFICIAL_REPORT_CATALOG: Tuple[OfficialReportSource, ...] = (
    OfficialReportSource(
        symbol="INFY",
        company_name="Infosys Limited",
        fiscal_year="FY2025",
        reporting_period="Year ended March 31, 2025",
        report_title="Infosys Integrated Annual Report 2024-25",
        doc_type="Annual Report",
        source_name="Infosys Limited Investor Relations",
        source_url="https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-25.pdf",
        publication_date=None,
        filename="INFY_FY2025_IAR.pdf",
        notes="Official Infosys IR PDF URL; automated HTTP fetch returns HTTP 403 (Forbidden) via Akamai CDN. Requires manual PDF download/upload.",
    ),
    OfficialReportSource(
        symbol="INFY",
        company_name="Infosys Limited",
        fiscal_year="FY2025",
        reporting_period="Year ended March 31, 2025",
        report_title="Infosys Q4 & FY2024-25 Audited IFRS-INR Financial Statements Release",
        doc_type="Annual Financial Results",
        source_name="Infosys Limited Investor Relations",
        source_url="https://www.infosys.com/investors/reports-filings/quarterly-results/2024-2025/q4/documents/ifrs-inr-press-release.pdf",
        publication_date="2025-04-17",
        filename="INFY_FY2025_IFRS_INR_Release.pdf",
    ),
    OfficialReportSource(
        symbol="INFY",
        company_name="Infosys Limited",
        fiscal_year="FY2024",
        reporting_period="Year ended March 31, 2024",
        report_title="Infosys Q4 & FY2023-24 Audited IFRS-INR Financial Statements Release",
        doc_type="Annual Financial Results",
        source_name="Infosys Limited Investor Relations",
        source_url="https://www.infosys.com/investors/reports-filings/quarterly-results/2023-2024/q4/documents/ifrs-inr-press-release.pdf",
        publication_date="2024-04-18",
        filename="INFY_FY2024_IFRS_INR_Release.pdf",
    ),
    OfficialReportSource(
        symbol="RELIANCE",
        company_name="Reliance Industries Limited",
        fiscal_year="FY2025",
        reporting_period="Year ended March 31, 2025",
        report_title="Reliance Industries Integrated Annual Report 2024-25",
        doc_type="Annual Report",
        source_name="Reliance Industries Limited Investor Relations",
        source_url="https://www.ril.com/sites/default/files/reports/RIL_IAR_2025.pdf",
        publication_date="2025-08-01",
        filename="RELIANCE_FY2025_IAR.pdf",
    ),
    OfficialReportSource(
        symbol="TATAMOTORS",
        company_name="Tata Motors Limited",
        fiscal_year="FY2025",
        reporting_period="Year ended March 31, 2025",
        report_title="Tata Motors Integrated Annual Report 2024-25",
        doc_type="Annual Report",
        source_name="Tata Motors Limited Investor Relations",
        source_url="https://www.tatamotors.com/wp-content/uploads/2024/05/tata-motor-IAR-2024-25.pdf",
        publication_date="2025-06-01",
        filename="TATAMOTORS_FY2025_IAR.pdf",
    ),
    OfficialReportSource(
        symbol="HDFCBANK",
        company_name="HDFC Bank Limited",
        fiscal_year="FY2025",
        reporting_period="Year ended March 31, 2025",
        report_title="HDFC Bank Integrated Annual Report 2024-25",
        doc_type="Annual Report",
        source_name="HDFC Bank Official Investor Relations (hdfc.bank.in)",
        source_url="https://www.hdfc.bank.in/content/dam/hdfcbankpws/in/en/pdf/annual-reports/2024-25/HDFC_Bank_Annual_Report_2024_25-310202.pdf",
        publication_date=None,
        filename="HDFCBANK_FY2025_IAR.pdf",
        notes="Direct official PDF link resolved from HDFC Bank Investor Relations Annual Reports portal.",
    ),
    OfficialReportSource(
        symbol="SUNPHARMA",
        company_name="Sun Pharmaceutical Industries Limited",
        fiscal_year="FY2025",
        reporting_period="Year ended March 31, 2025",
        report_title="Sun Pharmaceutical Industries Annual Report 2024-25",
        doc_type="Annual Report",
        source_name="Sun Pharma Official Investor Relations (sunpharma.com)",
        source_url="https://sunpharma.com/wp-content/uploads/2025/07/SPIL-Annual-Report-2024-25.pdf",
        publication_date=None,
        filename="SUNPHARMA_FY2025_AR.pdf",
        notes="Direct official PDF link resolved from Sun Pharma Investor Relations Annual Reports portal.",
    ),
)


def compute_file_sha256(path: Union[str, Path]) -> str:
    """Compute SHA-256 hex digest of a local file without loading everything into memory."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def make_stable_company_doc_id(symbol: str, fiscal_year: str, title: str) -> str:
    safe_title = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:48]
    return f"{symbol.strip().upper()}_{fiscal_year.strip().upper()}_{safe_title}"


def _build_acquisition_id(symbol: str, fiscal_year: str, title: str) -> str:
    return "ACQ_" + make_stable_company_doc_id(symbol, fiscal_year, title)


def attempt_download_official_pdf(
    source: OfficialReportSource,
    *,
    dest_dir: Optional[Union[str, Path]] = None,
    db: Optional[CompanyDatabase] = None,
    timeout_seconds: float = 45.0,
    opener: Optional[Callable[..., Any]] = None,
) -> AcquisitionRecord:
    """Respectfully attempt to download an official PDF; never bypass access controls."""
    today_iso = date.today().isoformat()
    raw_root = (
        Path(dest_dir)
        if dest_dir is not None
        else Path(settings.company_data_dir) / "raw_pdfs" / source.symbol.upper()
    )
    raw_root.mkdir(parents=True, exist_ok=True)
    target_filename = source.filename or f"{make_stable_company_doc_id(source.symbol, source.fiscal_year, source.report_title)}.pdf"
    target_path = raw_root / target_filename
    acq_id = _build_acquisition_id(source.symbol, source.fiscal_year, source.report_title)

    # Idempotent reuse if valid PDF already exists locally
    if target_path.exists() and target_path.stat().st_size > 1024:
        with open(target_path, "rb") as fh:
            magic = fh.read(5)
        if magic == b"%PDF-":
            sha = compute_file_sha256(target_path)
            rec = AcquisitionRecord(
                acquisition_id=acq_id,
                symbol=source.symbol.upper(),
                fiscal_year=source.fiscal_year,
                report_title=source.report_title,
                source_url=source.source_url,
                publication_date=source.publication_date,
                download_date=today_iso,
                status="downloaded",
                local_path=str(target_path),
                file_sha256=sha,
                reason="Reused existing verified local PDF.",
            )
            if db is not None:
                db.upsert_acquisition_log(rec)
            return rec

    req = Request(
        source.source_url,
        headers={
            "User-Agent": "ReguLens-Academic-Research/1.0 (+https://github.com/local-academic-prototype)",
            "Accept": "application/pdf,*/*;q=0.8",
        },
    )
    fetch_fn = opener if opener is not None else urlopen

    status: str = "manual_upload_required"
    reason = ""
    local_path: Optional[str] = None
    file_sha: Optional[str] = None

    try:
        with fetch_fn(req, timeout=timeout_seconds) as resp:
            http_status = getattr(resp, "status", 200)
            content_type = ""
            headers = getattr(resp, "headers", None)
            if headers is not None:
                content_type = str(headers.get("Content-Type", "")).lower()

            payload = resp.read()
            if http_status != 200:
                status = "manual_upload_required"
                reason = f"Server returned HTTP {http_status}; automated access not permitted."
            elif not payload.startswith(b"%PDF-"):
                status = "manual_upload_required"
                reason = (
                    f"Endpoint returned non-PDF content (Content-Type: {content_type or 'unknown'}). "
                    "Portal likely uses dynamic links or anti-bot filtering; manual PDF upload required."
                )
            else:
                target_path.write_bytes(payload)
                file_sha = compute_file_sha256(target_path)
                local_path = str(target_path)
                status = "downloaded"
                reason = f"Downloaded {len(payload)} bytes cleanly from official source."
    except HTTPError as exc:
        status = "manual_upload_required" if exc.code in (401, 403, 404, 429) else "download_failed"
        reason = f"HTTP {exc.code} ({exc.reason}); manual upload from official IR portal required."
    except URLError as exc:
        status = "download_failed"
        reason = f"Network error fetching official report: {exc.reason}"
    except Exception as exc:
        status = "download_failed"
        reason = f"Unexpected download error ({type(exc).__name__}): {exc}"

    rec = AcquisitionRecord(
        acquisition_id=acq_id,
        symbol=source.symbol.upper(),
        fiscal_year=source.fiscal_year,
        report_title=source.report_title,
        source_url=source.source_url,
        publication_date=source.publication_date,
        download_date=today_iso,
        status=status,  # type: ignore[arg-type]
        local_path=local_path,
        file_sha256=file_sha,
        reason=reason,
    )
    if db is not None:
        db.upsert_acquisition_log(rec)
        if status != "downloaded":
            doc_id = make_stable_company_doc_id(
                source.symbol, source.fiscal_year, source.report_title
            )
            db.upsert_document(
                CompanyDocumentRecord(
                    doc_id=doc_id,
                    symbol=source.symbol.upper(),
                    title=source.report_title,
                    doc_type=source.doc_type,
                    fiscal_year=source.fiscal_year,
                    reporting_period=source.reporting_period,
                    file_path=None,
                    source_name=source.source_name,
                    document_reference=f"{source.report_title} ({source.fiscal_year})",
                    source_url=source.source_url,
                    publication_date=source.publication_date,
                    download_date=today_iso,
                    ingestion_status="manual_upload_required"
                    if status == "manual_upload_required"
                    else "download_failed",
                    download_note=reason,
                )
            )
    return rec


def _extract_processed_pages_and_offsets(
    existing_doc: Optional[CompanyDocumentRecord],
    processed_json_path: Path,
) -> Tuple[int, int, int, List[CompanyChunkRecord]]:
    """Inspect existing processed JSON & DB note to find last processed page and chunk ID offsets."""
    existing_chunks: List[CompanyChunkRecord] = []
    max_chunk_page = 0
    max_parent_num = 0
    max_child_num = 0

    if processed_json_path.exists():
        try:
            payload = json.loads(processed_json_path.read_text(encoding="utf-8"))
            for raw in payload.get("chunks") or []:
                rec = CompanyChunkRecord(**raw)
                existing_chunks.append(rec)
                if rec.page_end > max_chunk_page:
                    max_chunk_page = rec.page_end
                m_p = re.search(r"#(?:tp|p)(\d+)$", rec.chunk_id)
                if m_p:
                    max_parent_num = max(max_parent_num, int(m_p.group(1)))
                m_c = re.search(r"#(?:t|c)(\d+)$", rec.chunk_id)
                if m_c:
                    max_child_num = max(max_child_num, int(m_c.group(1)))
        except Exception as exc:
            logger.warning("Could not parse existing chunks JSON %s: %s", processed_json_path, exc)

    note_pages = 0
    if existing_doc and existing_doc.download_note:
        m_note = re.search(r"Processed\s+(\d+)\s+of\s+\d+\s+pages", existing_doc.download_note)
        if m_note:
            note_pages = int(m_note.group(1))

    return max(note_pages, max_chunk_page), max_parent_num, max_child_num, existing_chunks


def ingest_company_pdf_idempotently(
    rag: CompanyRAG,
    db: CompanyDatabase,
    pdf_path: Union[str, Path],
    *,
    symbol: str,
    company_name: str,
    title: str,
    doc_type: str = "Annual Report",
    fiscal_year: str = "FY2025",
    reporting_period: Optional[str] = None,
    source_name: Optional[str] = None,
    source_url: Optional[str] = None,
    publication_date: Optional[str] = None,
    download_date: Optional[str] = None,
    processed_dir: Optional[Union[str, Path]] = None,
    max_pages: Optional[int] = None,
    force_reindex: bool = False,
    chunk_size: int = 480,
    chunk_overlap: int = 60,
    embed_max_tokens: int = 360,
    skip_decorative: bool = False,
    priority_dense_only: bool = False,
) -> Dict[str, Any]:
    """Ingest and index a local company PDF idempotently, resuming partial page progress."""
    path_obj = Path(pdf_path)
    if not path_obj.exists() or not path_obj.is_file():
        return {"success": False, "error": f"PDF file not found: {pdf_path}"}

    with pymupdf.open(path_obj) as pdf_doc:
        pdf_total_pages = len(pdf_doc)
    target_end_page = (
        pdf_total_pages if max_pages is None else min(max_pages, pdf_total_pages)
    )

    norm_sym = symbol.strip().upper()
    norm_fy = fiscal_year.strip().upper()
    doc_id = make_stable_company_doc_id(norm_sym, norm_fy, title)
    sha = compute_file_sha256(path_obj)
    today_iso = download_date or date.today().isoformat()

    proc_out = (
        Path(processed_dir)
        if processed_dir is not None
        else Path(settings.company_data_dir) / "processed"
    )
    processed_json_path = proc_out / f"{doc_id}_chunks.json"

    existing_docs = {d.doc_id: d for d in db.get_documents(norm_sym)}
    existing_doc = existing_docs.get(doc_id)
    has_indexed_chunks = any(
        (c.get("doc_id") or c.get("metadata", {}).get("doc_id")) == doc_id
        for c in (getattr(rag.bm25_indexer, "chunks", None) or [])
    )

    previously_processed_pages = 0
    parent_offset = 0
    child_offset = 0
    prior_chunks: List[CompanyChunkRecord] = []

    if (
        not force_reindex
        and existing_doc is not None
        and existing_doc.file_sha256 == sha
        and existing_doc.ingestion_status == "downloaded_and_indexed"
        and has_indexed_chunks
    ):
        (
            previously_processed_pages,
            parent_offset,
            child_offset,
            prior_chunks,
        ) = _extract_processed_pages_and_offsets(existing_doc, processed_json_path)

        if previously_processed_pages >= target_end_page:
            return {
                "success": True,
                "resumed": True,
                "skipped": True,
                "doc_id": doc_id,
                "file_sha256": sha,
                "pages_previously_indexed": previously_processed_pages,
                "additional_pages_processed": 0,
                "total_pages": pdf_total_pages,
                "pages_processed": target_end_page,
                "vectors_computed": 0,
                "cache_hits": 0,
                "document": existing_doc,
            }

    resume_start_page = (
        previously_processed_pages + 1
        if 0 < previously_processed_pages < target_end_page
        else 1
    )
    pages_to_process = target_end_page - (resume_start_page - 1)

    doc_rec, new_chunks, proc_stats = process_company_pdf(
        path_obj,
        symbol=norm_sym,
        company_name=company_name,
        title=title,
        doc_type=doc_type,
        fiscal_year=norm_fy,
        reporting_period=reporting_period,
        doc_id=doc_id,
        source_name=source_name,
        source_url=source_url,
        start_page=resume_start_page,
        max_pages=pages_to_process,
        parent_offset=parent_offset,
        child_offset=child_offset,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        embed_max_tokens=embed_max_tokens,
        skip_decorative=skip_decorative,
        priority_dense_only=priority_dense_only,
    )

    # Deduplicate newly extracted chunks cleanly by chunk_id
    dedup_new_by_id: Dict[str, CompanyChunkRecord] = {}
    for ch in new_chunks:
        dedup_new_by_id[ch.chunk_id] = ch
    unique_new_chunks = list(dedup_new_by_id.values())

    # Merge prior chunks + newly extracted chunks cleanly without duplicating chunk_ids
    merged_by_id: Dict[str, CompanyChunkRecord] = {}
    for ch in prior_chunks:
        merged_by_id[ch.chunk_id] = ch
    for ch in unique_new_chunks:
        merged_by_id[ch.chunk_id] = ch
    merged_chunks = list(merged_by_id.values())

    bm25_pages_set = set()
    dense_pages_set = set()
    for ch in merged_chunks:
        if ch.is_parent:
            continue
        p_rng = range(max(1, ch.page_start), max(ch.page_start, ch.page_end) + 1)
        bm25_pages_set.update(p_rng)
        if not bool((ch.metadata or {}).get("skip_dense")):
            dense_pages_set.update(p_rng)

    bm25_pages_cnt = len(bm25_pages_set)
    dense_pages_cnt = len(dense_pages_set)
    if target_end_page < pdf_total_pages:
        cov_type = "partial"
    elif (skip_decorative or priority_dense_only) and (
        dense_pages_cnt < pdf_total_pages or bm25_pages_cnt < pdf_total_pages
    ):
        cov_type = "selective_priority" if dense_pages_cnt > 0 else "bm25_only"
    else:
        cov_type = "full"

    base_note = (
        f"Processed {target_end_page} of {pdf_total_pages} pages."
        if resume_start_page == 1
        else f"Processed {target_end_page} of {pdf_total_pages} pages (resumed pages {resume_start_page}-{target_end_page})."
    )
    if cov_type != "full":
        note = (
            f"{base_note} Indexed {bm25_pages_cnt} substantive pages in keyword search and "
            f"{dense_pages_cnt} priority business/risk/financial pages in semantic search."
        )
    else:
        note = base_note

    enriched_doc = doc_rec.model_copy(
        update={
            "publication_date": publication_date,
            "download_date": today_iso,
            "ingestion_status": "downloaded_and_indexed",
            "file_sha256": sha,
            "page_count": pdf_total_pages,
            "bm25_pages_indexed": bm25_pages_cnt,
            "dense_pages_indexed": dense_pages_cnt,
            "coverage_type": cov_type,
            "download_note": note,
        }
    )

    saved_json = save_company_processed_chunks(enriched_doc, merged_chunks, proc_out)

    if db.get_company(norm_sym) is not None:
        db.upsert_document(enriched_doc)

    # Index newly added chunks incrementally (BM25 merges by chunk_id; Qdrant resume + SHA-256 cache skip recomputation)
    idx_stats = rag.index_chunks(unique_new_chunks, persist_bm25=True)
    if cov_type == "selective_priority" and not idx_stats.get("dense_indexed") and dense_pages_cnt > 0:
        # Check if dense indexing actually failed (e.g. lock/offline); reflect bm25_only honestly if so
        if idx_stats.get("dense_error"):
            enriched_doc = enriched_doc.model_copy(
                update={
                    "dense_pages_indexed": 0,
                    "coverage_type": "bm25_only",
                    "download_note": f"{base_note} Indexed {bm25_pages_cnt} pages in keyword search (semantic search pending).",
                }
            )
            if db.get_company(norm_sym) is not None:
                db.upsert_document(enriched_doc)
    elif cov_type == "full" and idx_stats.get("dense_error"):
        enriched_doc = enriched_doc.model_copy(
            update={
                "bm25_pages_indexed": bm25_pages_cnt,
                "dense_pages_indexed": 0,
                "coverage_type": "bm25_only",
                "download_note": f"{base_note} Indexed {bm25_pages_cnt} pages in keyword search (semantic search pending).",
            }
        )
        if db.get_company(norm_sym) is not None:
            db.upsert_document(enriched_doc)
    return {
        "success": True,
        "resumed": resume_start_page > 1,
        "skipped": False,
        "doc_id": doc_id,
        "file_sha256": sha,
        "processed_path": str(saved_json),
        "pages_previously_indexed": previously_processed_pages,
        "additional_pages_processed": proc_stats.get("pages_processed", 0),
        "document": enriched_doc,
        **proc_stats,
        "total_doc_chunks": len(merged_chunks),
        **idx_stats,
    }


def save_acquisition_manifest(
    records: List[AcquisitionRecord],
    manifest_path: Optional[Union[str, Path]] = None,
) -> Path:
    out = (
        Path(manifest_path)
        if manifest_path is not None
        else Path(settings.company_data_dir) / "acquisition_manifest.json"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps([r.model_dump() for r in records], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return out
