"""FastAPI router and synchronous handler functions for Deep Company Analysis (/company/*).

Kept strictly independent from regulatory handlers in src/api/router.py so
existing RBI/SEBI/IRDAI search, citations, and withdrawn safeguards remain unchanged.
"""

import base64
import logging
from pathlib import Path
import re
import threading
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse

from config import settings
from src.api.company_models import (
    CompanyAnalyzeRequest,
    CompanyAskRequest,
    CompanyDocumentUploadResponse,
    CompanyFinancialsResponse,
    CompanyManualPdfUploadRequest,
    CompanyProfileResponse,
    CompanySearchResponse,
)
from src.api.dependencies import (
    get_company_db,
    get_company_rag,
    get_company_report_builder,
    get_generator,
)
from src.company.acquisition import ingest_company_pdf_idempotently
from src.company.company_rag import CompanyRAG
from src.company.database import CompanyDatabase
from src.company.financial_engine import analyze_financials
from src.company.models import (
    CompanyDataAvailability,
    CompanyIntelligenceReport,
    CompanyRAGAnswer,
)
from src.company.report_builder import (
    CompanyReportBuilder,
    filter_statements_by_year_range,
    normalize_company_symbol,
    parse_fiscal_year_number,
)
from src.generation.generator import RegulatoryGenerator

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/company", tags=["Company Analysis"])
_company_rag_lock = threading.Lock()


def handle_company_search(
    q: Optional[str],
    db: CompanyDatabase,
    limit: int = 20,
    offset: int = 0,
    sector: Optional[str] = None,
) -> CompanySearchResponse:
    if q is not None and not q.strip():
        raise HTTPException(
            status_code=422,
            detail="Search query parameter 'q' must not be blank.",
        )
    cleaned = (q or "").strip()
    bounded_limit = min(100, max(1, int(limit)))
    bounded_offset = max(0, int(offset))
    matches, total_matching = db.search_catalogue(
        query=cleaned or None,
        limit=bounded_limit,
        offset=bounded_offset,
        sector=sector,
    )
    return CompanySearchResponse(
        query=cleaned,
        total=len(matches),
        total_matching=total_matching,
        offset=bounded_offset,
        limit=bounded_limit,
        has_more=(bounded_offset + len(matches)) < total_matching,
        sectors=db.list_sectors(),
        results=matches,
    )


def handle_company_profile(
    symbol: str,
    db: CompanyDatabase,
) -> CompanyProfileResponse:
    try:
        norm = normalize_company_symbol(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    profile = db.get_company(norm)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Company '{norm}' was not found.",
        )

    docs = db.get_documents(norm)
    anns = db.get_announcements(norm, limit=20)
    acq_logs = db.get_acquisition_logs(norm)
    avail = profile.data_availability or CompanyDataAvailability(
        profile_available=True,
        financial_data_available=False,
        annual_reports_indexed=len(docs) > 0,
        announcements_available=len(anns) > 0,
        indexed_documents_count=len(docs),
        announcements_count=len(anns),
    )
    return CompanyProfileResponse(
        profile=profile,
        data_availability=avail,
        available_documents=docs,
        announcements=anns,
        acquisition_logs=acq_logs,
    )


