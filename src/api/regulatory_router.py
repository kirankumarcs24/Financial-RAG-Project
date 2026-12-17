"""FastAPI router and handlers for Regulatory Source Management & User-Uploaded PDFs (/regulatory/*).

Strictly isolates:
1. Public catalog (`/regulatory/sources`) and ephemeral user-uploaded PDFs (`/regulatory/user-docs/*`,
   in-memory only, explicitly labeled `source_origin="user_uploaded"` / `status="user_provided"`).
2. Admin-gated official corpus ingestion (`/regulatory/admin/*`, guarded by `REGULATORY_ADMIN_KEY`
   via `X-Admin-Key` header using constant-time comparison).
"""

from __future__ import annotations

import base64
from email.parser import BytesParser
from email.policy import default as email_default_policy
import hmac
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from config import settings
from src.api.dependencies import (
    get_regulatory_registry,
    get_retriever,
    get_user_reg_doc_store,
)
from src.regulatory.ingestion_pipeline import (
    RegulatoryIngestionError,
    download_official_pdf,
    ingest_official_regulatory_pdf,
)
from src.regulatory.source_registry import (
    ALLOWED_OFFICIAL_DOMAINS,
    APPROVED_OFFICIAL_PORTAL_LINKS,
    SUPPORTED_DOC_TYPES_BY_REGULATOR,
    RegulatorySourceRegistry,
)
from src.regulatory.user_doc_store import (
    InMemoryUserRegDocStore,
    UserRegulatoryDocNotFoundError,
    UserRegulatoryDocValidationError,
)
from src.retrieval.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/regulatory", tags=["Regulatory Sources & Admin"])


class UserRegDocUploadJsonRequest(BaseModel):
    """JSON/base64 fallback payload for uploading a temporary regulatory PDF in memory."""

    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1)
    title: Optional[str] = Field(default=None, max_length=300)


class AdminUploadPdfJsonRequest(BaseModel):
    """JSON/base64 payload for admin ingestion of an official regulatory PDF."""

    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1)
    title: str = Field(min_length=2, max_length=400)
    regulator: str = Field(min_length=2, max_length=20)
    doc_type: str = Field(default="circular", min_length=2, max_length=60)
    source_url: Optional[str] = None
    publication_date: Optional[str] = None
    effective_date: Optional[str] = None
    last_updated_date: Optional[str] = None
    reference_number: Optional[str] = None
    version: Optional[str] = None
    status: str = "active"
    superseded_by: Optional[str] = None
    amends_doc_id: Optional[str] = None
    supersedes_doc_id: Optional[str] = None
    doc_id: Optional[str] = None


class AdminImportUrlRequest(BaseModel):
    """Request body for admin URL import from an approved RBI/SEBI/IRDAI domain."""

    url: str = Field(min_length=10, max_length=2000)
    regulator: str = Field(min_length=2, max_length=20)
    doc_type: str = Field(default="circular", min_length=2, max_length=60)
    title: Optional[str] = Field(default=None, max_length=400)
    publication_date: Optional[str] = None
    effective_date: Optional[str] = None
    last_updated_date: Optional[str] = None
    reference_number: Optional[str] = None
    version: Optional[str] = None
    status: str = "active"
    superseded_by: Optional[str] = None
    amends_doc_id: Optional[str] = None
    supersedes_doc_id: Optional[str] = None
    doc_id: Optional[str] = None


def verify_admin_key(x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key")) -> None:
    """Validate admin API access via constant-time comparison against REGULATORY_ADMIN_KEY."""
    configured = (settings.regulatory_admin_key or os.getenv("REGULATORY_ADMIN_KEY", "") or "").strip()
    if not configured:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authorised source management is locked until REGULATORY_ADMIN_KEY is configured on the server.",
        )
    if not x_admin_key or not hmac.compare_digest(x_admin_key.strip(), configured):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing admin access key.",
        )