def handle_company_financials(
    symbol: str,
    db: CompanyDatabase,
    statement_type: Literal["consolidated", "standalone"] = "consolidated",
    start_year: Optional[str] = None,
    end_year: Optional[str] = None,
    years: int = 5,
) -> CompanyFinancialsResponse:
    try:
        norm = normalize_company_symbol(symbol)
        raw_stmts = db.get_financial_statements(
            norm,
            statement_type=statement_type,
            limit_years=15,
            include_unverified=False,
        )
        all_stmts = db.get_financial_statements(
            norm,
            statement_type=statement_type,
            limit_years=15,
            include_unverified=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    profile = db.get_company(norm)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Company '{norm}' was not found.",
        )

    is_bank = "bank" in (profile.sector + " " + profile.industry).lower()
    needs_review_stmts = [
        s for s in all_stmts if getattr(s, "validation_status", "verified") != "verified"
    ]

    try:
        filtered, range_label = filter_statements_by_year_range(
            raw_stmts,
            start_year=start_year,
            end_year=end_year,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    if start_year is None and end_year is None:
        bounded_years = min(15, max(1, int(years)))
        filtered = filtered[-bounded_years:]

    trends = analyze_financials(filtered, is_banking_entity=is_bank)
    missing_warnings: list[str] = []
    if not filtered:
        missing_warnings.append(
            f"No verified {statement_type} financial statements found for {norm}"
            + (f" in range {range_label}." if range_label else ".")
        )
    else:
        for r in trends.yearly_ratios:
            if r.missing_inputs:
                missing_warnings.append(
                    f"{r.fiscal_year}: omitted/uncomputable ratios — {', '.join(r.missing_inputs)}"
                )

    if needs_review_stmts:
        missing_warnings.append(
            f"{len(needs_review_stmts)} {statement_type} statement(s) awaiting validation review were excluded from authoritative ratios."
        )

    limitations = [
        "All financial figures come from official company filings. Information not found in the reviewed reports has not been estimated.",
        "Only verified figures from official company filings are used to calculate financial ratios and trends.",
        "Financial ratios and growth rates are calculated directly from the reported filing numbers.",
    ]

    return CompanyFinancialsResponse(
        symbol=norm,
        company_name=profile.name,
        statement_type=statement_type,
        fiscal_years_requested=range_label,
        statements=filtered,
        needs_review_statements=needs_review_stmts,
        trends=trends,
        missing_data_warnings=missing_warnings,
        source_limitations=limitations,
    )


def handle_company_ask(
    symbol: str,
    body: CompanyAskRequest,
    db: CompanyDatabase,
    rag: CompanyRAG,
    generator: Optional[RegulatoryGenerator] = None,
) -> CompanyRAGAnswer:
    try:
        norm = normalize_company_symbol(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if body.fiscal_year:
        try:
            parse_fiscal_year_number(body.fiscal_year)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    profile = db.get_company(norm)
    has_indexed_for_symbol = any(
        (c.get("metadata", {}).get("symbol") or c.get("symbol", "")).upper() == norm
        for c in (getattr(rag.bm25_indexer, "chunks", None) or [])
    )
    if profile is None and not has_indexed_for_symbol:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Company '{norm}' was not found.",
        )

    try:
        with _company_rag_lock:
            return rag.answer_question(
                body.question,
                symbol=norm,
                fiscal_year=body.fiscal_year,
                doc_type=body.doc_type,
                top_k=body.top_k,
                generator=generator,
            )
    except Exception as exc:
        logger.error("Company Q&A failed for %s: %s", norm, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Company document query error: {type(exc).__name__} — {exc}",
        )


def handle_company_analyze(
    symbol: str,
    body: CompanyAnalyzeRequest,
    builder: CompanyReportBuilder,
) -> CompanyIntelligenceReport:
    try:
        with _company_rag_lock:
            return builder.build_report(
                symbol,
                statement_type=body.statement_type,
                start_year=body.start_year,
                end_year=body.end_year,
                focus_question=body.focus_question,
                top_k_evidence=body.top_k_evidence,
                include_ai_summary=body.include_ai_summary,
            )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        logger.error("Company analysis failed for %s: %s", symbol, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Company analysis service error: {type(exc).__name__} — {exc}",
        )


@router.get("/search", response_model=CompanySearchResponse)
def search_companies(
    q: Optional[str] = Query(
        default=None,
        description="Optional search query (company name, NSE symbol, BSE code, ISIN, or sector). Omit to browse catalogue.",
    ),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sector: Optional[str] = Query(default=None, description="Optional sector filter."),
    db: CompanyDatabase = Depends(get_company_db),
) -> CompanySearchResponse:
    """Search or browse Indian listed companies by name, NSE symbol, BSE code, ISIN, or sector."""
    return handle_company_search(
        q=q,
        db=db,
        limit=limit,
        offset=offset,
        sector=sector,
    )


@router.get("/{symbol}/profile", response_model=CompanyProfileResponse)
def get_company_profile(
    symbol: str,
    db: CompanyDatabase = Depends(get_company_db),
) -> CompanyProfileResponse:
    """Retrieve company identification, overview, available documents, and announcements."""
    return handle_company_profile(symbol=symbol, db=db)


@router.get("/{symbol}/financials", response_model=CompanyFinancialsResponse)
def get_company_financials(
    symbol: str,
    statement_type: Literal["consolidated", "standalone"] = Query(default="consolidated"),
    start_year: Optional[str] = Query(default=None, description="Optional start fiscal year (e.g., FY2021)."),
    end_year: Optional[str] = Query(default=None, description="Optional end fiscal year (e.g., FY2025)."),
    years: int = Query(default=5, ge=1, le=15),
    db: CompanyDatabase = Depends(get_company_db),
) -> CompanyFinancialsResponse:
    """Retrieve verified multi-year financial statements and Python-computed ratios."""
    return handle_company_financials(
        symbol=symbol,
        db=db,
        statement_type=statement_type,
        start_year=start_year,
        end_year=end_year,
        years=years,
    )


@router.post("/{symbol}/ask", response_model=CompanyRAGAnswer)
def ask_company_documents(
    symbol: str,
    body: CompanyAskRequest,
    db: CompanyDatabase = Depends(get_company_db),
    rag: CompanyRAG = Depends(get_company_rag),
    generator: RegulatoryGenerator = Depends(get_generator),
) -> CompanyRAGAnswer:
    """Answer questions grounded strictly in a specific company's indexed filings."""
    return handle_company_ask(
        symbol=symbol,
        body=body,
        db=db,
        rag=rag,
        generator=generator,
    )


@router.post("/{symbol}/analyze", response_model=CompanyIntelligenceReport)
def analyze_company(
    symbol: str,
    body: CompanyAnalyzeRequest,
    builder: CompanyReportBuilder = Depends(get_company_report_builder),
) -> CompanyIntelligenceReport:
    """Generate a source-backed Deep Company Analysis report combining metrics and document evidence."""
    return handle_company_analyze(symbol=symbol, body=body, builder=builder)


_MAX_MANUAL_PDF_BYTES = 50 * 1024 * 1024


def handle_company_document_upload(
    symbol: str,
    body: CompanyManualPdfUploadRequest,
    db: CompanyDatabase,
    rag: CompanyRAG,
    raw_dir: Optional[Path] = None,
    processed_dir: Optional[Path] = None,
) -> CompanyDocumentUploadResponse:
    """Validate and idempotently ingest a manually uploaded official company PDF."""
    try:
        norm = normalize_company_symbol(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    profile = db.get_company(norm)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Company '{norm}' was not found.",
        )

    try:
        raw_bytes = base64.b64decode(body.content_base64.encode("ascii"), validate=True)
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid base64 PDF payload.")

    if len(raw_bytes) > _MAX_MANUAL_PDF_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded PDF exceeds 50 MB size limit.")
    if not raw_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="Uploaded file is not a valid PDF document.")

    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(body.filename).name) or f"{norm}_{body.fiscal_year}.pdf"
    if not safe_name.lower().endswith(".pdf"):
        safe_name = f"{safe_name}.pdf"

    target_dir = raw_dir if raw_dir is not None else Path(settings.company_data_dir) / "raw_pdfs" / norm
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / safe_name
    target_path.write_bytes(raw_bytes)

    with _company_rag_lock:
        result = ingest_company_pdf_idempotently(
            rag,
            db,
            target_path,
            symbol=norm,
            company_name=profile.name,
            title=body.title.strip(),
            doc_type=body.doc_type.strip(),
            fiscal_year=body.fiscal_year,
            reporting_period=body.reporting_period,
            source_name=body.source_name,
            source_url=body.source_url,
            processed_dir=processed_dir,
        )

    if not result.get("success"):
        raise HTTPException(
            status_code=422,
            detail=result.get("error") or "Failed to parse and index uploaded PDF.",
        )

    return CompanyDocumentUploadResponse(
        success=True,
        resumed=bool(result.get("resumed", False)),
        skipped=bool(result.get("skipped", False)),
        doc_id=str(result["doc_id"]),
        file_sha256=str(result["file_sha256"]),
        document=result["document"],
        pages_processed=int(result.get("pages_processed", 0)),
        child_chunks=int(result.get("child_chunks", 0)),
    )


@router.post("/{symbol}/documents/upload", response_model=CompanyDocumentUploadResponse)
def upload_company_document(
    symbol: str,
    body: CompanyManualPdfUploadRequest,
    db: CompanyDatabase = Depends(get_company_db),
    rag: CompanyRAG = Depends(get_company_rag),
) -> CompanyDocumentUploadResponse:
    """Manually upload and index an official company PDF when automated IR portal fetch is blocked."""
    return handle_company_document_upload(symbol=symbol, body=body, db=db, rag=rag)


_PDF_CHUNK_BYTES = 64 * 1024
_RANGE_HEADER_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def _resolve_registered_company_pdf(
    doc_id: str,
    db: CompanyDatabase,
    raw_dir: Optional[Path] = None,
) -> tuple[object, Path]:
    """Resolve a registered company document to a verified PDF inside data/company/raw_pdfs."""
    cleaned_id = (doc_id or "").strip()
    if not cleaned_id or len(cleaned_id) > 180 or "/" in cleaned_id or "\\" in cleaned_id:
        raise HTTPException(status_code=400, detail="Invalid company document ID.")

    doc = db.get_document(cleaned_id)
    if doc is None:
        raise HTTPException(
            status_code=404,
            detail=f"Document '{cleaned_id}' is not registered in company records.",
        )
    if not doc.file_path:
        raise HTTPException(
            status_code=404,
            detail=f"No local PDF file is available for '{doc.title}'.",
        )

    allowed_root = (
        raw_dir if raw_dir is not None else Path(settings.company_data_dir) / "raw_pdfs"
    ).resolve()
    normalized_rel = doc.file_path.replace("\\", "/")
    raw_candidate = Path(normalized_rel)
    resolved_path = (
        raw_candidate.resolve()
        if raw_candidate.is_absolute()
        else (Path(settings.base_dir) / raw_candidate).resolve()
    )

    if not resolved_path.is_relative_to(allowed_root):
        raise HTTPException(
            status_code=403,
            detail="Access denied: resolved document path is outside the company raw-PDF directory.",
        )
    if not resolved_path.is_file() or resolved_path.suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=404,
            detail=f"Original PDF file could not be found on disk for '{doc.title}'.",
        )

    return doc, resolved_path