def _sanitize_public_source(rec_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Strip internal filesystem paths/errors before exposing catalog entries publicly."""
    proc_status = str(rec_dict.get("processing_status") or "pending")
    return {
        "doc_id": rec_dict.get("doc_id"),
        "title": rec_dict.get("title"),
        "regulator": rec_dict.get("regulator"),
        "doc_type": rec_dict.get("doc_type"),
        "source_origin": rec_dict.get("source_origin"),
        "source_url": rec_dict.get("source_url"),
        "publication_date": rec_dict.get("publication_date"),
        "effective_date": rec_dict.get("effective_date"),
        "last_updated_date": rec_dict.get("last_updated_date"),
        "reference_number": rec_dict.get("reference_number"),
        "version": rec_dict.get("version"),
        "status": rec_dict.get("status"),
        "superseded_by": rec_dict.get("superseded_by"),
        "amends_doc_id": rec_dict.get("amends_doc_id"),
        "page_count": rec_dict.get("page_count", 0),
        "child_chunk_count": rec_dict.get("child_chunk_count", 0),
        "chunk_count": rec_dict.get("child_chunk_count", 0),
        "indexed": proc_status == "indexed",
        "processing_status": proc_status,
    }


def _approved_domains_flat() -> List[str]:
    return sorted({dom for doms in ALLOWED_OFFICIAL_DOMAINS.values() for dom in doms})


def _parse_multipart_fields(content_type: str, body_bytes: bytes) -> Tuple[Optional[bytes], Optional[str], Dict[str, str]]:
    """Parse multipart/form-data safely using stdlib email parser without python-multipart."""
    raw_msg = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1") + body_bytes
    msg = BytesParser(policy=email_default_policy).parsebytes(raw_msg)
    if not msg.is_multipart():
        raise HTTPException(status_code=422, detail="Expected multipart/form-data payload.")

    file_bytes: Optional[bytes] = None
    filename: Optional[str] = None
    fields: Dict[str, str] = {}

    for part in msg.iter_parts():
        field_name = part.get_param("name", header="content-disposition")
        part_filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if field_name == "file" or part_filename:
            file_bytes = payload
            filename = part_filename or "uploaded_document.pdf"
        elif field_name:
            fields[str(field_name)] = payload.decode("utf-8", errors="ignore").strip()

    return file_bytes, filename, fields


def handle_list_public_sources(
    registry: RegulatorySourceRegistry,
    *,
    regulator: Optional[str] = None,
    status_filter: Optional[str] = None,
    doc_type: Optional[str] = None,
    include_unindexed: bool = False,
) -> Dict[str, Any]:
    """Return official regulatory sources for Library & Query UI without admin details."""
    records = registry.list_sources(
        regulator=regulator,
        status=status_filter,
        doc_type=doc_type,
        indexed_only=not include_unindexed,
    )
    return {
        "sources": [_sanitize_public_source(r.model_dump()) for r in records],
        "summary": registry.summary_counts(),
        "supported_doc_types": SUPPORTED_DOC_TYPES_BY_REGULATOR,
        "approved_domains": _approved_domains_flat(),
        "portal_links": APPROVED_OFFICIAL_PORTAL_LINKS,
    }


def handle_user_doc_upload_bytes(
    *,
    raw_bytes: bytes,
    filename: str,
    store: InMemoryUserRegDocStore,
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """Process a temporary user-uploaded regulatory PDF strictly in memory."""
    try:
        session = store.create_from_pdf(raw_bytes, filename, title_hint=title)
    except UserRegulatoryDocValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    return {
        "success": True,
        "user_doc_id": session.user_doc_id,
        "filename": session.filename,
        "title": session.title,
        "page_count": session.page_count,
        "chunk_count": len(session.child_chunks),
        "source_origin": "user_uploaded",
        "status": "user_provided",
        "notice": (
            "Uploaded in memory for this session only. This file is labeled as a user-provided "
            "document and is never merged into the verified official RBI/SEBI/IRDAI corpus."
        ),
    }


def handle_user_doc_delete(user_doc_id: str, store: InMemoryUserRegDocStore) -> Dict[str, Any]:
    deleted = store.delete_session(user_doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Uploaded regulatory document session not found.")
    return {"success": True, "deleted": True, "user_doc_id": user_doc_id}


def _build_ingest_response(result: Dict[str, Any]) -> Any:
    rec = result.get("record")
    rec_dict = rec.model_dump() if hasattr(rec, "model_dump") else rec
    if result.get("duplicate_skipped"):
        existing_id = rec_dict.get("doc_id") if isinstance(rec_dict, dict) else None
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "detail": str(result.get("message") or f"Duplicate source detected ({existing_id})."),
                "duplicate": True,
                "existing_doc_id": existing_id,
                "source": rec_dict,
            },
        )
    return {
        "success": bool(result.get("success", True)),
        "status": "indexed",
        "doc_id": rec_dict.get("doc_id") if isinstance(rec_dict, dict) else None,
        "title": rec_dict.get("title") if isinstance(rec_dict, dict) else None,
        "child_chunks": result.get("new_child_chunks", 0),
        "bm25_total_chunks": result.get("bm25_total_chunks", 0),
        "source": rec_dict,
        "message": result.get("message"),
    }


@router.get("/sources")
def list_public_sources(
    regulator: Optional[str] = None,
    status: Optional[str] = None,
    doc_type: Optional[str] = None,
    include_unindexed: bool = False,
    registry: RegulatorySourceRegistry = Depends(get_regulatory_registry),
) -> Dict[str, Any]:
    """Public metadata list of official regulatory documents for Library and Query filters."""
    return handle_list_public_sources(
        registry,
        regulator=regulator,
        status_filter=status,
        doc_type=doc_type,
        include_unindexed=include_unindexed,
    )


@router.post("/user-docs/upload")
async def upload_user_regulatory_pdf(
    request: Request,
    store: InMemoryUserRegDocStore = Depends(get_user_reg_doc_store),
) -> Dict[str, Any]:
    """Upload a temporary regulatory PDF (multipart/form-data or JSON base64) strictly in memory."""
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/json" in content_type:
        payload_dict = await request.json()
        body = UserRegDocUploadJsonRequest.model_validate(payload_dict)
        try:
            raw_bytes = base64.b64decode(body.content_base64.encode("ascii"), validate=True)
        except Exception:
            raise HTTPException(status_code=422, detail="Invalid base64 PDF payload.")
        return handle_user_doc_upload_bytes(
            raw_bytes=raw_bytes,
            filename=body.filename,
            store=store,
            title=body.title,
        )

    body_bytes = await request.body()
    file_bytes, filename, fields = _parse_multipart_fields(request.headers.get("content-type") or "", body_bytes)
    if file_bytes is None:
        raise HTTPException(status_code=422, detail="No PDF file provided in multipart upload.")
    return handle_user_doc_upload_bytes(
        raw_bytes=file_bytes,
        filename=filename or "uploaded_regulatory.pdf",
        store=store,
        title=fields.get("title") or None,
    )


@router.get("/user-docs/{user_doc_id}/pdf")
def stream_user_regulatory_pdf(
    user_doc_id: str,
    store: InMemoryUserRegDocStore = Depends(get_user_reg_doc_store),
) -> Response:
    """Serve the user-uploaded regulatory PDF bytes for preview."""
    try:
        session = store.get_session(user_doc_id)
    except UserRegulatoryDocNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    return Response(
        content=session.raw_pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{session.filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.delete("/user-docs/{user_doc_id}")
def delete_user_regulatory_pdf(
    user_doc_id: str,
    store: InMemoryUserRegDocStore = Depends(get_user_reg_doc_store),
) -> Dict[str, Any]:
    """Delete an in-memory user-uploaded regulatory PDF session."""
    return handle_user_doc_delete(user_doc_id, store)


# ---------------------------------------------------------------------------
# Authorised Source Management endpoints (/regulatory/admin/*)
# ---------------------------------------------------------------------------

@router.get("/admin/sources", dependencies=[Depends(verify_admin_key)])
def admin_list_sources(
    regulator: Optional[str] = None,
    status: Optional[str] = None,
    doc_type: Optional[str] = None,
    registry: RegulatorySourceRegistry = Depends(get_regulatory_registry),
) -> Dict[str, Any]:
    """List all official sources including pending, failed, superseded, and proposed items."""
    records = registry.list_sources(
        regulator=regulator,
        status=status,
        doc_type=doc_type,
        indexed_only=False,
    )
    return {
        "sources": [r.model_dump() for r in records],
        "summary": registry.summary_counts(),
        "supported_doc_types": SUPPORTED_DOC_TYPES_BY_REGULATOR,
        "approved_domains": _approved_domains_flat(),
        "portal_links": APPROVED_OFFICIAL_PORTAL_LINKS,
    }


@router.post("/admin/upload-pdf", dependencies=[Depends(verify_admin_key)])
async def admin_upload_official_pdf(
    request: Request,
    registry: RegulatorySourceRegistry = Depends(get_regulatory_registry),
    retriever: HybridRetriever = Depends(get_retriever),
) -> Any:
    """Admin-only incremental ingestion of an official RBI/SEBI/IRDAI regulatory PDF."""
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/json" in content_type:
        body = AdminUploadPdfJsonRequest.model_validate(await request.json())
        try:
            raw_bytes = base64.b64decode(body.content_base64.encode("ascii"), validate=True)
        except Exception:
            raise HTTPException(status_code=422, detail="Invalid base64 PDF payload.")
        params = body.model_dump(exclude={"content_base64"})
        if not params.get("version"):
            params["version"] = "1.0"
    else:
        body_bytes = await request.body()
        raw_bytes, filename, fields = _parse_multipart_fields(request.headers.get("content-type") or "", body_bytes)
        if raw_bytes is None:
            raise HTTPException(status_code=422, detail="No PDF file provided in multipart upload.")
        params = {
            "filename": filename or "official_regulatory.pdf",
            "title": fields.get("title") or (filename or "Official Regulatory Document").rsplit(".", 1)[0],
            "regulator": fields.get("regulator", ""),
            "doc_type": fields.get("doc_type") or "circular",
            "source_url": fields.get("source_url") or None,
            "publication_date": fields.get("publication_date") or None,
            "effective_date": fields.get("effective_date") or None,
            "last_updated_date": fields.get("last_updated_date") or None,
            "reference_number": fields.get("reference_number") or None,
            "version": fields.get("version") or "1.0",
            "status": fields.get("status") or "active",
            "superseded_by": fields.get("superseded_by") or None,
            "amends_doc_id": fields.get("amends_doc_id") or None,
            "supersedes_doc_id": fields.get("supersedes_doc_id") or None,
            "doc_id": fields.get("doc_id") or None,
        }

    try:
        result = ingest_official_regulatory_pdf(
            raw_bytes,
            registry=registry,
            dense_indexer=getattr(retriever, "dense_indexer", None),
            live_retriever=retriever,
            **params,
        )
    except RegulatoryIngestionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    return _build_ingest_response(result)


@router.post("/admin/import-url", dependencies=[Depends(verify_admin_key)])
def admin_import_official_url(
    body: AdminImportUrlRequest,
    registry: RegulatorySourceRegistry = Depends(get_regulatory_registry),
    retriever: HybridRetriever = Depends(get_retriever),
) -> Any:
    """Admin-only download and incremental ingestion from an allowlisted official regulator URL."""
    dup = registry.find_duplicate(
        regulator=body.regulator,
        reference_number=body.reference_number,
        doc_id=body.doc_id,
    )
    if dup is not None:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "detail": f"Duplicate source detected. Already registered under doc_id '{dup.doc_id}'.",
                "duplicate": True,
                "existing_doc_id": dup.doc_id,
                "source": dup.model_dump(),
            },
        )

    try:
        raw_bytes, filename = download_official_pdf(body.url, regulator=body.regulator)
        title = body.title or filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ")
        result = ingest_official_regulatory_pdf(
            raw_bytes,
            filename=filename,
            title=title,
            regulator=body.regulator,
            doc_type=body.doc_type,
            registry=registry,
            source_url=body.url,
            publication_date=body.publication_date,
            effective_date=body.effective_date,
            last_updated_date=body.last_updated_date,
            reference_number=body.reference_number,
            version=body.version or "1.0",
            status=body.status,
            superseded_by=body.superseded_by,
            amends_doc_id=body.amends_doc_id,
            supersedes_doc_id=body.supersedes_doc_id,
            doc_id=body.doc_id,
            dense_indexer=getattr(retriever, "dense_indexer", None),
            live_retriever=retriever,
        )
    except RegulatoryIngestionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    return _build_ingest_response(result)


@router.post("/admin/sources/{doc_id}/retry", dependencies=[Depends(verify_admin_key)])
def admin_retry_source(
    doc_id: str,
    registry: RegulatorySourceRegistry = Depends(get_regulatory_registry),
    retriever: HybridRetriever = Depends(get_retriever),
) -> Any:
    """Retry ingestion for a failed or pending registered official document."""
    rec = registry.get_source(doc_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Regulatory source '{doc_id}' not found.")

    raw_bytes: Optional[bytes] = None
    filename = f"{rec.doc_id}.pdf"

    local_candidate = Path(rec.file_path) if rec.file_path else None
    if local_candidate and not local_candidate.is_absolute():
        local_candidate = settings.base_dir / local_candidate

    if local_candidate and local_candidate.exists():
        raw_bytes = local_candidate.read_bytes()
        filename = local_candidate.name
    elif rec.source_url:
        try:
            raw_bytes, filename = download_official_pdf(rec.source_url, regulator=rec.regulator)
        except RegulatoryIngestionError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc))
    else:
        raise HTTPException(
            status_code=422,
            detail="Neither a local PDF file nor a source URL is available to retry ingestion.",
        )

    try:
        result = ingest_official_regulatory_pdf(
            raw_bytes,
            filename=filename,
            title=rec.title,
            regulator=rec.regulator,
            doc_type=rec.doc_type,
            registry=registry,
            source_url=rec.source_url,
            publication_date=rec.publication_date,
            effective_date=rec.effective_date,
            last_updated_date=rec.last_updated_date,
            reference_number=rec.reference_number,
            version=rec.version or "1.0",
            status=rec.status,
            superseded_by=rec.superseded_by,
            amends_doc_id=rec.amends_doc_id,
            doc_id=rec.doc_id,
            dense_indexer=getattr(retriever, "dense_indexer", None),
            live_retriever=retriever,
            allow_duplicate_override=True,
        )
    except RegulatoryIngestionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    return _build_ingest_response(result)