def _parse_byte_range(range_header: str, file_size: int) -> tuple[int, int]:
    """Parse an HTTP single byte-range header; raises HTTPException(416) when invalid."""
    match = _RANGE_HEADER_RE.fullmatch(range_header.strip())
    if not match or file_size <= 0:
        raise HTTPException(
            status_code=416,
            detail="Invalid byte range requested.",
            headers={"Content-Range": f"bytes */{file_size}"},
        )
    start_s, end_s = match.group(1), match.group(2)
    if not start_s and not end_s:
        raise HTTPException(
            status_code=416,
            detail="Empty byte range requested.",
            headers={"Content-Range": f"bytes */{file_size}"},
        )
    if not start_s:
        suffix_len = int(end_s)
        if suffix_len <= 0:
            raise HTTPException(
                status_code=416,
                detail="Suffix length must be positive.",
                headers={"Content-Range": f"bytes */{file_size}"},
            )
        start = max(0, file_size - suffix_len)
        end = file_size - 1
    else:
        start = int(start_s)
        end = int(end_s) if end_s else file_size - 1

    if start >= file_size or end < start:
        raise HTTPException(
            status_code=416,
            detail="Requested byte range is outside file bounds.",
            headers={"Content-Range": f"bytes */{file_size}"},
        )
    end = min(end, file_size - 1)
    return start, end


def _iter_file_range(file_path: Path, start: int, end: int):
    remaining = end - start + 1
    with file_path.open("rb") as fh:
        fh.seek(start)
        while remaining > 0:
            chunk = fh.read(min(_PDF_CHUNK_BYTES, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def _safe_pdf_filename(doc_id: str, page: Optional[int] = None) -> str:
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", doc_id).strip("_") or "company_report"
    return f"{base}_page_{page}.pdf" if page is not None else f"{base}.pdf"


def handle_company_document_pdf(
    doc_id: str,
    db: CompanyDatabase,
    *,
    request: Optional[Request] = None,
    page: Optional[int] = None,
    raw_dir: Optional[Path] = None,
) -> Response:
    """Serve a registered company PDF (full with byte ranges, or an exact single-page slice)."""
    doc, resolved_path = _resolve_registered_company_pdf(doc_id, db, raw_dir=raw_dir)
    disposition_name = _safe_pdf_filename(doc.doc_id, page=page)

    if page is not None:
        import pymupdf as fitz

        with fitz.open(resolved_path) as src_pdf:
            total_pages = len(src_pdf)
            if page < 1 or page > total_pages:
                raise HTTPException(
                    status_code=422,
                    detail=f"Requested page {page} is outside document range 1–{total_pages}.",
                )
            single_pdf = fitz.open()
            single_pdf.insert_pdf(src_pdf, from_page=page - 1, to_page=page - 1)
            pdf_bytes = single_pdf.tobytes()
            single_pdf.close()

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{disposition_name}"',
                "Content-Length": str(len(pdf_bytes)),
                "Cache-Control": "private, max-age=300",
                "X-Total-Pages": str(total_pages),
                "X-Page-Number": str(page),
            },
        )

    file_size = resolved_path.stat().st_size
    range_header = request.headers.get("range") if request is not None else None
    common_headers = {
        "Accept-Ranges": "bytes",
        "Content-Disposition": f'inline; filename="{disposition_name}"',
        "Cache-Control": "private, max-age=300",
    }

    if range_header:
        start, end = _parse_byte_range(range_header, file_size)
        content_len = end - start + 1
        return StreamingResponse(
            _iter_file_range(resolved_path, start, end),
            status_code=206,
            media_type="application/pdf",
            headers={
                **common_headers,
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Content-Length": str(content_len),
            },
        )

    return StreamingResponse(
        _iter_file_range(resolved_path, 0, file_size - 1),
        status_code=200,
        media_type="application/pdf",
        headers={
            **common_headers,
            "Content-Length": str(file_size),
        },
    )


def handle_company_document_page_preview(
    doc_id: str,
    page_number: int,
    db: CompanyDatabase,
    *,
    dpi: int = 144,
    raw_dir: Optional[Path] = None,
) -> Response:
    """Render an exact original annual-report PDF page to PNG while preserving full layout."""
    import pymupdf as fitz

    _, resolved_path = _resolve_registered_company_pdf(doc_id, db, raw_dir=raw_dir)
    with fitz.open(resolved_path) as src_pdf:
        total_pages = len(src_pdf)
        if page_number < 1 or page_number > total_pages:
            raise HTTPException(
                status_code=422,
                detail=f"Requested page {page_number} is outside document range 1–{total_pages}.",
            )
        pix = src_pdf[page_number - 1].get_pixmap(dpi=dpi, alpha=False)
        png_bytes = pix.tobytes("png")

    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={
            "Content-Length": str(len(png_bytes)),
            "Cache-Control": "private, max-age=600",
            "X-Total-Pages": str(total_pages),
            "X-Page-Number": str(page_number),
        },
    )


@router.get("/documents/{doc_id}/pdf")
def get_company_document_pdf(
    doc_id: str,
    request: Request,
    page: Optional[int] = Query(default=None, ge=1, description="Optional 1-based page slice"),
    db: CompanyDatabase = Depends(get_company_db),
) -> Response:
    """Serve a registered official company PDF inline (supports HTTP byte ranges and single-page view)."""
    return handle_company_document_pdf(doc_id=doc_id, db=db, request=request, page=page)


@router.get("/documents/{doc_id}/pages/{page_number}/preview")
def get_company_document_page_preview(
    doc_id: str,
    page_number: int,
    dpi: int = Query(default=144, ge=72, le=220),
    db: CompanyDatabase = Depends(get_company_db),
) -> Response:
    """Serve a crisp rendered image of an exact original company PDF page."""
    if page_number < 1:
        raise HTTPException(status_code=422, detail="Page number must be >= 1.")
    return handle_company_document_page_preview(
        doc_id=doc_id,
        page_number=page_number,
        db=db,
        dpi=dpi,
    )
